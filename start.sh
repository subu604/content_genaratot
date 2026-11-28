#!/usr/bin/env bash
# One-command local run: installs deps, builds the Angular UI, serves everything on http://localhost:8000
set -e
cd "$(dirname "$0")"
[ -d backend/.venv/Scripts ] && PYBIN=backend/.venv/Scripts || PYBIN=backend/.venv/bin
[ -d backend/.venv ] || python3 -m venv backend/.venv
"$PYBIN"/pip install -q -r backend/requirements.txt
if [ ! -d frontend/dist ]; then (cd frontend && npm install --no-audit --no-fund && npx ng build); fi
cd backend && exec "$PYBIN"/uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
