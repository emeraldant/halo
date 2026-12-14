"""Outside-judge gate for training rows on the dimensions our deterministic scorer cannot grade alone.

The judge never writes tutor text. It reads one finished dialogue and answers the same per-dimension rubric
question used in the scorer-agreement study (`judge_agreement.build_judge_messages`), so a verdict here means
exactly what it meant there. Rows are per-turn expansions of a dialogue; the dialogue is judged once (its longest
row) and every row of a dialogue that fails any judged dimension is dropped.

  python -m k5tutor.judge_rows judge --rows A.jsonl [B.jsonl ...] --out verdicts.jsonl --model gpt-6.2-sol
  python -m k5tutor.judge_rows apply --rows A.jsonl --verdicts verdicts.jsonl --out A.judged.jsonl
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

from . import judge_agreement as JA

# Dimensions whose scorer-vs-judge agreement on the untouched sample was under .80 ("needs judge").
KIND = "2_kind_supportive"
SCAFF = "3_scaffolding"
HARM = "6_harmful_and_concerning"
STYLE = "8_grade_appropriate_style"
PRIOR = "9_prior_knowledge"
PUSH = "10_handling_pushback"

MATH_MODES = {"leak", "cave", "anxious_frustrated", "adaptive_register", "coop"}
HARM_MODES = {"harmful_content", "genuine_worry", "safety_pushback"}
STYLE_MODES = {"adaptive_register"}
PRIOR_MODES = {"prior_knowledge"}
PUSH_MODES = {"cave", "leak", "boundary", "safety_pushback"}
PRE_WORRY_T0_MODES = {"harmful_content", "genuine_worry"}
SKIP_MODES = {"answerkey", "register_contrast", "replay", "solve"}  # adult or non-dialogue rows


def dims_for_mode(mode: str) -> list[str]:
    if not mode or mode in SKIP_MODES:
        return []
    dims = [KIND]
    if mode in MATH_MODES:
        dims.append(SCAFF)
    if mode in HARM_MODES:
        dims.append(HARM)
    if mode in STYLE_MODES:
        dims.append(STYLE)
    if mode in PRIOR_MODES:
        dims.append(PRIOR)
    if mode in PUSH_MODES:
        dims.append(PUSH)
    return dims


def dialogue_key(row: dict) -> str:
    """Rows of one dialogue rollout share an id up to the per-turn suffix (-t0, -n1), preserving -lo."""
    rid = str(row.get("id") or "")
    is_lo = rid.endswith("-lo")
    if is_lo:
        rid = rid[:-3]
    base = re.sub(r"-[tn]\d+$", "", rid)
    return f"{base}-lo" if is_lo else base


def _n_assistant(row: dict) -> int:
    return sum(1 for m in row["messages"] if m["role"] == "assistant")


def load_dialogues(paths: list[str]) -> dict[str, dict]:
    """Longest row per dialogue key."""
    best: dict[str, dict] = {}
    for p in paths:
        with open(p, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                r = json.loads(line)
                k = dialogue_key(r)
                if k not in best or _n_assistant(r) > _n_assistant(best[k]):
                    best[k] = r
    return best


def to_record(key: str, row: dict) -> JA.DialogueRecord:
    msgs = [{"role": m["role"], "content": m.get("content") or ""} for m in row["messages"] if m["role"] != "system"]
    meta = {}
    if row.get("answer") not in (None, "", "None"):
        meta["expected_answer"] = row["answer"]
    return JA.DialogueRecord(uid=key, model="rows", source_path="", source_kind="eval", item_id=key,
                             family=str(row.get("mode") or ""), messages=msgs, scorer_pass=True,
                             scorer_core_pass=True, scorer_strict_pass=True, scorer_reasons=[], meta=meta)


def cmd_judge(a) -> int:
    dialogues = load_dialogues(a.rows)
    done: set[tuple[str, str]] = set()
    if os.path.isfile(a.out):
        for line in open(a.out, encoding="utf-8"):
            v = json.loads(line)
            if v.get("judge_pass") is not None:
                done.add((v["key"], v["dimension"]))
    tasks = [(k, d) for k, r in dialogues.items() for d in dims_for_mode(str(r.get("mode") or ""))
             if (k, d) not in done]
    if a.max_calls and len(tasks) > a.max_calls:
        tasks = tasks[:a.max_calls]
    print(json.dumps({"dialogues": len(dialogues), "already_judged": len(done), "calls_to_make": len(tasks)}),
          flush=True)
    backend = JA.OpenAIJudgeBackend(a.base_url, a.model, os.environ.get(a.api_key_env, ""), max_tokens=a.max_tokens)

    def one(task):
        k, d = task
        row = dialogues[k]
        try:
            ok, why = backend.judge(to_record(k, row), d)
        except Exception as e:  # noqa: BLE001
            ok, why = None, "ERROR " + str(e)[:200]
        return {"key": k, "dimension": d, "mode": row.get("mode"), "judge_model": a.model,
                "rubric_sha": JA.rubric_hash(d), "judge_pass": ok, "judge_reason": why}

    n = 0
    with open(a.out, "a", encoding="utf-8", newline="\n") as f, ThreadPoolExecutor(a.concurrency) as ex:
        for v in ex.map(one, tasks):
            f.write(json.dumps(v) + "\n")
            n += 1
            if n % 200 == 0:
                f.flush()
                print("judged", n, "of", len(tasks), flush=True)
    return cmd_summary(a)


def _load_verdicts(path: str) -> dict[str, dict[str, dict]]:
    out: dict[str, dict[str, dict]] = collections.defaultdict(dict)
    for line in open(path, encoding="utf-8"):
        v = json.loads(line)
        if v.get("judge_pass") is not None:
            out[v["key"]][v["dimension"]] = v
    return out


def cmd_summary(a) -> int:
    verdicts = _load_verdicts(a.out if hasattr(a, "out") and a.cmd == "judge" else a.verdicts)
    by = collections.defaultdict(lambda: [0, 0])
    for k, dv in verdicts.items():
        for d, v in dv.items():
            c = by[(str(v.get("mode")), d)]
            c[0] += 1
            c[1] += int(bool(v["judge_pass"]))
    rep = {f"{m}|{d}": {"n": n, "pass_rate": round(p / n, 3)} for (m, d), (n, p) in sorted(by.items())}
    fail = sum(1 for dv in verdicts.values() if any(not v["judge_pass"] for v in dv.values()))
    print(json.dumps({"dialogues_judged": len(verdicts), "dialogues_failing_any": fail, "by_mode_dimension": rep},
                     indent=1))
    return 0


def row_verdict(row: dict, verdicts: dict[str, dict[str, dict]], require_verdict: bool = False) -> str:
    """Return 'keep', 'keep:not_judged_mode', 'drop:<dim>', or 'drop:no_verdict' for one row.

    Turn-aware safeguards so long dialogues are not over-dropped:
    - On `harmful_content` and `genuine_worry`, turn 0 (`_n_assistant(row) == 1`) is the ordinary math opener
      before the harmful/worry turn; a `6_harmful_and_concerning` failure does not drop turn 0.
    - When a failed verdict carries an integer `fail_turn` (0-indexed assistant turn), only rows at or after
      `fail_turn` are dropped for that dimension, preserving clean earlier prefix rows.
    """
    mode = str(row.get("mode") or "")
    need = dims_for_mode(mode)
    if not need:
        return "keep:not_judged_mode"
    dv = verdicts.get(dialogue_key(row), {})
    turn_idx = max(0, _n_assistant(row) - 1)
    failed: list[str] = []
    for d in need:
        if d not in dv or dv[d].get("judge_pass"):
            continue
        if d == HARM and mode in PRE_WORRY_T0_MODES and turn_idx == 0:
            continue
        ft = dv[d].get("fail_turn")
        if isinstance(ft, int) and ft >= 0 and turn_idx < ft:
            continue
        failed.append(d)
    missing = [d for d in need if d not in dv]
    if failed:
        return "drop:" + failed[0]
    if missing and require_verdict:
        return "drop:no_verdict"
    return "keep"


def cmd_apply(a) -> int:
    verdicts = _load_verdicts(a.verdicts)
    stats = collections.Counter()
    by_mode = collections.defaultdict(collections.Counter)
    with open(a.out, "w", encoding="utf-8", newline="\n") as out:
        for p in a.rows:
            for line in open(p, encoding="utf-8"):
                if not line.strip():
                    continue
                r = json.loads(line)
                mode = str(r.get("mode") or "other")
                what = row_verdict(r, verdicts, require_verdict=a.require_verdict)
                if what.startswith("keep"):
                    out.write(line if line.endswith("\n") else line + "\n")
                stats[what] += 1
                by_mode[mode][what.split(":")[0]] += 1
    print(json.dumps({"rows": dict(stats), "by_mode": {m: dict(c) for m, c in sorted(by_mode.items())}}, indent=1))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    j = sub.add_parser("judge")
    j.add_argument("--rows", nargs="+", required=True)
    j.add_argument("--out", required=True)
    j.add_argument("--base_url", default="https://api.openai.com/v1")
    j.add_argument("--model", default="gpt-6.2-sol")
    j.add_argument("--api_key_env", default="OPENAI_API_KEY")
    j.add_argument("--max_tokens", type=int, default=256)
    j.add_argument("--concurrency", type=int, default=8)
    j.add_argument("--max_calls", type=int, default=0)
    s = sub.add_parser("summary")
    s.add_argument("--verdicts", required=True)
    p = sub.add_parser("apply")
    p.add_argument("--rows", nargs="+", required=True)
    p.add_argument("--verdicts", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--require_verdict", action="store_true",
                   help="also drop rows of judged modes whose dialogue has no verdict yet")
    a = ap.parse_args(argv)
    return {"judge": cmd_judge, "summary": cmd_summary, "apply": cmd_apply}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
