#!/usr/bin/env bash
# Pull only evaluation transcripts and external results.json files from the Modal volume so
# `python -m k5tutor.eval_table` can live-rescore everything locally with no GPU.
#
# Usage (Windows Git Bash or Linux/macOS):
#   ARM=gates_r64_r16a-dec6b bash k5_tutor/scripts/pull_eval.sh
#   ARM=gates_r64_r16b-dec6a SEEDS="0 1 2" DEST=k5_tutor/runs/local_dec6 bash k5_tutor/scripts/pull_eval.sh
#
# Env flags (all optional except ARM):
#   ARM         Target arm name on the volume (e.g. gates_r64_r16a-dec6b). Required.
#   BASELINES   Space-separated baseline specs (default: "base base@3").
#   EXTRA_ARMS  Optional space-separated extra comparison arms.
#   SEEDS       Space-separated eval/profile seeds (default: "0 1 2").
#   EFFORT      Reasoning effort suffix (default: default).
#   VOL         Modal volume name (default: halo-runs).
#   REMOTE_ROOT Path inside volume (default: /k5).
#   DEST        Local destination root (default: k5_tutor/runs/eval_pull).
#   FORCE       Set to 1 to re-download files that already exist locally.
#   SKIP_TABLE  Set to 1 to skip running `python -m k5tutor.eval_table` after pulling.
#   PYTHON      Python executable (default: python).
set -uo pipefail

ARM="${ARM:?set ARM, e.g. gates_r64_r16a-dec6b}"
BASELINES="${BASELINES:-base base@3}"
EXTRA_ARMS="${EXTRA_ARMS:-}"
SEEDS="${SEEDS:-0 1 2}"
EFFORT="${EFFORT:-default}"
VOL="${VOL:-halo-runs}"
REMOTE_ROOT="${REMOTE_ROOT:-/k5}"
DEST="${DEST:-k5_tutor/runs/eval_pull}"
FORCE="${FORCE:-0}"
PYTHON="${PYTHON:-python}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
K5_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
mkdir -p "$DEST"
DEST="$(cd "$DEST" && (pwd -W 2>/dev/null || pwd))"  # absolute, in Windows form under Git Bash so modal.exe and python agree

pulled=0
skipped=0
missing=0

pull_one() {
  local rel="$1"
  local remote="${REMOTE_ROOT%/}/$rel"
  local local_path="${DEST%/}/$rel"
  if [ -f "$local_path" ] && [ "$FORCE" != "1" ]; then
    skipped=$((skipped + 1))
    return 0
  fi
  mkdir -p "$(dirname "$local_path")"
  # MSYS_NO_PATHCONV=1 prevents Git Bash on Windows from rewriting /k5/... into C:/Program Files/Git/k5/...
  if MSYS_NO_PATHCONV=1 modal volume get --force "$VOL" "$remote" "$local_path" >/dev/null 2>&1; then
    echo "  [ok] $rel"
    pulled=$((pulled + 1))
  else
    rm -f "$local_path" 2>/dev/null || true
    missing=$((missing + 1))
  fi
}

ALL_SPECS="$BASELINES $EXTRA_ARMS $ARM"
seen_names=""
echo "=== pull_eval: vol=$VOL remote=$REMOTE_ROOT -> $DEST (effort=$EFFORT seeds=$SEEDS) ==="

for SPEC in $ALL_SPECS; do
  name="${SPEC%@*}"
  level=1
  [[ "$SPEC" == *@* ]] && level="${SPEC#*@}"
  lvl_tag=""
  [ "$level" != "1" ] && lvl_tag="-L$level"

  # 5-context eval transcripts + 4-family profile transcripts per seed
  for SEED in $SEEDS; do
    st=""
    [ "$SEED" != "0" ] && st="-seed$SEED"
    pull_one "$name/eval-L${level}${st}-${EFFORT}/transcripts.jsonl"
    pull_one "$name/eval-L${level}${st}-${EFFORT}/profile_transcripts.jsonl"
    pull_one "profile/${name}-L${level}${st}-${EFFORT}/transcripts.jsonl"
  done

  # Use-case transcripts (seed 0)
  pull_one "usecases/${name}${lvl_tag}-${EFFORT}/transcripts.jsonl"

  # External benchmark results (KIDBench, MathTutorBench, GSM8K)
  pull_one "ext3/${name}-sys${level}-${EFFORT}/results.json"
  pull_one "ext3/${name}-gsm8k-sys${level}-${EFFORT}/results.json"

  # General check transcripts (level-independent, pull once per unique arm name)
  if [[ " $seen_names " != *" $name "* ]]; then
    seen_names="$seen_names $name"
    pull_one "$name/general-default/general_transcripts.jsonl"
    pull_one "$name/general-none/general_transcripts.jsonl"
  fi
done

echo "=== pull_eval done: pulled=$pulled cached=$skipped missing=$missing ==="

if [ -z "${SKIP_TABLE:-}" ]; then
  SEEDS_CSV="$(echo "$SEEDS" | tr ' ' ',')"
  BASE_CSV="$(echo "$BASELINES" | tr ' ' ',')"
  EXTRA_CSV="$(echo "$EXTRA_ARMS" | tr ' ' ',')"
  args=(
    -m k5tutor.eval_table
    --root "$DEST"
    --arm "$ARM"
    --baselines "$BASE_CSV"
    --seeds "$SEEDS_CSV"
    --effort "$EFFORT"
    --out "${DEST%/}/table_${ARM}.md"
    --json "${DEST%/}/table_${ARM}.json"
  )
  [ -n "$EXTRA_CSV" ] && args+=(--extra_arms "$EXTRA_CSV")
  (cd "$K5_DIR" && "$PYTHON" "${args[@]}")
fi
