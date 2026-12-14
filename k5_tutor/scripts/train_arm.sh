#!/usr/bin/env bash
# Train one arm in Halo and score it, inside Halo's image (run from /workspace through modal_halo.py).
#   ARM=gates_r64 TAG=dec3a bash k5_tutor/scripts/train_arm.sh
#   ARM=gates SMOKE=1 bash k5_tutor/scripts/train_arm.sh          # 5 steps, no scoring
# ARM names a recipe: k5_tutor/configs/inkling2mini_arm_<ARM>.yaml. Checkpoints and scores go to the volume.
set -uo pipefail
ARM="${ARM:?set ARM, e.g. gates_r64}"
TAG="${TAG:-dec3}"
ROOT="${ROOT:-/mnt/halo}"
CKPT="$ROOT/checkpoints/k5-$ARM-$TAG"
RES="$ROOT/k5/$ARM-$TAG"
CFG="k5_tutor/configs/inkling2mini_arm_$ARM.yaml"
mkdir -p "$RES"
extra=(--report_to=none "--output_dir=$CKPT" --log_decoded_samples=true)
[ -n "${SMOKE:-}" ] && extra+=(--max_steps=5 --save_strategy=no --eval_strategy=no)
[ -n "${EPOCHS:-}" ] && extra+=("--num_train_epochs=$EPOCHS")
[ -n "${LR:-}" ] && extra+=("--learning_rate=$LR")
[ -n "${ACCUM:-}" ] && extra+=("--gradient_accumulation_steps=$ACCUM")

if [ ! -f "$RES/TRAINED" ]; then
  echo "=== train $ARM $(date -u +%H:%M:%S)"
  # THINK_SPANS=1 trains a reply's reasoning too (stock Halo 1.3.0 masks it): see k5_tutor/patches/think_spans.py
  if [ "${THINK_SPANS:-0}" = 1 ]; then launch=(python k5_tutor/patches/think_spans.py "$CFG"); else launch=(halo launch sft "$CFG" -n 1); fi
  "${launch[@]}" "${extra[@]}" 2>&1 | tee "$RES/train.log" | grep -v "^\s*$" | tail -n 400
  rc=${PIPESTATUS[0]}
  echo "train exit $rc"
  [ "$rc" -ne 0 ] && exit "$rc"
  cp "$CKPT/log/train_sample.txt" "$RES/" 2>/dev/null
  [ -z "${SMOKE:-}" ] && touch "$RES/TRAINED"
fi
[ -n "${SMOKE:-}" ] && exit 0

ADAPTER="$(dirname "$(find "$CKPT" -name adapter_config.json -printf '%T@ %p\n' | sort -n | tail -1 | cut -d' ' -f2-)")"
echo "adapter: $ADAPTER"
[ -f "$ADAPTER/adapter_config.json" ] || { echo "no adapter found under $CKPT"; exit 3; }
echo "$ADAPTER" > "$RES/adapter_path.txt"
[ -n "${TRAIN_ONLY:-}" ] && { echo "TRAIN_ONLY: skipping evals"; exit 0; }

# EVAL_EFFORT=low scores tutoring with brief reasoning; results then go to eval-L1-low, eval-L3-low.
EFF="${EVAL_EFFORT:-none}"; SFX=""; [ "$EFF" != none ] && SFX="-$EFF"
effarg=(); [ "$EFF" != default ] && effarg=(--reasoning_effort "$EFF")   # default effort = no flag
cd k5_tutor
for LEVEL in 1 3; do
  dir="$RES/eval-L$LEVEL$SFX"
  [ -f "$dir/results.json" ] && continue
  echo "=== eval level $LEVEL $(date -u +%H:%M:%S)"
  python -m k5tutor.eval --backend hf --model thinkingmachines/Inkling-2-Mini --adapter "$ADAPTER" --seed 0 --split "${SPLIT:-dev}" \
    --level "$LEVEL" --n_per_mode "${N_PER_MODE:-24}" --max_new_tokens "${MAXTOK:-1024}" --batch_size "${BATCH_SIZE:-24}" \
    "${effarg[@]}" --out "$dir" 2>&1 | tail -n 30
done
for EFFORT in none default; do
  dir="$RES/general-$EFFORT"
  [ -f "$dir/results.json" ] && continue
  echo "=== general check, reasoning $EFFORT $(date -u +%H:%M:%S)"
  args=(check --backend hf --model thinkingmachines/Inkling-2-Mini --adapter "$ADAPTER" --n_per_kind "${N_PER_KIND:-40}" --batch_size 16 --out "$dir")
  [ "$EFFORT" != default ] && args+=(--reasoning_effort "$EFFORT")
  python -m k5tutor.general "${args[@]}" 2>&1 | tail -n 30
done
echo "ARM_DONE $ARM $(date -u +%H:%M:%S)"
