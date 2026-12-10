"""서류 등록(명세서 4.3·4.4절): 비동기 처리와 상태 조회. BackgroundTasks + 메모리 상태만 사용.

단계: uploaded → reading(판독) → extracting(가리기·추출) → indexing(Markdown 저장·색인 갱신) → done
- 원본 사진은 디스크에 저장하지 않음(가리기 전 개인정보가 남지 않게 함). 가린 본문만 저장함.
- 올린 서류는 앞부분 정보의 owner(X-User-Id)로 주인을 구분하고, 보관 시간이 지나면 지움.
"""
import logging
import shutil
import subprocess
import threading
import time
from datetime import datetime, timedelta

from . import config, extractor, llm, masking, reader
from .documents import load_documents, strip_front_matter

log = logging.getLogger("uvicorn.error")

IMAGE_TYPES = set(reader.MIME)
TEXT_TYPES = {".md", ".txt"}
ERRORS = {"OCR_FAILED": "사진의 글자를 읽지 못했습니다",
          "LLM_ERROR": "서류 내용을 확인하지 못했습니다",
          "SEARCH_ERROR": "검색 준비에 실패했습니다"}

_jobs: dict[str, dict] = {}  # doc_id → {owner, status, stage, error, created}
_jobs_lock = threading.Lock()
_index_lock = threading.Lock()  # 색인 갱신은 한 번에 하나만


# ---------- 상태 ----------
def create_job(owner: str | None) -> str:
    """등록 시각으로 doc_id를 만들고 처리 상태를 등록함(명세서 3.1절: upload_YYYYMMDD_HHMMSS)."""
    with _jobs_lock:
        base = datetime.now().strftime("upload_%Y%m%d_%H%M%S")
        doc_id, n = base, 1
        while doc_id in _jobs or doc_id in load_documents("demo"):
            n += 1
            doc_id = f"{base}_{n}"
        _jobs[doc_id] = {"owner": owner, "status": "processing", "stage": "uploaded", "error": None,
                         "created": time.time()}
        return doc_id


def _set(doc_id: str, **values) -> None:
    with _jobs_lock:
        _jobs[doc_id].update(values)
    log.info("[서류 등록] %s %s", doc_id, values.get("stage") or values.get("status"))


def get_job(doc_id: str, user_id: str | None) -> dict | None:
    """처리 중이거나 실패한 내 등록 건. 남의 것이나 이미 끝난 것은 None."""
    with _jobs_lock:
        job = _jobs.get(doc_id)
        if job and job["status"] != "done" and job["owner"] == user_id:
            return dict(job, doc_id=doc_id)
    return None


def jobs_of(user_id: str | None) -> list[dict]:
    with _jobs_lock:
        return [dict(j, doc_id=k) for k, j in sorted(_jobs.items(), reverse=True)
                if j["status"] != "done" and j["owner"] == user_id]


# ---------- 색인 ----------
def refresh_index(expect_doc: tuple[str, str] | None = None) -> None:
    """시연 색인을 갱신함. expect_doc=(doc_id, 검색어)를 주면 떠 있는 MCP 서버가 그 서류를 찾는지 확인하고,
    못 찾으면 MCP 서버를 다시 띄움."""
    from .retrievers import SearchError, autorag_mcp, get_retriever

    bin_path = shutil.which(config.AUTORAG_BIN)
    if not bin_path:
        raise SearchError(f"AutoRAG 실행 파일을 찾지 못함: {config.AUTORAG_BIN}")
    with _index_lock:
        t = time.time()
        proc = subprocess.run([bin_path, "lite", "refresh", "--config", str(config.AUTORAG_CONFIGS["demo"])],
                              capture_output=True, encoding="utf-8", errors="replace", timeout=300, cwd=config.ROOT)
        if proc.returncode != 0:
            raise SearchError(f"색인 갱신 실패: {(proc.stderr or proc.stdout or '')[-300:]}")
        log.info("[AutoRAG] lite refresh %.1fs", time.time() - t)
        if config.AUTORAG_MODE != "mcp":
            return
        server = autorag_mcp.get_server("demo")
        if not config.MCP_RESTART_AFTER_REFRESH and expect_doc:
            found = any(c["doc_id"] == expect_doc[0] for c in get_retriever("autorag", "demo").retrieve_chunks(expect_doc[1]))
            log.info("[AutoRAG] 떠 있는 MCP 서버가 새 서류를 %s", "찾음" if found else "못 찾음 → 다시 띄움")
            if found:
                return
        elif not config.MCP_RESTART_AFTER_REFRESH:
            return
        t = time.time()
        server.close()
        server.call("autorag.search", {"query": (expect_doc or ("", "서류"))[1], "topK": 1})  # 다시 뜰 때까지 기다림
        log.info("[AutoRAG] MCP 서버 다시 띄움 %.1fs", time.time() - t)


