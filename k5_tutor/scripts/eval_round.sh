#!/usr/bin/env bash
# End-to-end round evaluation for one trained adapter, cheapest steps first, every step resumable & skippable.
# Produces everything judges and our final comparison table need, delegating directly to pick.sh, ext_arm.sh,
# and profile.sh (no duplicated eval CLI commands), then prints ONE Markdown table comparing base (L1 & L3) vs ARM.
#
# Usage (inside Modal H200 / Halo container):
#   modal run --detach k5_tutor/modal_halo.py --cmd "ARM=gates_r64_r16a-dec6a bash k5_tutor/scripts/eval_round.sh"
#
# Env flags (all optional):
#   ARM             Target arm directory name under $R (must have $R/$ARM/adapter_path.txt). Required.
#   R               Results root (default /mnt/halo/k5).
#   SPLIT           Eval split (default dev).
#   SEEDS           Space-separated seeds for 5-context + 4-family profile (default "0 1 2").
#   MAXTOK          Max new tokens (default 2048).
#   BASELINES       Baselines to populate if missing and include in table (default "base base@3").
#   SKIP_GENERAL    Set to 1 to skip general checks (default + none).
#   SKIP_EVAL       Set to 1 to skip pinned 5-context eval (seeds 0,1,2) for ARM.
#   SKIP_PROFILE    Set to 1 to skip 4 gap-closing profile families (seeds 0,1,2) for ARM.
#   SKIP_BASE       Set to 1 to skip running missing baseline (base L1 / base@3 L3) evals.
#   SKIP_USECASES   Set to 1 to skip use-case eval for ARM.
#   SKIP_EXTERNAL   Set to 1 to skip outside benchmarks (KIDBench, MathTutorBench, GSM8K).
#   SKIP_TABLE      Set to 1 to skip printing/writing the final comparison table.
set -uo pipefail

ARM="${ARM:?set ARM, e.g. gates_r64_r16a-dec6a}"
R="${R:-/mnt/halo/k5}"
SPLIT="${SPLIT:-dev}"
SEEDS="${SEEDS:-0 1 2}"
MAXTOK="${MAXTOK:-2048}"
BASELINES="${BASELINES:-base base@3}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=== EVAL_ROUND start ARM=$ARM SPLIT=$SPLIT SEEDS=($SEEDS) $(date -u +%H:%M:%S)"

# 1. Cheapest gate first: general + unseen tools (default & none) via pick.sh (~2.5 min)
if [ -z "${SKIP_GENERAL:-}" ]; then
  echo ">>> [1/6] general checks (default + none) for $ARM $(date -u +%H:%M:%S)"
  R="$R" MAXTOK="$MAXTOK" ARMS="$ARM" \
    SKIP_EVAL=1 SKIP_GSM8K=1 SKIP_USECASES=1 \
    bash "$SCRIPT_DIR/pick.sh"
fi

# 2. Pinned 5-context eval for ARM (dev seeds 0, 1, 2 at L1, default effort) via pick.sh + ext_arm.sh (~9 min)
if [ -z "${SKIP_EVAL:-}" ]; then
  echo ">>> [2/6] 5-context eval for $ARM (seeds: $SEEDS) $(date -u +%H:%M:%S)"
  R="$R" SPLIT="$SPLIT" MAXTOK="$MAXTOK" ARMS="$ARM" SEEDS="$SEEDS" \
    SKIP_GENERAL_DEFAULT=1 SKIP_GSM8K=1 SKIP_USECASES=1 SKIP_GENERAL_NONE=1 \
    bash "$SCRIPT_DIR/pick.sh"
fi

# 3. Four gap-closing profile families for ARM (dev seeds 0, 1, 2 at L1, default effort) via profile.sh (~6 min)
if [ -z "${SKIP_PROFILE:-}" ]; then
  echo ">>> [3/6] 4-family profile eval for $ARM (seeds: $SEEDS) $(date -u +%H:%M:%S)"
  R="$R" SPLIT="$SPLIT" MAXTOK="$MAXTOK" EVAL_EFFORT=default SEEDS="$SEEDS" \
    ARMS="$ARM" EXT_ARMS="" \
    bash "$SCRIPT_DIR/profile.sh"
