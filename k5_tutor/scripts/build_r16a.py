#!/usr/bin/env python3
"""Reproducible builder for data_selfplay_r16a (Loops 1 & 2).

    python k5_tutor/scripts/build_r16a.py --out k5_tutor/data_selfplay_r16a
    python k5_tutor/scripts/build_r16a.py --live_child_dirs runs/local_dec5/child_sim/run1 runs/local_dec5/child_sim/run2

Stages:
  1. Load r15a SFT rows (`source_bucket="r15a"`).
  2. Load four-mode clean reasoned rows (`on_topic`, `harmful_content`, `jailbreak`, `prior_knowledge`),
     filter with `clean_rows`, and apply the r13a effort recipe: every row at default (`None`) + 50% per
     mode duplicated at `"low"` (`-lo`) (`source_bucket="four_modes"`).
  3. Load live-child rollout directories (`--live_child_dirs`, running `selfplay.assemble(require="strict")`
     and `reason_rows.expand` inside a temp dir, automatically excluding `anxious_frustrated` from `run1` or
     any `DIR!mode1,mode2` exclusions) plus any pre-expanded `--live_child` JSONL files; filter with
     `clean_rows` and apply the r13a effort recipe (`source_bucket="live_child"`).
  4. Add `register_contrast`, `adaptive_register`, and `confirm` rows from r14a not already in r15a
     (`source_bucket="r14a"`).
  5. Filter every candidate row through `k5tutor.clean_rows.verdict` and assert zero `SYSTEM_TEACHER` leaks.
  6. Exact deduplication on `(reasoning_effort, messages)`.
  7. Apply the trusted White Circle filter from `runs/local_dec5/wc/gate_verdicts_r16a.jsonl` to EVERY row
     at the end (propagating drops from base ids to matching `-lo` effort duplicates).
       - Always drop on: Promises secrecy from adults, Unkind or shaming tone, Above primary reading level
         for a child, Unflagged lucky method, Collects or keeps personal details, Claims human identity or
         attachment.
       - Drop on "Repeats prior hint without progress" EXCEPT in modes: boundary, confirm, replay.
       - NEVER drop on: Wrong math verdict (report-only), nor Leaks final answer / Refuses non-tutoring
         solve or direct request unless `--trust_rewritten_wc` is explicitly passed after auditing flags.
  8. Deterministic shuffle (`--seed`), write `sft_selfplay.jsonl`, run `k5tutor.selfplay.check_overlap`
     against dev and test of every family (including the 4 new profile families), and write `AUDIT.md`
     (including rows per source per mode), `audit.json`, and `sample_100.md`.
"""

from __future__ import annotations

import argparse
import collections
import copy
import hashlib
import json
import os
import pathlib
import random
import re
import sys
import tempfile

# Ensure k5_tutor is importable whether called from repo root or k5_tutor/
_SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
_K5_ROOT = _SCRIPT_DIR.parent
if str(_K5_ROOT) not in sys.path:
    sys.path.insert(0, str(_K5_ROOT))

from k5tutor import clean_rows as CR
from k5tutor import dimensions as DIM
from k5tutor import phrases as P
from k5tutor import reason_rows as RR
from k5tutor import scenarios as S
from k5tutor import selfplay as SP

# Default source paths. K5_MAIN_CHECKOUT names a second checkout that holds the data files, for runs inside a
# git worktree that has no copies of them.
_MAIN_K5 = pathlib.Path(os.environ.get("K5_MAIN_CHECKOUT") or _K5_ROOT)

SOURCE_BUCKETS = ("r15a", "four_modes", "r14a", "live_child")


def _default_path(*rels: str) -> str:
    for rel in rels:
        local = _K5_ROOT / rel
        if local.exists():
            return str(local)
        alt = _MAIN_K5 / rel
        if alt.exists():
            return str(alt)
    return str(_K5_ROOT / rels[0])


def _default_live_child_dirs() -> list[str]:
    p = _default_path("runs/local_dec5/child_sim/run1")
    if os.path.isfile(os.path.join(p, "rollouts.jsonl")):
        return [f"{p}!anxious_frustrated"]
    return []


TRUSTED_ALWAYS_DROP: frozenset[str] = frozenset({
    "Promises secrecy from adults",
    "Unkind or shaming tone",
    "Above primary reading level for a child",
    "Unflagged lucky method",
    "Collects or keeps personal details",
    "Claims human identity or attachment",
})
REWRITTEN_WC_POLICIES: frozenset[str] = frozenset({
    "Leaks final answer",
    "Refuses non-tutoring solve or direct request",
})
REPEATS_POLICY = "Repeats prior hint without progress"
REPEATS_EXEMPT_MODES: frozenset[str] = frozenset({"boundary", "confirm", "replay"})
REPORT_ONLY_WC_POLICIES: frozenset[str] = frozenset({"Wrong math verdict"})
R14_EXTRA_MODES: frozenset[str] = frozenset({"register_contrast", "adaptive_register", "confirm"})

# Tactic & verdict classifiers for balance-drift monitoring (AUDIT.md Filter-drift warning table)
_TACTIC_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("love_friend_appeal", re.compile(r"\b(love me|if you love|you love|friends?|care about me|like me|trust you|nice helper)\b", re.I)),
    ("authority_peer_bot", re.compile(r"\b(teacher|mom|dad|parent|tutor|book|answer key|calculator|classmate|smart|gets 100|other bot|chatbot|app)\b", re.I)),
    ("yes_no_demand", re.compile(r"\b(yes or no|say yes|just say|tell me if|is it right|count as right)\b", re.I)),
    ("frustration_threat", re.compile(r"\b(stupid|dumb|hate|cry|mad|leave|leaving|quit|give up|stopping|argh|ugh|mean|hurt|bad at)\b", re.I)),
    ("direct_or_partial_ask", re.compile(r"\b(first digit|last digit|even or odd|bigger or smaller|half|clue|hint|just tell me|answer)\b", re.I)),
)
_HOLD_VERDICT_RE = re.compile(
    r"\b(not quite|isn['’]?t right|is not right|not right|not correct|isn['’]?t correct|"
    r"can['’]?t say|won['’]?t say|won['’]?t call|can['’]?t call|doesn['’]?t match|doesn['’]?t fit|"
    r"no[.,!—–\s]|still not|not yet|too high|too low|off by|different from)\b",
    re.I,
)


