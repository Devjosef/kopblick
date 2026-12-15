#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

UVICORN_BIN="uvicorn"
if [ -x "$SCRIPT_DIR/venv/bin/uvicorn" ]; then
  UVICORN_BIN="$SCRIPT_DIR/venv/bin/uvicorn"
elif [ -x "$SCRIPT_DIR/.venv/bin/uvicorn" ]; then
  UVICORN_BIN="$SCRIPT_DIR/.venv/bin/uvicorn"
elif command -v python3 >/dev/null 2>&1 && python3 -m uvicorn --version >/dev/null 2>&1; then
  UVICORN_BIN="python3 -m uvicorn"
fi

HOST="${KOPBLICK_HOST:-127.0.0.1}"
PORT="${KOPBLICK_PORT:-8000}"

exec $UVICORN_BIN main:app --reload --host "$HOST" --port "$PORT" "$@"