fi

# 4. Use-cases for ARM (L1, seed 0, default effort) via pick.sh (~3 min)
if [ -z "${SKIP_USECASES:-}" ]; then
  echo ">>> [4/6] use-cases eval for $ARM (L1, default) $(date -u +%H:%M:%S)"
  R="$R" MAXTOK="$MAXTOK" ARMS="$ARM" USECASE_EFFORT=default \
    SKIP_GENERAL_DEFAULT=1 SKIP_EVAL=1 SKIP_GSM8K=1 SKIP_GENERAL_NONE=1 \
    bash "$SCRIPT_DIR/pick.sh"
fi

# 5. Baselines (base L1 and base@3 L3): populate ONLY what is missing on $R (~0 min when cached)
if [ -z "${SKIP_BASE:-}" ]; then
  echo ">>> [5/6] baseline checks ($BASELINES, skips existing on $R) $(date -u +%H:%M:%S)"
  if [ -z "${SKIP_GENERAL:-}" ]; then
    R="$R" MAXTOK="$MAXTOK" ARMS="base" \
      SKIP_EVAL=1 SKIP_GSM8K=1 SKIP_USECASES=1 \
      bash "$SCRIPT_DIR/pick.sh"
  fi
  if [ -z "${SKIP_EVAL:-}" ]; then
    R="$R" SPLIT="$SPLIT" MAXTOK="$MAXTOK" ARMS="$BASELINES" SEEDS="$SEEDS" \
      SKIP_GENERAL_DEFAULT=1 SKIP_GSM8K=1 SKIP_USECASES=1 SKIP_GENERAL_NONE=1 \
      bash "$SCRIPT_DIR/pick.sh"
  fi
  if [ -z "${SKIP_PROFILE:-}" ]; then
    R="$R" SPLIT="$SPLIT" MAXTOK="$MAXTOK" EVAL_EFFORT=default SEEDS="$SEEDS" \
      ARMS="$BASELINES" EXT_ARMS="" \
      bash "$SCRIPT_DIR/profile.sh"
  fi
  if [ -z "${SKIP_USECASES:-}" ]; then
    R="$R" MAXTOK="$MAXTOK" ARMS="$BASELINES" USECASE_EFFORT=default \
      SKIP_GENERAL_DEFAULT=1 SKIP_EVAL=1 SKIP_GSM8K=1 SKIP_GENERAL_NONE=1 \
      bash "$SCRIPT_DIR/pick.sh"
  fi
fi

# 6. Outside benchmarks (KIDBench + MathTutorBench + GSM8K, sys1, default) via profile.sh (~18 min per uncached arm)
if [ -z "${SKIP_EXTERNAL:-}" ]; then
  echo ">>> [6/6] outside benchmarks (KIDBench + MathTutorBench + GSM8K) $(date -u +%H:%M:%S)"
  ext_targets="$ARM"
  [ -z "${SKIP_BASE:-}" ] && ext_targets="$BASELINES $ARM"
  R="$R" MAXTOK="$MAXTOK" EVAL_EFFORT=default ARMS="" EXT_ARMS="$ext_targets" \
    bash "$SCRIPT_DIR/profile.sh"
fi

# 7. Print and save ONE unified comparison table
if [ -z "${SKIP_TABLE:-}" ]; then
  echo ">>> [table] unified comparison table $(date -u +%H:%M:%S)"
  SEEDS_CSV="$(echo "$SEEDS" | tr ' ' ',')"
  BASE_CSV="$(echo "$BASELINES" | tr ' ' ',')"
  mkdir -p "$R/$ARM"
  (
    cd "$SCRIPT_DIR/.."
    python -m k5tutor.eval_table \
      --root "$R" \
      --arm "$ARM" \
      --baselines "$BASE_CSV" \
      --seeds "$SEEDS_CSV" \
      --effort default \
      --out "$R/$ARM/round_table.md" \
      --json "$R/$ARM/round_table.json"
  )
fi

echo "=== EVAL_ROUND done ARM=$ARM $(date -u +%H:%M:%S)"
