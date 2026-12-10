#!/usr/bin/env bash
# 서버(Linux) 준비와 실행: 설정 파일 → 시연 색인 → 화면 빌드 → 백엔드 8000번 → 80번을 8000번으로 넘기기
#
# 먼저 할 일(이 스크립트가 하지 않는 것)
#   1) Node 24 이상, Python 3.11 이상, git 설치 후 저장소를 받아 저장소 루트에서 실행: bash scripts/server_setup.sh
#   2) 저장소 루트에 .env를 직접 만들기(키는 어떤 파일에도 커밋하지 않음). .env.example의 이름 중 최소한:
#        QWEN_API_KEY=...
#        QWEN_BASE_URL=...
#   3) 더 찾아보기(AutoRAG Agent 본 기능)를 쓰려면 서버에서 AutoRAG의 Dazzi 로그인을 따로 해야 함.
#      로그인하지 않으면 /ask/agent는 SEARCH_ERROR를 돌려주고, 나머지 기능은 그대로 동작함.
#      더 찾아보기를 아예 끄려면 .env에 AGENT_ENABLED=0 (이때 /ask/agent는 503 AGENT_DISABLED).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
PORT="${PORT:-8000}"
export AUTORAG_BIN=autorag
export AUTORAG_MCP_BIN=autorag-mcp

if [ ! -f .env ]; then
  echo "[중단] $ROOT/.env 가 없습니다. QWEN_API_KEY, QWEN_BASE_URL을 넣어 직접 만든 뒤 다시 실행하세요." >&2
  exit 1
fi
command -v node >/dev/null || { echo "[중단] node가 없습니다(24 이상 필요)." >&2; exit 1; }
command -v python3 >/dev/null || { echo "[중단] python3가 없습니다." >&2; exit 1; }

echo "== 1. AutoRAG Agent, Python 패키지 =="
command -v autorag >/dev/null || npm install -g @autorag/librarian@2.17.2
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements-server.txt

echo "== 2. 설정 파일(Linux 경로) =="
mkdir -p .autorag data/demo_docs/uploads
cat > .autorag/demo.json <<JSON
{
  "searchPaths": ["$ROOT/data/demo_docs"],
  "workspacePath": "$ROOT/.autorag/demo",
  "memoryPath": "$ROOT/.autorag/demo_memory.json",
  "languages": ["ko", "en"],
  "minSync": {"enabled": true, "autoInstall": true},
  "dupey": {"enabled": true},
  "excludeExactDuplicates": true
}
JSON
cat > .autorag/demo_agent.json <<JSON
{
  "searchPaths": ["$ROOT/data/demo_docs"],
  "workspacePath": "$ROOT/.autorag/demo",
  "memoryPath": "$ROOT/.autorag/demo_agent_memory.json",
  "languages": ["ko", "en"],
  "minSync": {"enabled": true, "autoInstall": true},
  "dupey": {"enabled": true},
  "excludeExactDuplicates": true,
  "webSearch": {"enabled": false},
  "jev": {"backend": "dazzi"},
  "queryDecomposition": {"model": {"provider": "dazzi", "id": "qwen/qwen3.8-flash"}},
  "model": {"provider": "dazzi", "id": "qwen/qwen4-35b-a3b"}
}
JSON

echo "== 3. 시연 색인 =="
autorag lite refresh --config .autorag/demo.json

echo "== 4. 화면 빌드(frontend/dist) =="
npm --prefix frontend ci
npm --prefix frontend run build

echo "== 5. 백엔드 실행(${PORT}번) =="
if [ -f .server.pid ] && kill -0 "$(cat .server.pid)" 2>/dev/null; then
  kill "$(cat .server.pid)"; sleep 2
fi
nohup .venv/bin/python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port "$PORT" > server.log 2>&1 &
echo $! > .server.pid
echo "PID $(cat .server.pid), 로그: $ROOT/server.log (검색 서버 예열에 약 40초)"

echo "== 6. 80번 → ${PORT}번 =="
if ! sudo iptables -t nat -C PREROUTING -p tcp --dport 80 -j REDIRECT --to-port "$PORT" 2>/dev/null; then
  sudo iptables -t nat -A PREROUTING -p tcp --dport 80 -j REDIRECT --to-port "$PORT"
fi
echo "끝. http://<서버 주소>/ 로 접속하세요. 서류 등록을 끄려면 .env에 ALLOW_UPLOAD=0, 더 찾아보기를 끄려면 AGENT_ENABLED=0."
