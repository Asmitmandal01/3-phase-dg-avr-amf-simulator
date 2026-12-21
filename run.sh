#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

if [ ! -f "frontend/dist/index.html" ]; then
  echo "Building frontend production bundle..."
  (cd frontend && npm run build)
fi

if [ -x ".venv/bin/uvicorn" ]; then
  UVICORN=".venv/bin/uvicorn"
elif [ -x ".venv/bin/python3" ]; then
  UVICORN=".venv/bin/python3 -m uvicorn"
else
  UVICORN="python3 -m uvicorn"
fi

PORT="${PORT:-8000}"
echo "Starting 3-Phase DG Sizing, AVR & AMF Switchgear Simulator on http://0.0.0.0:${PORT}"
exec $UVICORN backend.main:app --host 0.0.0.0 --port "$PORT"
