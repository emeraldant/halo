#!/usr/bin/env bash
# Reproducible wrapper to assemble data_selfplay_r16a, AUDIT.md, and sample_100.md.
# Pass any extra flags (e.g. --live_child PATH --out DIR) through to build_r16a.py.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python "${SCRIPT_DIR}/build_r16a.py" "$@"
