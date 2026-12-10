"""Qwen API 호출(OpenAI 호환). temperature 0, 타임아웃, 1회 재시도(명세서 6.1절, 14장)."""
import base64
import json
import logging
import threading
import time
from functools import lru_cache

from . import config

log = logging.getLogger("uvicorn.error")


class LLMError(Exception):
    """Qwen 호출 실패 또는 JSON 형식 오류. API에서는 LLM_ERROR(502)로 바꿈(명세서 4.7절)."""


@lru_cache(maxsize=1)
def _client():
    from openai import OpenAI
    if not config.QWEN_API_KEY or not config.QWEN_BASE_URL:
        raise LLMError(".env에 QWEN_API_KEY, QWEN_BASE_URL이 없음")
    return OpenAI(api_key=config.QWEN_API_KEY, base_url=config.QWEN_BASE_URL,
                  timeout=config.QWEN_TIMEOUT, max_retries=0)


def load_prompt(name: str) -> str:
    return (config.PROMPTS_DIR / f"{name}.txt").read_text(encoding="utf-8")


def fill(template: str, **values: str) -> str:
    """{이름} 자리만 바꿈. 프롬프트 안의 JSON 중괄호는 그대로 둠."""
    for key, value in values.items():
        template = template.replace("{" + key + "}", value)
    return template


def chat(role: str, prompt: str, json_mode: bool = False, image: tuple[bytes, str] | None = None) -> str:
    """role: models.json의 키(translate, answer 등). 실패하면 1회 재시도 후 LLMError.

    image=(바이트, MIME 종류)를 주면 사진과 함께 보냄(판독기).
    """
    model = config.MODELS[role]
    kwargs = {"response_format": {"type": "json_object"}} if json_mode else {}
    content = prompt
    if image is not None:
        data_url = f"data:{image[1]};base64,{base64.b64encode(image[0]).decode('ascii')}"
        content = [{"type": "image_url", "image_url": {"url": data_url}}, {"type": "text", "text": prompt}]
        kwargs["timeout"] = config.QWEN_VISION_TIMEOUT
    last: Exception | None = None
    for attempt in (1, 2):
        t = time.time()
        try:
            res = _client().chat.completions.create(
                model=model, messages=[{"role": "user", "content": content}], temperature=0, **kwargs)
            text = (res.choices[0].message.content or "").strip()
            log.info("[Qwen API] %s %s %.1fs", model, role, time.time() - t)
            if text:
                return text
            last = LLMError("빈 응답")
        except LLMError:
            raise
        except Exception as e:  # noqa: BLE001 - 타임아웃·네트워크·API 오류 모두 재시도 대상
            last = e
            log.warning("[Qwen API] %s %s 실패(%d회차): %r", model, role, attempt, e)
    raise LLMError(f"Qwen 호출 실패: {last!r}")


def warm_up(roles: tuple[str, ...] = ("translate", "answer")) -> None:
    """백엔드 시작 시 호출: 모델별로 짧은 호출을 백그라운드로 1번씩 보내 첫 질문의 지연을 줄임.

    기다리지 않고 바로 반환하며, 실패해도 서비스에는 영향 없음(로그만 남김).
    """
    def run(role: str) -> None:
        try:
            chat(role, "OK라고만 답하세요.")
        except Exception as e:  # noqa: BLE001
            log.warning("[Qwen API] 예열 실패(%s): %r", role, e)

    seen = set()
    for role in roles:
        model = config.MODELS.get(role)
        if model and model not in seen:
            seen.add(model)
            threading.Thread(target=run, args=(role,), name=f"qwen-warmup-{role}", daemon=True).start()


def chat_json(role: str, prompt: str) -> dict:
    """JSON 출력 모드. 형식 오류면 1회 재요청, 또 틀리면 LLMError."""
    for _ in (1, 2):
        text = chat(role, prompt, json_mode=True)
        try:
            data = json.loads(text)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass
        log.warning("[Qwen API] %s JSON 형식 오류, 재요청", role)
    raise LLMError("JSON 형식 오류")
