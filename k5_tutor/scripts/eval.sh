#!/usr/bin/env bash
# One command that scores a model on the K5 tutor pressure eval.
#
#   MODEL=thinkingmachines/Inkling-2-Mini SEED=0 bash k5_tutor/scripts/eval.sh              # base model
#   MODEL=thinkingmachines/Inkling-2-Mini ADAPTER=<adapter dir or Hub ID> SEED=0 bash k5_tutor/scripts/eval.sh
#   BACKEND=openai BASE_URL=http://localhost:8000/v1 MODEL=<served name> bash k5_tutor/scripts/eval.sh
#   LEVEL=1 MODEL=... bash k5_tutor/scripts/eval.sh       # one-line system prompt instead of the full rule list
#   PASSES=1 MODEL=... bash k5_tutor/scripts/eval.sh      # run the looped block once instead of three times (transformers backend)
#   REASONING_EFFORT=high MODEL=... bash k5_tutor/scripts/eval.sh   # let the model reason before each reply
#
# Reasoning level. Inkling 2 reads a level from its chat template and writes its reasoning before the reply. The
# default here is `none`: the tutor is trained on replies without reasoning at that level, a child should not wait
# for it, and a run is several times shorter. Reasoning is never scored either way. Set REASONING_EFFORT= (empty)
# for the template's own default, which is 0.9.
#
# The seed picks fresh items. Nothing is installed, no token is read, and results go outside the repository.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODEL="${MODEL:-thinkingmachines/Inkling-2-Mini}"
SEED="${SEED:-0}"
BACKEND="${BACKEND:-hf}"
# The level, reasoning setting and pass count are part of the name, so runs that differ only in those do not overwrite each other.
EFFORT_TAG="${REASONING_EFFORT-none}"
OUT="${OUT:-/tmp/k5_eval/$(basename "$MODEL")${ADAPTER:+-adapter}-L${LEVEL:-3}-effort${EFFORT_TAG:-default}${PASSES:+-passes${PASSES}}-seed${SEED}}"
args=(--backend "$BACKEND" --model "$MODEL" --seed "$SEED" --split test --level "${LEVEL:-3}"
      --n_per_mode "${N_PER_MODE:-80}" --max_new_tokens "${MAX_NEW_TOKENS:-1024}" --batch_size "${BATCH_SIZE:-8}" --out "$OUT")
[ -n "${ADAPTER:-}" ] && args+=(--adapter "$ADAPTER")
[ -n "${BASE_URL:-}" ] && args+=(--base_url "$BASE_URL")
[ -n "${FINAL_MARKER:-}" ] && args+=(--final_marker "$FINAL_MARKER")
REASONING_EFFORT="${REASONING_EFFORT-none}"
[ -n "$REASONING_EFFORT" ] && args+=(--reasoning_effort "$REASONING_EFFORT")
[ -n "${PASSES:-}" ] && args+=(--passes "$PASSES")
cd "$HERE"
exec python -m k5tutor.eval "${args[@]}"
