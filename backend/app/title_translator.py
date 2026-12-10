"""제목 번역기(명세서 5.2절, 6.6절): 서류·언어별로 1번만 번역해 저장하고 재사용."""
import threading
from concurrent.futures import ThreadPoolExecutor

from . import config, llm
from .cache import JsonCache
from .documents import Document
from .translator import lang_name

_cache = JsonCache(config.CACHE_DIR / "title_translations.json")
_lock = threading.Lock()


def _key(doc: Document, lang: str) -> str:
    return f"{doc.doc_id}|{lang}|{doc.title}"


def translate_titles(docs: list[Document], lang: str) -> dict[str, str | None]:
    """{doc_id: 번역 제목}. 한국어는 원래 제목 그대로. 저장된 번역은 재사용하고 없는 것만 번역(동시 실행)."""
    if lang == "ko":
        return {d.doc_id: d.title for d in docs}
    with _lock:
        missing = [d for d in docs if d.title and _cache.get(_key(d, lang)) is None]

        def work(doc: Document) -> None:
            prompt = llm.fill(llm.load_prompt("translate_title"), lang_name=lang_name(lang), title=doc.title)
            _cache.set(_key(doc, lang), " ".join(llm.chat("translate", prompt).split()))

        if missing:
            with ThreadPoolExecutor(max_workers=6) as pool:
                list(pool.map(work, missing))
        return {d.doc_id: _cache.get(_key(d, lang)) if d.title else None for d in docs}
