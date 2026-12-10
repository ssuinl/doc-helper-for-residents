"""FastAPI 앱. API 라우트는 이후 단계에서 추가함.

backend 폴더에서 실행: ..\\.venv\\Scripts\\python.exe -m uvicorn app.main:app
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from . import config


@asynccontextmanager
async def lifespan(app: FastAPI):
    if config.AUTORAG_MODE == "mcp":
        from .retrievers import autorag_mcp
        # 시연용 서버를 미리 띄움(시작 약 35초). 기다리지 않고 바로 요청을 받음.
        autorag_mcp.warm_up("demo")
    yield
    if config.AUTORAG_MODE == "mcp":
        from .retrievers import autorag_mcp
        autorag_mcp.close_all()


app = FastAPI(title="외국인 주민 생활 서류 비서", lifespan=lifespan)
