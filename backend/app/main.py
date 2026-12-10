"""FastAPI 앱(명세서 4장).

backend 폴더에서 실행: ..\\.venv\\Scripts\\python.exe -m uvicorn app.main:app
"""
from contextlib import asynccontextmanager
from datetime import date

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from . import config, extractor, llm
from .ask import CORPUS, DocNotFound, answer_question
from .documents import load_documents
from .title_translator import translate_titles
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
    # 시연 서류의 기한·금액을 미리 추출해 두어 첫 서류함 조회가 기다리지 않게 함
    extractor.warm_up("demo")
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


# --- GET /documents(명세서 4.2절) ---
@app.get("/documents")
def list_documents(lang: str = "ko"):
    # lang은 받기만 함. 4.2절 응답에는 번역 항목이 없음(번역 제목은 /deadlines에서 제공).
    docs = sorted(load_documents(CORPUS).values(),
                  key=lambda d: (d.meta.get("received_at") or "", d.doc_id), reverse=True)
    fields = extractor.get_fields_many(docs)
    return [{"doc_id": d.doc_id, "title": d.title, "doc_type": d.meta.get("doc_type"),
             "due_date": fields[d.doc_id]["due_date"], "status": "done", "stage": None} for d in docs]


# --- GET /documents/{doc_id}(명세서 4.4절) ---
@app.get("/documents/{doc_id}")
def get_document(doc_id: str):
    doc = load_documents(CORPUS).get(doc_id)
    if doc is None:
        raise ApiError(404, "NOT_FOUND_DOC", "서류를 찾을 수 없습니다")
    # text는 /ask의 start·end와 같은 기준(documents.py의 Document.text)
    return {"doc_id": doc.doc_id, "status": "done",
            "title": doc.title, "doc_type": doc.meta.get("doc_type"), "issuer": doc.meta.get("issuer"),
            "received_at": doc.meta.get("received_at"),
            "text": doc.text,
            "fields": extractor.get_fields(doc)}


# --- GET /deadlines?lang=(명세서 4.6절) ---
@app.get("/deadlines")
def list_deadlines(lang: str = "ko"):
    lang = lang.strip().lower() or "ko"
    docs = list(load_documents(CORPUS).values())
    fields = extractor.get_fields_many(docs)
    docs = sorted((d for d in docs if fields[d.doc_id]["due_date"]),
                  key=lambda d: (fields[d.doc_id]["due_date"], d.doc_id))  # 기한이 가까운 순
    titles = translate_titles(docs, lang)
    today = date.today()
    return [{"doc_id": d.doc_id, "title": d.title, "title_translated": titles[d.doc_id],
             "due_date": fields[d.doc_id]["due_date"],
             "days_left": (date.fromisoformat(fields[d.doc_id]["due_date"]) - today).days,
             "amount": fields[d.doc_id]["amount"]} for d in docs]


# --- POST /ask(명세서 4.5절) ---
class AskRequest(BaseModel):
    question: str = ""
    lang: str = "ko"
    doc_id: str | None = None


def _ask(req: AskRequest, agent: bool) -> dict:
    question = req.question.strip()
    if not question:
        raise ApiError(400, "EMPTY_QUESTION", "질문을 입력해 주세요")
    try:
        response, _ = answer_question(question, req.lang.strip().lower() or "ko", req.doc_id or None, agent=agent)
    except DocNotFound:
        raise ApiError(404, "NOT_FOUND_DOC", "서류를 찾을 수 없습니다")
    return response


@app.post("/ask")
def ask(req: AskRequest):
    return _ask(req, agent=False)


# --- POST /ask/agent(명세서 4.5.1절, 더 찾아보기): 요청·응답 모양은 /ask와 같음 ---
@app.post("/ask/agent")
def ask_agent(req: AskRequest):
    return _ask(req, agent=True)
