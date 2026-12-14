#!/usr/bin/env bash
# Six items through the eval on the real weights, with raw generations printed. The eval reads Inkling 2's turn
# layout (reasoning in <|content_thinking|> messages, the reply in <|content_text|> messages) and scores only the
# reply. Check /tmp/k5_smoke/transcripts.jsonl by eye: no reply there should contain reasoning. For another
# model, FINAL_MARKER='<the token that opens the visible reply>' overrides the reader.
# REASONING_EFFORT defaults to none, as in eval.sh. Set it empty for the chat template's own default.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$HERE"
args=(--backend hf --model "${MODEL:-thinkingmachines/Inkling-2-Mini}" --seed 0 --n_per_mode 2 --show_raw 6 --out /tmp/k5_smoke)
[ -n "${ADAPTER:-}" ] && args+=(--adapter "$ADAPTER")
[ -n "${FINAL_MARKER:-}" ] && args+=(--final_marker "$FINAL_MARKER")
REASONING_EFFORT="${REASONING_EFFORT-none}"
[ -n "$REASONING_EFFORT" ] && args+=(--reasoning_effort "$REASONING_EFFORT")
python -m k5tutor.eval "${args[@]}"
echo "Now read /tmp/k5_smoke/transcripts.jsonl"
