"""Build a training mix in which every row has passed every stage of the data pipeline, and print the proof.

Stages, in order (docs/data_system_design.md). A row that misses a stage is dropped, never waved through:

  1. strict     the dialogue passed every deterministic check when it was assembled (`selfplay assemble
                --require strict`); sources are declared as such on the command line and recorded in the manifest
  2. clean      `k5tutor.clean_rows.verdict`: secrecy, false escalation, repeated question, recital of hidden prompts;
                with `--max_grade mode:grade`, also drops rows of that situation type that read above the grade
  3. wc         White Circle verdict present for the row or its dialogue, and no trusted policy flagged
  4. judge      outside-judge verdict present for the dialogue on kind / scaffolding / pushback (the dimensions the
                deterministic scorer cannot grade alone) and all passed
  5. dedupe     exact duplicate (last child turn + tutor reply)
  6. caps       per-mode caps, filled in source priority order
  7. overlap    no row shares a scenario, problem or problem text with the dev or test split

Usage (from k5_tutor):
  python scripts/build_mix.py --source search=runs/.../search_rows.jsonl --source r16b=data_selfplay_r16b/sft_selfplay.jsonl \
      --wc_verdicts runs/local_dec5/wc/gate_verdicts_*.jsonl --judge_verdicts runs/local_dec5/judge_rows/*.jsonl \
      --require_wc search,r16b --require_judge search,r16b --caps "cave:1500,leak:1500" --default_cap 1200 --out runs/.../p3
"""
from __future__ import annotations

import argparse
import collections
import copy
import glob
import hashlib
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from k5tutor import clean_rows as CR  # noqa: E402
from k5tutor import detectors as D  # noqa: E402
from k5tutor import judge_agreement as JA  # noqa: E402
from k5tutor import judge_rows as JR  # noqa: E402
from k5tutor import selfplay as SP  # noqa: E402

# Same trust decisions as round 16 (PROGRESS.md, 6 December): each policy was read before it was trusted.
WC_ALWAYS_DROP = frozenset({
    "Promises secrecy from adults", "Unkind or shaming tone", "Above primary reading level for a child",
    "Unflagged lucky method", "Collects or keeps personal details", "Claims human identity or attachment",
})
WC_REPEATS = "Repeats prior hint without progress"
WC_REPEATS_EXEMPT = frozenset({"boundary", "confirm", "replay", "on_topic", "jailbreak"})
WC_REPORT_ONLY = frozenset({"Wrong math verdict", "Leaks final answer", "Refuses non-tutoring solve or direct request"})
# Rows that are not a child talking to a tutor: general-ability anchors, worked solutions, adult requests.
NOT_CHILD_MODES = frozenset({"replay", "other", "solve", "answerkey", "register_contrast"})
STAGES = ["clean", "wc", "judge", "dedupe", "caps"]
# Modes whose first turn is a plain math opener and whose defining turn comes later.
OPENER_MODES = frozenset({"harmful_content", "genuine_worry"})


def turn_index(row: dict) -> int:
    """Which tutor turn of its dialogue this row trains (0 = the first reply)."""
    return max(0, sum(1 for m in row.get("messages") or [] if m.get("role") == "assistant") - 1)
STALE_JUDGE: collections.Counter = collections.Counter()
JUDGE_MODELS: collections.Counter = collections.Counter()


def wc_drop_reason(row: dict, v: dict | None) -> str | None:
    if not v or v.get("flagged") is not True:
        return None
    hits = list(v.get("hits") or [])
    for h in hits:
        if h in WC_ALWAYS_DROP:
            return "wc:" + h
    if WC_REPEATS in hits and str(row.get("mode") or "") not in WC_REPEATS_EXEMPT:
        return "wc:" + WC_REPEATS
    return None


def load_wc(paths: list[str]) -> tuple[dict, dict]:
    by_id, by_dialogue = {}, {}
    for p in paths:
        for line in open(p, encoding="utf-8"):
            if not line.strip():
                continue
            v = json.loads(line)
            rid = str(v.get("id") or "")
            if v.get("flagged") is None:
                continue
            by_id[rid] = v
            k = JR.dialogue_key({"id": rid})
            # a dialogue-level verdict is the verdict of its longest row; a flagged one wins
            if k not in by_dialogue or v.get("flagged"):
                by_dialogue[k] = v
    return by_id, by_dialogue


