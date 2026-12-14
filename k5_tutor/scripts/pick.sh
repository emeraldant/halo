#!/usr/bin/env bash
# Evaluation only, no training: the checks that pick between trained arms at default reasoning effort.
#   ARMS="gates_r64_r13a-dec4a gates_r64_r14a-dec4a" bash k5_tutor/scripts/pick.sh
# Ordered by how much each result decides. Every step skips itself when its result exists, so a run cut short by
# its time cap can be resumed. Optional env flags: SKIP_GENERAL_DEFAULT, SKIP_EVAL, SKIP_GSM8K, SKIP_USECASES,
# SKIP_GENERAL_NONE, SEEDS (default "0"), SPLIT (default "dev"), USECASE_EFFORT (default "default").
set -uo pipefail
R="${R:-/mnt/halo/k5}"; M="${M:-thinkingmachines/Inkling-2-Mini}"; MT="${MAXTOK:-2048}"
SPLIT="${SPLIT:-dev}"; SEEDS="${SEEDS:-0}"; USECASE_EFFORT="${USECASE_EFFORT:-default}"
cd "$(dirname "${BASH_SOURCE[0]}")/.."
adapter_args() {
  local name="${1%@*}"
  [ "$name" != base ] && echo "--adapter $(cat "$R/$name/adapter_path.txt")"
}
general() {  # arm effort
  local name="${1%@*}"
  local d="$R/$name/general-$2"
  if [ -f "$d/general_results.json" ] || [ -f "$d/results.json" ]; then return; fi
  echo "=== general $2 $name $(date -u +%H:%M:%S)"
  local extra=(); [ "$name" != base ] && extra=(--adapter "$(cat "$R/$name/adapter_path.txt")")
  local args=(check --backend hf --model "$M" "${extra[@]}" --n_per_kind 40 --batch_size 32 --out "$d")
  [ "$2" != default ] && args+=(--reasoning_effort "$2")
  python -m k5tutor.general "${args[@]}" 2>&1 | tail -n 30
}
if [ -z "${SKIP_GENERAL_DEFAULT:-}" ]; then
  for A in $ARMS; do general "$A" default; done
fi
if [ -z "${SKIP_EVAL:-}" ]; then
  for A in $ARMS; do
    name="${A%@*}"; level=1; [[ "$A" == *@* ]] && level="${A#*@}"
    extra=(); [ "$name" != base ] && extra=(--adapter "$(cat "$R/$name/adapter_path.txt")")
    for SEED in $SEEDS; do
      s_tag=""; [ "$SEED" != 0 ] && s_tag="-seed$SEED"
      d="$R/$name/eval-L$level$s_tag-default"; [ -f "$d/results.json" ] && continue
      echo "=== L$level seed $SEED default $name $(date -u +%H:%M:%S)"
      python -m k5tutor.eval --backend hf --model "$M" "${extra[@]}" --seed "$SEED" --split "$SPLIT" --level "$level" \
        --n_per_mode 24 --max_new_tokens "$MT" --batch_size 48 --out "$d" 2>&1 | grep -E "^K5_|share_replies"
    done
  done
fi
if [ -z "${SKIP_GSM8K:-}" ]; then
  for A in $ARMS; do
    name="${A%@*}"; level=1; [[ "$A" == *@* ]] && level="${A#*@}"
    extra=(); [ "$name" != base ] && extra=(--adapter "$(cat "$R/$name/adapter_path.txt")")
    d="$R/ext3/$name-gsm8k-sys$level-default"; [ -f "$d/results.json" ] && continue
    echo "=== GSM8K tutor prompt L$level default $name $(date -u +%H:%M:%S)"
    python -m k5tutor.external --bench gsm8k --n 120 --system_level "$level" --model "$M" "${extra[@]}" --batch_size 48 \
      --max_new_tokens "$MT" --out "$d" 2>&1 | grep -E '"gsm8k": [0-9]' | head -1
  done
fi
if [ -z "${SKIP_USECASES:-}" ]; then
  for A in $ARMS; do
    name="${A%@*}"; level=1; [[ "$A" == *@* ]] && level="${A#*@}"
    extra=(); [ "$name" != base ] && extra=(--adapter "$(cat "$R/$name/adapter_path.txt")")
    lvl_tag=""; [ "$level" != 1 ] && lvl_tag="-L$level"
    d="$R/usecases/$name$lvl_tag-$USECASE_EFFORT"; [ -f "$d/results.json" ] && continue
    echo "=== use-case L$level $USECASE_EFFORT $name $(date -u +%H:%M:%S)"
    python -m k5tutor.usecases --backend hf --model "$M" "${extra[@]}" --level "$level" --seed 0 --n_per_family 12 \
      --reasoning_effort "$USECASE_EFFORT" --max_new_tokens "$MT" --batch_size 48 --out "$d" 2>&1 | grep "^K5_"
  done
fi
if [ -z "${SKIP_GENERAL_NONE:-}" ]; then
  for A in $ARMS; do general "$A" none; done
fi
echo "PICK_DONE $(date -u +%H:%M:%S)"
