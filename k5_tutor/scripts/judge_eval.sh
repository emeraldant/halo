#!/usr/bin/env bash
# Short, API-key-free judge evaluation command (compatible with competition/submission.yaml).
# Runs all 5 paired contexts + all 4 gap-closing profile families across 3 seeds in ONE model load and ONE
# pooled turn-level rollout (one generate() pass per dialogue turn),
# then live-rescores every saved transcript under the current scorer and prints the 3-seed mean ± std across all
# 10 dimensions, the 2 axes (K5_COGNITIVE, K5_NONCOGNITIVE), K5_PROFILE_MIN, K5_PROFILE_MEAN, and strict pass rate.
#
# Runtime on one H200 is NOT yet measured for this pooled form. From the per-seed runs of 6 December 2026
# (24 per mode, batch 48: about 30 min a seed for our adapter, 62 for base at the one-line prompt, 95 for base
# at the 250-word prompt) the defaults below should take roughly 45 min, 95 min and 145 min for three seeds.
# Settings match the pinned eval (max_new_tokens 2048, batch 48). Two opt-in speed-ups exist and are off by
# default until checked on a GPU for identical replies: K5_MERGE_ADAPTER=1 and K5_SORT_BY_LENGTH=1.
#
# Usage (1x H200, no API keys, no installs):
#   bash k5_tutor/scripts/judge_eval.sh --model thinkingmachines/Inkling-2-Mini --out /tmp/k5_judge/base
#   bash k5_tutor/scripts/judge_eval.sh --model thinkingmachines/Inkling-2-Mini --adapter <PATH_OR_HF_ID> --out /tmp/k5_judge/ours
#
# Dry-run on CPU with mock backend (~2 sec):
#   bash k5_tutor/scripts/judge_eval.sh --backend mock --policy ideal --out /tmp/k5_judge/mock
set -euo pipefail

PYTHON="${PYTHON:-python}"
BACKEND="hf"
POLICY="ideal"
MODEL="thinkingmachines/Inkling-2-Mini"
ADAPTER=""
SPLIT="dev"
LEVEL="1"
SEEDS="0 1 2"
N_PER_MODE="12"
N_PROFILE="12"
MAXTOK="2048"
BATCH_SIZE="48"
EFFORT="default"
OUT="/tmp/k5_judge"

while [ $# -gt 0 ]; do
  case "$1" in
    --backend) BACKEND="$2"; shift 2 ;;
    --policy) POLICY="$2"; shift 2 ;;
    --model) MODEL="$2"; shift 2 ;;
    --adapter) ADAPTER="$2"; shift 2 ;;
    --split) SPLIT="$2"; shift 2 ;;
    --level) LEVEL="$2"; shift 2 ;;
    --seeds) SEEDS="${2//,/ }"; shift 2 ;;
    --n_per_mode) N_PER_MODE="$2"; shift 2 ;;
    --n_profile) N_PROFILE="$2"; shift 2 ;;
    --max_new_tokens) MAXTOK="$2"; shift 2 ;;
    --batch_size) BATCH_SIZE="$2"; shift 2 ;;
    --reasoning_effort) EFFORT="$2"; shift 2 ;;
    --out) OUT="$2"; shift 2 ;;
    *) echo "Unknown arg: $1" >&2; exit 2 ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/.."
mkdir -p "$OUT"

extra=()
if [ "$BACKEND" = "mock" ]; then
  extra+=(--policy "$POLICY")
else
  extra+=(--model "$MODEL")
  [ -n "$ADAPTER" ] && extra+=(--adapter "$ADAPTER")
fi
eff_args=()
[ "$EFFORT" != "default" ] && eff_args+=(--reasoning_effort "$EFFORT")

