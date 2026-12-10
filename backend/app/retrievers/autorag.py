"""AutoRAG 검색기: `autorag lite retrieve`를 subprocess로 호출(명세서 5.3절)."""
import json
import shutil
import subprocess
from pathlib import Path

from .. import config
from .common import FETCH_K, SearchError, collapse, doc_meta


class AutoRagRetriever:
    def __init__(self, corpus: str = "eval"):
        self.corpus = corpus
        self.config_path = config.AUTORAG_CONFIGS[corpus]

    def _bin(self) -> str:
        found = shutil.which(config.AUTORAG_BIN)
        if not found:
            raise SearchError(f"AutoRAG 실행 파일을 찾지 못함: {config.AUTORAG_BIN} (AUTORAG_BIN 확인)")
        return found

    def retrieve_chunks(self, query: str) -> list[dict]:
        """조각 20개를 받아 [{doc_id, text, score, pos}] 순위순으로 반환."""
        cmd = [self._bin(), "lite", "retrieve", query,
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

        chunks = []
        for r in data.get("results", []):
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

    def search(self, query: str, doc_id: str | None = None) -> list[dict]:
        chunks = self.retrieve_chunks(query)
        if doc_id:
            chunks = [c for c in chunks if c["doc_id"] == doc_id]
        return collapse(chunks)
