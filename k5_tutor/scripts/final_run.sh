#!/usr/bin/env bash
# Final two-stage recipe on Halo. Run from the root of the checkout inside Halo's image, on one H200:
#   bash k5_tutor/scripts/final_run.sh                                   # checkpoints under $HALO_DATA_ROOT
#   ROOT=/path/on/a/large/disk TRAIN_ONLY=1 bash k5_tutor/scripts/final_run.sh
#   modal run --detach k5_tutor/modal_halo.py --cmd "bash k5_tutor/scripts/final_run.sh"     # how we ran it
# Every step skips itself when its result exists, so the job can be relaunched after a failure.
# Stage 1: SFT on mix P15 (configs/inkling2mini_arm_p15.yaml), 928 steps. Stage 2: SMPO on 4,079 on-policy pairs
# (configs/inkling2mini_smpo_all4.yaml) on top of the merged stage-1 model, 1,000 steps. The two adapters are then
# folded into one adapter on the base model (scripts/combine_adapters.py), which is what we publish.
# The training files are on the Hugging Face Hub and are fetched by checksum (scripts/fetch_data.py, hub.json).
set -uo pipefail
TAG="${TAG:-dec12}"
ROOT="${ROOT:-${HALO_DATA_ROOT:-/mnt/halo}}"
R=$ROOT/k5/final-$TAG; mkdir -p "$R"
BASE=thinkingmachines/Inkling-2-Mini
MERGED=$ROOT/checkpoints/k5-p15-$TAG-merged
C2=$ROOT/checkpoints/k5-smpo-all4-$TAG-b
SEEDS="${SEEDS:-0 1 2}"

python k5_tutor/scripts/fetch_data.py || { echo "FATAL: training data is not in place"; exit 4; }

echo "=== stage 1 train $(date -u +%H:%M:%S)"
THINK_SPANS=1 ARM=p15 TAG=$TAG TRAIN_ONLY=1 ROOT=$ROOT bash k5_tutor/scripts/train_arm.sh 2>&1 | tail -n 15
A1="$(cat "$ROOT/k5/p15-$TAG/adapter_path.txt" 2>/dev/null)"
[ -f "$A1/adapter_config.json" ] || { echo "FATAL: no stage-1 adapter"; exit 3; }
echo "stage-1 adapter: $A1"

if [ ! -f "$MERGED/MERGED_OK" ]; then
  echo "=== merge stage 1 $(date -u +%H:%M:%S)"
  python scripts/after_training/merge_peft_adapters.py --adapter_dir "$A1" --output_dir "$MERGED" --streaming 2>&1 | tail -n 25 \
    && [ -n "$(ls "$MERGED" 2>/dev/null | grep -i "safetensors\|config.json")" ] && touch "$MERGED/MERGED_OK"
  ls -la "$MERGED" | head -n 30
fi

if [ -f "$MERGED/MERGED_OK" ] && [ ! -f "$R/STAGE2_TRAINED" ]; then
  echo "=== stage 2 train $(date -u +%H:%M:%S)"
  halo launch smpo k5_tutor/configs/inkling2mini_smpo_all4.yaml -n 1 --model_name_or_path="$MERGED" \
    --report_to=none --output_dir="$C2" --eval_strategy=no --save_strategy=steps --save_steps=250 2>&1 | tee "$R/smpo.log" | grep -v "^\s*$" | grep "'loss'\|Error\|error\|completed" | awk 'NR%25==1' | cut -c1-400 | tail -n 80
  [ "${PIPESTATUS[0]}" -eq 0 ] && touch "$R/STAGE2_TRAINED"
fi
A2=""
if [ -f "$R/STAGE2_TRAINED" ]; then
  A2="$(dirname "$(find "$C2" -name adapter_config.json -printf '%T@ %p\n' | sort -n | tail -1 | cut -d' ' -f2-)")"
  echo "stage-2 adapter: $A2"; echo "$A2" > "$R/adapter2_path.txt"
fi

ONE=$ROOT/checkpoints/k5-two-stage-$TAG-combined
if [ -n "$A2" ] && [ ! -f "$ONE/adapter_config.json" ]; then
  echo "=== combine the two adapters $(date -u +%H:%M:%S)"
  python k5_tutor/scripts/combine_adapters.py --stage1 "$A1" --stage2 "$A2" --out "$ONE" 2>&1 | tail -n 3
fi
[ -f "$ONE/adapter_config.json" ] && echo "final adapter: $ONE   (score it: ADAPTER=$ONE bash k5_tutor/scripts/eval_submission.sh)"
[ -n "${TRAIN_ONLY:-}" ] && { echo "FINAL_RUN_DONE training only $(date -u +%H:%M:%S)"; exit 0; }

cd k5_tutor
export K5_ITEM_VERSION=v3
ev() {  # name, adapter argument, seed
  local d="$R/eval-$1-L1-seed$3"; [ -f "$d/results.json" ] && return 0
  echo "=== eval $1 seed $3 $(date -u +%H:%M:%S)"
  python -m k5tutor.eval --backend hf --model $BASE --adapter "$2" --seed "$3" --split dev --level 1 --n_per_mode 24 \
    --n_profile 24 --profile --max_new_tokens 2048 --batch_size 48 --out "$d" 2>&1 | grep "K5_\|Error\|error" | tail -n 12
}
# The two-stage model first (the claim), one seed of stage 1 next (the fallback), then the remaining seeds.
[ -n "$A2" ] && ev two "$A1,$A2" 0
ev one "$A1" 0
for S in $SEEDS; do [ -n "$A2" ] && ev two "$A1,$A2" "$S"; done
if [ -n "$A2" ]; then FIN="$A1,$A2"; else FIN="$A1"; fi
d="$R/general"; [ -f "$d/results.json" ] || { echo "=== general check $(date -u +%H:%M:%S)"; unset K5_ITEM_VERSION
  python -m k5tutor.general check --backend hf --model $BASE --adapter "$FIN" --n_per_kind 40 --batch_size 16 --max_new_tokens 2048 --out "$d" 2>&1 | tail -n 12; export K5_ITEM_VERSION=v3; }
for S in $SEEDS; do ev one "$A1" "$S"; done
echo "FINAL_RUN_DONE $(date -u +%H:%M:%S)"
