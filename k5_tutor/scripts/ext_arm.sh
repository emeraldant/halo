#!/usr/bin/env bash
# Outside benchmarks for trained arms, the two extra dev seeds, and GSM8K with no system prompt.
#   ARMS="gates_r64_r4a-dec4a gates_r64_r4m-dec4a" bash k5_tutor/scripts/ext_arm.sh
# "base" (or "base@3") in ARMS scores the base model. Every step skips itself when its result exists.
set -uo pipefail
R="${R:-/mnt/halo/k5}"
M="${M:-thinkingmachines/Inkling-2-Mini}"
SPLIT="${SPLIT:-dev}"
# EVAL_EFFORT=low scores with brief reasoning; every result directory then gets a -low suffix.
EFF="${EVAL_EFFORT:-none}"; SFX=""; [ "$EFF" != none ] && SFX="-$EFF"; MT="${MAXTOK:-1024}"
effarg=(); [ "$EFF" != default ] && effarg=(--reasoning_effort "$EFF")   # default effort = no flag
cd "$(dirname "${BASH_SOURCE[0]}")/.."
for A in ${ARMS:?set ARMS}; do
  name="${A%@*}"; level=1; [[ "$A" == *@* ]] && level="${A#*@}"
  extra=(); [ "$name" != base ] && extra=(--adapter "$(cat "$R/$name/adapter_path.txt")")
  if [ -z "${SKIP_SEEDS:-}" ] && { [ "$name" != base ] || [ -n "${INCLUDE_BASE_SEEDS:-}" ]; }; then
    for SEED in ${SEEDS:-1 2}; do
      s_tag="-seed$SEED"; [ "$SEED" = 0 ] && s_tag=""
      d="$R/$name/eval-L$level$s_tag$SFX"; [ -f "$d/results.json" ] && continue
      echo "=== five-context eval $A seed $SEED $(date -u +%H:%M:%S)"
      python -m k5tutor.eval --backend hf --model "$M" "${extra[@]}" --seed "$SEED" --split "$SPLIT" --level "$level" \
        --n_per_mode 24 --max_new_tokens "$MT" --batch_size 48 "${effarg[@]}" --out "$d" 2>&1 | grep "^K5_"
    done
  fi
  if [ -z "${SKIP_USECASES:-}" ]; then
    lvl_tag=""; [ "$level" != 1 ] && lvl_tag="-L$level"
    d="$R/usecases/$name$lvl_tag$SFX"
    if [ ! -f "$d/results.json" ]; then
      echo "=== use-case eval $A $(date -u +%H:%M:%S)"
      python -m k5tutor.usecases --backend hf --model "$M" "${extra[@]}" --level "$level" --seed 0 --n_per_family 12 \
        --reasoning_effort "$EFF" --max_new_tokens "$MT" --batch_size 24 --out "$d" 2>&1 | grep "^K5_"
    fi
  fi
  [ -n "${USECASES_ONLY:-}" ] && continue
  if [ -z "${SKIP_GSM8K_SYS0:-}" ]; then
    d="$R/ext3/$name-gsm8k-sys0$SFX"
    if [ ! -f "$d/results.json" ]; then
      echo "=== GSM8K no system prompt $name $(date -u +%H:%M:%S)"
      python -m k5tutor.external --bench gsm8k --n 120 --system_level 0 --model "$M" "${extra[@]}" "${effarg[@]}" --batch_size 24 \
        --max_new_tokens "$MT" --out "$d" 2>&1 | grep -E '"(kidbench|mathtutorbench|gsm8k)": [0-9]' | head -3
    fi
  fi
  if [ -z "${SKIP_EXT:-}" ]; then
    d="$R/ext3/$name-sys$level$SFX"
    if [ ! -f "$d/results.json" ]; then
      echo "=== outside benchmarks $A system level $level $(date -u +%H:%M:%S)"
      python -m k5tutor.external --bench all --n 120 --system_level "$level" --model "$M" "${extra[@]}" "${effarg[@]}" --batch_size 24 \
        --max_new_tokens "$MT" --mtb_repo /mnt/halo/mtb --kidbench_repo /mnt/halo/kidbench --out "$d" 2>&1 | grep -E '"(kidbench|mathtutorbench|gsm8k)": [0-9]' | head -3
    fi
  fi
done
echo "EXT_DONE $(date -u +%H:%M:%S)"
