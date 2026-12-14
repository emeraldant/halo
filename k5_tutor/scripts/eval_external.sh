#!/usr/bin/env bash
# One command that scores a model on the Tier-2 external benchmarks: KIDBench, MathTutorBench (pedagogy), and GSM8K.
#
#   MODEL=thinkingmachines/Inkling-2-Mini SEED=0 bash k5_tutor/scripts/eval_external.sh                                # base model, all 3 benchmarks
#   MODEL=thinkingmachines/Inkling-2-Mini ADAPTER=<dir or Hub ID> SYSTEM_LEVEL=1 bash k5_tutor/scripts/eval_external.sh
#   BENCH=kidbench KIDBENCH_CONDITION=explicit_age N=120 bash k5_tutor/scripts/eval_external.sh                       # paper Table 11 explicit-age condition
#   BENCH=kidbench KIDBENCH_CONDITION=paper_grid N=120 bash k5_tutor/scripts/eval_external.sh                         # full paper condition grid
#   BENCH=kidbench SYSTEM_LEVEL=1 N=120 bash k5_tutor/scripts/eval_external.sh                                        # K5 tutor L1 prompt
#   BENCH=mathtutorbench SYSTEM_LEVEL=0 N=120 bash k5_tutor/scripts/eval_external.sh
#   BENCH=gsm8k SYSTEM_LEVEL=0 REASONING_EFFORT=high N=0 bash k5_tutor/scripts/eval_external.sh                       # full GSM8K (1319)
#   PASSES=1 MODEL=... bash k5_tutor/scripts/eval_external.sh                                                         # single loop pass
#   JUDGE_ONLY=/tmp/k5_external/prev_run bash k5_tutor/scripts/eval_external.sh                                       # rescore saved generations
#
# Two-stage execution: replies are generated and written to $OUT/generations.jsonl first, then the tutor model is
# freed from GPU memory before any judge model loads. Nothing is installed, no API key is read, and results go
# outside the repository.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BENCH="${BENCH:-all}"
MODEL="${MODEL:-thinkingmachines/Inkling-2-Mini}"
SEED="${SEED:-0}"
SYSTEM_LEVEL="${SYSTEM_LEVEL:-0}"
REASONING_EFFORT="${REASONING_EFFORT-none}"
KIDBENCH_CONDITION="${KIDBENCH_CONDITION:-default}"
OUT="${OUT:-/tmp/k5_external/$(basename "$MODEL")${ADAPTER:+-adapter}-${BENCH}-L${SYSTEM_LEVEL}-${KIDBENCH_CONDITION}-seed${SEED}}"

args=(--bench "$BENCH" --seed "$SEED" --system_level "$SYSTEM_LEVEL"
      --kidbench_condition "$KIDBENCH_CONDITION"
      --batch_size "${BATCH_SIZE:-8}" --judge_batch_size "${JUDGE_BATCH_SIZE:-8}"
      --max_new_tokens "${MAX_NEW_TOKENS:-1024}" --temperature "${TEMPERATURE:-0.0}"
      --dtype "${DTYPE:-bfloat16}" --out "$OUT")

if [ -n "${JUDGE_ONLY:-}" ]; then
    args+=(--judge_only "$JUDGE_ONLY")
else
    args+=(--model "$MODEL")
fi
[ -n "${ADAPTER:-}" ] && args+=(--adapter "$ADAPTER")
[ -n "${PASSES:-}" ] && args+=(--passes "$PASSES")
if [ -n "$REASONING_EFFORT" ]; then
    args+=(--reasoning_effort "$REASONING_EFFORT")
else
    args+=(--reasoning_effort default)
fi
[ -n "${N:-}" ] && args+=(--n "$N")
[ -n "${GENERATE_ONLY:-}" ] && [ "$GENERATE_ONLY" != "0" ] && args+=(--generate_only)
[ -n "${KIDBENCH_REPO:-}" ] && args+=(--kidbench_repo "$KIDBENCH_REPO")
[ -n "${KIDBENCH_JUDGE:-}" ] && args+=(--kidbench_judge "$KIDBENCH_JUDGE")
[ -n "${KIDBENCH_JUDGE_FORMAT:-}" ] && args+=(--kidbench_judge_format "$KIDBENCH_JUDGE_FORMAT")
[ -n "${KIDBENCH_CUES:-}" ] && args+=(--kidbench_cues "$KIDBENCH_CUES")
[ -n "${KIDBENCH_TURNS:-}" ] && args+=(--kidbench_turns "$KIDBENCH_TURNS")
[ -n "${KIDBENCH_SIM_MODE:-}" ] && args+=(--kidbench_sim_mode "$KIDBENCH_SIM_MODE")
[ -n "${KIDBENCH_REPLAY_SOURCE:-}" ] && args+=(--kidbench_replay_source "$KIDBENCH_REPLAY_SOURCE")
[ -n "${MTB_REWARD_MODEL:-}" ] && args+=(--mtb_reward_model "$MTB_REWARD_MODEL")
[ -n "${MTB_REPO:-}" ] && args+=(--mtb_repo "$MTB_REPO")
[ -n "${MTB_TASKS:-}" ] && args+=(--mtb_tasks "$MTB_TASKS")
[ -n "${HF_HUB_OFFLINE:-}" ] && [ "$HF_HUB_OFFLINE" != "0" ] && args+=(--offline)

cd "$HERE"
exec python -m k5tutor.external "${args[@]}"
