#!/usr/bin/env bash
# Smoke test for the final two-stage recipe (run from /workspace through modal_halo.py). Trains nothing useful:
# 5 steps of each stage, and saves Halo's preference-trainer source so the pair rendering can be read.
set -uo pipefail
R=/mnt/halo/k5/final-smoke; mkdir -p "$R"
echo "=== halo preference sources"; ls scripts/training | tee "$R/training_scripts.txt"
for f in $(ls scripts/training | grep -i "smpo\|dpo\|pref"); do cp "scripts/training/$f" "$R/"; done
grep -rln "chosen_sft_ratio\|rejected" --include=*.py . 2>/dev/null | grep -v k5_tutor | head -n 20 | tee "$R/pref_files.txt"
tar -czf "$R/pref_src.tgz" $(cat "$R/pref_files.txt") 2>/dev/null
ls examples/preference 2>/dev/null | tee "$R/pref_examples.txt"
echo "=== stage 1 smoke $(date -u +%H:%M:%S)"
THINK_SPANS=1 ARM=p15 TAG=smoke SMOKE=1 bash k5_tutor/scripts/train_arm.sh 2>&1 | tail -n 40
echo "=== stage 2 smoke on the base model $(date -u +%H:%M:%S)"
C=/mnt/halo/checkpoints/k5-smpo-all4-smoke
halo launch smpo k5_tutor/configs/inkling2mini_smpo_all4.yaml -n 1 --model_name_or_path=thinkingmachines/Inkling-2-Mini \
  --max_steps=5 --save_strategy=no --eval_strategy=no --report_to=none --output_dir=$C --log_decoded_samples=true 2>&1 | tee "$R/smpo.log" | grep -v "^\s*$" | tail -n 120
echo "smpo exit ${PIPESTATUS[0]}"
cp $C/log/train_sample.txt "$R/smpo_train_sample.txt" 2>/dev/null; ls $C $C/log 2>/dev/null
echo "FINAL_SMOKE_DONE $(date -u +%H:%M:%S)"
