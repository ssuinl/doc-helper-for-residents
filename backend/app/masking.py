"""저장 전 가리기: 올린 서류 본문에서 민감한 번호를 ●로 바꿈.

대상: 주민·외국인등록번호(000000-0000000), 카드번호(4자리씩 4묶음, 일부 * 포함), '여권번호' 글자 뒤의 값.
납부 계좌·금액·기한·기관 전화는 건드리지 않음(계좌 581-007-221505, 전화 1588-5788 같은 모양은 해당 없음).
"""
import re

DOT = "●"
_DIGITISH = r"[\dXx*＊]"
_RRN = re.compile(rf"(?<![\d-])(\d{{6}})(\s*[-–]\s*)({_DIGITISH}{{7}})(?![\d-])")
_CARD = re.compile(rf"(?<![\d-])({_DIGITISH}{{4}})([- ])({_DIGITISH}{{4}})\2({_DIGITISH}{{4}})\2({_DIGITISH}{{4}})(?![\d-])")
_PASSPORT = re.compile(r"(여권\s*번호\s*[:：]?\s*)([A-Za-z0-9]{5,12})")


def mask(text: str) -> tuple[str, dict]:
    """반환: (가린 본문, {rrn, card, passport} 가린 개수)."""
    counts = {}
    text, counts["rrn"] = _RRN.subn(lambda m: DOT * 6 + "-" + DOT * 7, text)
    text, counts["card"] = _CARD.subn(lambda m: m.group(2).join([DOT * 4] * 4), text)
    text, counts["passport"] = _PASSPORT.subn(lambda m: m.group(1) + DOT * len(m.group(2)), text)
    return text, counts
