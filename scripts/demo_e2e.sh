#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

export MCPILOT_MCP_MODE=mock
export MCPILOT_DB_URL=sqlite:///./demo.db

uvicorn mcpilot.app:app --host 127.0.0.1 --port 8000 >/tmp/mcpilot_demo.log 2>&1 &
API_PID=$!
trap 'kill $API_PID >/dev/null 2>&1 || true; rm -f demo.db' EXIT

sleep 2

echo "Creating run..."
RUN_JSON=$(curl -sS -X POST http://127.0.0.1:8000/runs \
  -H 'Content-Type: application/json' \
  -d '{"gitlab_project":"platform/mcpilot","ref":"main","environment":"staging","options":{"notes_mode":"commit"}}')

echo "$RUN_JSON"
RUN_ID=$(echo "$RUN_JSON" | python -c 'import json,sys; print(json.load(sys.stdin)["id"])')

echo "Fetching run status..."
curl -sS "http://127.0.0.1:8000/runs/${RUN_ID}" | python -m json.tool
