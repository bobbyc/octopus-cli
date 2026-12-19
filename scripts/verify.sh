#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "==> 1/3 Syntax check (compileall)"
uv run python -m compileall -q src test scripts

echo "==> 2/3 Guardrails (privacy, links, specs, configs, CLI)"
uv run python scripts/check_guardrails.py --strict

echo "==> 3/3 Offline test suite (pytest)"
uv run pytest -q