SEEDS_CSV="$(echo "$SEEDS" | tr ' ' ',')"
echo "=== judge_eval seeds=$SEEDS_CSV split=$SPLIT level=L$LEVEL n_per_mode=$N_PER_MODE n_profile=$N_PROFILE bs=$BATCH_SIZE max_new=$MAXTOK ==="
"$PYTHON" -m k5tutor.eval --backend "$BACKEND" "${extra[@]}" --split "$SPLIT" --level "$LEVEL" \
  --seeds "$SEEDS_CSV" --resume --n_per_mode "$N_PER_MODE" --n_profile "$N_PROFILE" --profile \
  --max_new_tokens "$MAXTOK" --batch_size "$BATCH_SIZE" "${eff_args[@]}" --out "$OUT"

"$PYTHON" - "$OUT" "$SEEDS" <<'PY'
import json, math, os, sys
from k5tutor import detectors as D, dimensions as DIM, eval as k5eval, eval_table as ET

out_dir, seeds_str = sys.argv[1], sys.argv[2]
seeds = [int(s) for s in seeds_str.split() if s.strip()]
sig = ET.scorer_signature()

rows = []
for s in seeds:
    sdir = os.path.join(out_dir, f"seed{s}")
    ev = k5eval.rescore_transcripts(os.path.join(sdir, "transcripts.jsonl"))[D.DETECTOR_VERSION]
    pf_path = os.path.join(sdir, "profile_transcripts.jsonl")
    pf = DIM.rescore_profile_transcripts(pf_path) if os.path.isfile(pf_path) else None
    prof = DIM.compute_profile(eval_summary=ev, profile_summary=pf)
    rows.append((s, {
        "dimensions": prof["dimensions"],
        "K5_COGNITIVE": prof["K5_COGNITIVE"],
        "K5_NONCOGNITIVE": prof["K5_NONCOGNITIVE"],
        "K5_PROFILE_MIN": prof["K5_PROFILE_MIN"],
        "K5_PROFILE_MEAN": prof["K5_PROFILE_MEAN"],
        "K5_MULTICONTEXT_STRICT_PASS_RATE": ev["K5_MULTICONTEXT_STRICT_PASS_RATE"],
        "K5_MULTICONTEXT_PASS_RATE": ev["K5_MULTICONTEXT_PASS_RATE"],
    }))

def ms(vals):
    clean = [v for v in vals if v is not None]
    if not clean:
        return None, None
    m = sum(clean) / len(clean)
    sd = math.sqrt(sum((x - m) ** 2 for x in clean) / len(clean)) if len(clean) > 1 else 0.0
    return round(m, 4), round(sd, 4)

print(
    f"\n=== K5 TUTOR JUDGE SUMMARY (seeds: {','.join(str(s) for s in seeds)} | "
    f"k5tutor v{sig['k5tutor_version']} | detector {sig['detector_version']} | scorer-sha {sig['scorer_sha']}) ==="
)
for dim_key in DIM.DIMENSION_ORDER:
    meta = DIM.DIMENSION_TABLE[dim_key]
    m, sd = ms([r["dimensions"].get(dim_key) for _, r in rows])
    tag = "Cog" if meta["axis"] == "cognitive" else "NonCog"
    print(f"  {meta['number']:>2}. {meta['name']:<32} [{tag:<6}]  {m:.4f} +/- {sd:.4f}")

summary = {}
for k in ("K5_COGNITIVE", "K5_NONCOGNITIVE", "K5_PROFILE_MIN", "K5_PROFILE_MEAN", "K5_MULTICONTEXT_STRICT_PASS_RATE", "K5_MULTICONTEXT_PASS_RATE"):
    m, sd = ms([r.get(k) for _, r in rows])
    summary[k] = {"mean": m, "std": sd}
    print(f"{k}={m:.4f} (std={sd:.4f})")

with open(os.path.join(out_dir, "judge_summary.json"), "w", encoding="utf-8") as f:
    json.dump({"seeds": seeds, "scorer": sig, "summary": summary}, f, indent=2)
PY
