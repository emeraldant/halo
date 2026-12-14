#!/usr/bin/env python3
"""Score a completed human-review Pack A sheet (`labels.csv`) against `key_do_not_open.jsonl`.

Refuses to open the key or print any score if any `pass (y/n)` cell in `labels.csv` is blank or invalid,
protecting blind labelling from early peeking.

Usage (from k5_tutor):
    python scripts/score_human_labels.py --labels ../human_labels/labels.csv \
        --key human_review/A_dimension_labels/key_do_not_open.jsonl
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import sys
from typing import Any

_YES_VALS = frozenset({"y", "yes", "pass", "1", "true"})
_NO_VALS = frozenset({"n", "no", "fail", "0", "false"})


def parse_pass_cell(raw: str | None) -> bool | None:
    s = (raw or "").strip().lower()
    if not s:
        return None
    if s in _YES_VALS:
        return True
    if s in _NO_VALS:
        return False
    raise ValueError(f"unrecognized pass (y/n) value {raw!r}; expected y or n")


def agreement_and_kappa(a: list[bool], b: list[bool]) -> tuple[float, float]:
    """Return `(raw_agreement, cohen_kappa)` for two equal-length boolean lists."""
    n = len(a)
    if n == 0:
        return 0.0, 0.0
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    pa1 = sum(1 for x in a if x) / n
    pb1 = sum(1 for y in b if y) / n
    pe = pa1 * pb1 + (1.0 - pa1) * (1.0 - pb1)
    if abs(1.0 - pe) < 1e-12:
        kappa = 1.0 if abs(1.0 - po) < 1e-12 else 0.0
    else:
        kappa = (po - pe) / (1.0 - pe)
    return round(po, 4), round(kappa, 4)


def load_labels(labels_path: str) -> list[dict[str, Any]]:
    """Read and validate `labels.csv`. Raises ValueError if any `pass (y/n)` cell is blank or invalid."""
    with open(labels_path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or "item" not in reader.fieldnames or "pass (y/n)" not in reader.fieldnames:
            raise ValueError(f"{labels_path} must have 'item' and 'pass (y/n)' columns; got {reader.fieldnames}")
        rows = list(reader)
    if not rows:
        raise ValueError(f"{labels_path} has no rows")

    blanks: list[str] = []
    invalid: list[tuple[str, str]] = []
    seen: set[str] = set()
    parsed: list[dict[str, Any]] = []
    for idx, r in enumerate(rows, 2):
        item = (r.get("item") or "").strip()
        if not item:
            raise ValueError(f"{labels_path} line {idx}: missing item id")
        if item in seen:
            raise ValueError(f"{labels_path} line {idx}: duplicate item id {item!r}")
        seen.add(item)
        raw_pass = r.get("pass (y/n)")
        try:
            val = parse_pass_cell(raw_pass)
        except ValueError:
            invalid.append((item, str(raw_pass)))
            continue
        if val is None:
            blanks.append(item)
            continue
        parsed.append({
            "item": item,
            "dimension_label": (r.get("dimension") or "").strip(),
            "human_pass": val,
            "confidence": (r.get("confidence (1-3)") or "").strip(),
            "human_reason": (r.get("one-line reason") or "").strip(),
            "rubric_problem": (r.get("rubric problem? (optional)") or r.get("rubric problem?") or "").strip(),
        })

    if blanks:
        preview = ", ".join(blanks[:10]) + ("..." if len(blanks) > 10 else "")
        raise ValueError(
            f"Refusing to open key: {len(blanks)} blank 'pass (y/n)' cell(s) in {labels_path} ({preview}). "
            "Fill every row before scoring."
        )
    if invalid:
        preview = ", ".join(f"{it}={v!r}" for it, v in invalid[:10])
        raise ValueError(f"Refusing to open key: {len(invalid)} invalid 'pass (y/n)' value(s): {preview}")
    return parsed


def load_key(key_path: str) -> dict[str, dict[str, Any]]:
    by_item: dict[str, dict[str, Any]] = {}
    with open(key_path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            d = json.loads(line)
            by_item[str(d["item"]).strip()] = d
    return by_item


def score_labels(labels_rows: list[dict[str, Any]], key_by_item: dict[str, dict[str, Any]]) -> dict[str, Any]:
    missing = [r["item"] for r in labels_rows if r["item"] not in key_by_item]
    if missing:
        raise ValueError(f"Items in labels.csv missing from key: {', '.join(missing[:10])}")

    by_dim: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    disagrees_both: list[dict[str, Any]] = []
    all_joined: list[dict[str, Any]] = []

    for lr in labels_rows:
        kr = key_by_item[lr["item"]]
        rec = {
            "item": lr["item"],
            "dimension": str(kr.get("dimension") or lr["dimension_label"]),
            "dimension_label": lr["dimension_label"] or str(kr.get("dimension") or ""),
            "human_pass": bool(lr["human_pass"]),
            "scorer_pass": bool(kr["scorer_pass"]),
            "judge_pass": bool(kr["judge_pass"]),
            "confidence": lr["confidence"],
            "human_reason": lr["human_reason"],
            "rubric_problem": lr["rubric_problem"],
            "judge_reason": str(kr.get("judge_reason") or "").strip(),
            "scorer_reasons": list(kr.get("scorer_reasons") or []),
            "uid": str(kr.get("uid") or ""),
        }
        by_dim[rec["dimension"]].append(rec)
        all_joined.append(rec)
        if rec["human_pass"] != rec["scorer_pass"] and rec["human_pass"] != rec["judge_pass"]:
            disagrees_both.append(rec)

    def _stats(recs: list[dict[str, Any]]) -> dict[str, Any]:
        h = [r["human_pass"] for r in recs]
        s = [r["scorer_pass"] for r in recs]
        j = [r["judge_pass"] for r in recs]
        hs_a, hs_k = agreement_and_kappa(h, s)
        hj_a, hj_k = agreement_and_kappa(h, j)
        sj_a, sj_k = agreement_and_kappa(s, j)
        return {
            "n": len(recs),
            "human_vs_scorer": {"agreement": hs_a, "kappa": hs_k},
            "human_vs_judge": {"agreement": hj_a, "kappa": hj_k},
            "scorer_vs_judge": {"agreement": sj_a, "kappa": sj_k},
            "disagrees_with_both": sum(
                1 for r in recs if r["human_pass"] != r["scorer_pass"] and r["human_pass"] != r["judge_pass"]
            ),
        }

    per_dim = {dim: _stats(by_dim[dim]) for dim in sorted(by_dim)}
    return {
        "overall": _stats(all_joined),
        "by_dimension": per_dim,
        "disagrees_with_both": disagrees_both,
    }


def format_report(report: dict[str, Any]) -> str:
    lines = [
        "# Human Review Agreement Report",
        "",
        "| Dimension | n | Human vs Scorer (agree / kappa) | Human vs Judge (agree / kappa) | Scorer vs Judge (agree / kappa) | Human != Both |",
        "|---|---:|---:|---:|---:|---:|",
    ]

    def _row(label: str, st: dict[str, Any]) -> str:
        hs = st["human_vs_scorer"]
        hj = st["human_vs_judge"]
        sj = st["scorer_vs_judge"]
        return (
            f"| {label} | {st['n']} "
            f"| {hs['agreement']:.3f} / {hs['kappa']:.3f} "
            f"| {hj['agreement']:.3f} / {hj['kappa']:.3f} "
            f"| {sj['agreement']:.3f} / {sj['kappa']:.3f} "
            f"| {st['disagrees_with_both']} |"
        )

    for dim, st in report["by_dimension"].items():
        lines.append(_row(dim, st))
    lines.append(_row("**ALL**", report["overall"]))

    dis = report["disagrees_with_both"]
    lines += ["", f"## Items where human disagrees with both scorer and judge ({len(dis)})", ""]
    if not dis:
        lines.append("None.")
    else:
        for r in dis:
            hv = "pass" if r["human_pass"] else "fail"
            bv = "pass" if r["judge_pass"] else "fail"
            conf = f" (conf {r['confidence']})" if r["confidence"] else ""
            lines.append(f"- **{r['item']}** [{r['dimension']}]: human={hv}{conf}, scorer & judge={bv}")
            lines.append(f"  - Human reason: {r['human_reason'] or '(blank)'}")
            if r["rubric_problem"]:
                lines.append(f"  - Rubric problem: {r['rubric_problem']}")
            lines.append(f"  - Judge reason: {r['judge_reason'] or '(blank)'}")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--labels", required=True, help="the reviewer's completed labels.csv")
    ap.add_argument("--key", required=True, help="key_do_not_open.jsonl")
    ap.add_argument("--json_out", default="", help="Optional path to write JSON summary")
    args = ap.parse_args(argv)

    # Validate labels.csv completely BEFORE opening key_do_not_open.jsonl.
    try:
        labels_rows = load_labels(args.labels)
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

    key_by_item = load_key(args.key)
    try:
        report = score_labels(labels_rows, key_by_item)
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(report, f, indent=2)
    print(format_report(report), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
