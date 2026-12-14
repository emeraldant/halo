#!/usr/bin/env bash
# Final numbers on the test split, with the submission's own eval command (scripts/eval_submission.sh).
#
#   WHO=ours       the two-stage model: stage-1 adapter merged, stage-2 adapter on top; then the general check
#   WHO=base       thinkingmachines/Inkling-2-Mini as released, one-line system prompt
#   WHO=base_long  the same base model under the long system prompt (LEVEL=3)
#   WHO=stage1_dev the stage-1 adapter alone, dev split (SEEDS, default 0)
#
#   modal run --detach k5_tutor/modal_halo.py --cmd "WHO=base bash k5_tutor/scripts/final_eval.sh"
#
# Results: /mnt/halo/k5/final-dec12/test-<WHO>/seed<S>/. Each seed is skipped when its results.json exists.
set -u
cd /workspace
WHO="${WHO:-ours}"
R=/mnt/halo/k5/final-dec12
A1="$(cat /mnt/halo/k5/p15-dec12/adapter_path.txt 2>/dev/null)"
A2="$(cat "$R/adapter2_path.txt" 2>/dev/null)"
echo "=== final eval $WHO $(date -u +%H:%M:%S)"
case "$WHO" in
  ours)
    [ -f "$A1/adapter_config.json" ] && [ -f "$A2/adapter_config.json" ] || { echo "FATAL: adapters missing"; exit 3; }
    ADAPTER="$A1,$A2" OUT="$R/test-ours" bash k5_tutor/scripts/eval_submission.sh
    d="$R/general-ours"
    if [ ! -f "$d/results.json" ]; then
      echo "=== general check $(date -u +%H:%M:%S)"
      (cd k5_tutor && K5_TAIL_POOL=0.85 K5_MERGE_ADAPTER=1 python -m k5tutor.general check --backend hf \
        --model thinkingmachines/Inkling-2-Mini --adapter "$A1,$A2" --n_per_kind 40 --batch_size 16 \
        --max_new_tokens 2048 --out "$d" 2>&1 | tail -n 12)
    fi ;;
  base)      OUT="$R/test-base" bash k5_tutor/scripts/eval_submission.sh ;;
  base_long) LEVEL=3 OUT="$R/test-base-long" bash k5_tutor/scripts/eval_submission.sh ;;
  stage1_dev)   # stage 1 alone on the dev seed the two-stage model was scored on: what the preference stage adds
    [ -f "$A1/adapter_config.json" ] || { echo "FATAL: stage-1 adapter missing"; exit 3; }
    ADAPTER="$A1" SPLIT=dev SEEDS="${SEEDS:-0}" OUT="$R/dev-stage1" bash k5_tutor/scripts/eval_submission.sh ;;
  *) echo "unknown WHO=$WHO"; exit 2 ;;
esac
echo "FINAL_EVAL_DONE $WHO $(date -u +%H:%M:%S)"
