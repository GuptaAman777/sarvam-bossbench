#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

if [[ ! -d .venv ]]; then
  echo "ERROR: .venv missing. Run: python3 -m venv .venv && .venv/bin/pip install -r backend/requirements.txt"
  exit 1
fi

if [[ ! -f frontend/dist/index.html ]]; then
  echo "Building frontend..."
  if [[ -x .tools/node/bin/npm ]]; then
    PATH="$PWD/.tools/node/bin:$PATH" npm --prefix frontend run build
  else
    npm --prefix frontend run build
  fi
fi

echo "Starting Sarvam BossBench on http://127.0.0.1:8000"
exec .venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8000
