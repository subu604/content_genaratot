#!/usr/bin/env bash
# One-command local run (Mac/Linux/Git Bash): installs deps, builds the Angular UI, serves on http://localhost:8000
set -e
cd "$(dirname "$0")"
[ -d backend/.venv ] || (python3 -m venv backend/.venv 2>/dev/null || python -m venv backend/.venv)
if [ -d backend/.venv/Scripts ]; then PY="$PWD/backend/.venv/Scripts/python"; else PY="$PWD/backend/.venv/bin/python"; fi
"$PY" -m pip install -q -r backend/requirements.txt
if [ ! -d frontend/dist ]; then (cd frontend && npm install --no-audit --no-fund && npx ng build); fi
cd backend && exec "$PY" -m uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
