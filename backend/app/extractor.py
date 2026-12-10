"""추출기(명세서 5.2절, 6.3절): 본문에서 {title, doc_type, issuer, due_date, amount, method}를 뽑음.

서류함에 이미 있는 서류는 제목·종류·기관을 앞부분 정보에서 읽고, 앞부분 정보에 없는
기한·금액·납부 방법(fields)만 추출 결과를 씀. 결과는 서류별로 한 번만 만들어 저장하고 재사용함.
"""
import hashlib
import logging
import re
import threading
from concurrent.futures import ThreadPoolExecutor

from . import config, llm
from .cache import JsonCache
from .documents import Document, load_documents

log = logging.getLogger("uvicorn.error")

DOC_TYPES = ("고지서", "안내문", "계약서", "병원", "학교")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_cache = JsonCache(config.CACHE_DIR / "fields.json")
_lock = threading.Lock()


def _text_or_none(value) -> str | None:
    return value.strip() if isinstance(value, str) and value.strip() and value.strip().lower() != "null" else None


def extract(text: str) -> dict:
    """본문 → 6개 항목. 값이 없거나 형식이 맞지 않으면 None(명세서 5.2절). 실패하면 llm.LLMError."""
    raw = llm.chat_json("extract", llm.fill(llm.load_prompt("extract"), text=text))
    due = _text_or_none(raw.get("due_date"))
    amount = raw.get("amount")
    if isinstance(amount, str) and amount.replace(",", "").strip().isdigit():
        amount = int(amount.replace(",", "").strip())
    doc_type = _text_or_none(raw.get("doc_type"))
    return {
        "title": _text_or_none(raw.get("title")),
        "doc_type": doc_type if doc_type in DOC_TYPES else None,
        "issuer": _text_or_none(raw.get("issuer")),
        "due_date": due if due and _DATE.match(due) else None,
        "amount": amount if isinstance(amount, int) and not isinstance(amount, bool) else None,
        "method": _text_or_none(raw.get("method")),
    }


def _key(doc: Document) -> str:
    return f"{doc.doc_id}|{hashlib.sha1(doc.text.encode('utf-8')).hexdigest()[:12]}"


def get_fields_many(docs: list[Document]) -> dict[str, dict]:
    """{doc_id: {due_date, amount, method}}. 저장된 값은 재사용하고, 없는 서류만 Qwen으로 추출(동시 실행)."""
    with _lock:  # 예열과 요청이 겹쳐도 같은 서류를 두 번 추출하지 않게 함
        missing = [d for d in docs if _cache.get(_key(d)) is None]

        def work(doc: Document) -> None:
            _cache.set(_key(doc), extract(doc.text))

        if missing:
            with ThreadPoolExecutor(max_workers=6) as pool:
                list(pool.map(work, missing))
        result = {}
        for d in docs:
            e = _cache.get(_key(d))
            result[d.doc_id] = {"due_date": e["due_date"], "amount": e["amount"], "method": e["method"]}
        return result


def remember(doc: Document, info: dict) -> None:
    """이미 추출한 결과를 저장해 둠(서류 등록 때 같은 본문을 두 번 추출하지 않게 함)."""
    _cache.set(_key(doc), info)


def get_fields(doc: Document) -> dict:
    return get_fields_many([doc])[doc.doc_id]


def warm_up(corpus: str = "demo") -> None:
    """백엔드 시작 시 호출: 서류함 서류의 기한·금액을 백그라운드로 미리 추출(기다리지 않음)."""
    def run() -> None:
        try:
            get_fields_many(list(load_documents(corpus).values()))
        except Exception as e:  # noqa: BLE001
            log.warning("[추출기] 미리 추출 실패: %r", e)

    threading.Thread(target=run, name="extract-warmup", daemon=True).start()
