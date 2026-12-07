#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"

if [[ ! -x .venv/bin/mptcp-lab ]]; then
  echo "Missing .venv. Run: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt" >&2
  exit 2
fi

mkdir -p .cache/matplotlib .cache/fontconfig
export MPLCONFIGDIR="$PROJECT_DIR/.cache/matplotlib"
export XDG_CACHE_HOME="$PROJECT_DIR/.cache"
export MPLBACKEND="Agg"

.venv/bin/pytest
.venv/bin/mptcp-lab --config configs/default.yaml --output results/pilot
.venv/bin/python scripts/make_assessment_outputs.py
