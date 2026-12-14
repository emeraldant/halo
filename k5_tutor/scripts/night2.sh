#!/usr/bin/env bash
# Dec 3, second batch on one GPU: what the first trained gates adapter does per pass, base general check,
# and the outside benchmarks for base and tuned. Each step skips itself if its results exist.
#   ADAPTER=/mnt/halo/checkpoints/k5-gates_r64-dec3a/checkpoint-216 bash k5_tutor/scripts/night2.sh
set -uo pipefail
ADAPTER="${ADAPTER:?}"
NAME="${NAME:-gates_r64-dec3a}"
R=/mnt/halo/k5
M=thinkingmachines/Inkling-2-Mini
cd "$(dirname "${BASH_SOURCE[0]}")/.."

# 2. base general check at both reasoning levels
for EFFORT in none default; do
  d="$R/base/general-$EFFORT"; [ -f "$d/results.json" ] && continue
  echo "=== base general $EFFORT $(date -u +%H:%M:%S)"
  args=(check --backend hf --model $M --n_per_kind 40 --batch_size 16 --out "$d")
  [ "$EFFORT" != default ] && args+=(--reasoning_effort "$EFFORT")
  python -m k5tutor.general "${args[@]}" 2>&1 | tail -n 30
done

# 3. outside benchmarks (KIDBench by the published protocol: recorded child turns, KIDGuardLlama judge in its own format): tuned and base, no system prompt and the one-line prompt; base also at the full prompt
[ -d /mnt/halo/mtb/.git ] || git clone --depth 1 https://github.com/eth-lre/mathtutorbench /mnt/halo/mtb
[ -d /mnt/halo/kidbench/.git ] || git clone --depth 1 https://github.com/MichiganNLP/kidbench /mnt/halo/kidbench
ext() {  # name, system level, extra args...
  local d="$R/ext2/$1-sys$2"; [ -f "$d/results.json" ] && return
  echo "=== outside benchmarks $1 system level $2 $(date -u +%H:%M:%S)"
  python -m k5tutor.external --bench all --n 120 --system_level "$2" --model $M --reasoning_effort none --batch_size 48 \
    --max_new_tokens 768 --mtb_repo /mnt/halo/mtb --kidbench_repo /mnt/halo/kidbench --out "$d" "${@:3}" 2>&1 | grep -v "it/s\|s/it" | tail -n 90
}
ext "$NAME" 1 --adapter "$ADAPTER"
ext "$NAME" 0 --adapter "$ADAPTER"
ext base 3
ext base 1
ext base 0
# 4. tuned model at 2 and 4 passes, one-line prompt (3 is in $R/$NAME/eval-L1; 1 pass is the base model and scored 0)
# Off-nominal pass counts ramble to the token cap, so the cap is low here.
for P in 2 4; do
  d="$R/$NAME/passes/L1-passes$P-cap384"; [ -f "$d/results.json" ] && continue
  echo "=== tuned passes $P $(date -u +%H:%M:%S)"
  python -m k5tutor.eval --backend hf --model $M --adapter "$ADAPTER" --seed 0 --split dev --level 1 --n_per_mode 24 \
    --max_new_tokens 384 --batch_size 64 --reasoning_effort none --passes "$P" --out "$d" 2>&1 | tail -n 12
done

echo "NIGHT2_DONE $(date -u +%H:%M:%S)"