# ---------- 처리 ----------
def _decode(data: bytes) -> str:
    for enc in ("utf-8-sig", "cp949"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            pass
    raise reader.OcrError("글자 인코딩을 알 수 없음")


def _one_line(value) -> str:
    return " ".join(str(value).split())


def process(doc_id: str, data: bytes, suffix: str, owner: str | None) -> None:
    """등록 1건을 끝까지 처리함(BackgroundTasks가 호출). 실패하면 상태에 error를 남김."""
    from .retrievers import SearchError
    try:
        _set(doc_id, stage="reading")
        text = reader.read_image(data, suffix) if suffix in IMAGE_TYPES else strip_front_matter(_decode(data))
        text = "\n".join(line.rstrip() for line in text.replace("\r\n", "\n").split("\n")).strip()
        if not text:
            raise reader.OcrError("본문이 비어 있음")

        _set(doc_id, stage="extracting")
        text, masked = masking.mask(text)  # 저장·추출 전에 민감한 번호를 가림
        if any(masked.values()):
            log.info("[서류 등록] %s 가리기 %s", doc_id, masked)
        info = extractor.extract(text)

        _set(doc_id, stage="indexing")
        now = datetime.now()
        meta = {"doc_id": doc_id, "title": info["title"] or "등록한 서류", "doc_type": info["doc_type"],
                "issuer": info["issuer"], "received_at": now.strftime("%Y-%m-%d"), "original": "null",
                "owner": owner, "uploaded_at": now.isoformat(timespec="seconds")}
        front = "\n".join(f"{k}: {_one_line(v)}" for k, v in meta.items() if v)
        config.UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        # 파일명 규칙(3.1절): 종류_YYYY-MM_내용.md. 내용 자리에 doc_id를 써서 겹치지 않게 함
        path = config.UPLOADS_DIR / f"{info['doc_type'] or '서류'}_{now:%Y-%m}_{doc_id}.md"
        path.write_text(f"---\n{front}\n---\n{text}\n", encoding="utf-8", newline="\n")
        doc = load_documents("demo")[doc_id]
        extractor.remember(doc, info)  # 방금 추출한 기한·금액을 그대로 재사용(다시 추출하지 않음)
        refresh_index((doc_id, meta["title"]))
        _set(doc_id, status="done", stage=None)
    except reader.OcrError as e:
        log.warning("[서류 등록] %s 판독 실패: %s", doc_id, e)
        _set(doc_id, status="failed", stage=None, error="OCR_FAILED")
    except llm.LLMError as e:
        log.warning("[서류 등록] %s Qwen 실패: %s", doc_id, e)
        _set(doc_id, status="failed", stage=None, error="LLM_ERROR")
    except (SearchError, subprocess.TimeoutExpired) as e:
        log.warning("[서류 등록] %s 색인 실패: %s", doc_id, e)
        _set(doc_id, status="failed", stage=None, error="SEARCH_ERROR")
    except Exception as e:  # noqa: BLE001 - 어떤 실패든 처리 중 상태로 남지 않게 함
        log.exception("[서류 등록] %s 실패", doc_id)
        _set(doc_id, status="failed", stage=None, error="LLM_ERROR")


# ---------- 보관 시간이 지난 서류 삭제 ----------
def cleanup_expired() -> int:
    """올린 지 UPLOAD_TTL_HOURS가 지난 서류를 지우고, 지운 것이 있으면 색인을 갱신함."""
    limit = datetime.now() - timedelta(hours=config.UPLOAD_TTL_HOURS)
    removed = 0
    for doc in list(load_documents("demo").values()):
        if doc.path.parent != config.UPLOADS_DIR:
            continue
        try:
            uploaded = datetime.fromisoformat(doc.meta.get("uploaded_at") or "")
        except ValueError:
            uploaded = datetime.fromtimestamp(doc.path.stat().st_mtime)
        if uploaded < limit:
            doc.path.unlink(missing_ok=True)
            removed += 1
            log.info("[서류 등록] 보관 시간이 지나 삭제: %s", doc.doc_id)
    with _jobs_lock:  # 끝났거나 오래된 처리 상태도 정리
        for k in [k for k, j in _jobs.items() if time.time() - j["created"] > config.UPLOAD_TTL_HOURS * 3600]:
            del _jobs[k]
    if removed:
        refresh_index()
    return removed


def start_cleaner(interval_s: float = 600) -> None:
    """백엔드 시작 때 1번, 이후 10분마다 확인(기다리지 않고 바로 반환)."""
    def run() -> None:
        while True:
            try:
                cleanup_expired()
            except Exception as e:  # noqa: BLE001
                log.warning("[서류 등록] 삭제 확인 실패: %r", e)
            time.sleep(interval_s)

    threading.Thread(target=run, name="upload-cleaner", daemon=True).start()
