"""검색기 공통: 서류 메타데이터 읽기, 조각 20개 → 서로 다른 서류 5개 축약(명세서 5.3절)."""
from functools import lru_cache
from pathlib import Path

FETCH_K = 20  # 검색기에서 받는 조각 수
TOP_DOCS = 5  # 반환할 서로 다른 서류 수


class SearchError(Exception):
    """검색 실패. API에서는 SEARCH_ERROR(502)로 바꿈(명세서 4.7절)."""


def parse_front_matter(text: str) -> dict:
    """'---'로 감싼 앞부분 정보를 key: value 사전으로 읽음."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    meta = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        key, sep, value = line.partition(":")
        if sep:
            meta[key.strip()] = value.strip()
    return meta


@lru_cache(maxsize=1024)
def _read_meta(path: str, mtime: float) -> dict:
    return parse_front_matter(Path(path).read_text(encoding="utf-8"))


def doc_meta(path: Path) -> dict:
    """서류 파일의 앞부분 정보. 파일이 바뀌면 다시 읽음."""
    return _read_meta(str(path), path.stat().st_mtime)


def collapse(chunks: list[dict], top: int = TOP_DOCS) -> list[dict]:
    """조각 목록(순위순, 각 {doc_id, text, score, pos})을 서류 단위로 묶음.

    서류 점수 = 그 서류 조각 중 최고 점수, text = 그 서류 조각들을 원문 위치 순서로 이어 붙임.
    """
    groups: dict[str, dict] = {}
    for c in chunks:
        g = groups.setdefault(c["doc_id"], {"doc_id": c["doc_id"], "score": c["score"], "parts": []})
        g["score"] = max(g["score"], c["score"])
        g["parts"].append((c["pos"], c["text"]))
    # 같은 점수면 먼저 나온 서류가 앞(정렬 안정성)
    docs = sorted(groups.values(), key=lambda g: g["score"], reverse=True)[:top]
    result = []
    for g in docs:
        seen, texts = set(), []
        for _, t in sorted(g["parts"], key=lambda p: p[0]):
            if t not in seen:
                seen.add(t)
                texts.append(t.strip())
        result.append({"doc_id": g["doc_id"], "text": "\n\n".join(texts), "score": float(g["score"])})
    return result
