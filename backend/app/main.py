"""FastAPI 앱(명세서 4장).

backend 폴더에서 실행: ..\\.venv\\Scripts\\python.exe -m uvicorn app.main:app
"""
from contextlib import asynccontextmanager
from datetime import date

from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, File, Header, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import config, extractor, llm, uploads
from .ask import CORPUS, DocNotFound, answer_question
from .documents import clean_user_id, visible_documents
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
    # 보관 시간(24시간)이 지난 올린 서류를 시작 때와 주기적으로 지움
    uploads.start_cleaner()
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
# 사용자 분리: 화면이 모든 요청에 X-User-Id를 보냄. owner 없는 공용 예시 서류 + 내 서류만 다룸(헤더가 없으면 공용만).
@app.get("/documents")
def list_documents(lang: str = "ko", x_user_id: str | None = Header(default=None)):
    # lang이 한국어가 아니면 항목마다 title_translated를 덧붙임(기한이 없는 서류는 /deadlines에 안 나와
    # 화면이 번역 제목을 얻을 곳이 없었음). lang이 없거나 ko면 4.2절 예시와 같은 키만 돌려줌.
    lang = lang.strip().lower() or "ko"
    uid = clean_user_id(x_user_id)
    docs = sorted(visible_documents(uid, CORPUS).values(),
                  key=lambda d: (d.meta.get("received_at") or "", d.doc_id), reverse=True)
    fields = extractor.get_fields_many(docs)
    # 처리 중이거나 실패한 내 등록 건을 맨 위에 둠
    pending = [{"doc_id": j["doc_id"], "title": None, "doc_type": None, "due_date": None,
                "status": j["status"], "stage": j["stage"]} for j in uploads.jobs_of(uid)]
    done = [{"doc_id": d.doc_id, "title": d.title, "doc_type": d.meta.get("doc_type"),
             "due_date": fields[d.doc_id]["due_date"], "status": "done", "stage": None}
            for d in docs if d.doc_id not in {p["doc_id"] for p in pending}]
    if lang != "ko":
        titles = translate_titles(docs, lang)
        for item in done:
            item["title_translated"] = titles[item["doc_id"]]
    return pending + done


# --- POST /documents(명세서 4.3절): 즉시 202, 처리는 백그라운드 ---
@app.post("/documents")
async def post_document(background: BackgroundTasks, file: UploadFile = File(...),
                        x_user_id: str | None = Header(default=None)):
    if not config.ALLOW_UPLOAD:
        raise ApiError(403, "UPLOAD_DISABLED", "서류 등록이 꺼져 있습니다")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in uploads.IMAGE_TYPES | uploads.TEXT_TYPES:
        raise ApiError(400, "UNSUPPORTED_FILE", "지원하지 않는 파일 형식입니다")
    data = await file.read()
    if not data or len(data) > config.UPLOAD_MAX_MB * 1024 * 1024:
        raise ApiError(400, "UNSUPPORTED_FILE", "지원하지 않는 파일 형식입니다")
    uid = clean_user_id(x_user_id)
    doc_id = uploads.create_job(uid)
    background.add_task(uploads.process, doc_id, data, suffix, uid)
    return JSONResponse(status_code=202, content={"doc_id": doc_id, "status": "processing", "stage": "uploaded"})


# --- GET /documents/{doc_id}(명세서 4.4절) ---
@app.get("/documents/{doc_id}")
def get_document(doc_id: str, x_user_id: str | None = Header(default=None)):
    uid = clean_user_id(x_user_id)
    job = uploads.get_job(doc_id, uid)
    if job and job["status"] == "processing":
        return {"doc_id": doc_id, "status": "processing", "stage": job["stage"]}
    if job:  # 처리 실패: 조회 자체는 성공이므로 200
        return {"doc_id": doc_id, "status": "failed",
                "error": {"code": job["error"], "message": uploads.ERRORS[job["error"]]}}
    doc = visible_documents(uid, CORPUS).get(doc_id)
    if doc is None:  # 없는 서류와 남의 서류를 구분하지 않음
        raise ApiError(404, "NOT_FOUND_DOC", "서류를 찾을 수 없습니다")
    # text는 /ask의 start·end와 같은 기준(documents.py의 Document.text)
    return {"doc_id": doc.doc_id, "status": "done",
            "title": doc.title, "doc_type": doc.meta.get("doc_type"), "issuer": doc.meta.get("issuer"),
            "received_at": doc.meta.get("received_at"),
            "text": doc.text,
            "fields": extractor.get_fields(doc)}


# --- GET /deadlines?lang=(명세서 4.6절) ---
@app.get("/deadlines")
def list_deadlines(lang: str = "ko", x_user_id: str | None = Header(default=None)):
    lang = lang.strip().lower() or "ko"
    docs = list(visible_documents(clean_user_id(x_user_id), CORPUS).values())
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


def _ask(req: AskRequest, agent: bool, x_user_id: str | None) -> dict:
    question = req.question.strip()
    if not question:
        raise ApiError(400, "EMPTY_QUESTION", "질문을 입력해 주세요")
    try:
        response, _ = answer_question(question, req.lang.strip().lower() or "ko", req.doc_id or None, agent=agent,
                                      user_id=clean_user_id(x_user_id))
    except DocNotFound:
        raise ApiError(404, "NOT_FOUND_DOC", "서류를 찾을 수 없습니다")
    return response


@app.post("/ask")
def ask(req: AskRequest, x_user_id: str | None = Header(default=None)):
    return _ask(req, agent=False, x_user_id=x_user_id)


# --- POST /ask/agent(명세서 4.5.1절, 더 찾아보기): 요청·응답 모양은 /ask와 같음 ---
@app.post("/ask/agent")
def ask_agent(req: AskRequest, x_user_id: str | None = Header(default=None)):
    if not config.AGENT_ENABLED:
        raise ApiError(503, "AGENT_DISABLED", "더 찾아보기가 꺼져 있습니다")
    return _ask(req, agent=True, x_user_id=x_user_id)


# --- 화면(배포용): frontend/dist가 있으면 / 에서 같이 띄움 ---
# 맨 마지막에 붙이므로 위의 API 경로가 항상 우선함. 화면은 hash 라우팅이라 index.html만 나오면 됨.
if (config.FRONTEND_DIST / "index.html").is_file():
    app.mount("/", StaticFiles(directory=config.FRONTEND_DIST, html=True), name="frontend")
