"""설정. 경로·실행 파일 이름은 모두 환경 변수(.env)로 바꿀 수 있음.

상대 경로는 저장소 루트 기준으로 해석함(Windows·Linux 공통).
"""
import json
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

# 내려받은 임베딩 모델만 사용(명세서 5.3절). sentence_transformers 불러오기 전에 설정해야 함.
os.environ.setdefault("HF_HUB_OFFLINE", "1")


def _path(name: str, default: str) -> Path:
    p = Path(os.environ.get(name) or default)
    return p if p.is_absolute() else ROOT / p


# AutoRAG 호출 방식: mcp(기본, 서버를 띄워 재사용) 또는 cli(매번 실행, 대체 경로)
AUTORAG_MODE = (os.environ.get("AUTORAG_MODE") or "mcp").lower()
# 실행 파일: Windows는 .cmd, 그 외는 확장자 없음. 전체 경로를 넣어도 됨.
AUTORAG_BIN = os.environ.get("AUTORAG_BIN") or ("autorag.cmd" if os.name == "nt" else "autorag")
AUTORAG_MCP_BIN = os.environ.get("AUTORAG_MCP_BIN") or ("autorag-mcp.cmd" if os.name == "nt" else "autorag-mcp")
AUTORAG_TIMEOUT = float(os.environ.get("AUTORAG_TIMEOUT") or 60)  # 검색 1건 제한 시간(초)
AUTORAG_MCP_START_TIMEOUT = float(os.environ.get("AUTORAG_MCP_START_TIMEOUT") or 180)  # MCP 서버 시작 제한 시간(초)

# 더 찾아보기(에이전트 본 기능, `autorag search`): 시연 색인을 쓰는 에이전트용 설정 파일
AUTORAG_AGENT_CONFIG = _path("AUTORAG_AGENT_CONFIG", ".autorag/demo_agent.json")
AUTORAG_AGENT_CONFIG_EVAL = _path("AUTORAG_AGENT_CONFIG_EVAL", ".autorag/eval_agent.json")  # 표본 평가용
# 더 찾아보기(/ask/agent)를 끌 수 있게 함(기본 켜짐). 0이면 503 AGENT_DISABLED
AGENT_ENABLED = (os.environ.get("AGENT_ENABLED") or "1").strip().lower() not in ("0", "false", "no", "off")
# 서비스의 더 찾아보기 실행 모드. local = 서류함만 검색(사용자 질문이 웹 검색으로 나가지 않게 함)
AUTORAG_AGENT_MODE = (os.environ.get("AUTORAG_AGENT_MODE") or "local").strip()
AUTORAG_AGENT_TIMEOUT = float(os.environ.get("AUTORAG_AGENT_TIMEOUT") or 180)  # 제한 시간(초)

# 서류함(corpus)별 AutoRAG 설정 파일과 서류 폴더
AUTORAG_CONFIGS = {
    "eval": _path("AUTORAG_CONFIG_EVAL", ".autorag/eval.json"),
    "demo": _path("AUTORAG_CONFIG_DEMO", ".autorag/demo.json"),
}
DOCS_DIRS = {
    "eval": _path("EVAL_DOCS_DIR", "data/eval_docs"),
    "demo": _path("DEMO_DOCS_DIR", "data/demo_docs"),
}

# Qwen API(OpenAI 호환). 키와 주소는 .env에만 둠.
QWEN_API_KEY = os.environ.get("QWEN_API_KEY") or ""
QWEN_BASE_URL = os.environ.get("QWEN_BASE_URL") or ""
QWEN_TIMEOUT = float(os.environ.get("QWEN_TIMEOUT") or 45)  # 호출 1회 제한 시간(초)
# 모델명은 설정 파일(backend/models.json)에만 둠(명세서 6.1절)
MODELS = json.loads(_path("MODELS_FILE", "backend/models.json").read_text(encoding="utf-8"))
PROMPTS_DIR = _path("PROMPTS_DIR", "backend/prompts")
# Qwen 결과 저장소(기한·금액 추출, 제목 번역). 실행 중 생기는 파일이라 커밋하지 않음.
CACHE_DIR = _path("CACHE_DIR", "data/cache")

# 화면 빌드 결과(npm run build). 이 폴더가 있으면 백엔드가 / 에서 화면도 같이 띄움(배포용)
FRONTEND_DIST = _path("FRONTEND_DIST", "frontend/dist")

# 서류 등록(명세서 4.3절). 올린 서류는 시연 서류함 아래 uploads 폴더에 저장(커밋 제외)
UPLOADS_DIR = DOCS_DIRS["demo"] / "uploads"
ALLOW_UPLOAD = (os.environ.get("ALLOW_UPLOAD") or "1").strip().lower() not in ("0", "false", "no", "off")
UPLOAD_TTL_HOURS = float(os.environ.get("UPLOAD_TTL_HOURS") or 24)  # 올린 서류 보관 시간
UPLOAD_MAX_MB = float(os.environ.get("UPLOAD_MAX_MB") or 10)
# 색인 갱신 뒤 MCP 서버를 항상 다시 띄울지(기본: 새 서류를 못 찾을 때만 다시 띄움)
MCP_RESTART_AFTER_REFRESH = (os.environ.get("MCP_RESTART_AFTER_REFRESH") or "0").strip().lower() in ("1", "true", "yes", "on")
QWEN_VISION_TIMEOUT = float(os.environ.get("QWEN_VISION_TIMEOUT") or 90)  # 사진 판독 1회 제한 시간(초)

# 기본 RAG
EMBED_MODEL = os.environ.get("EMBED_MODEL") or "Qwen/Qwen3-Embedding-0.6B"
QDRANT_PATH = _path("QDRANT_PATH", ".qdrant")