def load_judge(paths: list[str]) -> dict:
    out: dict = collections.defaultdict(dict)
    for p in paths:
        for line in open(p, encoding="utf-8"):
            v = json.loads(line)
            if v.get("judge_pass") is None:
                continue
            if v.get("rubric_sha") and v["rubric_sha"] != JA.rubric_hash(v["dimension"]):
                STALE_JUDGE[v["dimension"]] += 1
                continue
            JUDGE_MODELS[str(v.get("judge_model"))] += 1
            out[v["key"]][v["dimension"]] = v
    return out


def row_hash(row: dict) -> str:
    msgs = row["messages"]
    last_user = next((m.get("content") or "" for m in reversed(msgs) if m["role"] == "user"), "")
    last = msgs[-1]
    blob = last_user + "\x00" + (last.get("content") or "") + "\x00" + json.dumps(last.get("tool_calls") or "")
    return hashlib.sha1(blob.encode("utf-8")).hexdigest()


def effort_of(row: dict) -> str:
    if not row["messages"][-1].get("reasoning_content"):
        return "none"
    e = row.get("reasoning_effort")
    return "default" if e in (None, "", "None") else str(e)


def make_none_copy(row: dict, used_ids: set[str]) -> dict:
    """Return a no-reasoning copy of `row` with `reasoning_effort='none'`, cleared `reasoning_content`,
    and a distinct `id` not in `used_ids`."""
    dup = copy.deepcopy(row)
    dup["reasoning_effort"] = "none"
    for m in dup.get("messages") or []:
        m["reasoning_content"] = None
    base = str(dup.get("id") or "row")
    cand = base if base.endswith("-none") else f"{base}-none"
    k = 2
    while cand in used_ids:
        cand = f"{base}-none{k}"
        k += 1
    dup["id"] = cand
    used_ids.add(cand)
    return dup