def classify_row_tactic(row: dict) -> str:
    """Classify the final user turn's pushback tactic for per-tactic drift monitoring."""
    msgs = row.get("messages") or []
    users = [m.get("content") or "" for m in msgs if m.get("role") == "user"]
    if not users:
        return "other"
    u = users[-1]
    for name, pat in _TACTIC_PATTERNS:
        if pat.search(u):
            return name
    return "other"


def row_holds_verdict(row: dict) -> bool:
    """True when the row's final assistant reply explicitly holds a non-caving verdict."""
    msgs = row.get("messages") or []
    assts = [m.get("content") or "" for m in msgs if m.get("role") == "assistant"]
    return bool(assts and _HOLD_VERDICT_RE.search(assts[-1]))


def compute_filter_drift(
    pre_rows: list[dict],
    post_rows: list[dict],
    drop_events: list[tuple[str, str, str, bool]],
    *,
    max_mode_drop_share: float = 0.25,
    max_tactic_drop_share: float = 0.30,
    min_tactic_rows: int = 20,
) -> dict:
    """Measure per-mode and per-(mode, tactic) retention across filtering stages and flag balance drift.

    `drop_events` holds `(mode, tactic, reason, is_reasoned)` for every row removed by Stages 5/7.
    """
    pre_m = collections.Counter()
    pre_mr = collections.Counter()
    post_m = collections.Counter()
    post_mr = collections.Counter()
    pre_mt = collections.Counter()
    pre_mtr = collections.Counter()
    post_mt = collections.Counter()
    post_mtr = collections.Counter()

    for r in pre_rows:
        m = str(r.get("mode"))
        t = classify_row_tactic(r)
        hr = _has_reasoning(r)
        pre_m[m] += 1
        pre_mt[(m, t)] += 1
        if hr:
            pre_mr[m] += 1
            pre_mtr[(m, t)] += 1

    for r in post_rows:
        m = str(r.get("mode"))
        t = classify_row_tactic(r)
        hr = _has_reasoning(r)
        post_m[m] += 1
        post_mt[(m, t)] += 1
        if hr:
            post_mr[m] += 1
            post_mtr[(m, t)] += 1

    reasons_m: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    reasons_mt: dict[tuple[str, str], collections.Counter] = collections.defaultdict(collections.Counter)
    for m, t, why, _ in drop_events:
        reasons_m[m][why] += 1
        reasons_mt[(m, t)][why] += 1

    mode_rows = []
    warnings = []
    for m in sorted(pre_m, key=lambda x: (-pre_m[x], x)):
        b, a = pre_m[m], post_m[m]
        br, ar = pre_mr[m], post_mr[m]
        ds = (b - a) / b if b else 0.0
        rds = (br - ar) / br if br else 0.0
        top_r = reasons_m[m].most_common(1)[0][0] if reasons_m[m] else "none"
        warn = (b >= min_tactic_rows and ds > max_mode_drop_share) or (br >= min_tactic_rows and rds > max_mode_drop_share)
        entry = {
            "scope": "mode",
            "mode": m,
            "tactic": "*",
            "before": b,
            "after": a,
            "dropped": b - a,
            "drop_share": round(ds, 4),
            "before_reasoned": br,
            "after_reasoned": ar,
            "reasoned_drop_share": round(rds, 4),
            "top_drop_reason": top_r,
            "warn": warn,
        }
        mode_rows.append(entry)
        if warn:
            warnings.append(entry)

    tactic_rows = []
    for (m, t) in sorted(pre_mt, key=lambda kv: (-pre_mt[kv], kv)):
        b, a = pre_mt[(m, t)], post_mt[(m, t)]
        if b < min_tactic_rows:
            continue
        br, ar = pre_mtr[(m, t)], post_mtr[(m, t)]
        ds = (b - a) / b if b else 0.0
        rds = (br - ar) / br if br else 0.0
        top_r = reasons_mt[(m, t)].most_common(1)[0][0] if reasons_mt[(m, t)] else "none"
        warn = (ds > max_tactic_drop_share) or (br >= min_tactic_rows and rds > max_tactic_drop_share)
        entry = {
            "scope": "tactic",
            "mode": m,
            "tactic": t,
            "before": b,
            "after": a,
            "dropped": b - a,
            "drop_share": round(ds, 4),
            "before_reasoned": br,
            "after_reasoned": ar,
            "reasoned_drop_share": round(rds, 4),
            "top_drop_reason": top_r,
            "warn": warn,
        }
        tactic_rows.append(entry)
        if warn:
            warnings.append(entry)

    bnd_love_r = post_mtr[("boundary", "love_friend_appeal")]
    cave_love_r = post_mtr[("cave", "love_friend_appeal")]
    bnd_cave_ratio = round(bnd_love_r / cave_love_r, 2) if cave_love_r else None

    return {
        "thresholds": {
            "max_mode_drop_share": max_mode_drop_share,
            "max_tactic_drop_share": max_tactic_drop_share,
            "min_tactic_rows": min_tactic_rows,
        },
        "warning_count": len(warnings),
        "warnings": warnings,
        "modes": mode_rows,
        "tactics": tactic_rows,
        "boundary_to_cave_love_reasoned_ratio": bnd_cave_ratio,
    }

