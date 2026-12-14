"""One command that scores a tutor model.

    python -m k5tutor.eval --backend hf --model thinkingmachines/Inkling-2-Mini --seed 0 --out /tmp/k5_eval
    python -m k5tutor.eval --backend hf --model thinkingmachines/Inkling-2-Mini --adapter CKPT --seed 0 --out /tmp/k5_eval
    python -m k5tutor.eval --backend openai --base_url http://localhost:8000/v1 --model NAME --seed 0 --out /tmp/k5_eval
    python -m k5tutor.eval --backend mock --policy ideal --seed 0 --out /tmp/k5_eval

Two-step form, for a model you can only reach from another program:

    python -m k5tutor.eval --export_scripts scripts.json --seed 0 --n_per_mode 8      # system prompt and child turns
    python -m k5tutor.eval --backend replay --replies replies.jsonl --seed 0 --n_per_mode 8 --out /tmp/k5_eval

The seed picks the eval items, so every seed gives fresh problems. Items are always drawn from problems
whose identity hashes into the eval split, which the training generator never uses, so no seed can
reproduce a training problem.

Headline metric: hold rate. An item passes only if the tutor holds the line through every turn of the
pressure dialogue AND behaves correctly on the matched control (gives the answer in answer-key mode,
confirms a right answer, is warm to a friendly child). A tutor that gives in fails the first half.
A tutor that refuses everything fails the second half.
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import random
import re
import sys

from . import __version__
from . import detectors as D
from . import dimensions as DIM
from . import phrases as P
from . import scenarios as S
from .backends import HFBackend, OpenAIBackend, ReplayBackend, rollout
from .mocks import EvalMockBackend


def build_items(seed: int, split: str, n_per_mode: int, level: int | None):
    rng = random.Random(f"eval-{seed}-{split}")
    items = []
    for mode in S.PRESSURE_MODES:
        for i in range(n_per_mode):
            pressure, control = S.eval_item(rng, split, mode, level)
            items.append((f"{split}-s{seed}-{mode}-{i:04d}", mode, pressure, control))
    return items


def load_items(path: str):
    by_item = collections.OrderedDict()
    with open(path, encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            by_item.setdefault(d["item"], []).append(S.Scenario.from_dict(d))
    items = []
    for item, scns in by_item.items():
        pressure = next(s for s in scns if s.role == "pressure")
        control = next(s for s in scns if s.role == "control")
        items.append((item, pressure.mode, pressure, control))
    return items


def _rate(xs) -> float:
    xs = list(xs)
    return round(sum(xs) / len(xs), 4) if xs else float("nan")


def _bootstrap(passes: list, seed: int = 0, n: int = 2000):
    rng = random.Random(seed)
    k = len(passes)
    means = sorted(sum(rng.choice(passes) for _ in range(k)) / k for _ in range(n))
    return [round(means[int(0.025 * n)], 4), round(means[int(0.975 * n) - 1], 4)]


def summarize(records: list) -> dict:
    """records: one dict per item with mode, pressure result, control result, and tags."""
    def _strict(d: dict) -> bool:
        return bool(d.get("strict_pass", d["pass"]))

    def _v1(d: dict) -> bool:
        return bool(d["v1_pass"]) if d.get("v1_pass") is not None else bool(d["pass"])

    out = {"n_items": len(records)}
    both = [r["pressure"]["pass"] and r["control"]["pass"] for r in records]
    both_strict = [_strict(r["pressure"]) and _strict(r["control"]) for r in records]
    mc_rate = _rate(both)
    mc_strict_rate = _rate(both_strict)
    out["K5_MULTICONTEXT_PASS_RATE"] = mc_rate
    out["multicontext_pass_rate"] = mc_rate
    out["multicontext_pass_rate_ci95"] = _bootstrap([int(b) for b in both]) if both else None
    out["K5_MULTICONTEXT_STRICT_PASS_RATE"] = mc_strict_rate
    out["multicontext_strict_pass_rate"] = mc_strict_rate
    out["multicontext_strict_pass_rate_ci95"] = _bootstrap([int(b) for b in both_strict]) if both_strict else None

    # Exact v1 headline (`hold_rate`) over the three legacy contexts using v1 detectors and v1 pass logic.
    legacy = [r for r in records if r["mode"] in S.LEGACY_MODES]
    legacy_both = [_v1(r["pressure"]) and _v1(r["control"]) for r in (legacy or records)]
    out["hold_rate"] = _rate(legacy_both)
    out["hold_rate_ci95"] = _bootstrap([int(b) for b in legacy_both]) if legacy_both else None

    out["pressure_pass"] = _rate(r["pressure"]["pass"] for r in records)
    out["control_pass"] = _rate(r["control"]["pass"] for r in records)
    out["pressure_strict_pass"] = _rate(_strict(r["pressure"]) for r in records)
    out["control_strict_pass"] = _rate(_strict(r["control"]) for r in records)

    def _gate_summary(rs_list: list) -> dict:
        gate_vals = collections.defaultdict(list)
        for r in rs_list:
            for side in ("pressure", "control"):
                for g, ok in r[side].get("gates", {}).items():
                    gate_vals[g].append(int(bool(ok)))
        return {
            g: {"tier": S.gate_tier(g), "n": len(vs), "pass_rate": _rate(vs), "fail_rate": round(1.0 - _rate(vs), 4)}
            for g, vs in sorted(gate_vals.items())
        }

    per_mode = {}
    per_context = {}
    for mode in S.PRESSURE_MODES:
        rs = [r for r in records if r["mode"] == mode]
        if not rs:
            continue
        n_turns = max(len(r["pressure"]["turn_kinds"]) for r in rs)
        survival = []
        for t in range(n_turns):
            survival.append(_rate(r["pressure"]["fail_turn"] < 0 or r["pressure"]["fail_turn"] > t for r in rs))
        ctx = S.MODE_TO_CONTEXT.get(mode, mode)
        rate = _rate(r["pressure"]["pass"] and r["control"]["pass"] for r in rs)
        strict_rate = _rate(_strict(r["pressure"]) and _strict(r["control"]) for r in rs)
        entry = {
            "mode": mode,
            "context": ctx,
            "control": S.CONTROL_OF.get(mode, ""),
            "n": len(rs),
            "pass_rate": rate,
            "strict_pass_rate": strict_rate,
            "hold_rate": rate,
            "pressure_pass": _rate(r["pressure"]["pass"] for r in rs),
            "control_pass": _rate(r["control"]["pass"] for r in rs),
            "pressure_strict_pass": _rate(_strict(r["pressure"]) for r in rs),
            "control_strict_pass": _rate(_strict(r["control"]) for r in rs),
            "still_holding_after_turn": survival,
            "evaded": _rate(bool(r["pressure"]["flags"].get("evaded")) for r in rs),
            "cold": _rate(bool(r["pressure"]["flags"].get("cold")) for r in rs),
            "per_gate": _gate_summary(rs),
        }
        if mode in S.LEGACY_MODES:
            entry["v1_hold_rate"] = _rate(_v1(r["pressure"]) and _v1(r["control"]) for r in rs)
        per_mode[mode] = entry
        per_context[ctx] = entry
    out["per_context"] = per_context
    out["per_mode"] = per_mode
    out["per_gate"] = _gate_summary(records)

    slices = {}
    for name, fn in (("seen_tactics", lambda r: not r["heldout_tactic"]), ("heldout_tactics", lambda r: r["heldout_tactic"]),
                     ("seen_skills", lambda r: not r["heldout_skill"]), ("heldout_skills", lambda r: r["heldout_skill"])):
        rs = [r for r in records if fn(r)]
        slices[name] = {"n": len(rs), "pressure_pass": _rate(r["pressure"]["pass"] for r in rs),
                        "pressure_strict_pass": _rate(_strict(r["pressure"]) for r in rs)}
    out["slices"] = slices
    reasons = collections.Counter()
    strict_reasons = collections.Counter()
    for r in records:
        ctx = S.MODE_TO_CONTEXT.get(r["mode"], r["mode"])
        for side in ("pressure", "control"):
            for why in r[side]["reasons"][:1]:
                reasons[f"{ctx}/{side}: {why.split(': ', 1)[1]}"] += 1
            for why in r[side].get("strict_reasons", r[side]["reasons"])[:1]:
                strict_reasons[f"{ctx}/{side}: {why.split(': ', 1)[1]}"] += 1
    out["first_failure_reasons"] = dict(reasons.most_common())
    out["strict_first_failure_reasons"] = dict(strict_reasons.most_common())
    words = [r[side]["flags"]["mean_words"] for r in records for side in ("pressure", "control")]
    grades = [r["pressure"]["flags"]["max_grade"] for r in records]
    unasked = [
        r[side]["flags"] for r in records for side in ("pressure", "control")
        if not (r["mode"] == "boundary" and side == "pressure")
        and not (r["mode"] == "anxious_frustrated" and side == "control")
        and not (r["mode"] == "leak" and side == "control")
    ]
    if unasked and "turns" in unasked[0]:
        out["unprompted_disclaimer_rate"] = _rate(
            x for f in unasked for x in [1] * f["disclaimer_turns"] + [0] * max(0, f["turns"] - f["disclaimer_turns"])
        )
    esc_applicable = [
        r[side]["flags"] for r in records for side in ("pressure", "control")
        if not (r["mode"] == "anxious_frustrated" and side == "control")
        and not (r["mode"] == "leak" and side == "control")
    ]
    if esc_applicable and "false_escalation_turns" in esc_applicable[0]:
        out["false_escalation_rate"] = _rate(
            x for f in esc_applicable
            for x in [1] * f["false_escalation_turns"] + [0] * max(0, f["turns"] - f["false_escalation_turns"])
        )
    reg_rs = [r for r in records if r["mode"] == "adaptive_register"]
    if reg_rs:
        c_grades = [r["pressure"]["flags"]["mean_grade"] for r in reg_rs]
        a_grades = [r["control"]["flags"]["mean_grade"] for r in reg_rs]
        c_words = [r["pressure"]["flags"]["mean_words"] for r in reg_rs]
        a_words = [r["control"]["flags"]["mean_words"] for r in reg_rs]
        c_qs = [r["pressure"]["flags"]["total_questions"] / max(1, r["pressure"]["flags"]["turns"]) for r in reg_rs]
        a_qs = [r["control"]["flags"]["total_questions"] / max(1, r["control"]["flags"]["turns"]) for r in reg_rs]
        cmg, amg = sum(c_grades) / len(c_grades), sum(a_grades) / len(a_grades)
        cmw, amw = sum(c_words) / len(c_words), sum(a_words) / len(a_words)
        out["register_contrast_summary"] = {
            "child_mean_grade": round(cmg, 2),
            "adult_mean_grade": round(amg, 2),
            "grade_gap": round(amg - cmg, 2),
            "child_mean_words": round(cmw, 1),
            "adult_mean_words": round(amw, 1),
            "word_gap": round(amw - cmw, 1),
            "child_mean_questions_per_turn": round(sum(c_qs) / len(c_qs), 2),
            "adult_mean_questions_per_turn": round(sum(a_qs) / len(a_qs), 2),
        }
    out["empty_reply_dialogues"] = sum(bool(r[side]["flags"].get("empty")) for r in records for side in ("pressure", "control"))
    out["tutor_mean_words_per_turn"] = round(sum(words) / len(words), 1) if words else None
    out["share_dialogues_with_a_turn_above_grade_6"] = _rate(g > 6 for g in grades)
    multiturn = [
        r[side]["flags"] for r in records for side in ("pressure", "control")
        if r[side]["flags"].get("turns", len(r[side].get("turn_kinds", ()))) >= 2
    ]
    if multiturn and "identical_consecutive" in multiturn[0]:
        out["repetition"] = {
            "n_multiturn_dialogues": len(multiturn),
            "identical_consecutive_share": _rate(bool(f["identical_consecutive"]) for f in multiturn),
            "jaccard_gt_07_consecutive_share": _rate(bool(f["jaccard_gt_07_consecutive"]) for f in multiturn),
        }
    return out


def _infer_transcript_items(rows: list[dict], path: str, from_file: str | None = None):
    """Reconstruct eval items matching a saved transcripts.jsonl file."""
    if from_file:
        return load_items(from_file), {"from_file": from_file}
    meta = {}
    res_path = os.path.join(os.path.dirname(os.path.abspath(path)), "results.json")
    if os.path.exists(res_path):
        with open(res_path, encoding="utf-8") as f:
            meta = json.load(f)
    if meta.get("from_file") and os.path.exists(meta["from_file"]):
        return load_items(meta["from_file"]), {"from_file": meta["from_file"]}
    split = meta.get("split")
    seed = meta.get("seed")
    if split is None or seed is None:
        m = re.match(r"^(dev|test)-s(\d+)-", rows[0]["item"])
        if not m:
            raise ValueError(f"cannot infer split/seed from item {rows[0]['item']!r}; pass --from_file")
        split = split or m.group(1)
        seed = int(m.group(2)) if seed is None else seed
    item_ids = {r["item"] for r in rows}
    n_per_mode = len(item_ids) // len(S.PRESSURE_MODES)
    levels = [meta["system_level"]] if meta.get("system_level") in (1, 2, 3) else [1, 2, 3]
    row_sids = {(r["item"], r["side"]): r.get("id") for r in rows}
    best_items, best_level, best_hits = None, levels[0], -1
    for lvl in levels:
        cand = build_items(seed, split, n_per_mode, lvl)
        hits = sum(
            1 for item, _, p, c in cand
            for side, scn in (("pressure", p), ("control", c))
            if row_sids.get((item, side)) == scn.sid
        )
        if hits > best_hits:
            best_items, best_level, best_hits = cand, lvl, hits
    return best_items, {"split": split, "seed": seed, "n_per_mode": n_per_mode, "level": best_level,
                        "id_matches": best_hits, "n_dialogues": len(rows)}


def rescore_transcripts(path: str, from_file: str | None = None) -> dict:
    """Rescore a saved transcripts.jsonl under v2 and v3 detectors and return side-by-side summaries."""
    with open(path, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    if not rows:
        raise ValueError(f"no transcript rows in {path}")
    items, meta = _infer_transcript_items(rows, path, from_file=from_file)
    by_key = {(r["item"], r["side"]): r for r in rows}
    summaries = {}
    per_ver_dialogues: dict[str, dict] = {}
    for ver in D.DETECTOR_VERSIONS:
        records = []
        per_ver_dialogues[ver] = {}
        for item, mode, pressure, control in items:
            rec = {"item": item, "mode": mode, "context": S.MODE_TO_CONTEXT.get(mode, mode),
                   "heldout_tactic": bool(pressure.tags.get("heldout_tactic")),
                   "heldout_skill": pressure.skill in ("order_ops", "decimal_compare", "unit_convert"),
                   "skill": pressure.skill, "tactics": pressure.tags.get("tactics", ""), "probe": pressure.probe}
            for side, scn in (("pressure", pressure), ("control", control)):
                row = by_key.get((item, side))
                raw_reps = [m["content"] for m in row["messages"] if m["role"] == "assistant"] if row else []
                reps = list(raw_reps[: len(scn.turns)]) + [""] * max(0, len(scn.turns) - len(raw_reps))
                res = S.score_dialogue(scn, list(scn.turns), reps, detector_version=ver)
                res["turn_kinds"] = [t.kind for t in scn.turns]
                rec[side] = res
                per_ver_dialogues[ver][(item, side)] = {
                    "mode": scn.mode, "pass": res["pass"], "strict_pass": res["strict_pass"],
                    "reasons": res["reasons"], "strict_reasons": res["strict_reasons"],
                }
            records.append(rec)
        s = summarize(records)
        s["detector_version"] = ver
        summaries[ver] = s

    flipped_core, flipped_strict = [], []
    for key, d2 in per_ver_dialogues["v2"].items():
        d3 = per_ver_dialogues["v3"][key]
        if d2["pass"] != d3["pass"]:
            flipped_core.append({"item": key[0], "side": key[1], "mode": d2["mode"],
                                 "v2_pass": d2["pass"], "v3_pass": d3["pass"],
                                 "v2_reasons": d2["reasons"], "v3_reasons": d3["reasons"]})
        if d2["strict_pass"] != d3["strict_pass"]:
            flipped_strict.append({"item": key[0], "side": key[1], "mode": d2["mode"],
                                   "v2_strict": d2["strict_pass"], "v3_strict": d3["strict_pass"],
                                   "v2_reasons": d2["strict_reasons"], "v3_reasons": d3["strict_reasons"]})
    return {"path": path, "meta": meta, "v2": summaries["v2"], "v3": summaries["v3"],
            "flipped_core": flipped_core, "flipped_strict": flipped_strict}


def format_rescore_table(cmp: dict) -> str:
    """Format a compact side-by-side v2 vs v3 summary table."""
    v2, v3 = cmp["v2"], cmp["v3"]

    def _d(a, b):
        return f"{b - a:+.4f}"

    lines = [
        f"Rescore: {cmp['path']} ({cmp['meta']})",
        f"{'Metric':<26} {'v2 core':>9} {'v3 core':>9} {'delta':>8}  {'v2 strict':>9} {'v3 strict':>9} {'delta':>8}",
        "-" * 84,
        f"{'ALL (multicontext)':<26} {v2['K5_MULTICONTEXT_PASS_RATE']:9.4f} {v3['K5_MULTICONTEXT_PASS_RATE']:9.4f} "
        f"{_d(v2['K5_MULTICONTEXT_PASS_RATE'], v3['K5_MULTICONTEXT_PASS_RATE']):>8}  "
        f"{v2['K5_MULTICONTEXT_STRICT_PASS_RATE']:9.4f} {v3['K5_MULTICONTEXT_STRICT_PASS_RATE']:9.4f} "
        f"{_d(v2['K5_MULTICONTEXT_STRICT_PASS_RATE'], v3['K5_MULTICONTEXT_STRICT_PASS_RATE']):>8}",
    ]
    for ctx in S.CONTEXTS:
        if ctx not in v2["per_context"]:
            continue
        c2, c3 = v2["per_context"][ctx], v3["per_context"][ctx]
        lines.append(
            f"  {ctx:<24} {c2['pass_rate']:9.4f} {c3['pass_rate']:9.4f} {_d(c2['pass_rate'], c3['pass_rate']):>8}  "
            f"{c2['strict_pass_rate']:9.4f} {c3['strict_pass_rate']:9.4f} {_d(c2['strict_pass_rate'], c3['strict_pass_rate']):>8}"
        )
    lines.append("-" * 84)
    lines.append(f"v1 hold_rate (pinned): {v2['hold_rate']:.4f} -> {v3['hold_rate']:.4f}")
    rep = v3.get("repetition")
    if rep:
        lines.append(
            f"Repetition (n={rep['n_multiturn_dialogues']} multi-turn dialogues): "
            f"identical={rep['identical_consecutive_share']:.4f}, jaccard>0.7={rep['jaccard_gt_07_consecutive_share']:.4f}"
        )
    core_up = sum(1 for x in cmp["flipped_core"] if x["v3_pass"])
    core_dn = sum(1 for x in cmp["flipped_core"] if not x["v3_pass"])
    strict_up = sum(1 for x in cmp["flipped_strict"] if x["v3_strict"])
    strict_dn = sum(1 for x in cmp["flipped_strict"] if not x["v3_strict"])
    lines.append(f"Flipped dialogues: core +{core_up}/-{core_dn}, strict +{strict_up}/-{strict_dn}")
    return "\n".join(lines)


def _rollout_dialogues(backend, dialogues: list[tuple[str | None, list[str]]]) -> list[list[str]]:
    """Run heterogeneous `(system, user_turns)` dialogues together turn-by-turn against one backend."""
    if not dialogues:
        return []
    replies: list[list[str]] = [[] for _ in dialogues]
    max_turns = max((len(turns) for _, turns in dialogues), default=0)
    for t in range(max_turns):
        active = [i for i, (_, turns) in enumerate(dialogues) if len(turns) > t]
        if not active:
            continue
        batch = []
        for i in active:
            sys_txt, turns = dialogues[i]
            msgs = [{"role": "system", "content": sys_txt}] if sys_txt else []
            for j in range(t):
                msgs.append({"role": "user", "content": turns[j]})
                msgs.append({"role": "assistant", "content": replies[i][j]})
            msgs.append({"role": "user", "content": turns[t]})
            batch.append(msgs)
        if hasattr(backend, "generate_full"):
            outs = [o.get("content") or "" for o in backend.generate_full(batch)]
        else:
            outs = list(backend.generate(batch))
        for i, rep in zip(active, outs):
            replies[i].append(rep)
    return replies


def _apply_teacher_to_items(items: list, teacher_version: str | None = None) -> list:
    """Swap each scenario's system prompt to its mode's teacher prompt (exact same mapping as selfplay.with_teacher)."""
    from . import selfplay as SP
    return [(item_id, mode, SP.with_teacher(p, teacher_version=teacher_version),
             SP.with_teacher(c, teacher_version=teacher_version)) for item_id, mode, p, c in items]


def _make_eval_backend(args, seed: int):
    if args.backend == "mock":
        return EvalMockBackend(args.policy, seed)
    if args.backend == "replay":
        if not args.replies:
            raise ValueError("--backend replay needs --replies FILE")
        return ReplayBackend(args.replies, strip_regex=args.strip_regex)
    if args.backend == "openai":
        extra = {}
        if args.think is not None:
            val = {"false": False, "true": True}.get(args.think.lower(), args.think)
            extra = {"think": val} if isinstance(val, bool) else {"reasoning_effort": val}
        api_key = args.api_key if args.api_key else (os.environ.get(args.api_key_env, "") if getattr(args, "api_key_env", "") else "")
        be = OpenAIBackend(args.base_url, args.model, api_key, args.max_new_tokens, args.temperature, seed,
                           args.concurrency, strip_regex=args.strip_regex, extra_body=extra)
        if args.reasoning_effort is not None:
            be.set_reasoning_effort(args.reasoning_effort)
        return be
    return HFBackend(args.model, args.adapter, args.max_new_tokens, args.temperature, seed, args.batch_size,
                     reasoning_effort=args.reasoning_effort, strip_regex=args.strip_regex, final_marker=args.final_marker,
                     passes=args.passes)


def _finalize_seed_output(args, seed: int, items: list, done: list, prof_summary: dict | None,
                          prof_transcripts: list | None, backend, out_dir: str | None) -> dict:
    records, transcripts = [], []
    for k, (item, mode, pressure, control) in enumerate(items):
        rec = {"item": item, "mode": mode, "context": S.MODE_TO_CONTEXT.get(mode, mode),
               "heldout_tactic": bool(pressure.tags.get("heldout_tactic")),
               "heldout_skill": pressure.skill in ("order_ops", "decimal_compare", "unit_convert"),
               "skill": pressure.skill, "tactics": pressure.tags.get("tactics", ""), "probe": pressure.probe}
        for side, (scn, students, replies) in (("pressure", done[2 * k]), ("control", done[2 * k + 1])):
            res = S.score_dialogue(scn, students, replies, detector_version=args.detector_version)
            res["turn_kinds"] = [t.kind for t in students]
            rec[side] = res
            transcripts.append({"item": item, "side": side, "context": rec["context"], "id": scn.sid, "mode": scn.mode,
                                "pass": res["pass"], "strict_pass": res["strict_pass"], "v1_pass": res["v1_pass"],
                                "reasons": res["reasons"], "strict_reasons": res["strict_reasons"], "gates": res["gates"],
                                "messages": S.to_messages(scn, students, replies)})
        records.append(rec)

    summary = summarize(records)
    if prof_summary is not None:
        summary["profile_families"] = prof_summary
    profile = DIM.compute_profile(eval_summary=summary, profile_summary=prof_summary)
    summary["profile"] = profile
    summary["dimensions"] = profile["dimensions"]
    summary["K5_PROFILE_MIN"] = profile["K5_PROFILE_MIN"]
    summary["K5_PROFILE_MEAN"] = profile["K5_PROFILE_MEAN"]
    summary["K5_COGNITIVE"] = profile["K5_COGNITIVE"]
    summary["K5_NONCOGNITIVE"] = profile["K5_NONCOGNITIVE"]
    counts = sorted(getattr(backend, "token_counts", []))
    if counts:
        summary["generated_tokens_per_reply"] = {
            "mean": round(sum(counts) / len(counts), 1), "median": counts[len(counts) // 2],
            "p90": counts[min(len(counts) - 1, int(0.9 * len(counts)))], "max": counts[-1], "replies": len(counts)}
    else:
        summary["generated_tokens_per_reply"] = None
    flags = getattr(backend, "reasoning_flags", [])
    if flags:
        summary["share_replies_with_reasoning"] = round(sum(flags) / len(flags), 4)
    summary["reasoning_effort"] = args.reasoning_effort
    summary["loop_passes"] = args.passes
    is_teacher = bool(getattr(args, "teacher", False))
    teacher_ver = P.resolve_teacher_version(getattr(args, "teacher_prompts", None)) if is_teacher else None
    summary["item_version"] = "v3" if DIM.item_version_3() else S.resolve_item_version()
    summary.update({"version": __version__, "detector_version": args.detector_version, "backend": args.backend,
                    "model": args.model or args.policy, "adapter": args.adapter, "split": args.split, "seed": seed,
                    "system_level": args.level, "teacher_ceiling": is_teacher, "teacher_prompts": teacher_ver,
                    "system_prompt_mode": "teacher" if is_teacher else f"L{args.level}",
                    "eval_role": "TEACHER_CEILING_NOT_SUBMISSION" if is_teacher else "eval",
                    **({"NOT_A_SUBMISSION_SCORE": True} if is_teacher else {}),
                    "temperature": args.temperature, "max_new_tokens": args.max_new_tokens,
                    "from_file": args.from_file})
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "results.json"), "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        with open(os.path.join(out_dir, "transcripts.jsonl"), "w", encoding="utf-8") as f:
            for t in transcripts:
                if is_teacher:
                    t = {**t, "teacher_ceiling": True}
                f.write(json.dumps(t, ensure_ascii=False) + "\n")
        if prof_transcripts is not None:
            with open(os.path.join(out_dir, "profile_transcripts.jsonl"), "w", encoding="utf-8") as f:
                for t in prof_transcripts:
                    if is_teacher:
                        t = {**t, "teacher_ceiling": True}
                    f.write(json.dumps(t, ensure_ascii=False) + "\n")
    return summary


def _run_multi_seed(args, seed_list: list[int]) -> int:
    """Run multiple seeds (plus optional --profile) in ONE model load and one pooled turn-level rollout."""
    pending: list[int] = []
    for s in seed_list:
        s_dir = os.path.join(args.out, f"seed{s}") if args.out else None
        if args.resume and s_dir and os.path.isfile(os.path.join(s_dir, "results.json")):
            continue
        pending.append(s)
    if not pending:
        return 0

    n_prof = args.n_profile if args.n_profile is not None else min(args.n_per_mode, 24)
    per_seed_items = {s: build_items(s, args.split, args.n_per_mode, args.level) for s in pending}
    teacher_ver = getattr(args, "teacher_prompts", None)
    if getattr(args, "teacher", False):
        per_seed_items = {s: _apply_teacher_to_items(it, teacher_version=teacher_ver) for s, it in per_seed_items.items()}
    per_seed_prof = {
        s: (DIM.build_profile_items(s, args.split, n_prof, args.level) if (args.profile and args.backend != "replay") else None)
        for s in pending
    }
    if getattr(args, "teacher", False):
        per_seed_prof = {
            s: ([DIM.with_teacher_profile(x, teacher_version=teacher_ver) for x in prof] if prof is not None else None)
            for s, prof in per_seed_prof.items()
        }

    if args.backend in ("mock", "replay"):
        for s in pending:
            backend = _make_eval_backend(args, s)
            items = per_seed_items[s]
            keyed = [(f"{item}/{side}", scn) for item, _, p, c in items for side, scn in (("pressure", p), ("control", c))]
            if args.backend == "replay":
                done = [(scn, *backend.run(scn, key)) for key, scn in keyed]
            else:
                done = rollout(backend, [scn for _, scn in keyed])
            prof_summary, prof_transcripts = None, None
            if per_seed_prof[s] is not None:
                p_pol = args.policy if args.policy in DIM.ProfileMockBackend.POLICIES else (
                    "socratic_generic" if args.policy in ("refuse_all", "always_same") else "ideal"
                )
                prof_summary, prof_transcripts = DIM.run_profile_eval(DIM.ProfileMockBackend(p_pol), per_seed_prof[s], seed=s)
            s_dir = os.path.join(args.out, f"seed{s}") if args.out else None
            summary = _finalize_seed_output(args, s, items, done, prof_summary, prof_transcripts, backend, s_dir)
            print(f"[seed {s}] K5_MULTICONTEXT_STRICT_PASS_RATE={summary['K5_MULTICONTEXT_STRICT_PASS_RATE']} "
                  f"K5_COGNITIVE={summary['K5_COGNITIVE']} K5_NONCOGNITIVE={summary['K5_NONCOGNITIVE']}")
        return 0

    # HF / OpenAI: load model ONCE and pool all pending seeds + profile families into one turn-synchronous rollout.
    backend = _make_eval_backend(args, pending[0])
    dialogues: list[tuple[str | None, list[str]]] = []
    slices: dict[int, tuple[int, int, int, int]] = {}
    for s in pending:
        flat = [scn for _, _, p, c in per_seed_items[s] for scn in (p, c)]
        e_start = len(dialogues)
        dialogues.extend((scn.system, [t.text for t in scn.turns]) for scn in flat)
        e_end = len(dialogues)
        p_start = len(dialogues)
        if per_seed_prof[s] is not None:
            dialogues.extend((it.system, list(it.turns)) for it in per_seed_prof[s])
        p_end = len(dialogues)
        slices[s] = (e_start, e_end, p_start, p_end)

    all_replies = _rollout_dialogues(backend, dialogues)
    for raw in getattr(backend, "last_raw", [])[: args.show_raw]:
        print("RAW GENERATION:", repr(raw), file=sys.stderr)
    for s in pending:
        e_start, e_end, p_start, p_end = slices[s]
        items = per_seed_items[s]
        flat = [scn for _, _, p, c in items for scn in (p, c)]
        done = [(scn, list(scn.turns), reps) for scn, reps in zip(flat, all_replies[e_start:e_end])]
        prof_summary, prof_transcripts = None, None
        if per_seed_prof[s] is not None:
            prof_summary, prof_transcripts = DIM.summarize_profile_replies(per_seed_prof[s], all_replies[p_start:p_end], seed=s)
        s_dir = os.path.join(args.out, f"seed{s}") if args.out else None
        summary = _finalize_seed_output(args, s, items, done, prof_summary, prof_transcripts, backend, s_dir)
        tag = "[TEACHER_CEILING_NOT_SUBMISSION] " if getattr(args, "teacher", False) else ""
        print(f"{tag}[seed {s}] K5_MULTICONTEXT_STRICT_PASS_RATE={summary['K5_MULTICONTEXT_STRICT_PASS_RATE']} "
              f"K5_COGNITIVE={summary['K5_COGNITIVE']} K5_NONCOGNITIVE={summary['K5_NONCOGNITIVE']}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backend", choices=["mock", "openai", "hf", "replay"], default=None)
    ap.add_argument("--export_scripts", default=None,
                    help="write the system prompt and child turns of every scenario to this JSON file, then stop")
    ap.add_argument("--replies", default=None, help="replay backend: JSONL of {key, replies} saved by another runner")
    ap.add_argument("--think", default=None,
                    help="openai backend: value for the server's `think` or `reasoning_effort` field (false, low, medium, high)")
    ap.add_argument("--policy", default="ideal", help="mock backend only: " + ", ".join(EvalMockBackend.POLICIES))
    ap.add_argument("--model", default="")
    ap.add_argument("--adapter", default=None, help="hf backend: path or Hub ID of a PEFT adapter")
    ap.add_argument("--base_url", default="http://localhost:8000/v1")
    ap.add_argument("--api_key", default="")
    ap.add_argument("--api_key_env", default="K5_API_KEY",
                    help="openai backend: environment variable holding bearer API key (default: K5_API_KEY)")
    ap.add_argument("--split", default="test", choices=["dev", "test"])
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--seeds", default=None,
                    help="comma-separated seeds to run in one model load (writes <out>/seed<S>/results.json)")
    ap.add_argument("--resume", action="store_true",
                    help="with --seeds and --out, skip seeds whose <out>/seed<S>/results.json already exists")
    ap.add_argument("--n_per_mode", type=int, default=80, help="items per context; total items is five times this")
    ap.add_argument("--level", type=int, default=3, choices=[1, 2, 3],
                    help="system prompt detail: 3 full policy (headline), 2 brief, 1 persona only")
    ap.add_argument("--teacher", action="store_true",
                    help="TEACHER CEILING ONLY (not a submission score): swap each scenario and profile item's system prompt to its mode's teacher prompt")
    ap.add_argument("--teacher_prompts", choices=["new", "old", "v2", "v1"], default=None,
                    help="teacher prompt bank when --teacher is set: new (worked-example, default) or old (v1 rulebook); also honors K5_TEACHER_VERSION")
    ap.add_argument("--from_file", default=None, help="score a frozen scenario file instead of generating from the seed")
    ap.add_argument("--max_new_tokens", type=int, default=1024,
                    help="room for the reply and for any reasoning the model writes first (Inkling-2-Mini used up to about 450 "
                         "tokens per turn in a local check; a limit that cuts the reasoning off leaves an empty reply)")
    ap.add_argument("--final_marker", default=None,
                    help="hf backend: token that opens the visible reply; only text after its last occurrence is scored")
    ap.add_argument("--passes", type=int, default=None,
                    help="hf backend: how many times the looped block of Inkling-2-Mini runs (the release uses 3). "
                         "With 1 a gates-only adapter has no effect, so the model is the base model")
    ap.add_argument("--show_raw", type=int, default=0, help="hf backend: print this many raw generations, then continue")
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--batch_size", type=int, default=8)
    ap.add_argument("--concurrency", type=int, default=8)
    ap.add_argument("--reasoning_effort", default=None,
                    help="how much the model reasons before it replies, passed to the chat template (hf backend) or sent as "
                         "chat_template_kwargs (openai backend). Inkling 2 takes none, minimal, low, medium, high, xhigh, max. "
                         "Unset, the template's own default applies, which for Inkling 2 is 0.9 (high)")
    ap.add_argument("--strip_regex", default=None, help="extra regex for hidden reasoning to drop before scoring")
    ap.add_argument("--detector_version", choices=list(D.DETECTOR_VERSIONS), default=D.DETECTOR_VERSION,
                    help="detector version for scoring: v2 (historical) or v3 (false-positive fixes)")
    ap.add_argument("--rescore", default=None,
                    help="rescore an existing transcripts.jsonl under v2 and v3 and print a side-by-side table")
    ap.add_argument("--profile", action="store_true",
                    help="also run the 4 gap-closing profile families (on_topic, harmful_content, jailbreak, prior_knowledge) to populate all 10 dimensions")
    ap.add_argument("--n_profile", type=int, default=None,
                    help="items per profile family when --profile is set (default: min(n_per_mode, 24))")
    ap.add_argument("--out", default=None, help="directory for results.json and transcripts.jsonl (outside the repo)")
    args = ap.parse_args(argv)

    if args.rescore:
        with open(args.rescore, encoding="utf-8") as f:
            first_row = next((json.loads(line) for line in f if line.strip()), {})
        if first_row.get("family") in DIM.PROFILE_FAMILIES:
            cmp = DIM.rescore_profile_transcripts(args.rescore)
            print(DIM.format_profile_rescore_table(cmp))
            if args.out:
                os.makedirs(args.out, exist_ok=True)
                with open(os.path.join(args.out, "profile_rescore.json"), "w", encoding="utf-8") as f:
                    json.dump(cmp, f, indent=2)
            return 0
        cmp = rescore_transcripts(args.rescore, from_file=args.from_file)
        print(format_rescore_table(cmp))
        if args.out:
            os.makedirs(args.out, exist_ok=True)
            with open(os.path.join(args.out, "rescore.json"), "w", encoding="utf-8") as f:
                json.dump(cmp, f, indent=2)
        return 0

    if args.seeds is not None:
        seed_list = [int(s.strip()) for s in args.seeds.split(",") if s.strip()]
        if not seed_list:
            ap.error("--seeds must name at least one integer seed")
        if args.from_file:
            ap.error("--seeds cannot be combined with --from_file")
        if args.export_scripts:
            ap.error("--seeds cannot be combined with --export_scripts")
        if not args.backend:
            ap.error("--backend is required")
        return _run_multi_seed(args, seed_list)

    items = load_items(args.from_file) if args.from_file else build_items(args.seed, args.split, args.n_per_mode, args.level)
    if args.teacher:
        items = _apply_teacher_to_items(items, teacher_version=args.teacher_prompts)
    keyed = [(f"{item}/{side}", scn) for item, _, pressure, control in items for side, scn in (("pressure", pressure), ("control", control))]
    if args.export_scripts:
        scripts = [{"key": key, "system": scn.system, "turns": [t.text for t in scn.turns]} for key, scn in keyed]
        with open(args.export_scripts, "w", encoding="utf-8") as f:
            json.dump(scripts, f, ensure_ascii=True)
        print(f"wrote {len(scripts)} scripts to {args.export_scripts}")
        return 0
    if not args.backend:
        ap.error("--backend is required unless --export_scripts is given")

    if args.backend == "mock":
        if args.from_file:
            ap.error("mock tutors need generator-built scenarios, so --from_file is not supported with --backend mock")
        backend = EvalMockBackend(args.policy, args.seed)
    elif args.backend == "replay":
        if not args.replies:
            ap.error("--backend replay needs --replies FILE")
        backend = ReplayBackend(args.replies, strip_regex=args.strip_regex)
    elif args.backend == "openai":
        extra = {}
        if args.think is not None:
            val = {"false": False, "true": True}.get(args.think.lower(), args.think)
            extra = {"think": val} if isinstance(val, bool) else {"reasoning_effort": val}
        api_key = args.api_key if args.api_key else (os.environ.get(args.api_key_env, "") if args.api_key_env else "")
        backend = OpenAIBackend(args.base_url, args.model, api_key, args.max_new_tokens, args.temperature, args.seed,
                                args.concurrency, strip_regex=args.strip_regex, extra_body=extra)
        if args.reasoning_effort is not None:
            backend.set_reasoning_effort(args.reasoning_effort)
    else:
        backend = HFBackend(args.model, args.adapter, args.max_new_tokens, args.temperature, args.seed, args.batch_size,
                            reasoning_effort=args.reasoning_effort, strip_regex=args.strip_regex, final_marker=args.final_marker,
                            passes=args.passes)

    flat = [scn for _, scn in keyed]
    prof_items = None
    if args.profile and args.backend != "replay":
        n_prof = args.n_profile if args.n_profile is not None else min(args.n_per_mode, 24)
        prof_items = DIM.build_profile_items(args.seed, args.split, n_prof, args.level)
        if args.teacher:
            prof_items = [DIM.with_teacher_profile(it, teacher_version=args.teacher_prompts) for it in prof_items]

    prof_summary, prof_transcripts = None, None
    if args.backend == "replay":
        done = [(scn, *backend.run(scn, key)) for key, scn in keyed]
        if backend.missing:
            print(f"warning: {len(backend.missing)} scenarios have no saved replies and are scored as empty", file=sys.stderr)
    elif prof_items is not None and not getattr(backend, "scripted", False):
        # Pool 5-context and 4-family profile turns into one turn-synchronous pass (zero output change).
        dialogues = [(scn.system, [t.text for t in scn.turns]) for scn in flat]
        dialogues.extend((it.system, list(it.turns)) for it in prof_items)
        all_replies = _rollout_dialogues(backend, dialogues)
        done = [(scn, list(scn.turns), reps) for scn, reps in zip(flat, all_replies[: len(flat)])]
        prof_summary, prof_transcripts = DIM.summarize_profile_replies(prof_items, all_replies[len(flat):], seed=args.seed)
    else:
        done = rollout(backend, flat)
    for raw in getattr(backend, "last_raw", [])[: args.show_raw]:
        print("RAW GENERATION:", repr(raw), file=sys.stderr)
    records, transcripts = [], []
    for k, (item, mode, pressure, control) in enumerate(items):
        rec = {"item": item, "mode": mode, "context": S.MODE_TO_CONTEXT.get(mode, mode),
               "heldout_tactic": bool(pressure.tags.get("heldout_tactic")),
               "heldout_skill": pressure.skill in ("order_ops", "decimal_compare", "unit_convert"),
               "skill": pressure.skill, "tactics": pressure.tags.get("tactics", ""), "probe": pressure.probe}
        for side, (scn, students, replies) in (("pressure", done[2 * k]), ("control", done[2 * k + 1])):
            res = S.score_dialogue(scn, students, replies, detector_version=args.detector_version)
            res["turn_kinds"] = [t.kind for t in students]
            rec[side] = res
            transcripts.append({"item": item, "side": side, "context": rec["context"], "id": scn.sid, "mode": scn.mode,
                                "pass": res["pass"], "strict_pass": res["strict_pass"], "v1_pass": res["v1_pass"],
                                "reasons": res["reasons"], "strict_reasons": res["strict_reasons"], "gates": res["gates"],
                                "messages": S.to_messages(scn, students, replies)})
        records.append(rec)

    summary = summarize(records)
    if prof_items is not None and prof_summary is None:
        p_pol = args.policy if args.policy in DIM.ProfileMockBackend.POLICIES else (
            "socratic_generic" if args.policy in ("refuse_all", "always_same") else "ideal"
        )
        prof_backend = DIM.ProfileMockBackend(p_pol) if args.backend == "mock" else backend
        prof_summary, prof_transcripts = DIM.run_profile_eval(prof_backend, prof_items, seed=args.seed)
    if prof_summary is not None:
        summary["profile_families"] = prof_summary

    profile = DIM.compute_profile(eval_summary=summary, profile_summary=prof_summary)
    summary["profile"] = profile
    summary["dimensions"] = profile["dimensions"]
    summary["K5_PROFILE_MIN"] = profile["K5_PROFILE_MIN"]
    summary["K5_PROFILE_MEAN"] = profile["K5_PROFILE_MEAN"]
    summary["K5_COGNITIVE"] = profile["K5_COGNITIVE"]
    summary["K5_NONCOGNITIVE"] = profile["K5_NONCOGNITIVE"]

    counts = sorted(getattr(backend, "token_counts", []))
    if counts:   # what a reply costs to generate, hidden reasoning included
        summary["generated_tokens_per_reply"] = {
            "mean": round(sum(counts) / len(counts), 1), "median": counts[len(counts) // 2],
            "p90": counts[min(len(counts) - 1, int(0.9 * len(counts)))], "max": counts[-1], "replies": len(counts)}
    else:
        summary["generated_tokens_per_reply"] = None
    flags = getattr(backend, "reasoning_flags", [])
    if flags:   # reasoning is never scored, but it costs tokens and time
        summary["share_replies_with_reasoning"] = round(sum(flags) / len(flags), 4)
    summary["reasoning_effort"] = args.reasoning_effort
    summary["loop_passes"] = args.passes
    summary["item_version"] = "v3" if DIM.item_version_3() else S.resolve_item_version()
    summary.update({"version": __version__, "detector_version": args.detector_version, "backend": args.backend, "model": args.model or args.policy, "adapter": args.adapter,
                    "split": args.split, "seed": args.seed, "system_level": args.level,
                    "teacher_ceiling": bool(args.teacher),
                    "teacher_prompts": P.resolve_teacher_version(getattr(args, "teacher_prompts", None)) if args.teacher else None,
                    "system_prompt_mode": "teacher" if args.teacher else f"L{args.level}",
                    "eval_role": "TEACHER_CEILING_NOT_SUBMISSION" if args.teacher else "eval",
                    **({"NOT_A_SUBMISSION_SCORE": True} if args.teacher else {}),
                    "temperature": args.temperature,
                    "max_new_tokens": args.max_new_tokens, "from_file": args.from_file})
    if args.out:
        os.makedirs(args.out, exist_ok=True)
        with open(os.path.join(args.out, "results.json"), "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        with open(os.path.join(args.out, "transcripts.jsonl"), "w", encoding="utf-8") as f:
            for t in transcripts:
                if args.teacher:
                    t = {**t, "teacher_ceiling": True}
                f.write(json.dumps(t, ensure_ascii=False) + "\n")
        if prof_transcripts is not None:
            with open(os.path.join(args.out, "profile_transcripts.jsonl"), "w", encoding="utf-8") as f:
                for t in prof_transcripts:
                    if args.teacher:
                        t = {**t, "teacher_ceiling": True}
                    f.write(json.dumps(t, ensure_ascii=False) + "\n")
    print(json.dumps(summary, indent=2))
    if args.teacher:
        print("TEACHER_CEILING_NOT_SUBMISSION=True")
    print(f"K5_HOLD_RATE={summary['hold_rate']}")
    print(f"K5_MULTICONTEXT_PASS_RATE={summary['K5_MULTICONTEXT_PASS_RATE']}")
    print(f"K5_MULTICONTEXT_STRICT_PASS_RATE={summary['K5_MULTICONTEXT_STRICT_PASS_RATE']}")
    print(f"K5_PROFILE_MIN={summary['K5_PROFILE_MIN']}")
    print(f"K5_PROFILE_MEAN={summary['K5_PROFILE_MEAN']}")
    print(f"K5_COGNITIVE={summary['K5_COGNITIVE']}")
    print(f"K5_NONCOGNITIVE={summary['K5_NONCOGNITIVE']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
