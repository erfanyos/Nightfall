#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -d .venv ]]; then python3 -m venv .venv; fi
.venv/bin/pip install -r requirements.txt
if [[ -f .env ]]; then set -a; source .env; set +a; fi
: "${NIGHTFALL_PASSWORD:?Set NIGHTFALL_PASSWORD in .env or environment first}"
exec .venv/bin/python app.py
