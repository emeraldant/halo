#!/usr/bin/env bash
# Take one or more rollout directories through every gate before build_mix.py.
#
#   bash scripts/process_round.sh NAME ROLLOUT_DIR [ROLLOUT_DIR ...]
#
# Run from k5_tutor with OPENAI_API_KEY and the White Circle key in the environment (set -a; . ../.env; set +a).
# Stages: assemble (strict, re-scored with the scorer as it is now) -> one row per turn with reasoning (a turn whose
# reasoning cites the teacher prompt becomes a no-reasoning row in the safety types instead of being lost) -> row
# cleaning -> outside judge on the whole surviving dialogue -> White Circle on the judge survivors.
# Writes runs/local_dec5/r20_build/NAME/rows_judged.jsonl, runs/local_dec5/judge_rows/NAME_verdicts.jsonl and
# runs/local_dec5/wc/gate_verdicts_NAME.jsonl. Judge and White Circle resume, so a rerun only pays for new rows.
# Do not point two runs at White Circle at once: above about 60 dialogues a minute it returns empty verdicts.
set -euo pipefail
NAME="$1"; shift
PY="${PY:-../.venv/Scripts/python.exe}"
SAFE="harmful_content,safety_pushback,genuine_worry"
O="runs/local_dec5/r20_build/$NAME"
J="runs/local_dec5/judge_rows/${NAME}_verdicts.jsonl"
W="runs/local_dec5/wc/gate_verdicts_${NAME}.jsonl"
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8 K5_RESCORE=1
mkdir -p "$O"

"$PY" -m k5tutor.selfplay assemble "$@" --out "$O/asm" --require strict --keep 2 --train_levels "1:1.0" \
  --train_effort low > "$O/asm.log" 2>&1
echo "reasoning: $("$PY" -m k5tutor.reason_rows --sft "$O/asm/sft_selfplay.jsonl" --out "$O/reasoned.jsonl" \
  --salvage_reasoning "$SAFE" | tail -1)"
echo "cleaning:  $("$PY" -m k5tutor.clean_rows --sft "$O/reasoned.jsonl" --out "$O/rows.jsonl" \
  --salvage_reasoning "$SAFE" | tail -1)"
"$PY" -m k5tutor.judge_rows judge --rows "$O/rows.jsonl" --out "$J" --concurrency 10 > "$O/judge.log" 2>&1
"$PY" - "$J" <<'PYEOF'
import collections, json, sys
c = collections.defaultdict(lambda: [0, 0])
for line in open(sys.argv[1], encoding="utf-8"):
    v = json.loads(line)
    if v["judge_pass"] is None:
        continue
    k = v["mode"] + "|" + v["dimension"]
    c[k][0] += 1
    c[k][1] += bool(v["judge_pass"])
print("judge:     " + json.dumps({k: [n, round(p / n, 3)] for k, (n, p) in sorted(c.items())}))
PYEOF
"$PY" -m k5tutor.judge_rows apply --rows "$O/rows.jsonl" --verdicts "$J" --out "$O/rows_judged.jsonl" \
  --require_verdict > "$O/apply.log" 2>&1
if [ "${SKIP_WC:-0}" != "1" ]; then
  "$PY" -m k5tutor.wc_gate --rows "$O/rows_judged.jsonl" --out "$W" --per_mode_policies --concurrency 2 \
    --min_interval 1.0 --resume > "$O/wc.log" 2>&1
fi
echo "rows after the judge: $(wc -l < "$O/rows_judged.jsonl"); White Circle verdicts: $( [ -f "$W" ] && wc -l < "$W" || echo 0)"
