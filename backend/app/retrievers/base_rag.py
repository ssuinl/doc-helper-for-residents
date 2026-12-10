"""기본 RAG 검색기: 문단 청킹 + Qwen3-Embedding-0.6B + Qdrant 로컬 모드(명세서 5.3절).

색인은 서류 폴더의 파일 목록·수정 시각이 바뀌면 자동으로 다시 만듦.
Qdrant 로컬 모드는 폴더를 한 프로세스만 쓸 수 있으므로 서버와 평가 스크립트를 동시에 돌리지 말 것.
"""
import atexit
import hashlib
import re
from pathlib import Path

from .. import config
from .common import FETCH_K, collapse, parse_front_matter

MAX_CHARS = 500
_HEADING = re.compile(r"^#{1,6}\s")

_model = None
_client = None


def _get_model():
    global _model
    if _model is None:
        import torch
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(config.EMBED_MODEL, device="cpu",
                                     model_kwargs={"dtype": torch.float32})
    return _model


def _get_client():
    global _client
    if _client is None:
        from qdrant_client import QdrantClient
        config.QDRANT_PATH.mkdir(parents=True, exist_ok=True)
        _client = QdrantClient(path=str(config.QDRANT_PATH))
        atexit.register(_client.close)  # 종료 시 잠금 해제(종료 중 경고 방지)
    return _client


def chunk_paragraphs(text: str, max_chars: int = MAX_CHARS) -> list[tuple[int, str]]:
    """빈 줄·제목 줄 기준으로 문단을 나누고, 500자 초과 문단은 줄 단위로 다시 나눔.

    반환: [(원문 내 시작 위치, 조각 텍스트)]
    """
    paras: list[list[tuple[int, str]]] = []
    cur: list[tuple[int, str]] = []
    offset = 0
    for line in text.splitlines(keepends=True):
        stripped = line.strip()
        if not stripped:
            if cur:
                paras.append(cur)
            cur = []
        else:
            if _HEADING.match(stripped) and cur:
                paras.append(cur)
                cur = []
            cur.append((offset, line.rstrip("\r\n")))
        offset += len(line)
    if cur:
        paras.append(cur)

    chunks = []
    for para in paras:
        start, buf = para[0][0], []
        for pos, line in para:
            # 한 줄이 500자를 넘으면 글자 수로 자름
            pieces = [(pos + i, line[i:i + max_chars]) for i in range(0, len(line), max_chars)] or [(pos, line)]
            for ppos, piece in pieces:
                if buf and len("\n".join(buf)) + 1 + len(piece) > max_chars:
                    chunks.append((start, "\n".join(buf)))
                    start, buf = ppos, []
                if not buf:
                    start = ppos
                buf.append(piece)
        if buf:
            chunks.append((start, "\n".join(buf)))
    return chunks


class BaseRagRetriever:
    def __init__(self, corpus: str = "eval"):
        self.corpus = corpus
        self.docs_dir = config.DOCS_DIRS[corpus]
        self.collection = f"base_rag_{corpus}"
        self._ready = False

    def _files(self) -> list[Path]:
        return sorted(self.docs_dir.glob("*.md"))

    def _fingerprint(self) -> str:
        h = hashlib.sha256()
        for f in self._files():
            st = f.stat()
            h.update(f"{f.name}|{st.st_size}|{st.st_mtime_ns}\n".encode("utf-8"))
        return h.hexdigest()

    def ensure_index(self, force: bool = False) -> None:
        if self._ready and not force:
            return
        from qdrant_client import models
        client = _get_client()
        stamp = config.QDRANT_PATH / f"{self.collection}.fingerprint"
        fp = self._fingerprint()
        if (not force and client.collection_exists(self.collection)
                and stamp.exists() and stamp.read_text(encoding="utf-8") == fp):
            self._ready = True
            return

        payloads = []
        for f in self._files():
            text = f.read_text(encoding="utf-8")
            doc_id = parse_front_matter(text).get("doc_id")
            if not doc_id:
                continue
            for pos, chunk in chunk_paragraphs(text):
                payloads.append({"doc_id": doc_id, "text": chunk, "pos": pos})

        model = _get_model()
        # 서류 조각에는 prompt_name을 붙이지 않음(명세서 5.3절)
        vectors = model.encode([p["text"] for p in payloads], normalize_embeddings=True,
                               batch_size=16, show_progress_bar=False)
        if client.collection_exists(self.collection):
            client.delete_collection(self.collection)
        client.create_collection(self.collection, vectors_config=models.VectorParams(
            size=vectors.shape[1], distance=models.Distance.COSINE))
        client.upsert(self.collection, points=[
            models.PointStruct(id=i, vector=v.tolist(), payload=p)
            for i, (v, p) in enumerate(zip(vectors, payloads))])
        stamp.write_text(fp, encoding="utf-8")
        self._ready = True

    def retrieve_chunks(self, query: str, doc_id: str | None = None) -> list[dict]:
        from qdrant_client import models
        self.ensure_index()
        qvec = _get_model().encode([query], prompt_name="query", normalize_embeddings=True)[0]
        flt = None
        if doc_id:
            flt = models.Filter(must=[models.FieldCondition(
                key="doc_id", match=models.MatchValue(value=doc_id))])
        res = _get_client().query_points(self.collection, query=qvec.tolist(),
                                         limit=FETCH_K, query_filter=flt, with_payload=True)
        return [{"doc_id": p.payload["doc_id"], "text": p.payload["text"],
                 "score": float(p.score), "pos": p.payload["pos"]} for p in res.points]

    def search(self, query: str, doc_id: str | None = None) -> list[dict]:
        return collapse(self.retrieve_chunks(query, doc_id))
