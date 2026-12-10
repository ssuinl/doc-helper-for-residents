"""질의응답 흐름(명세서 4.5절, 5.1절): 질문 번역 → 검색 → 답변 생성 → 인용문 검증."""
import logging
import time
from functools import lru_cache

from . import config, llm
from .documents import strip_front_matter, visible_documents
from .retrievers import get_retriever
from .retrievers.autorag_agent import agent_search
from .translator import lang_name, translate_question
from .verifier import verify

log = logging.getLogger("uvicorn.error")

CORPUS = "demo"  # 서비스는 시연용 색인만 사용(명세서 5.3절)


class DocNotFound(Exception):
    """요청한 doc_id가 서류함에 없음(NOT_FOUND_DOC)."""


def build_context(results: list[dict], docs: dict) -> str:
    """검색 결과를 답변 프롬프트의 [서류 조각] 형식으로 만듦. 앞부분 정보는 빼고 본문만 넣음."""
    blocks = []
    for r in results:
        doc = docs.get(r["doc_id"])
        title = doc.title if doc else ""
        blocks.append(f"[doc_id: {r['doc_id']} | {title}]\n{strip_front_matter(r['text'])}\n")
    return "\n".join(blocks)


def generate_answer(question: str, lang: str, results: list[dict], docs: dict, retry: bool = False) -> dict:
    """답변 생성기(6.5절). 출력: {answer, not_found, citations[{doc_id, quote}]}

    retry=True면 '인용은 원문 글자 그대로만' 조건을 강조한 문단을 덧붙임.
    """
    prompt = llm.fill(llm.load_prompt("answer"), lang_name=lang_name(lang),
                      documents=build_context(results, docs), question=question)
    if retry:
        prompt += llm.load_prompt("answer_retry")
    return llm.chat_json("answer", prompt)


@lru_cache(maxsize=64)
def not_found_notice(lang: str) -> str:
    """선택 언어의 '서류 원문에서 근거를 찾지 못했다' 안내(번역 모델, 언어별 1회만 호출)."""
    return llm.chat("translate", llm.fill(llm.load_prompt("not_found_notice"), lang_name=lang_name(lang)))


def answer_question(question: str, lang: str, doc_id: str | None = None,
                    agent: bool = False, user_id: str | None = None, corpus: str = CORPUS) -> tuple[dict, dict]:
    """반환: (4.5절 응답, 단계별 걸린 시간·중간 결과). 실패는 LLMError·SearchError·DocNotFound.

    corpus는 서비스에서는 항상 시연 서류함. 평가(답변 지표)만 평가용 서류함을 넘김.
    agent=True면 검색만 AutoRAG Agent 본 기능으로 바꿈(/ask/agent). 답변 생성·인용 검증은 같음.
    """
    docs = visible_documents(user_id, corpus)  # 공용 예시 서류 + 내 서류만 근거로 씀
    if doc_id and doc_id not in docs:
        raise DocNotFound(doc_id)
    info: dict = {}

    t = time.time()
    question_ko = translate_question(question, lang)
    info["translate_s"], info["question_ko"] = time.time() - t, question_ko

    t = time.time()
    if agent:
        # 더 찾아보기(4.5.1절): 에이전트가 고른 서류의 본문 전체를 근거로 씀(에이전트 답변 문장은 안 씀)
        ids = [i for i in agent_search(question_ko, mode=config.AUTORAG_AGENT_MODE) if i in docs and (not doc_id or i == doc_id)]
        results = [{"doc_id": i, "text": docs[i].text, "score": 0.0} for i in ids]
    else:
        results = get_retriever("autorag", corpus).search(question_ko, doc_id, allowed=set(docs))
        if doc_id and not results:
            # 특정 서류 질의인데 검색 조각에 그 서류가 없으면 서류 본문 전체를 근거로 씀
            results = [{"doc_id": doc_id, "text": docs[doc_id].text, "score": 0.0}]
    info["search_s"], info["retrieved"] = time.time() - t, [r["doc_id"] for r in results]
    if not agent:
        log.info("[AutoRAG Agent] autorag.search %.1fs → %s", info["search_s"], ", ".join(info["retrieved"]))

    if not results:
        # 에이전트도 근거 서류를 못 찾음: 답변 생성 없이 근거 없음 안내
        info.update({"answer_s": 0.0, "verify_s": 0.0, "cited": 0, "passed": 0, "first_cited": 0, "first_passed": 0,
                     "regenerated": False, "notice_replaced": False})
        return {"answer": not_found_notice(lang), "not_found": True, "citations": []}, info

    t = time.time()
    raw = generate_answer(question, lang, results, docs)
    info["answer_s"] = time.time() - t

    t = time.time()
    response, stats = verify(raw, docs)
    info["verify_s"] = time.time() - t
    info["regenerated"], info["notice_replaced"] = False, False
    info["first_cited"], info["first_passed"] = stats["cited"], stats["passed"]  # 재생성 전 기준(인용 통과율)

    # 모델은 답을 냈는데 인용이 전부 탈락한 경우: 조건을 강조해 1회만 다시 생성
    if raw.get("not_found") is not True and stats["passed"] == 0:
        info["regenerated"] = True
        log.info("[ask] 인용 %d개 전부 탈락 → 답변 1회 재생성", stats["cited"])
        t = time.time()
        raw = generate_answer(question, lang, results, docs, retry=True)
        info["answer_s"] += time.time() - t
        t = time.time()
        response, stats = verify(raw, docs)
        info["verify_s"] += time.time() - t
        # 그래도 전부 탈락하면 검증 안 된 답을 버리고 안내 문구로 바꿈
        if raw.get("not_found") is not True and stats["passed"] == 0:
            info["notice_replaced"] = True
            response = {"answer": not_found_notice(lang), "not_found": True, "citations": []}

    info.update(stats)
    log.info("[ask] 번역 %.1fs | 검색 %.1fs | 답변 %.1fs | 검증 %.3fs | 인용 %d개 중 %d개 통과 | "
             "재생성=%s 안내교체=%s not_found=%s",
             info["translate_s"], info["search_s"], info["answer_s"], info["verify_s"],
             stats["cited"], stats["passed"], info["regenerated"], info["notice_replaced"], response["not_found"])
    return response, info
