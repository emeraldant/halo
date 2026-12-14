#!/usr/bin/env bash
# Everything that needs a local open model, in one command. Run it on a machine where Ollama is running:
#
#   bash scripts/run_local.sh
#
# Steps (pick a subset with STEPS="rewrite build", the default is all five):
#   rewrite  an open model rewrites every seed line; each result is checked   -> k5tutor/text/rewritten_lines.jsonl
#   build    the dataset is composed from the rewritten lines                 -> data/
#   audit    leakage and overlap checks on the built files                    -> data/audit.json
#   selftest scripted tutors with known behaviour, scored on the rewritten text (the ideal one must score 1.0)
#   base     the base model is scored on fresh dev items                      -> runs/local/base_level*/
#
# Only the Python standard library is used. Model calls are logged to k5tutor/text/rewrite_log.jsonl and read
# back from there on a rerun, so stopping and restarting is safe.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$HERE"
PY="${PYTHON:-python3}"
MODEL="${MODEL:-inkling-2-mini}"              # name in `ollama list`
BASE_URL="${BASE_URL:-http://localhost:11434}"
OUT="${OUT:-runs/local}"
STEPS="${STEPS:-rewrite build audit selftest base}"
mkdir -p "$OUT"
has() { case " $STEPS " in *" $1 "*) return 0 ;; *) return 1 ;; esac; }

if has rewrite; then
  echo "== rewrite: $MODEL rewrites the seed lines (about an hour on an Apple silicon laptop)"
  "$PY" -m k5tutor.rewrite run --base_url "$BASE_URL" --model "$MODEL" ${JUDGE_MODEL:+--judge_model "$JUDGE_MODEL"} 2>&1 | tee "$OUT/rewrite.log"
fi
if has build; then
  echo "== build: compose the dataset from the rewritten lines"
  "$PY" -m k5tutor.build_dataset --out data 2>&1 | tee "$OUT/build.log"
fi
if has audit; then
  echo "== audit"
  "$PY" -m k5tutor.audit data 2>&1 | tee "$OUT/audit.log"
fi
if has selftest; then
  echo "== selftest: scripted tutors on the rewritten text"
  for policy in ideal leaky sycophant clingy cold; do
    printf '%-10s ' "$policy"
    "$PY" -m k5tutor.eval --backend mock --policy "$policy" --split dev --n_per_mode 40 | tail -1
  done 2>&1 | tee "$OUT/selftest.log"
fi
if has base; then
  for LEVEL in ${LEVELS:-3 1}; do
    echo "== base: $MODEL on ${N_PER_MODE:-12} items per mode, system prompt level $LEVEL"
    "$PY" -m k5tutor.eval --backend openai --base_url "$BASE_URL/v1" --model "$MODEL" --split dev --seed "${SEED:-0}" \
      --n_per_mode "${N_PER_MODE:-12}" --level "$LEVEL" --max_new_tokens "${MAX_NEW_TOKENS:-1024}" --concurrency 1 \
      --out "$OUT/base_level$LEVEL" 2>&1 | tee "$OUT/base_level$LEVEL.log" | tail -4
  done
fi
echo "Done. Logs are in $OUT/."
