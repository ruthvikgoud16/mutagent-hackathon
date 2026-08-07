#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m pip install -q -r requirements.txt
exec python3 -m uvicorn web.server:app --app-dir "$(pwd)" --host 127.0.0.1 --port 8787