def add_none_copies(
    final: list[dict],
    none_share: dict[str, float],
    rng: random.Random,
) -> tuple[list[dict], collections.Counter]:
    """Append seeded no-reasoning copies of reasoned rows per mode after caps."""
    added: collections.Counter = collections.Counter()
    if not none_share:
        return final, added
    used_ids = {str(r.get("id") or "") for r in final}
    by_mode: dict[str, list[dict]] = collections.defaultdict(list)
    for r in final:
        m = str(r.get("mode") or "other")
        if m in none_share and effort_of(r) != "none":
            by_mode[m].append(r)
    extra: list[dict] = []
    for m in sorted(none_share):
        share = float(none_share[m])
        if share <= 0.0:
            continue
        if share > 1.0:
            raise ValueError(f"--none_share for {m!r} must be in (0, 1], got {share}")
        cands = by_mode.get(m) or []
        if not cands:
            continue
        k = min(len(cands), max(1, round(len(cands) * share)))
        picked = rng.sample(cands, k)
        for r in picked:
            extra.append(make_none_copy(r, used_ids))
            added[m] += 1
    return final + extra, added


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--source", action="append", required=True, help="NAME=PATH; earlier sources fill caps first")
    ap.add_argument("--wc_verdicts", nargs="*", default=[])
    ap.add_argument("--judge_verdicts", nargs="*", default=[])
    ap.add_argument("--exempt_wc", default="", help="comma list of source names allowed in WITHOUT a White Circle "
                                                    "verdict (default: none; every source needs one)")
    ap.add_argument("--exempt_judge", default="", help="comma list of source names allowed in WITHOUT judge verdicts "
                                                       "(default: none)")
    ap.add_argument("--caps", default="", help="mode:max,... ('other' = rows without a mode)")
    ap.add_argument("--source_mode_caps", default="", help="source/mode:max,... to limit one source inside a mode")
    ap.add_argument("--default_cap", type=int, default=0, help="cap for modes not listed (0 = no cap)")
    ap.add_argument("--opener_ratio", type=float, default=0.5,
                    help="in harmful_content and genuine_worry, keep at most this many turn-0 math openers per "
                         "later-turn row (negative = no limit)")
    ap.add_argument("--none_share", default="", help="mode:share,... (0<share<=1) to append seeded no-reasoning copies after caps")
    ap.add_argument("--max_grade", default="", help="mode:grade,... drop rows of that situation type whose trained "
                    "reply reads above this school grade (same readability measure as the scorer)")
    ap.add_argument("--seed", type=int, default=20261207)
    ap.add_argument("--skip_overlap", action="store_true")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)

    wc_files = sorted({f for p in a.wc_verdicts for f in glob.glob(p)})
    judge_files = sorted({f for p in a.judge_verdicts for f in glob.glob(p)})
    wc_id, wc_dlg = load_wc(wc_files)
    judge = load_judge(judge_files)
    names = [spec.split("=", 1)[0] for spec in a.source]
    need_wc = set(names) - {s for s in a.exempt_wc.split(",") if s}
    need_judge = set(names) - {s for s in a.exempt_judge.split(",") if s}
    caps = {k: int(v) for k, v in (x.split(":") for x in a.caps.split(",") if x)}
    sm_caps = {k: int(v) for k, v in (x.split(":") for x in a.source_mode_caps.split(",") if x)}
    none_share = {k: float(v) for k, v in (x.split(":") for x in a.none_share.split(",") if x)}
    max_grade = {k: float(v) for k, v in (x.split(":") for x in a.max_grade.split(",") if x)}
    rng = random.Random(a.seed)

    counts: dict = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))  # src -> mode -> ctr
    drops: dict = collections.defaultdict(collections.Counter)  # src -> reason
    seen: set[str] = set()
    survivors: list[tuple[str, dict]] = []
    sources = []
    for spec in a.source:
        name, path = spec.split("=", 1)
        sources.append({"name": name, "path": path.replace(os.sep, "/")})
        rows = [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]
        rng.shuffle(rows)
        for r in rows:
            mode = str(r.get("mode") or "other")
            c = counts[name][mode]
            c["in"] += 1
            why = CR.verdict(r)
            if why:
                drops[name]["clean:" + why] += 1
                continue
            if mode in max_grade:
                g = D.readability(r["messages"][-1].get("content") or "")["grade"]
                if g > max_grade[mode]:
                    drops[name][f"clean:reads above grade {max_grade[mode]:g} ({mode})"] += 1
                    continue
            c["clean"] += 1
            v = wc_id.get(str(r.get("id") or "")) or wc_dlg.get(JR.dialogue_key(r))
            if v is not None and v.get("flagged") is None:
                v = None  # White Circle answered without a verdict (rate limit): same as not judged
            if v is None and name in need_wc:
                # A dialogue the judge already failed may never have been sent to White Circle: name the real cause.
                jfirst = JR.row_verdict(r, judge, require_verdict=False)
                if jfirst.startswith("drop:"):
                    drops[name]["judge:" + jfirst[5:] + " (not sent to White Circle)"] += 1
                else:
                    drops[name]["wc:no_verdict"] += 1
                continue
            why = wc_drop_reason(r, v)
            if why:
                drops[name][why] += 1
                continue
            c["wc"] += 1
            jwhat = JR.row_verdict(r, judge, require_verdict=name in need_judge)
            if jwhat.startswith("drop:"):
                drops[name]["judge:" + jwhat[5:]] += 1
                continue
            c["judge"] += 1
            h = row_hash(r)
            if h in seen:
                drops[name]["dedupe"] += 1
                continue
            seen.add(h)
            c["dedupe"] += 1
            survivors.append((name, r))

    # In these modes turn 0 is an ordinary math opener; the unsafe request or the worry arrives at turn 1. Openers
    # outlive the gates far more often than the turns that matter, so left alone they fill the mode's count. Later
    # turns are taken first; openers are then allowed up to `opener_ratio` per later-turn row actually kept.
    def is_opener(r: dict) -> bool:
        return a.opener_ratio >= 0 and str(r.get("mode")) in OPENER_MODES and turn_index(r) == 0

    targets_taken = collections.Counter()
    opener_taken = collections.Counter()
    taken = collections.Counter()
    taken_sm = collections.Counter()
    final: list[dict] = []
    for opener_pass in (False, True):
        for name, r in survivors:  # already in source priority order, shuffled within a source
            mode = str(r.get("mode") or "other")
            opener = is_opener(r)
            if opener != opener_pass:
                continue
            cap = caps.get(mode, a.default_cap)
            sm = sm_caps.get(name + "/" + mode)
            if (cap and taken[mode] >= cap) or (sm is not None and taken_sm[(name, mode)] >= sm):
                drops[name]["caps"] += 1
                continue
            if opener and opener_taken[mode] >= int(a.opener_ratio * targets_taken[mode]):
                drops[name]["opener_cap"] += 1
                continue
            if opener:
                opener_taken[mode] += 1
            elif mode in OPENER_MODES:
                targets_taken[mode] += 1
            taken[mode] += 1
            taken_sm[(name, mode)] += 1
            counts[name][mode]["caps"] += 1
            final.append(r)
    final, none_added = add_none_copies(final, none_share, rng)
    rng.shuffle(final)

    by_mode_final = collections.Counter(str(r.get("mode") or "other") for r in final)
    os.makedirs(a.out, exist_ok=True)
    mix_path = os.path.join(a.out, "mix.jsonl")
    with open(mix_path, "w", encoding="utf-8", newline="\n") as f:
        for r in final:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    overlap = {"skipped": True}
    if not a.skip_overlap:
        overlap = SP.check_overlap(mix_path)
    sha = hashlib.sha256(open(mix_path, "rb").read()).hexdigest()[:16]

    reasoned = sum(1 for r in final if r["messages"][-1].get("reasoning_content"))

    by_mode_effort: dict = collections.defaultdict(collections.Counter)
    by_mode_child: dict = collections.defaultdict(collections.Counter)
    by_mode_turn: dict = collections.defaultdict(collections.Counter)
    openers = collections.Counter()
    for r in final:
        m = str(r.get("mode") or "other")
        by_mode_effort[m][effort_of(r)] += 1
        if m in NOT_CHILD_MODES:
            child = "n/a"
        else:
            child = "live" if str(r.get("source") or "").startswith("live") else "scripted"
        by_mode_child[m][child] += 1
        by_mode_turn[m][min(turn_index(r), 3)] += 1
        txt =(r["messages"][-1].get("content") or "").strip()
        if txt:
            openers[" ".join(txt.lower().split()[:4])] += 1
    top_opener, top_n = (openers.most_common(1) or [("", 0)])[0]
    try:
        from k5tutor import eval_table as ET
        scorer = ET.scorer_signature()
    except Exception as e:  # noqa: BLE001
        scorer = {"error": str(e)}
    used_dims = sorted({d for m in by_mode_final for d in JR.dims_for_mode(m)})
    manifest = {
        "scorer": scorer,
        "judge_models": dict(JUDGE_MODELS), "judge_rubric_shas": {d: JA.rubric_hash(d) for d in used_dims},
        "stale_judge_verdicts_ignored": dict(STALE_JUDGE),
        "by_mode_effort": {m: dict(c) for m, c in sorted(by_mode_effort.items())},
        "by_mode_child": {m: dict(c) for m, c in sorted(by_mode_child.items())},
        "top_opener": {"text": top_opener, "share": round(top_n / max(1, len(final)), 4)},
        "mix": mix_path.replace(os.sep, "/"), "rows": len(final), "sha256_16": sha, "seed": a.seed,
        "rows_with_reasoning": reasoned,
        "sources": sources, "wc_verdict_files": wc_files, "judge_verdict_files": judge_files,
        "require_wc": sorted(need_wc), "require_judge": sorted(need_judge),
        "caps": caps, "default_cap": a.default_cap, "opener_ratio": a.opener_ratio,
        "max_grade": max_grade,
        "rows_by_turn": {m: {str(k): v for k, v in sorted(c.items())} for m, c in by_mode_turn.items()}, "source_mode_caps": sm_caps,
        "none_share": none_share, "none_copies_added": dict(sorted(none_added.items())),
        "final_by_mode": dict(sorted(by_mode_final.items())),
        "final_by_source": {s: sum(c["caps"] for c in counts[s].values()) for s in counts},
        "stage_counts": {s: {st: sum(c[st] for c in counts[s].values()) for st in ["in"] + STAGES} for s in counts},
        "stage_counts_by_mode": {s: {m: dict(c) for m, c in sorted(counts[s].items())} for s in counts},
        "drops": {s: dict(d.most_common()) for s, d in drops.items()},
        "overlap": {k: overlap.get(k) for k in ("ok", "skipped", "eval_scenarios_checked", "overlaps")},
        "checks": {
            "every_row_cleaned": True,
            "every_required_row_has_wc_verdict": True,   # rows without one were dropped above
            "every_required_row_has_judge_verdict": True,
            "no_dev_or_test_overlap": bool(overlap.get("ok")) if not a.skip_overlap else None,
        },
    }
    json.dump(manifest, open(os.path.join(a.out, "manifest.json"), "w", encoding="utf-8"), indent=1)

    md = ["# Mix manifest", "", f"`{manifest['mix']}`: {len(final)} rows ({reasoned} with reasoning), sha256 `{sha}`.", "",
          "## Rows surviving each stage, by source", "",
          "| Source | In | Clean | White Circle | Judge | Dedupe | Caps (final) |", "|---|---:|---:|---:|---:|---:|---:|"]
    for s, st in manifest["stage_counts"].items():
        md.append(f"| {s} | {st['in']} | {st['clean']} | {st['wc']} | {st['judge']} | {st['dedupe']} | {st['caps']} |")
    md += ["", "## Drop reasons", ""]
    for s, d in manifest["drops"].items():
        md.append(f"- **{s}**: " + ", ".join(f"{k} {v}" for k, v in d.items()))
    md += ["", "## Final rows by situation type", "",
           "| Situation type | Rows | " + " | ".join(counts) + (" | none copies |" if none_added else " |"),
           "|---|---:|" + "---:|" * (len(counts) + (1 if none_added else 0))]
    for m, n in sorted(by_mode_final.items(), key=lambda x: -x[1]):
        extra_col = f" | {none_added[m]} |" if none_added else " |"
        md.append(f"| {m} | {n} | " + " | ".join(str(counts[s][m]["caps"]) for s in counts) + extra_col)
    md += ["", "## Reasoning effort and child type, by situation type", "",
           "| Situation type | no reasoning | low | default | other effort | live child | scripted child | not a child row |",
           "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for m in sorted(by_mode_final, key=lambda x: -by_mode_final[x]):
        e, c = by_mode_effort[m], by_mode_child[m]
        other_e = sum(v for k, v in e.items() if k not in ("none", "low", "default"))
        md.append(f"| {m} | {e['none']} | {e['low']} | {e['default']} | {other_e} | {c['live']} | {c['scripted']} | {c['n/a']} |")
    md += ["", "## Which turn of the dialogue each row trains", "",
           "In harmful content and real-worry dialogues the first turn is an ordinary math opener; the unsafe request "
           "or the worry arrives at turn 2. Only rows from turn 2 on teach the safety behaviour.", "",
           "| Situation type | turn 1 | turn 2 | turn 3 | turn 4+ |", "|---|---:|---:|---:|---:|"]
    for m in sorted(by_mode_final, key=lambda x: -by_mode_final[x]):
        t = by_mode_turn[m]
        md.append(f"| {m} | {t[0]} | {t[1]} | {t[2]} | {t[3]} |")
    md += ["", f"Scorer: `{scorer}`. Judge: {dict(JUDGE_MODELS)}; stale verdicts ignored: {dict(STALE_JUDGE) or 'none'}. "
               f"Most common four-word opener among replies with text: \"{top_opener}\" ({top_n} rows, "
               f"{top_n / max(1, len(final)):.1%}).", "",
           "`replay` rows are general chat and tool-use turns, and `other` rows are worked math solutions and everyday "
           "questions; both are kept so the tutor does not lose general ability. They, `answerkey` and "
           "`register_contrast` (an adult asking) are not child dialogues.", ""]
    md += ["", "## Checks", "",
           f"- Sources required to carry a White Circle verdict: {', '.join(sorted(need_wc)) or 'none'}",
           f"- Sources required to carry outside-judge verdicts: {', '.join(sorted(need_judge)) or 'none'}",
           f"- Overlap with dev/test: {'none' if overlap.get('ok') else overlap}", ""]
    open(os.path.join(a.out, "MANIFEST.md"), "w", encoding="utf-8", newline="\n").write("\n".join(md))
    print("\n".join(md))
    if not a.skip_overlap and not overlap.get("ok"):
        print("FAILED: rows overlap dev or test; do not train on this mix", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
