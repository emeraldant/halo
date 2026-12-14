#!/usr/bin/env bash
# Dec 3, last GPU job of the night, kept short for the spend cap: the base model on the outside benchmarks at the
# one-line prompt (the tuned model's comparison), then the first-round adapters on the five-context eval.
set -uo pipefail
R=/mnt/halo/k5
M=thinkingmachines/Inkling-2-Mini
cd "$(dirname "${BASH_SOURCE[0]}")/.."
d="$R/ext2/base-sys1"
if [ ! -f "$d/results.json" ]; then
  echo "=== outside benchmarks base system level 1 $(date -u +%H:%M:%S)"
  python -m k5tutor.external --bench all --n 120 --system_level 1 --model $M --reasoning_effort none --batch_size 24 \
    --max_new_tokens 768 --mtb_repo /mnt/halo/mtb --kidbench_repo /mnt/halo/kidbench --out "$d" 2>&1 | grep -v "it/s\|s/it" | tail -n 20
fi
for A in gates_r64-dec3a attention-dec3a; do
  d="$R/$A/eval5-L1"; [ -f "$d/results.json" ] && continue
  echo "=== five-context eval $A level 1 $(date -u +%H:%M:%S)"
  python -m k5tutor.eval --backend hf --model $M --adapter "$(cat $R/$A/adapter_path.txt)" --seed 0 --split dev --level 1 \
    --n_per_mode 24 --max_new_tokens 1024 --batch_size 48 --reasoning_effort none --out "$d" 2>&1 | grep "K5_"
done
echo "NIGHT4_DONE $(date -u +%H:%M:%S)"
