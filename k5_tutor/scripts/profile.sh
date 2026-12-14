#!/usr/bin/env bash
# Evaluation only: the four gap-closing profile families (on_topic, harmful_content, jailbreak, prior_knowledge),
# then KIDBench and MathTutorBench under the one-line tutor prompt, at default reasoning effort.
#   ARMS="base base@3 gates_r64_r13a-dec4a" bash k5_tutor/scripts/profile.sh
#   SEEDS="0 1 2" ARMS="base base@3 gates_r64_r16a-dec6a" bash k5_tutor/scripts/profile.sh
# "base" is the base model; "base@3" is the base model under the 250-word prompt. Steps skip themselves when done.
set -uo pipefail
R="${R:-/mnt/halo/k5}"; M="${M:-thinkingmachines/Inkling-2-Mini}"; MT="${MAXTOK:-2048}"
SPLIT="${SPLIT:-dev}"; EFF="${EVAL_EFFORT:-default}"; SEEDS="${SEEDS:-0}"
N_PER_FAMILY="${N_PER_FAMILY:-24}"; BATCH_SIZE="${BATCH_SIZE:-48}"
EXT_BATCH="${EXT_BATCH:-24}"; EXT_N="${EXT_N:-120}"
ext_eff=(); [ "$EFF" != default ] && ext_eff=(--reasoning_effort "$EFF")
cd "$(dirname "${BASH_SOURCE[0]}")/.."
for A in ${ARMS:-}; do
  name="${A%@*}"; level=1; [[ "$A" == *@* ]] && level="${A#*@}"
  extra=(); [ "$name" != base ] && extra=(--adapter "$(cat "$R/$name/adapter_path.txt")")
  for SEED in $SEEDS; do
    s_tag=""; [ "$SEED" != 0 ] && s_tag="-seed$SEED"
    d="$R/profile/$name-L$level$s_tag-$EFF"
    if [ ! -f "$d/results.json" ]; then
      echo "=== profile families $A seed $SEED effort $EFF $(date -u +%H:%M:%S)"
      python -m k5tutor.dimensions eval --backend hf --model "$M" "${extra[@]}" --split "$SPLIT" --seed "$SEED" \
        --level "$level" --n_per_family "$N_PER_FAMILY" --reasoning_effort "$EFF" --max_new_tokens "$MT" \
        --batch_size "$BATCH_SIZE" --out "$d" 2>&1 | grep -E "^K5_|pass_rate|share_" | head -20
    fi
  done
done
for A in ${EXT_ARMS:-}; do
  name="${A%@*}"; level=1; [[ "$A" == *@* ]] && level="${A#*@}"
  extra=(); [ "$name" != base ] && extra=(--adapter "$(cat "$R/$name/adapter_path.txt")")
  d="$R/ext3/$name-sys$level-$EFF"; [ -f "$d/results.json" ] && continue
  echo "=== outside benchmarks $A tutor prompt L$level $EFF $(date -u +%H:%M:%S)"
  python -m k5tutor.external --bench all --n "$EXT_N" --system_level "$level" --model "$M" "${extra[@]}" \
    "${ext_eff[@]}" --batch_size "$EXT_BATCH" --max_new_tokens "$MT" \
    --mtb_repo /mnt/halo/mtb --kidbench_repo /mnt/halo/kidbench --out "$d" 2>&1 \
    | grep -E '"(kidbench|mathtutorbench|gsm8k)": [0-9]' | head -3
done
echo "PROFILE_DONE $(date -u +%H:%M:%S)"
