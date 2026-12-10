"""AutoRAG 검색기(명세서 5.3절).

호출 방식은 AUTORAG_MODE로 고름.
- mcp(기본): 서류함별로 띄워 둔 autorag-mcp 서버의 autorag.search 호출(1건 약 3초).
- cli: `autorag lite retrieve`를 매번 subprocess로 호출(1건 약 35초). 대체 경로.
두 방식 모두 조각 20개를 받아 같은 collapse로 서로 다른 서류 5개로 축약함.
"""
import json
import shutil
import subprocess
from pathlib import Path

from .. import config
from .common import FETCH_K, SearchError, collapse, doc_meta


def _to_chunks(results: list[dict]) -> list[dict]:
    """AutoRAG 결과(results[]: source, score, content, metadata)를 [{doc_id, text, score, pos}]로 변환."""
    chunks = []
    for r in results:
        path = Path(r["source"])
        doc_id = doc_meta(path).get("doc_id") if path.exists() else None
        if not doc_id:
            continue  # 서류함 밖 파일·메타데이터 없는 파일은 제외
        content = r.get("content", "")
        # content 첫 줄은 내부 색인 경로(files/...)라서 제거
        first, _, rest = content.partition("\n")
        if first.startswith("files/"):
            content = rest
        meta = r.get("metadata") or {}
        chunks.append({"doc_id": doc_id, "text": content, "score": float(r.get("score") or 0),
                       "pos": meta.get("lineNumber", 0)})
    return chunks


class AutoRagRetriever:
    def __init__(self, corpus: str = "eval", mode: str | None = None):
        self.corpus = corpus
        self.mode = (mode or config.AUTORAG_MODE).lower()
        if self.mode not in ("mcp", "cli"):
            raise ValueError(f"AUTORAG_MODE는 mcp 또는 cli: {self.mode}")
        self.config_path = config.AUTORAG_CONFIGS[corpus]

    # --- MCP(기본) ---
    def _retrieve_mcp(self, query: str) -> list[dict]:
        from .autorag_mcp import get_server
        data = get_server(self.corpus).call("autorag.search", {
            "query": query, "topK": FETCH_K, "includeFullContent": True})
        if not data.get("ok", True):
            raise SearchError(f"AutoRAG 오류: {data}")
        return data.get("results", [])

    # --- CLI(대체 경로) ---
    def _retrieve_cli(self, query: str) -> list[dict]:
        bin_path = shutil.which(config.AUTORAG_BIN)
        if not bin_path:
            raise SearchError(f"AutoRAG 실행 파일을 찾지 못함: {config.AUTORAG_BIN} (AUTORAG_BIN 확인)")
        cmd = [bin_path, "lite", "retrieve", query,
               "--top-k", str(FETCH_K), "--json", "--config", str(self.config_path)]
        try:
            proc = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace",
                                  timeout=config.AUTORAG_TIMEOUT, cwd=config.ROOT)
        except subprocess.TimeoutExpired as e:
            raise SearchError("AutoRAG 시간 초과") from e
        out = proc.stdout or ""
        if proc.returncode != 0 or "{" not in out:
            raise SearchError(f"AutoRAG 실패(exit {proc.returncode}): {(proc.stderr or out)[-300:]}")
        try:
            data = json.loads(out[out.index("{"):])
        except json.JSONDecodeError as e:
            raise SearchError("AutoRAG 출력 JSON 해석 실패") from e
        if not data.get("ok", True):
            raise SearchError(f"AutoRAG 오류: {data.get('error')}")
        return data.get("results", [])

    def retrieve_chunks(self, query: str) -> list[dict]:
        """조각 20개를 받아 [{doc_id, text, score, pos}] 순위순으로 반환."""
        results = self._retrieve_mcp(query) if self.mode == "mcp" else self._retrieve_cli(query)
        return _to_chunks(results)

    def search(self, query: str, doc_id: str | None = None, allowed: set[str] | None = None) -> list[dict]:
        """allowed를 주면 그 서류의 조각만 남김(남의 서류가 근거에 섞이지 않게 함)."""
        chunks = self.retrieve_chunks(query)
        if allowed is not None:
            chunks = [c for c in chunks if c["doc_id"] in allowed]
        if doc_id:
            chunks = [c for c in chunks if c["doc_id"] == doc_id]
        return collapse(chunks)
