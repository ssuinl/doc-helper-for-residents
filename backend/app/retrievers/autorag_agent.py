"""AutoRAG Agent 본 기능(더 찾아보기, 명세서 4.5.1절): `autorag search`를 CLI로 호출.

모델이 검색 계획·원문 읽기·근거 판정을 하는 에이전트라 1건에 40~55초 걸림.
에이전트의 답변 문장은 쓰지 않고, 근거로 고른 서류(results[].source)의 doc_id만 사용함.
"""
import json
import logging
import os
import shutil
import signal
import subprocess
import time
from pathlib import Path

from .. import config
from .common import SearchError, doc_meta

log = logging.getLogger("uvicorn.error")

TOP_K = 5


def _final_object(out: str) -> dict:
    """출력은 진행 줄({"type":"progress"} 여러 개) 뒤에 최종 JSON 하나가 옴. results가 든 마지막 객체를 찾음."""
    decoder, pos, found = json.JSONDecoder(), 0, None
    while True:
        start = out.find("{", pos)
        if start < 0:
            break
        try:
            obj, end = decoder.raw_decode(out, start)
        except json.JSONDecodeError:
            pos = start + 1
            continue
        if isinstance(obj, dict) and "results" in obj:
            found = obj
        pos = end
    if found is None:
        raise SearchError("AutoRAG Agent 출력에서 결과를 찾지 못함")
    return found


def _kill_tree(proc: subprocess.Popen) -> None:
    """프로세스와 그 하위 프로세스를 모두 끝냄(Windows는 .cmd 아래의 node가 남지 않게)."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, timeout=10)
        else:
            os.killpg(proc.pid, signal.SIGKILL)
    except Exception:  # noqa: BLE001
        proc.kill()
    try:
        proc.communicate(timeout=5)
    except Exception:  # noqa: BLE001
        pass


def agent_search(query: str, config_path: Path | None = None, memory_path: Path | None = None,
                 mode: str | None = None) -> list[str]:
    """에이전트가 근거로 고른 서류의 doc_id 목록(순서 유지, 중복 제거). 근거가 없으면 빈 목록.

    config_path를 안 주면 시연용 에이전트 설정을 씀(평가는 평가용 설정을 넘김).
    mode를 주면 `--mode`로 넘김. 서비스는 local(서류함만, 웹 검색 안 함), 안 주면 AutoRAG 기본값 auto(평가 조건).
    memory_path를 주면 설정 파일의 검색 기억 대신 그 파일을 씀(평가는 호출마다 새 파일을 줘서 기억이 이어지지 않게 함).
    """
    bin_path = shutil.which(config.AUTORAG_BIN)
    if not bin_path:
        raise SearchError(f"AutoRAG 실행 파일을 찾지 못함: {config.AUTORAG_BIN} (AUTORAG_BIN 확인)")
    cmd = [bin_path, "search", query, "--config", str(config_path or config.AUTORAG_AGENT_CONFIG),
           "--json", "--top-k", str(TOP_K)]
    if memory_path is not None:
        cmd += ["--memory-path", str(memory_path)]
    if mode:
        cmd += ["--mode", mode]
    t = time.time()
    # 새 프로세스 그룹으로 띄워, 시간 초과 시 하위 프로세스(node)까지 한 번에 끝냄
    group = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
             else {"start_new_session": True})
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                            encoding="utf-8", errors="replace", cwd=config.ROOT, **group)
    try:
        out, err = proc.communicate(timeout=config.AUTORAG_AGENT_TIMEOUT)
    except subprocess.TimeoutExpired as e:
        _kill_tree(proc)
        log.warning("[AutoRAG Agent] autorag search %.0f초 시간 초과", config.AUTORAG_AGENT_TIMEOUT)
        raise SearchError("AutoRAG Agent 시간 초과") from e
    if proc.returncode != 0:
        log.warning("[AutoRAG Agent] autorag search 실패(exit %s)", proc.returncode)
        raise SearchError(f"AutoRAG Agent 실패(exit {proc.returncode}): {(err or out or '')[-300:]}")
    data = _final_object(out or "")
    doc_ids: list[str] = []
    for r in data.get("results") or []:
        path = Path(str(r.get("source") or ""))
        doc_id = doc_meta(path).get("doc_id") if path.is_file() else None
        if doc_id and doc_id not in doc_ids:
            doc_ids.append(doc_id)
    log.info("[AutoRAG Agent] autorag search %.1f초 → %s", time.time() - t, ", ".join(doc_ids) or "근거 없음")
    return doc_ids
