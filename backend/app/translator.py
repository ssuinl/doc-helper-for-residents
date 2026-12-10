"""질문 번역기(명세서 5.5절, 6.4절). 서비스(/ask)와 평가의 번역 검색기가 함께 씀."""
from . import llm

# 답변 프롬프트의 {lang_name}에 넣는 언어 이름(ISO 639-1)
LANG_NAMES = {
    "ko": "한국어", "en": "영어", "zh": "중국어", "vi": "베트남어",
    "ja": "일본어", "th": "태국어", "ne": "네팔어", "uz": "우즈베크어",
}


def lang_name(lang: str) -> str:
    return LANG_NAMES.get(lang, f"언어 코드 '{lang}'에 해당하는 언어")


def translate_question(question: str, lang: str | None = None) -> str:
    """모국어 질문을 한국어로 번역. 한국어 질문은 그대로 돌려줌. 실패하면 llm.LLMError."""
    if lang == "ko":
        return question
    prompt = llm.fill(llm.load_prompt("translate_question"), question=question)
    return llm.chat("translate", prompt)
