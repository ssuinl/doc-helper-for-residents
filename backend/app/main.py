"""FastAPI 앱(명세서 4장).

backend 폴더에서 실행: ..\\.venv\\Scripts\\python.exe -m uvicorn app.main:app
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from . import config, llm
from .ask import DocNotFound, answer_question
from .llm import LLMError
from .retrievers import SearchError


@asynccontextmanager
async def lifespan(app: FastAPI):
    if config.AUTORAG_MODE == "mcp":
        from .retrievers import autorag_mcp
        # 시연용 서버를 미리 띄움(시작 약 35초). 기다리지 않고 바로 요청을 받음.
        autorag_mcp.warm_up("demo")
    # Qwen 번역·답변 모델에도 짧은 예열 호출을 백그라운드로 1번씩 보냄(첫 호출이 느림)
    llm.warm_up()
    yield
    if config.AUTORAG_MODE == "mcp":
        from .retrievers import autorag_mcp
        autorag_mcp.close_all()


app = FastAPI(title="외국인 주민 생활 서류 비서", lifespan=lifespan)

# 화면 개발 서버(Vite)와 출처가 달라도 부를 수 있게 허용(명세서 4.1절)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# --- 오류 응답(명세서 4.7절): {"error": {"code", "message"}} ---
class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})


@app.exception_handler(ApiError)
async def _api_error(request, exc: ApiError):
    return _error(exc.status, exc.code, exc.message)


@app.exception_handler(LLMError)
async def _llm_error(request, exc: LLMError):
    return _error(502, "LLM_ERROR", "답변 생성에 실패했습니다")


@app.exception_handler(SearchError)
async def _search_error(request, exc: SearchError):
    return _error(502, "SEARCH_ERROR", "검색에 실패했습니다")


@app.exception_handler(RequestValidationError)
async def _validation_error(request, exc: RequestValidationError):
    if request.url.path.startswith("/ask"):
        return _error(400, "EMPTY_QUESTION", "질문을 입력해 주세요")
    return JSONResponse(status_code=422, content={"detail": exc.errors()})


# --- POST /ask(명세서 4.5절) ---
class AskRequest(BaseModel):
    question: str = ""
    lang: str = "ko"
    doc_id: str | None = None


@app.post("/ask")
def ask(req: AskRequest):
    question = req.question.strip()
    if not question:
        raise ApiError(400, "EMPTY_QUESTION", "질문을 입력해 주세요")
    try:
        response, _ = answer_question(question, req.lang.strip().lower() or "ko", req.doc_id or None)
    except DocNotFound:
        raise ApiError(404, "NOT_FOUND_DOC", "서류를 찾을 수 없습니다")
    return response
