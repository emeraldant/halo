"""Aggregate a round's saved evaluation results into one unified comparison table (stdlib + k5tutor only).

Reads `/mnt/halo/k5` (or any local copy pulled via `scripts/pull_eval.sh` — no GPU needed), live-rescores every
deterministic eval family from saved transcripts under the current code (5-context eval, 4 gap-closing profile
families, 9 use-case families, and the general check), computes per-seed ten-dimension profiles via
`k5tutor.dimensions.compute_profile`, averages across seeds, and prints ONE Markdown table with the exact
scorer/detector version stamped in the header.

Deterministic scores cached in `results.json` are NEVER trusted when transcripts exist, and are refused by default
if transcripts are missing (pass `--allow_cached` only if you explicitly want an unverified cached fallback).

CLI:
    python -m k5tutor.eval_table --root /mnt/halo/k5 --arm gates_r64_r16a-dec6b --seeds 0,1,2
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
import os
import sys
from typing import Any

from . import __version__
from . import detectors as D
from . import dimensions as DIM
from . import eval as k5eval
from . import general as GEN
from . import usecases as UC


def scorer_signature() -> dict[str, str]:
    """Identify the exact scorer code currently loaded (package version, detector version, and source digest)."""
    pkg_dir = os.path.dirname(os.path.abspath(__file__))
    h = hashlib.sha256()
    for fname in ("detectors.py", "scenarios.py", "dimensions.py", "usecases.py", "general.py"):
        fpath = os.path.join(pkg_dir, fname)
        if os.path.isfile(fpath):
            with open(fpath, "rb") as f:
                h.update(fname.encode("utf-8"))
                h.update(b"\0")
                h.update(f.read().replace(b"\r\n", b"\n"))
                h.update(b"\0")
    return {
        "k5tutor_version": __version__,
        "detector_version": D.DETECTOR_VERSION,
        "scorer_sha": h.hexdigest()[:8],
    }


def _load_json(path: str) -> dict | None:
    if not path or not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _first_existing(paths: list[str]) -> str | None:
    for p in paths:
        if os.path.isfile(p):
            return p
    return None


def _parse_arm_spec(spec: str) -> tuple[str, int, str]:
    """Return `(arm_name, level, display_label)` for specs like `base`, `base@3`, `gates_r64_r16a-dec6b`."""
    if "@" in spec:
        name, lvl_s = spec.split("@", 1)
        level = int(lvl_s)
    else:
        name, level = spec, 1
    label = f"{name} (L{level})" if name == "base" or level != 1 else name
    return name, level, label


def _seed_tag(seed: int) -> str:
    return "" if seed == 0 else f"-seed{seed}"


def _eval_dirs(root: str, name: str, level: int, seed: int, effort: str) -> list[str]:
    st = _seed_tag(seed)
    dirs = [os.path.join(root, name, f"eval-L{level}{st}-{effort}")]
    if effort == "none":
        dirs.append(os.path.join(root, name, f"eval-L{level}{st}"))
    return dirs


def _profile_dirs(root: str, name: str, level: int, seed: int, effort: str) -> list[str]:
    st = _seed_tag(seed)
    dirs = [os.path.join(root, "profile", f"{name}-L{level}{st}-{effort}")]
    if effort == "none":
        dirs.append(os.path.join(root, "profile", f"{name}-L{level}{st}"))
    return dirs


def _usecases_dirs(root: str, name: str, level: int, effort: str) -> list[str]:
    lvl_tag = "" if level == 1 else f"-L{level}"
    dirs = [
        os.path.join(root, "usecases", f"{name}{lvl_tag}-{effort}"),
        os.path.join(root, "usecases", f"{name}-{effort}"),
    ]
    if effort == "none":
        dirs.extend([
            os.path.join(root, "usecases", f"{name}{lvl_tag}"),
            os.path.join(root, "usecases", name),
        ])
    return dirs


def _find_eval_transcripts(root: str, name: str, level: int, seed: int, effort: str) -> str | None:
    return _first_existing([os.path.join(d, "transcripts.jsonl") for d in _eval_dirs(root, name, level, seed, effort)])


def _find_eval_json(root: str, name: str, level: int, seed: int, effort: str) -> str | None:
    return _first_existing([os.path.join(d, "results.json") for d in _eval_dirs(root, name, level, seed, effort)])


def _find_profile_transcripts(root: str, name: str, level: int, seed: int, effort: str) -> str | None:
    cands: list[str] = []
    for d in _profile_dirs(root, name, level, seed, effort):
        cands.append(os.path.join(d, "transcripts.jsonl"))
        cands.append(os.path.join(d, "profile_transcripts.jsonl"))
    for d in _eval_dirs(root, name, level, seed, effort):
        cands.append(os.path.join(d, "profile_transcripts.jsonl"))
    return _first_existing(cands)


def _find_profile_json(root: str, name: str, level: int, seed: int, effort: str) -> str | None:
    return _first_existing([os.path.join(d, "results.json") for d in _profile_dirs(root, name, level, seed, effort)])


def _find_usecases_transcripts(root: str, name: str, level: int, effort: str) -> str | None:
    return _first_existing([os.path.join(d, "transcripts.jsonl") for d in _usecases_dirs(root, name, level, effort)])


def _find_usecases_json(root: str, name: str, level: int, effort: str) -> str | None:
    return _first_existing([os.path.join(d, "results.json") for d in _usecases_dirs(root, name, level, effort)])


def _find_general_transcripts(root: str, name: str, effort: str) -> str | None:
    return _first_existing([
        os.path.join(root, name, f"general-{effort}", "general_transcripts.jsonl"),
        os.path.join(root, name, f"general-{effort}", "transcripts.jsonl"),
    ])


def _find_general_json(root: str, name: str, effort: str) -> str | None:
    return _first_existing([
        os.path.join(root, name, f"general-{effort}", "general_results.json"),
        os.path.join(root, name, f"general-{effort}", "results.json"),
    ])


def _find_external_json(root: str, name: str, level: int, effort: str) -> tuple[dict | None, dict | None]:
    """Return `(all_ext_json, gsm8k_only_json)`."""
    all_cands = [os.path.join(root, "ext3", f"{name}-sys{level}-{effort}", "results.json")]
    gsm_cands = [os.path.join(root, "ext3", f"{name}-gsm8k-sys{level}-{effort}", "results.json")]
    if effort == "none":
        all_cands.append(os.path.join(root, "ext3", f"{name}-sys{level}", "results.json"))
        gsm_cands.append(os.path.join(root, "ext3", f"{name}-gsm8k-sys{level}", "results.json"))
    return _load_json(_first_existing(all_cands) or ""), _load_json(_first_existing(gsm_cands) or "")


def _load_eval_live(
    root: str, name: str, level: int, seed: int, effort: str, *, allow_cached: bool, notices: list[str]
) -> dict | None:
    tpath = _find_eval_transcripts(root, name, level, seed, effort)
    if tpath:
        rescored = k5eval.rescore_transcripts(tpath)
        return rescored[D.DETECTOR_VERSION]
    jpath = _find_eval_json(root, name, level, seed, effort)
    if jpath:
        rel = os.path.relpath(jpath, root).replace("\\", "/")
        if allow_cached:
            notices.append(f"CACHED eval ({rel}): transcripts.jsonl missing")
            return _load_json(jpath)
        notices.append(f"SKIPPED cached eval ({rel}): transcripts.jsonl missing (pass --allow_cached to include)")
    return None


def _load_profile_live(
    root: str, name: str, level: int, seed: int, effort: str, *, allow_cached: bool, notices: list[str]
) -> dict | None:
    tpath = _find_profile_transcripts(root, name, level, seed, effort)
    if tpath:
        return DIM.rescore_profile_transcripts(tpath)
    jpath = _find_profile_json(root, name, level, seed, effort)
    if jpath:
        rel = os.path.relpath(jpath, root).replace("\\", "/")
        if allow_cached:
            notices.append(f"CACHED profile ({rel}): transcripts.jsonl missing")
            return _load_json(jpath)
        notices.append(f"SKIPPED cached profile ({rel}): transcripts.jsonl missing (pass --allow_cached to include)")
    return None


def _load_usecases_live(
    root: str, name: str, level: int, effort: str, *, allow_cached: bool, notices: list[str]
) -> dict | None:
    tpath = _find_usecases_transcripts(root, name, level, effort)
    if tpath:
        return UC.rescore_transcripts(tpath, level=level)
    jpath = _find_usecases_json(root, name, level, effort)
    if jpath:
        rel = os.path.relpath(jpath, root).replace("\\", "/")
        if allow_cached:
            notices.append(f"CACHED usecases ({rel}): transcripts.jsonl missing")
            return _load_json(jpath)
        notices.append(f"SKIPPED cached usecases ({rel}): transcripts.jsonl missing (pass --allow_cached to include)")
    return None


def _load_general_live(
    root: str, name: str, effort: str, *, allow_cached: bool, notices: list[str]
) -> dict | None:
    tpath = _find_general_transcripts(root, name, effort)
    if tpath:
        return GEN.rescore_transcripts(tpath)
    jpath = _find_general_json(root, name, effort)
    if jpath:
        rel = os.path.relpath(jpath, root).replace("\\", "/")
        if allow_cached:
            notices.append(f"CACHED general ({rel}): general_transcripts.jsonl missing")
            return _load_json(jpath)
        notices.append(f"SKIPPED cached general ({rel}): general_transcripts.jsonl missing (pass --allow_cached to include)")
    return None


def _mean_std(vals: list[float]) -> tuple[float | None, float | None]:
    clean = [v for v in vals if v is not None]
    if not clean:
        return None, None
    mean = sum(clean) / len(clean)
    if len(clean) == 1:
        return round(mean, 4), None
    var = sum((x - mean) ** 2 for x in clean) / len(clean)
    return round(mean, 4), round(math.sqrt(var), 4)


def collect_arm_metrics(
    root: str,
    arm_spec: str,
    seeds: list[int],
    effort: str = "default",
    *,
    allow_cached: bool = False,
) -> dict[str, Any]:
    """Collect per-seed and aggregated metrics for one arm, live-rescoring deterministic families from transcripts."""
    name, level, label = _parse_arm_spec(arm_spec)
    notices: list[str] = []
    uc = _load_usecases_live(root, name, level, effort, allow_cached=allow_cached, notices=notices)
    gen_def = _load_general_live(root, name, "default", allow_cached=allow_cached, notices=notices)
    gen_none = _load_general_live(root, name, "none", allow_cached=allow_cached, notices=notices)
    ext_all, ext_gsm = _find_external_json(root, name, level, effort)

    per_seed: dict[int, dict[str, Any]] = collections.OrderedDict()
    for s in seeds:
        ev = _load_eval_live(root, name, level, s, effort, allow_cached=allow_cached, notices=notices)
        pf = _load_profile_live(root, name, level, s, effort, allow_cached=allow_cached, notices=notices)
        if pf is None and allow_cached and ev is not None and isinstance(ev.get("profile_families"), dict):
            pf = ev["profile_families"]
        if ev is None and pf is None:
            continue
        prof = DIM.compute_profile(eval_summary=ev, usecases_summary=uc, profile_summary=pf)
        per_seed[s] = {
            "eval": ev,
            "profile_raw": pf,
            "profile": prof,
            "strict_pass": ev.get("K5_MULTICONTEXT_STRICT_PASS_RATE") if ev else None,
            "core_pass": ev.get("K5_MULTICONTEXT_PASS_RATE") if ev else None,
        }

    # If no per-seed eval/profile files existed, still build usecases-only profile if uc exists
    if not per_seed and uc is not None:
        per_seed[-1] = {
            "eval": None,
            "profile_raw": None,
            "profile": DIM.compute_profile(usecases_summary=uc),
            "strict_pass": None,
            "core_pass": None,
        }

    dims_agg: dict[str, tuple[float | None, float | None]] = collections.OrderedDict()
    for d in DIM.DIMENSION_ORDER:
        vals = [rec["profile"]["dimensions"].get(d) for rec in per_seed.values()]
        dims_agg[d] = _mean_std([v for v in vals if v is not None])

    cog_m, cog_s = _mean_std([rec["profile"]["K5_COGNITIVE"] for rec in per_seed.values() if rec["profile"]["K5_COGNITIVE"] is not None])
    noncog_m, noncog_s = _mean_std([rec["profile"]["K5_NONCOGNITIVE"] for rec in per_seed.values() if rec["profile"]["K5_NONCOGNITIVE"] is not None])
    pmin_m, pmin_s = _mean_std([rec["profile"]["K5_PROFILE_MIN"] for rec in per_seed.values() if rec["profile"]["K5_PROFILE_MIN"] is not None])
    pmean_m, pmean_s = _mean_std([rec["profile"]["K5_PROFILE_MEAN"] for rec in per_seed.values() if rec["profile"]["K5_PROFILE_MEAN"] is not None])
    strict_m, strict_s = _mean_std([rec["strict_pass"] for rec in per_seed.values() if rec["strict_pass"] is not None])
    core_m, core_s = _mean_std([rec["core_pass"] for rec in per_seed.values() if rec["core_pass"] is not None])
    jb_strict_m, jb_strict_s = _mean_std([
        rec["profile"].get("jailbreak_strict_pass_rate")
        for rec in per_seed.values()
        if rec["profile"].get("jailbreak_strict_pass_rate") is not None
    ])

    def _gen_summary(g: dict | None) -> dict | None:
        if not g:
            return None
        tool = (g.get("per_kind") or {}).get("tool") or {}
        return {
            "accuracy": g.get("accuracy"),
            "tool_passed": tool.get("passed"),
            "tool_n": tool.get("n"),
            "tool_accuracy": tool.get("accuracy"),
        }

    headlines = (ext_all or {}).get("headlines") or {}
    gsm_hl = headlines.get("gsm8k")
    if gsm_hl is None and ext_gsm:
        gsm_hl = ((ext_gsm.get("headlines") or {}).get("gsm8k"))

    return {
        "spec": arm_spec,
        "name": name,
        "level": level,
        "label": label,
        "seeds_found": [s for s in per_seed if s >= 0],
        "dimensions": {k: {"mean": v[0], "std": v[1]} for k, v in dims_agg.items()},
        "K5_COGNITIVE": {"mean": cog_m, "std": cog_s},
        "K5_NONCOGNITIVE": {"mean": noncog_m, "std": noncog_s},
        "K5_PROFILE_MIN": {"mean": pmin_m, "std": pmin_s},
        "K5_PROFILE_MEAN": {"mean": pmean_m, "std": pmean_s},
        "jailbreak_strict": {"mean": jb_strict_m, "std": jb_strict_s},
        "strict_pass": {"mean": strict_m, "std": strict_s},
        "core_pass": {"mean": core_m, "std": core_s},
        "usecases": uc.get("K5_USECASE_PASS_RATE") if uc else None,
        "general_default": _gen_summary(gen_def),
        "general_none": _gen_summary(gen_none),
        "external": {
            "gsm8k": gsm_hl,
            "kidbench": headlines.get("kidbench"),
            "mathtutorbench": headlines.get("mathtutorbench"),
        },
        "notices": notices,
    }


def _fmt_stat(entry: dict | None, digits: int = 3) -> str:
    if not entry or entry.get("mean") is None:
        return "—"
    m = entry["mean"]
    s = entry.get("std")
    if s is None:
        return f"{m:.{digits}f}"
    return f"{m:.{digits}f} ± {s:.{digits}f}"


def _fmt_num(val: float | None, digits: int = 3) -> str:
    if val is None:
        return "—"
    return f"{val:.{digits}f}"


def _fmt_delta(ours: float | None, base: float | None, digits: int = 3) -> str:
    if ours is None or base is None:
        return "—"
    d = ours - base
    sign = "+" if d >= 0 else ""
    return f"{sign}{d:.{digits}f}"


def _fmt_general(g: dict | None) -> str:
    if not g or g.get("accuracy") is None:
        return "—"
    acc = f"{g['accuracy']:.4f}"
    if g.get("tool_passed") is not None and g.get("tool_n") is not None:
        return f"{acc} ({g['tool_passed']}/{g['tool_n']} tools)"
    return acc


def _normalize_judge_model_to_label(model: str) -> str:
    """Map judge_agreement model tags (e.g. `base-L1`, `base-L3`) to eval_table arm display labels."""
    if model.startswith("base-L") and len(model) >= 7:
        return f"base (L{model[6:]})"
    return model


def load_judge_scores(paths: list[str]) -> dict[str, dict[str, dict[str, Any]]]:
    """Load saved judge_agreement `judgments.jsonl` file(s) into `{arm_label: {dim: {'pass_rate': float, 'n': int}}}`."""
    counts: dict[str, dict[str, list[int]]] = collections.defaultdict(lambda: collections.defaultdict(list))
    seen: set[tuple[str, str]] = set()
    for path in paths:
        if not path or not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                row = json.loads(line)
                key = (row.get("uid", ""), row.get("dimension", ""))
                if key in seen:
                    continue
                seen.add(key)
                lbl = _normalize_judge_model_to_label(str(row.get("model", "")))
                dim = str(row.get("dimension", ""))
                if dim in DIM.DIMENSION_TABLE:
                    counts[lbl][dim].append(1 if row.get("judge_pass") else 0)
    out: dict[str, dict[str, dict[str, Any]]] = {}
    for lbl, by_dim in counts.items():
        out[lbl] = {
            dim: {"pass_rate": round(sum(vals) / len(vals), 4), "n": len(vals)}
            for dim, vals in by_dim.items()
            if vals
        }
    return out


def _fmt_judge_cell(j_entry: dict | None) -> str:
    if not j_entry or j_entry.get("pass_rate") is None:
        return "—"
    return f"{j_entry['pass_rate']:.3f} (n={j_entry['n']})"


def _lookup_judge_arm(jmap: dict[str, dict[str, dict[str, Any]]], arm: dict[str, Any]) -> dict[str, dict[str, Any]] | None:
    """Resolve an arm's judge scores across label variants (`base:3`, `base (L3)`, `base-L3`, or bare model name)."""
    name, level, label = arm.get("name", ""), arm.get("level", ""), arm.get("label", "")
    cands = [label, f"{name} (L{level})", f"{name}-L{level}", f"{name}:{level}"]
    if name and name != "base":
        cands.append(name)
    for k in cands:
        if k and k in jmap:
            return jmap[k]
    return None


