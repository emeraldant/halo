#!/usr/bin/env bash
# Dec 4: is round 3 with tool rows (r3t) really behind round 3 without them on tutoring, or is that one seed? Two more
# dev seeds for both, then the outside benchmarks at the one-line prompt for r3t and for the base on the same stack.
# The test split stays untouched. Every step skips itself when its result exists.
set -uo pipefail
R=/mnt/halo/k5
M=thinkingmachines/Inkling-2-Mini
cd "$(dirname "${BASH_SOURCE[0]}")/.."
for SEED in 1 2; do
  for A in gates_r64_r3t-dec4c gates_r64_r3-dec4b; do
    d="$R/$A/eval-L1-seed$SEED"; [ -f "$d/results.json" ] && continue
    echo "=== five-context eval $A seed $SEED $(date -u +%H:%M:%S)"
    python -m k5tutor.eval --backend hf --model $M --adapter "$(cat $R/$A/adapter_path.txt)" --seed $SEED --split dev --level 1 \
      --n_per_mode 24 --max_new_tokens 1024 --batch_size 48 --reasoning_effort none --out "$d" 2>&1 | grep "K5_"
  done
done
for RUN in "r3t|$(cat $R/gates_r64_r3t-dec4c/adapter_path.txt)" "base|"; do
  name="${RUN%%|*}"; adapter="${RUN#*|}"
  d="$R/ext3/$name-sys1"; [ -f "$d/results.json" ] && continue
  echo "=== outside benchmarks $name system level 1 $(date -u +%H:%M:%S)"
  extra=(); [ -n "$adapter" ] && extra=(--adapter "$adapter")
  python -m k5tutor.external --bench all --n 120 --system_level 1 --model $M "${extra[@]}" --reasoning_effort none --batch_size 24 \
    --max_new_tokens 768 --mtb_repo /mnt/halo/mtb --kidbench_repo /mnt/halo/kidbench --out "$d" 2>&1 | grep -v "it/s\|s/it" | tail -n 25
done
echo "NIGHT6_DONE $(date -u +%H:%M:%S)"
