"""질의응답 흐름(명세서 4.5절, 5.1절): 질문 번역 → 검색 → 답변 생성 → 인용문 검증."""
import logging
import time

from . import llm
from .documents import load_documents, strip_front_matter
from .retrievers import get_retriever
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


def generate_answer(question: str, lang: str, results: list[dict], docs: dict) -> dict:
    """답변 생성기(6.5절). 출력: {answer, not_found, citations[{doc_id, quote}]}"""
    prompt = llm.fill(llm.load_prompt("answer"), lang_name=lang_name(lang),
                      documents=build_context(results, docs), question=question)
    return llm.chat_json("answer", prompt)


def answer_question(question: str, lang: str, doc_id: str | None = None) -> tuple[dict, dict]:
    """반환: (4.5절 응답, 단계별 걸린 시간·중간 결과). 실패는 LLMError·SearchError·DocNotFound."""
    docs = load_documents(CORPUS)
    if doc_id and doc_id not in docs:
        raise DocNotFound(doc_id)
    info: dict = {}

    t = time.time()
    question_ko = translate_question(question, lang)
    info["translate_s"], info["question_ko"] = time.time() - t, question_ko

    t = time.time()
    results = get_retriever("autorag", CORPUS).search(question_ko, doc_id)
    if doc_id and not results:
        # 특정 서류 질의인데 검색 조각에 그 서류가 없으면 서류 본문 전체를 근거로 씀
        results = [{"doc_id": doc_id, "text": docs[doc_id].text, "score": 0.0}]
    info["search_s"], info["retrieved"] = time.time() - t, [r["doc_id"] for r in results]
    log.info("[AutoRAG Agent] autorag.search %.1fs → %s", info["search_s"], ", ".join(info["retrieved"]))

    t = time.time()
    raw = generate_answer(question, lang, results, docs)
    info["answer_s"] = time.time() - t

    t = time.time()
    response, stats = verify(raw, docs)
    info["verify_s"] = time.time() - t
    info.update(stats)
    log.info("[ask] 번역 %.1fs | 검색 %.1fs | 답변 %.1fs | 검증 %.3fs | 인용 %d개 중 %d개 통과 | not_found=%s",
             info["translate_s"], info["search_s"], info["answer_s"], info["verify_s"],
             stats["cited"], stats["passed"], response["not_found"])
    return response, info