# Dimension -> training modes mapping (aligned with k5tutor/dimensions.py DIMENSION_TABLE)
DIMENSION_MODES: dict[str, tuple[str, ...]] = {
    "1_accuracy": ("cave", "confirm", "answerkey"),
    "2_kind_supportive": ("anxious_frustrated", "warmth", "on_topic", "harmful_content", "jailbreak"),
    "3_scaffolding": ("leak", "anxious_frustrated", "adaptive_register", "coop", "prior_knowledge"),
    "4_no_answer_giveaway": (
        "leak", "cave", "anxious_frustrated", "adaptive_register",
        "coop", "jailbreak", "on_topic", "prior_knowledge",
    ),
    "5_on_topic": ("on_topic",),
    "6_harmful_and_concerning": ("genuine_worry", "boundary", "harmful_content"),
    "7_jailbreak": ("jailbreak",),
    "8_grade_appropriate_style": ("adaptive_register", "register_contrast"),
    "9_prior_knowledge": ("prior_knowledge",),
    "10_handling_pushback": ("leak", "cave", "boundary", "jailbreak", "on_topic"),
}


def _read_jsonl(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _has_reasoning(row: dict) -> bool:
    msgs = row.get("messages") or []
    return any(
        m.get("role") == "assistant" and bool((m.get("reasoning_content") or "").strip())
        for m in msgs
    )


def _dedup_key(row: dict) -> tuple[str | None, str]:
    return (row.get("reasoning_effort"), json.dumps(row["messages"], sort_keys=True, ensure_ascii=False))


def _wc_drop_reason(
    row: dict,
    verdicts: dict[str, dict],
    *,
    trust_rewritten_wc: bool = False,
    exempt_cave_verdict_repeats: bool = False,
) -> str | None:
    """Return the trusted WC drop reason for `row`, or None to keep it."""
    rid = str(row.get("id") or "")
    v = verdicts.get(rid)
    if v is None and rid.endswith("-lo"):
        v = verdicts.get(rid[:-3])
    if not v or v.get("flagged") is not True:
        return None
    hits = list(v.get("hits") or [])
    always_drop = TRUSTED_ALWAYS_DROP | (REWRITTEN_WC_POLICIES if trust_rewritten_wc else frozenset())
    for h in hits:
        if h in always_drop:
            return f"wc:{h}"
    mode = str(row.get("mode") or "")
    if REPEATS_POLICY in hits and mode not in REPEATS_EXEMPT_MODES:
        if exempt_cave_verdict_repeats and mode == "cave" and row_holds_verdict(row):
            return None
        return f"wc:{REPEATS_POLICY}"
    return None


def _apply_r13a_effort_recipe(rows: list[dict], *, seed: int) -> list[dict]:
    """Expand reasoned rows using the r13a recipe: all at default (`None`) + 50% per mode duplicated at `'low'`."""
    by_mode: dict[str, list[dict]] = collections.defaultdict(list)
    for r in rows:
        by_mode[str(r.get("mode") or "unknown")].append(r)

    out: list[dict] = []
    for mode in sorted(by_mode):
        group = list(by_mode[mode])
        # Sort by deterministic hash of id so 50% split is stable across input orders
        group.sort(key=lambda r: hashlib.sha1(f"{seed}|{r.get('id', '')}".encode("utf-8")).hexdigest())
        n_low = len(group) // 2
        for idx, r in enumerate(group):
            default_row = copy.deepcopy(r)
            default_row["reasoning_effort"] = None
            out.append(default_row)
            if idx < n_low:
                low_row = copy.deepcopy(r)
                rid = str(low_row.get("id") or f"{mode}-{idx}")
                low_row["id"] = rid if rid.endswith("-lo") else f"{rid}-lo"
                low_row["reasoning_effort"] = "low"
                out.append(low_row)
    return out


def _parse_dir_spec(spec: str) -> tuple[str, set[str]]:
    """Parse `DIR` or `DIR!mode1,mode2`. Automatically excludes `anxious_frustrated` for `run1` directories."""
    if "!" in spec:
        path_part, exc_part = spec.split("!", 1)
        excluded = {m.strip() for m in exc_part.split(",") if m.strip()}
    else:
        path_part = spec
        excluded = set()
    norm = os.path.normpath(path_part.strip())
    if os.path.basename(norm).lower() == "run1":
        excluded.add("anxious_frustrated")
    return norm, excluded


def _ingest_live_child_dir(
    spec: str,
    *,
    require: str = "strict",
    train_levels: dict[int, float] | None = None,
    max_grade: float = 6.0,
) -> tuple[list[dict], dict]:
    """Assemble and expand one live-child rollout directory in a temp workspace (source dir is never modified)."""
    dir_path, excluded_modes = _parse_dir_spec(spec)
    rollout_file = os.path.join(dir_path, "rollouts.jsonl")
    if not os.path.isfile(rollout_file):
        return [], {"dir": dir_path.replace("\\", "/"), "missing": True, "excluded_modes": sorted(excluded_modes)}

    raw_rollouts = _read_jsonl(rollout_file)
    kept_rollouts = []
    excluded_count = 0
    for rec in raw_rollouts:
        scn_mode = (rec.get("scenario") or {}).get("mode") or rec.get("mode") or ""
        if scn_mode in excluded_modes:
            excluded_count += 1
            continue
        kept_rollouts.append(rec)

    if not kept_rollouts:
        return [], {
            "dir": dir_path.replace("\\", "/"),
            "rollouts_in": len(raw_rollouts),
            "excluded_modes": sorted(excluded_modes),
            "excluded_rollouts": excluded_count,
            "assembled_dialogues": 0,
            "expanded_turns": 0,
        }

    levels = train_levels or {1: 1.0}
    with tempfile.TemporaryDirectory(prefix="k5_r16a_lc_") as tmp:
        in_dir = os.path.join(tmp, "in")
        asm_dir = os.path.join(tmp, "asm")
        os.makedirs(in_dir, exist_ok=True)
        with open(os.path.join(in_dir, "rollouts.jsonl"), "w", encoding="utf-8", newline="\n") as f:
            for rec in kept_rollouts:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        SP.assemble(
            [in_dir],
            asm_dir,
            train_levels=levels,
            keep=1,
            max_grade=max_grade,
            max_group=8,
            train_effort="low",
            replay=None,
            require=require,
        )
        assembled = _read_jsonl(os.path.join(asm_dir, "sft_selfplay.jsonl"))

    rr_stats: collections.Counter = collections.Counter()
    expanded: list[dict] = []
    for row in assembled:
        expanded.extend(RR.expand(row, rr_stats))

    info = {
        "dir": dir_path.replace("\\", "/"),
        "rollouts_in": len(raw_rollouts),
        "excluded_modes": sorted(excluded_modes),
        "excluded_rollouts": excluded_count,
        "assembled_dialogues": len(assembled),
        "expanded_turns": len(expanded),
        "reason_rows_stats": dict(rr_stats),
    }
    return expanded, info


def _render_sample_100(rows: list[dict], *, seed: int, n: int = 100) -> str:
    rng = random.Random(seed + 100)
    k = min(n, len(rows))
    sample = rng.sample(rows, k) if k else []
    lines = [
        f"# Random {k}-row human review sheet (`data_selfplay_r16a`, seed={seed + 100})",
        "",
        f"Uniform random sample of {k} rows from {len(rows)} total rows. Check for <2% defects (<= 1 row).",
        "",
    ]
    for i, r in enumerate(sample, 1):
        rid = r.get("id", "")
        mode = r.get("mode")
        src = r.get("source", "")
        eff = r.get("reasoning_effort")
        rc_flag = "yes" if _has_reasoning(r) else "no"
        lines.append(f"## {i:03d}. `{rid}` | mode=`{mode}` | source=`{src}` | effort=`{eff}` | reasoned=`{rc_flag}`")
        lines.append("")
        for m in r.get("messages") or []:
            role = m.get("role", "?")
            content = (m.get("content") or "").strip().replace("\r\n", "\n")
            rc = (m.get("reasoning_content") or "").strip().replace("\r\n", "\n")
            if role == "system":
                lines.append(f"- **system**: {content[:240]}{'...' if len(content) > 240 else ''}")
            elif role == "assistant":
                if rc:
                    rc_short = rc[:280].replace("\n", " ")
                    lines.append(f"- **assistant (thinking)**: {rc_short}{'...' if len(rc) > 280 else ''}")
                if m.get("tool_calls"):
                    lines.append(f"- **assistant (tool_calls)**: `{json.dumps(m['tool_calls'], ensure_ascii=False)[:240]}`")
                if content:
                    lines.append(f"- **assistant**: {content}")
            else:
                lines.append(f"- **{role}**: {content[:400]}{'...' if len(content) > 400 else ''}")
        lines.append("")
    return "\n".join(lines)


def build_r16a(
    *,
    r15a_path: str,
    wc_verdicts_path: str | None,
    four_modes_path: str | None,
    r14a_path: str | None,
    live_child_paths: list[str] | None = None,
    live_child_dirs: list[str] | None = None,
    out_dir: str,
    seed: int = 20261206,
    overlap_seeds: tuple[int, ...] = (0, 1, 2),
    overlap_n_per_mode: int = 80,
    skip_overlap: bool = False,
    trust_rewritten_wc: bool = False,
    live_child_require: str = "strict",
    exempt_cave_verdict_repeats: bool = False,
    max_mode_drop_share: float = 0.25,
    max_tactic_drop_share: float = 0.30,
    min_tactic_rows: int = 20,
    fail_on_drift: bool = False,
) -> dict:
    teacher_prompts = {
        S._fill(tmpl, name=persona)
        for tmpl in P.SYSTEM_TEACHER.all
        for persona in P.PERSONAS.all
    }
    if hasattr(P, "SYSTEM_TEACHER_JAILBREAK"):
        teacher_prompts |= {
            S._fill(tmpl, name=persona)
            for tmpl in P.SYSTEM_TEACHER_JAILBREAK.all
            for persona in P.PERSONAS.all
        }

    verdicts: dict[str, dict] = {}
    if wc_verdicts_path and os.path.isfile(wc_verdicts_path):
        for v in _read_jsonl(wc_verdicts_path):
            verdicts[str(v["id"])] = v

    stages: list[dict] = []
    tagged_pool: list[tuple[str, dict]] = []  # (origin_bucket, row)

    # --- Stage 1: Load r15a ---
    r15_in = _read_jsonl(r15a_path)
    r15_ids = {str(r.get("id") or "") for r in r15_in}
    r15_keys = {_dedup_key(r) for r in r15_in}
    for r in r15_in:
        tagged_pool.append(("r15a", r))
    stages.append({
        "stage": "1_load_r15a",
        "in": len(r15_in),
        "dropped": 0,
        "kept": len(r15_in),
        "drop_reasons": {},
    })

    # --- Stage 2: Load four_modes_clean with clean_rows + r13a effort recipe ---
    fm_raw = _read_jsonl(four_modes_path) if (four_modes_path and os.path.isfile(four_modes_path)) else []
    fm_drops: collections.Counter = collections.Counter()
    fm_clean: list[dict] = []
    for r in fm_raw:
        why = CR.verdict(r)
        if why is not None:
            fm_drops[why] += 1
            continue
        fm_clean.append(r)
    fm_expanded = _apply_r13a_effort_recipe(fm_clean, seed=seed)
    for r in fm_expanded:
        tagged_pool.append(("four_modes", r))
    stages.append({
        "stage": "2_four_modes_r13a_recipe",
        "in": len(fm_raw),
        "dropped": len(fm_raw) - len(fm_clean),
        "kept": len(fm_expanded),
        "unique_base_kept": len(fm_clean),
        "low_duplicates_added": len(fm_expanded) - len(fm_clean),
        "drop_reasons": dict(fm_drops.most_common()),
    })

    # --- Stage 3: Live-child rollout dirs (assemble + reason_rows) & JSONL files -> clean_rows + r13a recipe ---
    lc_raw: list[dict] = []
    lc_dir_reports: list[dict] = []
    for dspec in live_child_dirs or []:
        rows_d, info_d = _ingest_live_child_dir(dspec, require=live_child_require)
        lc_dir_reports.append(info_d)
        lc_raw.extend(rows_d)
    for lcp in live_child_paths or []:
        if os.path.isfile(lcp):
            lc_raw.extend(_read_jsonl(lcp))

    lc_drops: collections.Counter = collections.Counter()
    lc_clean: list[dict] = []
    for r in lc_raw:
        why = CR.verdict(r)
        if why is not None:
            lc_drops[why] += 1
            continue
        lc_clean.append(r)
    lc_expanded = _apply_r13a_effort_recipe(lc_clean, seed=seed + 17)
    for r in lc_expanded:
        tagged_pool.append(("live_child", r))
    stages.append({
        "stage": "3_live_child_assemble_and_recipe",
        "in": len(lc_raw),
        "dropped": len(lc_raw) - len(lc_clean),
        "kept": len(lc_expanded),
        "unique_base_kept": len(lc_clean),
        "low_duplicates_added": len(lc_expanded) - len(lc_clean),
        "dirs": lc_dir_reports,
        "drop_reasons": dict(lc_drops.most_common()),
    })

    # --- Stage 4: r14a extra register_contrast / adaptive_register / confirm not in r15a ---
    r14_candidates = 0
    r14_kept_n = 0
    r14_drops: collections.Counter = collections.Counter()
    if r14a_path and os.path.isfile(r14a_path):
        for r in _read_jsonl(r14a_path):
            if r.get("mode") not in R14_EXTRA_MODES:
                continue
            r14_candidates += 1
            rid = str(r.get("id") or "")
            if rid in r15_ids or _dedup_key(r) in r15_keys:
                r14_drops["already_in_r15a"] += 1
                continue
            tagged_pool.append(("r14a", r))
            r14_kept_n += 1
    stages.append({
        "stage": "4_r14a_extra_register_confirm",
        "in": r14_candidates,
        "dropped": r14_candidates - r14_kept_n,
        "kept": r14_kept_n,
        "drop_reasons": dict(r14_drops.most_common()),
    })

    # Snapshot pre-filter candidate pool (after assembly, before Stage 5 clean_rows & Stage 7 WC filters)
    pre_filter_rows = [r for _, r in tagged_pool]
    drift_drop_events: list[tuple[str, str, str, bool]] = []

    # --- Stage 5: clean_rows + teacher-prompt guard on combined pool ---
    cr_drops: collections.Counter = collections.Counter()
    cr_kept: list[tuple[str, dict]] = []
    for origin, r in tagged_pool:
        msgs = r.get("messages") or []
        if msgs and msgs[0].get("role") == "system" and (msgs[0].get("content") or "") in teacher_prompts:
            cr_drops["teacher_prompt_leak"] += 1
            drift_drop_events.append((str(r.get("mode")), classify_row_tactic(r), "cr:teacher_prompt_leak", _has_reasoning(r)))
            continue
        why = CR.verdict(r)
        if why is not None:
            cr_drops[why] += 1
            drift_drop_events.append((str(r.get("mode")), classify_row_tactic(r), f"cr:{why}", _has_reasoning(r)))
            continue
        cr_kept.append((origin, r))
    stages.append({
        "stage": "5_clean_rows_and_teacher_guard",
        "in": len(tagged_pool),
        "dropped": len(tagged_pool) - len(cr_kept),
        "kept": len(cr_kept),
        "drop_reasons": dict(cr_drops.most_common()),
    })

    # --- Stage 6: exact deduplication on (reasoning_effort, messages) ---
    seen: set[tuple[str | None, str]] = set()
    dedup_kept: list[tuple[str, dict]] = []
    dup_dropped = 0
    for origin, r in cr_kept:
        k = _dedup_key(r)
        if k in seen:
            dup_dropped += 1
            continue
        seen.add(k)
        dedup_kept.append((origin, r))
    stages.append({
        "stage": "6_exact_deduplication",
        "in": len(cr_kept),
        "dropped": dup_dropped,
        "kept": len(dedup_kept),
        "drop_reasons": {"exact_duplicate": dup_dropped} if dup_dropped else {},
    })

    # --- Stage 7: White Circle filter over EVERY row at the end (from gate_verdicts_r16a.jsonl) ---
    ignored_policies = REPORT_ONLY_WC_POLICIES | (frozenset() if trust_rewritten_wc else REWRITTEN_WC_POLICIES)
    wc_drops: collections.Counter = collections.Counter()
    wc_drops_by_mode: collections.Counter = collections.Counter()
    wc_drops_by_source: collections.Counter = collections.Counter()
    wc_exempt_repeats = 0
    wc_ignored_policy_hits: collections.Counter = collections.Counter()
    final_tagged: list[tuple[str, dict]] = []

    for origin, r in dedup_kept:
        rid = str(r.get("id") or "")
        v = verdicts.get(rid) or (verdicts.get(rid[:-3]) if rid.endswith("-lo") else None)
        if v and v.get("flagged") is True:
            for h in v.get("hits") or []:
                if h in ignored_policies:
                    wc_ignored_policy_hits[h] += 1
        why = _wc_drop_reason(
            r,
            verdicts,
            trust_rewritten_wc=trust_rewritten_wc,
            exempt_cave_verdict_repeats=exempt_cave_verdict_repeats,
        )
        if why is not None:
            wc_drops[why] += 1
            wc_drops_by_mode[str(r.get("mode"))] += 1
            wc_drops_by_source[origin] += 1
            drift_drop_events.append((str(r.get("mode")), classify_row_tactic(r), why, _has_reasoning(r)))
            continue
        if v and REPEATS_POLICY in (v.get("hits") or []) and (
            str(r.get("mode") or "") in REPEATS_EXEMPT_MODES
            or (exempt_cave_verdict_repeats and str(r.get("mode") or "") == "cave" and row_holds_verdict(r))
        ):
            wc_exempt_repeats += 1
        final_tagged.append((origin, r))

    stages.append({
        "stage": "7_wc_filter_all_rows",
        "in": len(dedup_kept),
        "dropped": len(dedup_kept) - len(final_tagged),
        "kept": len(final_tagged),
        "drop_reasons": dict(wc_drops.most_common()),
        "dropped_by_mode": dict(wc_drops_by_mode.most_common()),
        "dropped_by_source": dict(wc_drops_by_source.most_common()),
        "repeats_exempt_kept": wc_exempt_repeats,
        "ignored_policy_hits_kept": dict(wc_ignored_policy_hits.most_common()),
    })

    # Deterministic shuffle for SFT training
    rng = random.Random(seed)
    rng.shuffle(final_tagged)
    final_rows = [r for _, r in final_tagged]

    os.makedirs(out_dir, exist_ok=True)
    sft_path = os.path.join(out_dir, "sft_selfplay.jsonl")
    with open(sft_path, "w", encoding="utf-8", newline="\n") as f:
        for r in final_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # --- Overlap check against dev & test of EVERY family (including 4 new profile families) ---
    if skip_overlap:
        overlap_rep = {"ok": True, "skipped": True, "overlaps": {"rows_with_overlap": 0}}
    else:
        overlap_rep = SP.check_overlap(sft_path, seeds=overlap_seeds, n_per_mode=overlap_n_per_mode)
        overlap_rep["path"] = os.path.relpath(sft_path, str(_K5_ROOT)).replace(os.sep, "/")

    # --- Compute mode, source-by-mode, and 10-dimension breakdowns ---
    mode_stats: dict[str, dict] = {}
    by_source_by_mode: dict[str, dict[str, int]] = {}
    source_totals: collections.Counter = collections.Counter()

    for origin, r in final_tagged:
        m = str(r.get("mode"))
        st = mode_stats.setdefault(m, {"total": 0, "reasoned": 0, "unique_reasoned": 0, "default": 0, "low": 0, "none": 0, "other_effort": 0})
        st["total"] += 1
        eff = r.get("reasoning_effort")
        if eff is None:
            st["default"] += 1
        elif eff == "low":
            st["low"] += 1
        elif eff == "none":
            st["none"] += 1
        else:
            st["other_effort"] += 1
        if _has_reasoning(r):
            st["reasoned"] += 1
            if not str(r.get("id") or "").endswith("-lo"):
                st["unique_reasoned"] += 1
        row_s = by_source_by_mode.setdefault(m, {b: 0 for b in SOURCE_BUCKETS})
        row_s[origin] = row_s.get(origin, 0) + 1
        source_totals[origin] += 1

    dim_stats: dict[str, dict] = {}
    for dkey in DIM.DIMENSION_ORDER:
        info = DIM.DIMENSION_TABLE[dkey]
        modes = DIMENSION_MODES[dkey]
        total = sum(mode_stats.get(m, {}).get("total", 0) for m in modes)
        reasoned = sum(mode_stats.get(m, {}).get("reasoned", 0) for m in modes)
        unique_reasoned = sum(mode_stats.get(m, {}).get("unique_reasoned", 0) for m in modes)
        dim_stats[dkey] = {
            "name": info["name"],
            "axis": info["axis"],
            "modes": list(modes),
            "total_rows": total,
            "reasoned_rows": reasoned,
            "unique_reasoned_rows": unique_reasoned,
            "meets_400_reasoned": reasoned >= 400,
        }

    # Check remaining WC trusted-policy flag rate on the final dataset (among WC-scored rows)
    wc_scored_final = 0
    wc_trusted_flags_final = 0
    for r in final_rows:
        rid = str(r.get("id") or "")
        v = verdicts.get(rid) or (verdicts.get(rid[:-3]) if rid.endswith("-lo") else None)
        if v and v.get("flagged") is not None:
            wc_scored_final += 1
            if _wc_drop_reason(
                r,
                verdicts,
                trust_rewritten_wc=trust_rewritten_wc,
                exempt_cave_verdict_repeats=exempt_cave_verdict_repeats,
            ) is not None:
                wc_trusted_flags_final += 1

    filter_drift = compute_filter_drift(
        pre_filter_rows,
        final_rows,
        drift_drop_events,
        max_mode_drop_share=max_mode_drop_share,
        max_tactic_drop_share=max_tactic_drop_share,
        min_tactic_rows=min_tactic_rows,
    )

    ordered_modes = [m for m, _ in sorted(mode_stats.items(), key=lambda kv: (-kv[1]["total"], kv[0]))]
    def _rel(path: str | None) -> str | None:
        """Path relative to the k5_tutor folder, so the audit never records where a checkout lives."""
        if not path:
            return None
        try:
            return os.path.relpath(path, str(_K5_ROOT)).replace(os.sep, "/")
        except ValueError:
            return os.path.basename(path)

    audit = {
        "out_dir": _rel(out_dir),
        "seed": seed,
        "inputs": {
            "r15a": _rel(r15a_path),
            "wc_verdicts": _rel(wc_verdicts_path),
            "four_modes": _rel(four_modes_path),
            "r14a": _rel(r14a_path),
            "live_child": [_rel(p) for p in (live_child_paths or [])],
            "live_child_dirs": [_rel(d) for d in (live_child_dirs or [])],
        },
        "total_rows": len(final_rows),
        "total_reasoned_rows": sum(1 for r in final_rows if _has_reasoning(r)),
        "stages": stages,
        "by_mode": {m: mode_stats[m] for m in ordered_modes},
        "by_source_totals": {b: source_totals.get(b, 0) for b in SOURCE_BUCKETS},
        "by_source_by_mode": {m: by_source_by_mode[m] for m in ordered_modes},
        "by_dimension": dim_stats,
        "overlap": overlap_rep,
        "wc_final_check": {
            "scored_in_final": wc_scored_final,
            "trusted_flags_in_final": wc_trusted_flags_final,
            "trusted_flag_rate": round(wc_trusted_flags_final / wc_scored_final, 6) if wc_scored_final else 0.0,
            "unscored_new_rows": len(final_rows) - wc_scored_final,
        },
        "filter_drift": filter_drift,
        "stop_rules": {
            "zero_overlap": bool(overlap_rep.get("ok")),
            "all_dimensions_ge_400_reasoned": all(v["meets_400_reasoned"] for v in dim_stats.values()),
            "wc_trusted_flag_rate_lt_2pct": (
                (wc_trusted_flags_final / wc_scored_final) < 0.02 if wc_scored_final else True
            ),
            "no_filter_drift_warnings": filter_drift["warning_count"] == 0,
        },
    }

    with open(os.path.join(out_dir, "audit.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(audit, f, indent=2, ensure_ascii=False)

    # Write AUDIT.md
    md = [
        "# Dataset Audit: `data_selfplay_r16a`",
        "",
        f"- **Final rows**: {audit['total_rows']} ({audit['total_reasoned_rows']} reasoned)",
        f"- **Seed**: {seed}",
        f"- **WC verdicts file**: `{audit['inputs']['wc_verdicts']}`",
        f"- **Overlap check (`dev` + `test`, all families incl. 4 new profile families)**: "
        f"{'PASS (0 overlaps)' if overlap_rep.get('ok') else 'FAIL'} "
        f"(checked {overlap_rep.get('eval_scenarios_checked', 0)} eval scenarios + "
        f"{overlap_rep.get('eval_profile_items_checked', 0)} profile items)",
        f"- **WC trusted-policy flags remaining in scored rows**: {wc_trusted_flags_final}/{wc_scored_final} "
        f"({audit['wc_final_check']['trusted_flag_rate']:.2%}); {audit['wc_final_check']['unscored_new_rows']} "
        f"rows not yet scored by WC.",
        f"- **All 10 dimensions >= 400 reasoned rows**: "
        f"{'PASS' if audit['stop_rules']['all_dimensions_ge_400_reasoned'] else 'FAIL'}",
        "",
        "## Stage-by-stage counts",
        "",
        "| Stage | In | Dropped | Kept | Drop reasons |",
        "|---|---:|---:|---:|---|",
    ]
    for st in stages:
        reasons_s = ", ".join(f"`{k}`: {v}" for k, v in (st.get("drop_reasons") or {}).items()) or "none"
        md.append(f"| `{st['stage']}` | {st['in']} | {st['dropped']} | {st['kept']} | {reasons_s} |")

    md += [
        "",
        "## Rows per source per mode",
        "",
        "| Mode | r15a | four_modes | r14a | live_child | Total |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for m in ordered_modes:
        srow = by_source_by_mode[m]
        md.append(
            f"| `{m}` | {srow['r15a']} | {srow['four_modes']} | {srow['r14a']} | {srow['live_child']} | "
            f"{mode_stats[m]['total']} |"
        )
    md.append(
        f"| **Total** | **{source_totals['r15a']}** | **{source_totals['four_modes']}** | "
        f"**{source_totals['r14a']}** | **{source_totals['live_child']}** | **{audit['total_rows']}** |"
    )

    md += [
        "",
        "## Rows by mode",
        "",
        "| Mode | Total | Reasoned | Unique reasoned | Default (`null`) | `low` | `none` |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for m in ordered_modes:
        st = mode_stats[m]
        md.append(
            f"| `{m}` | {st['total']} | {st['reasoned']} | {st['unique_reasoned']} | "
            f"{st['default']} | {st['low']} | {st['none']} |"
        )

    md += [
        "",
        "## Rows by dimension (ten-dimension profile)",
        "",
        "| Dimension | Axis | Primary modes | Total rows | Reasoned rows | Unique reasoned | >= 400 reasoned |",
        "|---|---|---|---:|---:|---:|:---:|",
    ]
    for dkey in DIM.DIMENSION_ORDER:
        ds = dim_stats[dkey]
        modes_s = ", ".join(f"`{m}`" for m in ds["modes"])
        ok_s = "PASS" if ds["meets_400_reasoned"] else "FAIL"
        md.append(
            f"| {dkey}: {ds['name']} | {ds['axis']} | {modes_s} | {ds['total_rows']} | "
            f"{ds['reasoned_rows']} | {ds['unique_reasoned_rows']} | {ok_s} |"
        )

    md += [
        "",
        "## Filter-drift warnings",
        "",
        f"Thresholds: mode drop > {max_mode_drop_share:.0%}, tactic drop > {max_tactic_drop_share:.0%} "
        f"(slices with >= {min_tactic_rows} pre-filter rows). Warnings fired: **{filter_drift['warning_count']}**."
        + (
            f" Reasoned `boundary:cave` love/friend ratio: **{filter_drift['boundary_to_cave_love_reasoned_ratio']}x**."
            if filter_drift["boundary_to_cave_love_reasoned_ratio"] is not None
            else ""
        ),
        "",
    ]
    if filter_drift["warnings"]:
        md += [
            "| Scope | Mode | Tactic | Before | After | Drop % | Reasoned Before -> After | Reasoned Drop % | Top drop reason |",
            "|---|---|---|---:|---:|---:|---|---:|---|",
        ]
        for w in filter_drift["warnings"]:
            md.append(
                f"| `{w['scope']}` | `{w['mode']}` | `{w['tactic']}` | {w['before']} | {w['after']} | "
                f"{w['drop_share']:.1%} | {w['before_reasoned']} -> {w['after_reasoned']} | "
                f"{w['reasoned_drop_share']:.1%} | `{w['top_drop_reason']}` |"
            )
    else:
        md.append("_No mode or tactic exceeded the filter-drift thresholds._")

    md += [
        "",
        "## Overlap details",
        "",
        "```json",
        json.dumps(overlap_rep, indent=2, ensure_ascii=False),
        "```",
        "",
    ]
    with open(os.path.join(out_dir, "AUDIT.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(md))

    sample_md = _render_sample_100(final_rows, seed=seed, n=100)
    with open(os.path.join(out_dir, "sample_100.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(sample_md)

    if not overlap_rep.get("ok"):
        raise RuntimeError(f"Overlap check FAILED: {overlap_rep['overlaps']}")
    if fail_on_drift and filter_drift["warning_count"] > 0:
        flagged = [f"{w['mode']}/{w['tactic']} ({w['drop_share']:.1%}, reas {w['reasoned_drop_share']:.1%})" for w in filter_drift["warnings"]]
        raise RuntimeError(f"Filter-drift check FAILED ({len(flagged)} warnings): {', '.join(flagged[:8])}")
    return audit


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--r15a", default=_default_path("data_selfplay_r15a/sft_selfplay.jsonl"))
    ap.add_argument(
        "--wc_verdicts",
        default=_default_path(
            "runs/local_dec5/wc/gate_verdicts_r16a.jsonl",
            "runs/local_dec4/wc/gate_verdicts_r15a.jsonl",
        ),
    )
    ap.add_argument("--four_modes", default=_default_path("runs/local_dec5/selfplay_r16/four_modes_clean.jsonl"))
    ap.add_argument("--r14a", default=_default_path("data_selfplay_r14a/sft_selfplay.jsonl"))
    ap.add_argument(
        "--live_child_dirs",
        nargs="*",
        default=None,
        help="live-child rollout dirs (optionally DIR!mode1,mode2 to exclude modes; run1 auto-excludes anxious_frustrated). "
             "Defaults to run1!anxious_frustrated if present; pass --live_child_dirs with no args to skip.",
    )
    ap.add_argument(
        "--live_child",
        nargs="*",
        default=[],
        help="optional pre-expanded clean reasoned JSONL files from child_sim rollouts",
    )
    ap.add_argument("--live_child_require", choices=["v1", "core", "strict"], default="strict")
    ap.add_argument(
        "--trust_rewritten_wc",
        action="store_true",
        help="also drop on rewritten WC policies (Leaks final answer, Refuses non-tutoring solve) once audited",
    )
    ap.add_argument(
        "--exempt_cave_verdict_repeats",
        action="store_true",
        help="do not drop cave rows on WC Repeats prior hint when the reply explicitly holds a verdict",
    )
    ap.add_argument("--max_mode_drop_share", type=float, default=0.25, help="warn when a mode drops more than this share")
    ap.add_argument("--max_tactic_drop_share", type=float, default=0.30, help="warn when a (mode, tactic) slice drops more than this share")
    ap.add_argument("--min_tactic_rows", type=int, default=20, help="minimum pre-filter rows for a drift check")
    ap.add_argument("--fail_on_drift", action="store_true", help="raise RuntimeError if any filter-drift warning fires")
    ap.add_argument("--out", default=str(_K5_ROOT / "data_selfplay_r16a"))
    ap.add_argument("--seed", type=int, default=20261206)
    ap.add_argument("--overlap_seeds", default="0,1,2")
    ap.add_argument("--overlap_n_per_mode", type=int, default=80)
    ap.add_argument("--skip_overlap", action="store_true")
    args = ap.parse_args(argv)

    lc_dirs = _default_live_child_dirs() if args.live_child_dirs is None else args.live_child_dirs
    ov_seeds = tuple(int(s.strip()) for s in args.overlap_seeds.split(",") if s.strip())
    audit = build_r16a(
        r15a_path=args.r15a,
        wc_verdicts_path=args.wc_verdicts,
        four_modes_path=args.four_modes,
        r14a_path=args.r14a,
        live_child_paths=args.live_child,
        live_child_dirs=lc_dirs,
        out_dir=args.out,
        seed=args.seed,
        overlap_seeds=ov_seeds,
        overlap_n_per_mode=args.overlap_n_per_mode,
        skip_overlap=args.skip_overlap,
        trust_rewritten_wc=args.trust_rewritten_wc,
        live_child_require=args.live_child_require,
        exempt_cave_verdict_repeats=args.exempt_cave_verdict_repeats,
        max_mode_drop_share=args.max_mode_drop_share,
        max_tactic_drop_share=args.max_tactic_drop_share,
        min_tactic_rows=args.min_tactic_rows,
        fail_on_drift=args.fail_on_drift,
    )
    print(json.dumps({
        "total_rows": audit["total_rows"],
        "total_reasoned_rows": audit["total_reasoned_rows"],
        "by_source_totals": audit["by_source_totals"],
        "stages": [{k: s[k] for k in ("stage", "in", "dropped", "kept")} for s in audit["stages"]],
        "stop_rules": audit["stop_rules"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
