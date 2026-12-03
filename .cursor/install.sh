#!/usr/bin/env bash
# Idempotent cloud setup: Python 3.12 venv, the engine, and Playwright Chromium.
set -euo pipefail
cd "$(dirname "$0")/.."

if ! command -v uv >/dev/null 2>&1 && [ ! -x "$HOME/.local/bin/uv" ]; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
UV="$(command -v uv || echo "$HOME/.local/bin/uv")"

[ -x .venv/bin/python ] || "$UV" venv --python 3.12 .venv
"$UV" pip install --python .venv/bin/python -q -e "apply-engine[dev]"
.venv/bin/python -m playwright install --with-deps chromium
