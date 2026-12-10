"""인용문 검증기(명세서 5.6절). 생성형 AI가 아닌 규칙 코드.

1. 공백·줄바꿈을 정규화한 뒤 quote가 해당 서류 원문에 글자 그대로 있을 때만 통과.
2. 통과한 인용에 원문 내 위치(start, end)를 붙임. text[start:end]가 인용 구절임.
3. 통과 못 한 인용은 버리고, 남은 인용이 없으면 not_found를 true로 바꿈.
4. 유사도 허용 없음(12월 20일과 12월 26일은 다른 글자).
"""
from .documents import Document


def _normalize(text: str) -> tuple[str, list[int]]:
    """연속 공백·줄바꿈을 공백 1개로 줄인 문자열과, 각 글자의 원문 위치 목록."""
    chars: list[str] = []
    index: list[int] = []
    pending_space = False
    for i, ch in enumerate(text):
        if ch.isspace():
            pending_space = bool(chars)
            continue
        if pending_space:
            chars.append(" ")
            index.append(i - 1)
            pending_space = False
        chars.append(ch)
        index.append(i)
    return "".join(chars), index


def locate(quote: str, text: str) -> tuple[int, int] | None:
    """quote가 text 안에 있으면 원문 기준 (start, end), 없으면 None."""
    q, _ = _normalize(quote)
    if not q:
        return None
    norm, index = _normalize(text)
    pos = norm.find(q)
    if pos < 0:
        return None
    return index[pos], index[pos + len(q) - 1] + 1


def verify(answer: dict, docs: dict[str, Document]) -> tuple[dict, dict]:
    """답변 생성기 출력 {answer, not_found, citations[{doc_id, quote}]}을 검증.

    반환: (명세서 4.5절 응답 모양, {"cited": 모델이 낸 인용 수, "passed": 통과한 수})
    """
    raw = answer.get("citations")
    raw = raw if isinstance(raw, list) else []
    not_found = answer.get("not_found") is True
    citations, seen = [], set()
    for c in raw:
        if not isinstance(c, dict):
            continue
        doc = docs.get(str(c.get("doc_id") or ""))
        quote = c.get("quote")
        if doc is None or not isinstance(quote, str):
            continue
        span = locate(quote, doc.text)
        if span is None or (doc.doc_id, span) in seen:
            continue
        seen.add((doc.doc_id, span))
        start, end = span
        citations.append({"doc_id": doc.doc_id, "title": doc.title,
                          "quote": doc.text[start:end], "start": start, "end": end})
    stats = {"cited": len(raw), "passed": len(citations)}
    if not_found or not citations:
        return {"answer": str(answer.get("answer") or ""), "not_found": True, "citations": []}, stats
    return {"answer": str(answer.get("answer") or ""), "not_found": False, "citations": citations}, stats
