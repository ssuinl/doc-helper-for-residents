"""서류함 읽기. 서류 본문 text의 기준을 여기 한 곳에서 정함.

text = 앞부분 정보(front matter)를 뺀 본문(앞뒤 빈 줄 제거, 줄바꿈은 \\n).
/ask의 start·end와 GET /documents/{doc_id}의 text가 같은 기준을 써야 하이라이트 위치가 맞음.
"""
from dataclasses import dataclass
from pathlib import Path

from . import config
from .retrievers.common import parse_front_matter


@dataclass(frozen=True)
class Document:
    doc_id: str
    meta: dict
    text: str
    path: Path

    @property
    def title(self) -> str | None:
        return self.meta.get("title")


def strip_front_matter(raw: str) -> str:
    """'---' 블록으로 시작하면 그 블록을 뺀 나머지를 돌려줌."""
    lines = raw.splitlines()
    if lines and lines[0].strip() == "---":
        for i, line in enumerate(lines[1:], 1):
            if line.strip() == "---":
                return "\n".join(lines[i + 1:]).strip()
    return raw.strip()


_cache: dict[str, tuple[tuple, dict[str, Document]]] = {}


def load_documents(corpus: str = "demo") -> dict[str, Document]:
    """서류함의 모든 서류를 {doc_id: Document}로. 폴더가 바뀌면 다시 읽음."""
    files = sorted(config.DOCS_DIRS[corpus].glob("*.md"))
    stamp = tuple((f.name, f.stat().st_mtime_ns) for f in files)
    cached = _cache.get(corpus)
    if cached and cached[0] == stamp:
        return cached[1]
    docs = {}
    for f in files:
        raw = f.read_text(encoding="utf-8")
        meta = parse_front_matter(raw)
        if meta.get("doc_id"):
            docs[meta["doc_id"]] = Document(meta["doc_id"], meta, strip_front_matter(raw), f)
    _cache[corpus] = (stamp, docs)
    return docs
