"""autorag-mcp 서버를 서류함(eval/demo)별로 한 번만 띄워 재사용하는 동기 클라이언트.

- 서버 시작은 약 35초 걸리므로 프로세스당 서류함별 1회만 띄움.
- MCP 통신은 별도 스레드의 asyncio 이벤트 루프에서 처리하고, 호출자는 동기 함수로 씀
  (평가 스크립트·FastAPI 양쪽에서 사용).
- AUTORAG_REDACT_SECRETS=0으로 띄움. MCP는 기본으로 비밀값 가리기를 켜는데, 이 설정이 색인 지문에
  들어가서 CLI로 만든 색인을 전부 'parser-changed'(stale)로 판정하고, 본문 글자도 바뀔 수 있음
  (인용문 글자 일치 검증에 방해).
- 검색 도구는 stale이어도 재색인하지 않음(보고만 함). 자동 재색인 타이머는 설정의 autoRefresh가
  있을 때만 도는데 .autorag 설정에 없음.
"""
import asyncio
import atexit
import json
import os
import shutil
import threading

from .. import config
from .common import SearchError

_loop: asyncio.AbstractEventLoop | None = None
_loop_lock = threading.Lock()


def _get_loop() -> asyncio.AbstractEventLoop:
    global _loop
    with _loop_lock:
        if _loop is None:
            _loop = asyncio.new_event_loop()
            threading.Thread(target=_loop.run_forever, name="autorag-mcp", daemon=True).start()
        return _loop


def _run(coro, timeout: float):
    fut = asyncio.run_coroutine_threadsafe(coro, _get_loop())
    try:
        return fut.result(timeout)
    except TimeoutError:
        fut.cancel()
        raise


class McpServer:
    """서류함 하나에 대응하는 autorag-mcp 프로세스."""

    def __init__(self, corpus: str):
        self.corpus = corpus
        self._lock = threading.Lock()
        self._task: asyncio.Task | None = None
        self._session = None
        self._ready: asyncio.Event | None = None
        self._stop: asyncio.Event | None = None
        self._error: BaseException | None = None

    # --- 이벤트 루프 안에서 도는 부분 ---
    async def _create(self) -> None:
        self._ready, self._stop = asyncio.Event(), asyncio.Event()
        self._session, self._error = None, None
        self._task = asyncio.create_task(self._serve())

    async def _serve(self) -> None:
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        bin_path = shutil.which(config.AUTORAG_MCP_BIN)
        log_path = config.ROOT / ".autorag" / "logs" / f"mcp_{self.corpus}.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            if not bin_path:
                raise SearchError(f"autorag-mcp 실행 파일을 찾지 못함: {config.AUTORAG_MCP_BIN} (AUTORAG_MCP_BIN 확인)")
            env = {**os.environ,
                   "AUTORAG_CONFIG": str(config.AUTORAG_CONFIGS[self.corpus]),
                   "AUTORAG_REDACT_SECRETS": "0"}
            params = StdioServerParameters(command=bin_path, args=[], env=env, cwd=str(config.ROOT))
            with open(log_path, "a", encoding="utf-8") as errlog:
                async with stdio_client(params, errlog=errlog) as (r, w):
                    async with ClientSession(r, w) as session:
                        await session.initialize()
                        self._session = session
                        self._ready.set()
                        await self._stop.wait()
        except BaseException as e:  # noqa: BLE001 - 시작 실패 원인을 호출자에게 전달
            self._error = e
            if isinstance(e, asyncio.CancelledError):
                raise
        finally:
            self._session = None
            self._ready.set()

    async def _call(self, tool: str, args: dict) -> dict:
        await asyncio.wait_for(self._ready.wait(), config.AUTORAG_MCP_START_TIMEOUT)
        if self._session is None:
            raise SearchError(f"autorag-mcp({self.corpus}) 시작 실패: {self._error!r}")
        res = await asyncio.wait_for(self._session.call_tool(tool, args), config.AUTORAG_TIMEOUT)
        text = "".join(getattr(c, "text", "") for c in res.content)
        if getattr(res, "is_error", False):
            raise SearchError(f"autorag-mcp {tool} 오류: {text[:300]}")
        return json.loads(text)

    async def _shutdown(self) -> None:
        if self._task is not None and not self._task.done():
            self._stop.set()
            try:
                await asyncio.wait_for(self._task, 10)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                self._task.cancel()

    # --- 호출자(동기) 쪽 ---
    def start(self) -> None:
        """서버를 띄우기 시작함(기다리지 않음). 이미 떠 있으면 아무것도 안 함."""
        with self._lock:
            if self._task is not None and not self._task.done():
                return
            _run(self._create(), 10)

    def call(self, tool: str, args: dict) -> dict:
        """도구 호출. 실패하면 서버를 다시 띄워 1회 재시도."""
        timeout = config.AUTORAG_MCP_START_TIMEOUT + config.AUTORAG_TIMEOUT + 5
        for attempt in (1, 2):
            self.start()
            try:
                return _run(self._call(tool, args), timeout)
            except Exception as e:  # noqa: BLE001
                if attempt == 2:
                    raise e if isinstance(e, SearchError) else SearchError(f"autorag-mcp 호출 실패: {e!r}") from e
                self.close()
        raise AssertionError("unreachable")

    def close(self) -> None:
        with self._lock:
            if self._task is not None:
                try:
                    _run(self._shutdown(), 15)
                except Exception:  # noqa: BLE001
                    pass
                self._task = None


_servers: dict[str, McpServer] = {}
_servers_lock = threading.Lock()


def get_server(corpus: str) -> McpServer:
    with _servers_lock:
        if corpus not in _servers:
            _servers[corpus] = McpServer(corpus)
        return _servers[corpus]


def warm_up(corpus: str) -> None:
    """백엔드 시작 시 호출: 서버를 미리 띄워 첫 질문이 기다리지 않게 함(기다리지 않고 바로 반환)."""
    get_server(corpus).start()


def close_all() -> None:
    for server in list(_servers.values()):
        server.close()


atexit.register(close_all)
