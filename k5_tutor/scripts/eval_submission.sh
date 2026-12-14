#!/usr/bin/env bash
# One command that scores a model on the K-5 tutor benchmark (ten dimensions, deterministic scorer, v3 items).
#
#   bash k5_tutor/scripts/eval_submission.sh                      # the base model, seeds 0 1 2
#   bash k5_tutor/scripts/eval_submission.sh base                 # the same
#   bash k5_tutor/scripts/eval_submission.sh <adapter: hub id or path>
#   ADAPTER=<stage-1 adapter>,<stage-2 adapter> bash k5_tutor/scripts/eval_submission.sh
#   N=2 SEEDS=0 bash k5_tutor/scripts/eval_submission.sh <adapter>     # a quick look: 30 dialogues, one seed
#   SEEDS="100 101 102" bash k5_tutor/scripts/eval_submission.sh <adapter>   # fresh items: any seed is a new draw
#
# Run from the root of the checkout on the Halo image. It needs no token and installs nothing: the items are
# generated from the seed by code in this repository, and the scorer is plain Python. One GPU.
#
#   MODEL    base model Hub ID                      (default thinkingmachines/Inkling-2-Mini)
#   ADAPTER  PEFT adapter, or two separated by a comma; the first is merged before the second is loaded
#   LEVEL    system prompt: 1 is one line that names the tutor and the job (on the test split for example "Act as
#            Juno, a friendly math tutor for children ages 7 to 11."; the wordings of the dev and test splits are
#            not used in training), 3 is the long prompt that spells out the tutoring rules   (default 1)
#   SPLIT    dev or test                            (default test)
#   SEEDS    seeds, each a fresh draw of items      (default "0 1 2"; SEED=<one seed> is read too)
#   N        dialogues per situation type; a seed is 15 * N dialogues   (default 24)
#   EFFORT   thinking effort passed to the chat template; unset leaves the template's own default
#   OUT      where results go   (default /tmp/k5_eval/<model>-L<level>-<split>-n<N>-effort_<effort>; a seed that
#            already has results there is not run again)
#
# Speed. Replies are decoded greedily, 48 at a time. K5_TAIL_POOL=0.85 stops a batch when 85% of its replies
# have ended and continues the rest together, so a batch does not wait for its longest reply; K5_MERGE_ADAPTER=1
# folds the adapter into the weights. Neither changes what is decoded (tests/test_torch_paths.py). Set either
# to 0 to turn it off.
set -u
cd "$(dirname "$0")/.."
MODEL="${MODEL:-thinkingmachines/Inkling-2-Mini}"
ADAPTER="${ADAPTER:-}"
LEVEL="${LEVEL:-1}"
SPLIT="${SPLIT:-test}"
SEEDS="${SEEDS:-${SEED:-0 1 2}}"
N="${N:-24}"
# One argument names the model to score: "base" or the base model's Hub ID for the base model, else an adapter.
if [ $# -ge 1 ]; then case "$1" in base|"$MODEL") ADAPTER="";; *) ADAPTER="$1";; esac; fi
# Results are kept per model and setting, so scoring a second model never picks up the first one's files.
slug="$(printf '%s' "${ADAPTER:-base}" | tr -c 'A-Za-z0-9._-' '_' | tail -c 80)"
OUT="${OUT:-/tmp/k5_eval/$slug-L$LEVEL-$SPLIT-n$N-effort_${EFFORT:-default}}"
export K5_ITEM_VERSION=v3
export PYTHONDONTWRITEBYTECODE=1   # write nothing into the checkout; results go to OUT
export K5_TAIL_POOL="${K5_TAIL_POOL:-0.85}"
export K5_MERGE_ADAPTER="${K5_MERGE_ADAPTER:-1}"

dirs=()
for S in $SEEDS; do
  d="$OUT/seed$S"; dirs+=("$d")
  [ -f "$d/results.json" ] && continue
  echo "=== eval seed $S $(date -u +%H:%M:%S)"
  args=(--backend hf --model "$MODEL" --seed "$S" --split "$SPLIT" --level "$LEVEL" --n_per_mode "$N" --n_profile "$N"
        --profile --max_new_tokens "${MAXTOK:-2048}" --batch_size "${BATCH:-48}" --out "$d")
  [ -n "$ADAPTER" ] && args+=(--adapter "$ADAPTER")
  [ -n "${EFFORT:-}" ] && args+=(--reasoning_effort "$EFFORT")
  [ -n "${K5_DRY:-}" ] && { echo "python -m k5tutor.eval ${args[*]}"; continue; }
  python -m k5tutor.eval "${args[@]}" 2>&1 | grep "K5_\|Error\|error" | tail -n 12
done
[ -n "${K5_DRY:-}" ] && exit 0
echo "=== summary $(date -u +%H:%M:%S)"
python scripts/summarize_eval.py "${dirs[@]}"
