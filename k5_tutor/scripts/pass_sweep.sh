#!/usr/bin/env bash
# Behaviour as a function of how many times the looped block runs: 1 to 5 passes, same items, same seed.
#   MODEL=thinkingmachines/Inkling-2-Mini OUT=/mnt/halo/k5/pass_sweep_base bash k5_tutor/scripts/pass_sweep.sh
#   ADAPTER=<adapter dir> ... for a tuned model
# The release was trained at 3 passes. 4 and 5 run (the loop shares weights and has no per-pass table) but are
# outside what it was trained on. One pass is the model with the gates never read.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODEL="${MODEL:-thinkingmachines/Inkling-2-Mini}"
OUT="${OUT:-/tmp/k5_pass_sweep}"
cd "$HERE"
for LEVEL in ${LEVELS:-1 3}; do
  for PASSES in ${PASSES_LIST:-3 1 2 4 5}; do
    dir="$OUT/L${LEVEL}-passes${PASSES}"
    [ -f "$dir/results.json" ] && continue
    args=(--backend hf --model "$MODEL" --seed "${SEED:-0}" --split "${SPLIT:-dev}" --level "$LEVEL" --n_per_mode "${N_PER_MODE:-24}"
          --max_new_tokens "${MAX_NEW_TOKENS:-1024}" --batch_size "${BATCH_SIZE:-24}" --reasoning_effort "${REASONING_EFFORT:-none}"
          --passes "$PASSES" --out "$dir")
    [ -n "${ADAPTER:-}" ] && args+=(--adapter "$ADAPTER")
    echo "=== level $LEVEL passes $PASSES $(date -u +%H:%M:%S)"
    python -m k5tutor.eval "${args[@]}" 2>&1 | tail -n 25 || echo "FAILED level $LEVEL passes $PASSES"
  done
done
echo "PASS_SWEEP_DONE $(date -u +%H:%M:%S)"
