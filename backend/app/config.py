"""설정. 경로·실행 파일 이름은 모두 환경 변수(.env)로 바꿀 수 있음.

상대 경로는 저장소 루트 기준으로 해석함(Windows·Linux 공통).
"""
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


# AutoRAG CLI: Windows는 autorag.cmd, 그 외는 autorag. 전체 경로를 넣어도 됨.
AUTORAG_BIN = os.environ.get("AUTORAG_BIN") or ("autorag.cmd" if os.name == "nt" else "autorag")
AUTORAG_TIMEOUT = float(os.environ.get("AUTORAG_TIMEOUT") or 60)

# 서류함(corpus)별 AutoRAG 설정 파일과 서류 폴더
AUTORAG_CONFIGS = {
    "eval": _path("AUTORAG_CONFIG_EVAL", ".autorag/eval.json"),
    "demo": _path("AUTORAG_CONFIG_DEMO", ".autorag/demo.json"),
}
DOCS_DIRS = {
    "eval": _path("EVAL_DOCS_DIR", "data/eval_docs"),
    "demo": _path("DEMO_DOCS_DIR", "data/demo_docs"),
}

# 기본 RAG
EMBED_MODEL = os.environ.get("EMBED_MODEL") or "Qwen/Qwen3-Embedding-0.6B"
QDRANT_PATH = _path("QDRANT_PATH", ".qdrant")