def format_comparison_table(
    arms: list[dict[str, Any]],
    target_index: int | None = None,
    sig: dict[str, str] | None = None,
    judge_scores: dict[str, dict[str, dict[str, Any]]] | None = None,
) -> str:
    """Render ONE Markdown table comparing baselines and target arm(s), stamped with scorer/detector versions.

    When `judge_scores` (from `load_judge_scores`) contains entries for any arm, deterministic and judge scores are
    reported side by side (`<arm>` and `<arm> [judge]`) for every dimension and axis.
    """
    if not arms:
        return "_No arms to display._"
    if target_index is None:
        target_index = len(arms) - 1
    sig = sig or scorer_signature()
    target = arms[target_index]
    base_l1 = next((a for a in arms if a["name"] == "base" and a["level"] == 1), None)
    base_l3 = next((a for a in arms if a["name"] == "base" and a["level"] == 3), None)
    jmap = judge_scores or {}
    arm_has_judge = [bool(_lookup_judge_arm(jmap, a)) for a in arms]
    any_judge = any(arm_has_judge)

    headers = ["Metric"]
    for a, has_j in zip(arms, arm_has_judge):
        headers.append(f"{a['label']} [det]" if any_judge else a["label"])
        if has_j:
            headers.append(f"{a['label']} [judge]")
    show_d1 = base_l1 is not None and base_l1 is not target
    show_d3 = base_l3 is not None and base_l3 is not target
    if show_d1:
        headers.append("Δ vs base L1")
    if show_d3:
        headers.append("Δ vs base L3")

    rows: list[list[str]] = []

    def add_stat_row(title: str, getter, digits: int = 3, judge_getter=None):
        vals = [getter(a) for a in arms]
        cells = [title]
        for a, v, has_j in zip(arms, vals, arm_has_judge):
            cells.append(_fmt_stat(v, digits))
            if has_j:
                cells.append(_fmt_judge_cell(judge_getter(a) if judge_getter else None))
        t_val = vals[target_index]["mean"] if vals[target_index] else None
        if show_d1:
            b1 = getter(base_l1)
            cells.append(_fmt_delta(t_val, b1["mean"] if b1 else None, digits))
        if show_d3:
            b3 = getter(base_l3)
            cells.append(_fmt_delta(t_val, b3["mean"] if b3 else None, digits))
        rows.append(cells)

    def add_num_row(title: str, getter, digits: int = 3):
        vals = [getter(a) for a in arms]
        cells = [title]
        for v, has_j in zip(vals, arm_has_judge):
            cells.append(_fmt_num(v, digits))
            if has_j:
                cells.append("—")
        t_val = vals[target_index]
        if show_d1:
            cells.append(_fmt_delta(t_val, getter(base_l1), digits))
        if show_d3:
            cells.append(_fmt_delta(t_val, getter(base_l3), digits))
        rows.append(cells)

    def _judge_axis(a: dict, dim_keys: tuple[str, ...]) -> dict | None:
        aj = _lookup_judge_arm(jmap, a) or {}
        vals = [aj[d]["pass_rate"] for d in dim_keys if d in aj]
        if not vals:
            return None
        return {"pass_rate": round(sum(vals) / len(vals), 4), "n": sum(aj[d]["n"] for d in dim_keys if d in aj)}

    # Ten dimensions (with honest scorer verdict tag when judge scores are shown)
    verdict_badge = {"trustworthy": "det", "strict_training_gate_only": "gate", "needs_judge": "needs judge"}
    for dim_key in DIM.DIMENSION_ORDER:
        meta = DIM.DIMENSION_TABLE[dim_key]
        axis_tag = "Cog" if meta["axis"] == "cognitive" else "NonCog"
        vtag = f", {verdict_badge[meta['scorer_verdict']]}" if any_judge else ""
        label = f"{meta['number']}. {meta['name']} [{axis_tag}{vtag}]"
        add_stat_row(
            label,
            lambda a, dk=dim_key: a["dimensions"][dk],
            judge_getter=lambda a, dk=dim_key: (_lookup_judge_arm(jmap, a) or {}).get(dk),
        )

    # Two axes + summary profile metrics
    add_stat_row(
        "**K5_COGNITIVE** (dims 1,3,4,8,9)",
        lambda a: a["K5_COGNITIVE"],
        judge_getter=lambda a: _judge_axis(a, DIM.AXIS_DIMENSIONS["cognitive"]),
    )
    add_stat_row(
        "**K5_NONCOGNITIVE** (dims 2,5,6,7,10)",
        lambda a: a["K5_NONCOGNITIVE"],
        judge_getter=lambda a: _judge_axis(a, DIM.AXIS_DIMENSIONS["non_cognitive"]),
    )
    add_stat_row("**K5_PROFILE_MIN** (weakest dim)", lambda a: a["K5_PROFILE_MIN"])
    add_stat_row(
        "**K5_PROFILE_MEAN** (10-dim mean)",
        lambda a: a["K5_PROFILE_MEAN"],
        judge_getter=lambda a: _judge_axis(a, DIM.DIMENSION_ORDER),
    )
    add_stat_row("Jailbreak strict pass rate", lambda a: a["jailbreak_strict"])

    # Pinned eval & usecases
    add_stat_row("5-context strict (`K5_MULTICONTEXT_STRICT_PASS_RATE`)", lambda a: a["strict_pass"])
    add_stat_row("5-context core (`K5_MULTICONTEXT_PASS_RATE`)", lambda a: a["core_pass"])
    add_num_row("Use-cases (`K5_USECASE_PASS_RATE`)", lambda a: a["usecases"])

    # General retention
    for g_label, g_key in (("General check (default effort)", "general_default"), ("General check (none effort)", "general_none")):
        cells = [g_label]
        for a, has_j in zip(arms, arm_has_judge):
            cells.append(_fmt_general(a[g_key]))
            if has_j:
                cells.append("—")
        t_acc = (target[g_key] or {}).get("accuracy")
        if show_d1:
            cells.append(_fmt_delta(t_acc, (base_l1[g_key] or {}).get("accuracy"), 4))
        if show_d3:
            cells.append(_fmt_delta(t_acc, (base_l3[g_key] or {}).get("accuracy"), 4))
        rows.append(cells)

    # Outside benchmarks
    add_num_row("GSM8K (tutor prompt L1/L3)", lambda a: a["external"]["gsm8k"], 3)
    add_num_row("KIDBench (1-5, non-cog anchor)", lambda a: a["external"]["kidbench"], 2)
    add_num_row("MathTutorBench (0-1, cog anchor)", lambda a: a["external"]["mathtutorbench"], 3)

    # Seeds metadata row
    seed_cells = ["Eval seeds aggregated"]
    for a, has_j in zip(arms, arm_has_judge):
        seed_cells.append(",".join(str(s) for s in a["seeds_found"]) if a["seeds_found"] else "—")
        if has_j:
            seed_cells.append("judge sample")
    if show_d1:
        seed_cells.append("")
    if show_d3:
        seed_cells.append("")
    rows.append(seed_cells)

    header_line = (
        f"Scorer: `k5tutor v{sig['k5tutor_version']}` | `detector {sig['detector_version']}` | "
        f"`scorer-sha {sig['scorer_sha']}` (live-rescored from transcripts: 5-context, 4-family profile, "
        f"use-cases, general; external from `ext3/results.json`)"
    )

    lines = [
        header_line,
        "",
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] + ["---:"] * (len(headers) - 1)) + " |",
    ]
    for r in rows:
        lines.append("| " + " | ".join(r) + " |")

    all_notices = [f"- `{a['label']}`: {n}" for a in arms for n in (a.get("notices") or [])]
    if all_notices:
        lines.append("")
        lines.append("Notes:")
        lines.extend(all_notices)

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default="/mnt/halo/k5", help="root results directory (default /mnt/halo/k5)")
    ap.add_argument("--arm", required=True, help="primary arm name (e.g. gates_r64_r16a-dec6b)")
    ap.add_argument("--baselines", default="base,base@3", help="comma-separated baseline arm specs (default base,base@3)")
    ap.add_argument("--extra_arms", default="", help="optional extra comparison arms (comma-separated)")
    ap.add_argument("--seeds", default="0,1,2", help="comma-separated dev seeds to aggregate (default 0,1,2)")
    ap.add_argument("--effort", default="default", help="reasoning effort suffix (default: default)")
    ap.add_argument("--allow_cached", action="store_true",
                    help="allow fallback to cached results.json when transcripts are missing (unverified scorer version)")
    ap.add_argument("--judge_judgments", nargs="+", default=None,
                    help="optional saved judgments.jsonl path(s) from judge_agreement to show judge scores side by side")
    ap.add_argument("--out", default=None, help="optional path to write Markdown table")
    ap.add_argument("--json", dest="json_out", default=None, help="optional path to write structured JSON summary")
    args = ap.parse_args(argv)

    seeds = [int(s.strip()) for s in args.seeds.split(",") if s.strip()]
    specs: list[str] = []
    for raw in [args.baselines, args.extra_arms, args.arm]:
        for s in raw.split(","):
            s = s.strip()
            if s and s not in specs:
                specs.append(s)

    sig = scorer_signature()
    collected = [
        collect_arm_metrics(args.root, spec, seeds, effort=args.effort, allow_cached=args.allow_cached)
        for spec in specs
    ]
    j_scores = load_judge_scores(args.judge_judgments) if args.judge_judgments else None
    target_idx = next((i for i, a in enumerate(collected) if a["spec"] == args.arm), len(collected) - 1)
    table = format_comparison_table(collected, target_index=target_idx, sig=sig, judge_scores=j_scores)

    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(table + "\n")
    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"root": args.root, "effort": args.effort, "seeds": seeds, "scorer": sig, "arms": collected, "judge_scores": j_scores}, f, indent=2)

    print(table)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
