#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
export PORT="${PORT:-8000}"
PY="python3"
[ -x ".venv/bin/python" ] && PY=".venv/bin/python"
echo "Chem World  ->  http://127.0.0.1:${PORT}"
"$PY" server.py
