#!/usr/bin/env bash
# Base at the full prompt on the dev items (the like-for-like reference for the trained arms), then a look at the
# raw text the base model writes at 1, 2 and 4 passes on a handful of items.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
M=thinkingmachines/Inkling-2-Mini; R=/mnt/halo/k5
d=$R/base/eval-L3; [ -f $d/results.json ] || python -m k5tutor.eval --backend hf --model $M --seed 0 --split dev --level 3 --n_per_mode 24 \
  --max_new_tokens 1024 --batch_size 64 --reasoning_effort none --out $d 2>&1 | tail -n 40
for P in 1 2 4; do
  echo "=== raw text at $P passes"
  python -m k5tutor.eval --backend hf --model $M --seed 0 --split dev --level 1 --n_per_mode 2 --max_new_tokens 300 --batch_size 8 \
    --reasoning_effort none --passes $P --show_raw 3 --out $R/base/raw-passes$P 2>&1 | grep -v "it/s\|s/it" | head -c 6000
done
echo NIGHT3_DONE
