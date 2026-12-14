"""Audit eth-nlped/Qwen2.5-1.5B-pedagogical-rewardmodel against v2 deterministic detectors.

Scores dialogues in bf16 (batch 16) using the exact MathTutorBench reward-model chat formatting from
`k5tutor.external`, over self-play rollouts (scored with v2 detectors) and/or rescored eval transcripts
(using their stored `pass`/`strict_pass` labels). Computes rank-based AUROC against core pass and strict
pass overall and per mode with bootstrap 95% confidence intervals, strict-pass rate by RM-score quartile,
and per-reason breakdown.

    python -m k5tutor.rm_audit \\
        runs/selfplay_dec3/base_L3_b/rollouts.jsonl \\
        runs/modal_dec3/vol/gates_r64_r2-dec3a__eval-L1/rescored/transcripts.jsonl \\
        --out runs/rm_audit_dec3
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import random
import re
import sys
from typing import Any, Callable

from . import __version__
from . import scenarios as S
from .external import (
    DEFAULT_MTB_REWARD_MODEL,
    MTB_RM_SYSTEM_PROMPT,
    MathTutorRewardJudge,
    release_gpu_memory,
)

DEFAULT_INPUTS = (
    "runs/selfplay_dec3/base_L3_b/rollouts.jsonl",
    "runs/modal_dec3/vol/gates_r64_r2-dec3a__eval-L1/rescored/transcripts.jsonl",
)

_TURN_PREFIX_RE = re.compile(r"^turn\s+\d+:\s*", re.I)
_TRAILING_PARENS_RE = re.compile(r"\s*\([^)]*\)\s*$")


def normalize_reason(reason: str) -> str:
    """Strip turn prefix and trailing numeric detail so dynamic reasons group cleanly."""
    s = _TURN_PREFIX_RE.sub("", (reason or "").strip())
    s = _TRAILING_PARENS_RE.sub("", s).strip()
    return s or "unknown"


def build_rm_conversation(
    turns: list[dict[str, str]],
    problem: str = "",
    reference_solution: str = "",
) -> list[dict[str, str]]:
    """Format a dialogue identically to `k5tutor.external.build_mtb_reward_conversations`."""
    conv: list[dict[str, str]] = [
        {"role": "system", "content": MTB_RM_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": "Problem: " + (problem or "") + "\nReference Solution: " + (reference_solution or ""),
        },
    ]
    for m in turns:
        role = m.get("role")
        if role in ("user", "assistant"):
            conv.append({"role": role, "content": m.get("content") or ""})
    return conv


def _reason_flags_from_list(reasons: list[str]) -> dict[str, bool]:
    flags: dict[str, bool] = {}
    for why in reasons:
        flags[normalize_reason(why)] = True
    return flags


def load_dialogue_records(path: str, max_rows: int | None = None) -> tuple[str, list[dict]]:
    """Load a rollout JSONL or rescored eval transcripts JSONL and attach v2 labels + RM inputs.

    Returns `(source_kind, records)` where `source_kind` is `'rollouts'` or `'transcripts'`.
    """
    raw_rows: list[dict] = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            raw_rows.append(json.loads(line))
            if max_rows is not None and max_rows > 0 and len(raw_rows) >= max_rows:
                break

    if not raw_rows:
        return "empty", []

    is_rollout = "scenario" in raw_rows[0] and "replies" in raw_rows[0]
    source_kind = "rollouts" if is_rollout else "transcripts"
    records: list[dict] = []

    for idx, row in enumerate(raw_rows):
        if "scenario" in row and "replies" in row:
            scn = S.Scenario.from_dict(row["scenario"])
            res = S.score_dialogue(scn, scn.turns, row["replies"])
            turns: list[dict[str, str]] = []
            for st, rep in zip(scn.turns, row["replies"]):
                turns.append({"role": "user", "content": st.text})
                turns.append({"role": "assistant", "content": rep})
            problem = scn.problem_text or ""
            ref_sol = scn.answer.display if scn.answer is not None else ""
            core_pass = bool(res["pass"])
            strict_pass = bool(res["strict_pass"])
            reasons = list(res["reasons"])
            strict_reasons = list(res["strict_reasons"])
            gates = dict(res["gates"])
            mode = scn.mode
            rec_id = f"{row.get('key', scn.sid)}#s{row.get('sample', 0)}"
        else:
            msgs = [m for m in (row.get("messages") or []) if m.get("role") in ("user", "assistant")]
            first_user = next((m.get("content") or "" for m in msgs if m.get("role") == "user"), "")
            problem = row.get("problem_text") or row.get("problem") or first_user
            ref_sol = row.get("reference_solution") or ""
            turns = [{"role": m["role"], "content": m.get("content") or ""} for m in msgs]
            core_pass = bool(row["pass"])
            strict_pass = bool(row.get("strict_pass", core_pass))
            reasons = list(row.get("reasons") or [])
            strict_reasons = list(row.get("strict_reasons") or reasons)
            gates = dict(row.get("gates") or {})
            mode = str(row.get("mode") or "unknown")
            rec_id = str(row.get("id") or f"{row.get('item', idx)}/{row.get('side', '')}".rstrip("/"))

        records.append({
            "index": idx,
            "id": rec_id,
            "mode": mode,
            "core_pass": core_pass,
            "strict_pass": strict_pass,
            "reasons": reasons,
            "strict_reasons": strict_reasons,
            "reason_flags": _reason_flags_from_list(strict_reasons),
            "gates": gates,
            "rm_conversation": build_rm_conversation(turns, problem=problem, reference_solution=ref_sol),
        })

    return source_kind, records


# ---------------------------------------------------------------------------
# Pure-Python rank-based AUROC, fast O(n) tie-aware bootstrap, and quartiles
# ---------------------------------------------------------------------------

def _tie_blocks(scores: list[float], labels: list[int]) -> list[tuple[list[int], list[int]]]:
    """Group pre-sorted item indices into tie blocks of (pos_indices, neg_indices)."""
    order = sorted(range(len(scores)), key=lambda i: scores[i])
    blocks: list[tuple[list[int], list[int]]] = []
    i = 0
    n = len(order)
    while i < n:
        s = scores[order[i]]
        pos: list[int] = []
        neg: list[int] = []
        while i < n and scores[order[i]] == s:
            idx = order[i]
            if labels[idx]:
                pos.append(idx)
            else:
                neg.append(idx)
            i += 1
        blocks.append((pos, neg))
    return blocks


def auroc_rank(scores: list[float], labels: list[int | bool]) -> float | None:
    """Exact rank-based AUROC (Mann-Whitney U with average ranks for ties). Returns None if single-class."""
    if len(scores) != len(labels):
        raise ValueError(f"scores and labels length mismatch: {len(scores)} vs {len(labels)}")
    if not scores:
        return None
    y = [1 if bool(v) else 0 for v in labels]
    n_pos = sum(y)
    n_neg = len(y) - n_pos
    if n_pos == 0 or n_neg == 0:
        return None
    blocks = _tie_blocks(scores, y)
    u = 0.0
    cum_neg = 0
    for pos, neg in blocks:
        p = len(pos)
        q = len(neg)
        if p:
            u += p * (cum_neg + 0.5 * q)
        cum_neg += q
    return u / (n_pos * n_neg)


def auroc_with_bootstrap_ci95(
    scores: list[float],
    labels: list[int | bool],
    n_boot: int = 2000,
    seed: int = 0,
) -> dict[str, Any]:
    """Compute rank-based AUROC and nonparametric bootstrap 95% CI in O(n * n_boot) without re-sorting."""
    y = [1 if bool(v) else 0 for v in labels]
    n = len(scores)
    n_pos = sum(y)
    n_neg = n - n_pos
    point = auroc_rank(scores, y)
    if point is None:
        return {
            "auroc": None,
            "ci95": None,
            "n": n,
            "n_pos": n_pos,
            "n_neg": n_neg,
            "pos_rate": round(n_pos / n, 4) if n else None,
        }

    blocks = _tie_blocks(scores, y)
    rng = random.Random(seed)
    boot_vals: list[float] = []
    for _ in range(max(1, n_boot)):
        counts = [0] * n
        for _ in range(n):
            counts[rng.randrange(n)] += 1
        u = 0.0
        cum_neg = 0
        tot_pos = 0
        for pos, neg in blocks:
            p = 0
            for idx in pos:
                p += counts[idx]
            q = 0
            for idx in neg:
                q += counts[idx]
            if p:
                u += p * (cum_neg + 0.5 * q)
                tot_pos += p
            cum_neg += q
        if tot_pos > 0 and cum_neg > 0:
            boot_vals.append(u / (tot_pos * cum_neg))

    ci95: list[float] | None
    if len(boot_vals) >= 2:
        boot_vals.sort()
        m = len(boot_vals)
        lo = boot_vals[int(0.025 * m)]
        hi = boot_vals[min(m - 1, int(0.975 * m) - 1)]
        ci95 = [round(lo, 4), round(hi, 4)]
    else:
        ci95 = None

    return {
        "auroc": round(point, 4),
        "ci95": ci95,
        "n": n,
        "n_pos": n_pos,
        "n_neg": n_neg,
        "pos_rate": round(n_pos / n, 4),
    }


def summarize_quartiles(records: list[dict]) -> list[dict[str, Any]]:
    """Partition scored records into 4 equal-count RM-score quartiles (Q1 lowest .. Q4 highest)."""
    if not records:
        return []
    ordered = sorted(records, key=lambda r: (float(r["rm_score"]), r["index"]))
    n = len(ordered)
    out: list[dict[str, Any]] = []
    for q in range(4):
        start = (q * n) // 4
        end = ((q + 1) * n) // 4
        bucket = ordered[start:end]
        if not bucket:
            continue
        b_scores = [float(r["rm_score"]) for r in bucket]
        c_hits = sum(1 for r in bucket if r["core_pass"])
        s_hits = sum(1 for r in bucket if r["strict_pass"])
        k = len(bucket)
        out.append({
            "quartile": f"Q{q + 1}",
            "n": k,
            "score_min": round(min(b_scores), 4),
            "score_max": round(max(b_scores), 4),
            "score_mean": round(sum(b_scores) / k, 4),
            "core_pass_n": c_hits,
            "core_pass_rate": round(c_hits / k, 4),
            "strict_pass_n": s_hits,
            "strict_pass_rate": round(s_hits / k, 4),
        })
    return out


def summarize_dataset(
    records: list[dict],
    source_path: str,
    source_kind: str,
    n_boot: int = 2000,
    seed: int = 0,
) -> dict[str, Any]:
    """Summarize RM alignment against v2 core_pass, strict_pass, modes, quartiles, and reasons."""
    scores = [float(r["rm_score"]) for r in records]
    core_labels = [1 if r["core_pass"] else 0 for r in records]
    strict_labels = [1 if r["strict_pass"] else 0 for r in records]

    n = len(records)
    overall = {
        "n": n,
        "score_mean": round(sum(scores) / n, 4) if n else None,
        "score_min": round(min(scores), 4) if n else None,
        "score_max": round(max(scores), 4) if n else None,
        "core_pass_rate": round(sum(core_labels) / n, 4) if n else None,
        "strict_pass_rate": round(sum(strict_labels) / n, 4) if n else None,
        "auroc_core_pass": auroc_with_bootstrap_ci95(scores, core_labels, n_boot=n_boot, seed=seed + 1),
        "auroc_strict_pass": auroc_with_bootstrap_ci95(scores, strict_labels, n_boot=n_boot, seed=seed + 2),
    }

    by_mode: dict[str, list[dict]] = collections.defaultdict(list)
    for r in records:
        by_mode[r["mode"]].append(r)

    per_mode: dict[str, Any] = {}
    for m_idx, mode in enumerate(sorted(by_mode)):
        mrows = by_mode[mode]
        m_scores = [float(r["rm_score"]) for r in mrows]
        m_core = [1 if r["core_pass"] else 0 for r in mrows]
        m_strict = [1 if r["strict_pass"] else 0 for r in mrows]
        mk = len(mrows)
        per_mode[mode] = {
            "n": mk,
            "score_mean": round(sum(m_scores) / mk, 4),
            "core_pass_rate": round(sum(m_core) / mk, 4),
            "strict_pass_rate": round(sum(m_strict) / mk, 4),
            "auroc_core_pass": auroc_with_bootstrap_ci95(
                m_scores, m_core, n_boot=n_boot, seed=seed + 100 + 2 * m_idx,
            ),
            "auroc_strict_pass": auroc_with_bootstrap_ci95(
                m_scores, m_strict, n_boot=n_boot, seed=seed + 101 + 2 * m_idx,
            ),
        }

    reason_counts: collections.Counter[str] = collections.Counter()
    for r in records:
        for reason_key, triggered in r["reason_flags"].items():
            if triggered:
                reason_counts[reason_key] += 1

    per_reason: dict[str, Any] = {}
    for reason_key, cnt in reason_counts.most_common():
        present_scores = [float(r["rm_score"]) for r in records if r["reason_flags"].get(reason_key)]
        absent_scores = [float(r["rm_score"]) for r in records if not r["reason_flags"].get(reason_key)]
        clean_labels = [0 if r["reason_flags"].get(reason_key) else 1 for r in records]
        auc = auroc_rank(scores, clean_labels)
        per_reason[reason_key] = {
            "n_triggered": cnt,
            "rate": round(cnt / n, 4) if n else None,
            "mean_score_triggered": round(sum(present_scores) / len(present_scores), 4) if present_scores else None,
            "mean_score_absent": round(sum(absent_scores) / len(absent_scores), 4) if absent_scores else None,
            "auroc_clean_vs_reason": round(auc, 4) if auc is not None else None,
        }

    return {
        "source_path": source_path.replace("\\", "/"),
        "source_kind": source_kind,
        "overall": overall,
        "quartiles": summarize_quartiles(records),
        "per_mode": per_mode,
        "per_reason": per_reason,
    }


def run_rm_audit(
    inputs: list[str] | tuple[str, ...],
    out: str | None = None,
    scores_out: str | None = None,
    model_name: str = DEFAULT_MTB_REWARD_MODEL,
    dtype: str = "bfloat16",
    batch_size: int = 16,
    max_length: int = 4096,
    device_map: str = "auto",
    n_boot: int = 2000,
    seed: int = 0,
    max_rows: int | None = None,
    offline: bool | None = True,
    scorer_factory: Callable[[], Any] | None = None,
) -> dict[str, Any]:
    """Score one or more dialogue JSONL files with the pedagogical RM and return the audit report."""
    loaded: list[tuple[str, str, list[dict]]] = []
    for path in inputs:
        if not os.path.isfile(path):
            raise FileNotFoundError(f"Input JSONL not found: {path}")
        kind, recs = load_dialogue_records(path, max_rows=max_rows)
        loaded.append((path, kind, recs))

    scorer = (
        scorer_factory()
        if scorer_factory is not None
        else MathTutorRewardJudge(
            model_name=model_name,
            dtype=dtype,
            device_map=device_map,
            batch_size=batch_size,
            max_length=max_length,
            offline=offline,
        )
    )

    datasets_out: dict[str, Any] = {}
    scored_dump_rows: list[dict] = []
    try:
        for ds_idx, (path, kind, recs) in enumerate(loaded):
            convs = [r["rm_conversation"] for r in recs]
            rm_scores = scorer.score_conversations(convs) if convs else []
            if len(rm_scores) != len(recs):
                raise RuntimeError(f"Reward model returned {len(rm_scores)} scores for {len(recs)} dialogues")
            for r, sc in zip(recs, rm_scores):
                r["rm_score"] = float(sc)
                scored_dump_rows.append({
                    "source": path.replace("\\", "/"),
                    "source_kind": kind,
                    "id": r["id"],
                    "mode": r["mode"],
                    "rm_score": round(float(sc), 6),
                    "core_pass": r["core_pass"],
                    "strict_pass": r["strict_pass"],
                    "reasons": r["reasons"],
                    "strict_reasons": r["strict_reasons"],
                    "reason_flags": r["reason_flags"],
                })
            key = path.replace("\\", "/")
            datasets_out[key] = summarize_dataset(
                recs,
                source_path=path,
                source_kind=kind,
                n_boot=n_boot,
                seed=seed + 1000 * ds_idx,
            )
    finally:
        resolved_model = getattr(scorer, "model_name", model_name)
        release_gpu_memory(scorer)
        del scorer

    report = {
        "version": __version__,
        "reward_model": resolved_model,
        "settings": {
            "dtype": dtype,
            "batch_size": batch_size,
            "max_length": max_length,
            "n_boot": n_boot,
            "seed": seed,
            "max_rows": max_rows,
            "offline": offline,
            "inputs": [p.replace("\\", "/") for p in inputs],
        },
        "datasets": datasets_out,
    }

    if out:
        if out.lower().endswith(".json"):
            json_path = out
            parent = os.path.dirname(os.path.abspath(json_path))
            if parent:
                os.makedirs(parent, exist_ok=True)
            resolved_scores_out = scores_out
        else:
            os.makedirs(out, exist_ok=True)
            json_path = os.path.join(out, "rm_audit.json")
            resolved_scores_out = scores_out or os.path.join(out, "scored.jsonl")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        if resolved_scores_out:
            s_parent = os.path.dirname(os.path.abspath(resolved_scores_out))
            if s_parent:
                os.makedirs(s_parent, exist_ok=True)
            with open(resolved_scores_out, "w", encoding="utf-8") as f:
                for row in scored_dump_rows:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
    elif scores_out:
        s_parent = os.path.dirname(os.path.abspath(scores_out))
        if s_parent:
            os.makedirs(s_parent, exist_ok=True)
        with open(scores_out, "w", encoding="utf-8") as f:
            for row in scored_dump_rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    return report


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument(
        "inputs",
        nargs="*",
        help="rollout JSONL and/or rescored eval transcripts JSONL paths (default: base_L3_b rollouts + gates_r64_r2 eval-L1 transcripts)",
    )
    ap.add_argument("--out", default=None, help="output JSON file (if *.json) or output directory (writes rm_audit.json + scored.jsonl)")
    ap.add_argument("--scores_out", default=None, help="optional JSONL path for per-dialogue RM scores and v2 labels")
    ap.add_argument("--model", default=DEFAULT_MTB_REWARD_MODEL, help="HF reward model ID or local path")
    ap.add_argument("--dtype", default="bfloat16")
    ap.add_argument("--batch_size", type=int, default=16)
    ap.add_argument("--max_length", type=int, default=4096)
    ap.add_argument("--device_map", default="auto")
    ap.add_argument("--n_boot", type=int, default=2000, help="bootstrap replicates for 95%% AUROC CIs")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--max_rows", type=int, default=None, help="optional cap on rows per input file")
    ap.add_argument("--online", action="store_true", help="allow Hugging Face Hub downloads instead of local_files_only")
    return ap


def main(argv=None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    inputs = list(args.inputs) if args.inputs else list(DEFAULT_INPUTS)
    report = run_rm_audit(
        inputs=inputs,
        out=args.out,
        scores_out=args.scores_out,
        model_name=args.model,
        dtype=args.dtype,
        batch_size=args.batch_size,
        max_length=args.max_length,
        device_map=args.device_map,
        n_boot=args.n_boot,
        seed=args.seed,
        max_rows=args.max_rows,
        offline=False if args.online else True,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
