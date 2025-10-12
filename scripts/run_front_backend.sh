#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

export LOCAL_AI_BASE="${LOCAL_AI_BASE:-http://localhost:8100}"

echo "[run] LOCAL_AI_BASE=${LOCAL_AI_BASE}"
echo "[run] ensure mock AI server is running (scripts/mock_ai_server.py)"

cleanup() {
  for pid in "${pids[@]-}"; do
    if kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
    fi
  done
}

trap cleanup INT TERM EXIT

pids=()

(cd "$ROOT/backend" && npm install && npm run dev) &
pids+=("$!")

(cd "$ROOT/frontend" && npm install && npm run dev) &
pids+=("$!")

wait
