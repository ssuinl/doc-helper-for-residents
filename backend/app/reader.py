"""판독기(명세서 5.2절, 6.2절): 사진 → 한국어 본문. 번역·요약 없이 그대로 옮김."""
from . import llm

MIME = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}
UNREADABLE = "[판독 불가]"


class OcrError(Exception):
    """사진의 글자를 읽지 못함(OCR_FAILED)."""


def read_image(data: bytes, suffix: str) -> str:
    try:
        text = llm.chat("vision", llm.load_prompt("read_image"), image=(data, MIME[suffix]))
    except llm.LLMError as e:
        raise OcrError(str(e)) from e
    text = text.strip()
    if text.startswith("```"):  # 코드 블록으로 감싸서 답한 경우 벗김
        text = text.strip("`").split("\n", 1)[-1].strip()
    if len(text.replace(UNREADABLE, "").strip()) < 20:
        raise OcrError("읽은 글자가 거의 없음")
    return text
