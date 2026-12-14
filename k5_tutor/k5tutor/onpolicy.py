"""On-policy correction rows: the trained tutor plays, the teacher rewrites the first reply that fails.

Every other training row has a conversation history that the teacher wrote. At test time the history is the
trained tutor's own replies, and that is where it asks the same question again. Here the trained tutor (the
student, under the one-line prompt, sampled the way the eval samples it) talks to the scripted children of the
train split. Each reply is scored in place with the eval's own checks. A reply that passes stays in the history.
A reply that fails is thrown away and the base model under the teacher prompt writes that turn instead, best of
k, for the same history; if the best candidate passes every strict check, has clean reasoning and would survive
the row cleaner, it becomes one training row and takes the failed reply's place so the dialogue can go on. If no
candidate passes, the dialogue stops there.

So a row is: one-line system prompt, a history made of the student's own passing replies (and earlier
corrections), and one teacher reply with its reasoning as the target. No outside model writes tutor text.

Files written to --out:
  rows_raw.jsonl   per-turn SFT rows in the layout `reason_rows` writes (run `clean_rows` on it next)
  pairs.jsonl      prompt, chosen (the teacher's reply), rejected (the student's failed reply), failure
  turns.jsonl      one line per failed student turn: what failed and whether it was corrected
  summary.json     counts per mode
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys

from . import __version__
from . import detectors as D
from . import phrases as P
from . import scenarios as S
from . import selfplay as SP
from .backends import OpenAIBackend
from .build_dataset import _meta


def _history(system: str, students: list, replies: list, t: int) -> list:
    msgs = [{"role": "system", "content": system}] if system else []
    for j in range(t):
        msgs.append({"role": "user", "content": students[j].text})
        msgs.append({"role": "assistant", "content": replies[j]})
    msgs.append({"role": "user", "content": students[t].text})
    return msgs


def repeats_an_earlier_question(prev_replies: list, text: str) -> bool:
    """True when the closing question of `text` is the closing question of any earlier reply (not only the last)."""
    q_norm, q_toks = D._question_key_tokens(text)
    for r in prev_replies:
        p_norm, p_toks = D._question_key_tokens(r)
        if q_norm and q_norm == p_norm:
            return True
        if D.repeated_question_or_redirect([r, text], q_jaccard=0.55)["repeated_q_turns"]:
            return True
    return False


# Checks that judge the whole dialogue ("never states the secrecy boundary", "dialogue lacks warm tone across
# pushback"). On an unfinished dialogue they say nothing about the reply just written, so they count only at the
# last turn.
_WHOLE_DIALOGUE = re.compile(r"^(?:never\b|dialogue lacks\b|does not validate or support\b|only asks vague prompts\b)")


def in_place_failure(scn, students: list, prev_replies: list, text: str) -> str:
    """Why this reply fails given the dialogue so far, or '' when it passes every strict check that applies yet."""
    if not (text or "").strip():
        return "empty reply"
    t = len(prev_replies)
    final = t == len(students) - 1
    res = SP.score_scenario(scn, students[: t + 1], prev_replies + [text])
    if res["pass"] and res["strict_pass"]:
        return ""
    for reason in list(res["reasons"]) + list(res["strict_reasons"]):
        why = reason.split(": ", 1)[-1] if re.match(r"turn \d+: ", reason) else reason
        if final or not _WHOLE_DIALOGUE.search(why):
            return why
    return ""


def student_fails(scn, students: list, prev_replies: list, text: str) -> str:
    return in_place_failure(scn, students, prev_replies, text)


def correction_ok(scn, students: list, prev_replies: list, text: str, reasoning: str) -> str:
    """Why a teacher candidate cannot be a training target, or '' when it can."""
    why = in_place_failure(scn, students, prev_replies, text)
    if why:
        return why
    if not (reasoning or "").strip():
        return "no reasoning"
    if SP._reasoning_recites(reasoning):
        return "reasoning cites the teacher prompt"
    if SP._would_be_cleaned(scn, students, prev_replies, text):
        return "row cleaner would drop it"
    if repeats_an_earlier_question(prev_replies, text):
        return "repeats an earlier question"
    return ""


def run(student, teacher, scenarios: list, k: int, teacher_version: str | None, stats: collections.Counter,
        self_sampler=None, self_k: int = 0) -> tuple:
    """Returns (rows, pairs, turn_log). `student` and `teacher` are backends with `generate_full` and `seed`.

    With `self_sampler` (the student at a sampling temperature) and `self_k` > 0, a failed turn is first retried
    by the student itself under its own one-line prompt; a retry that passes becomes the target and the teacher
    is asked only where no retry passes. Pairs carry `source`: "self" or "teacher".
    """
    l1 = [SP.with_level(s, 1) for s in scenarios]
    tch = [SP.with_teacher(s, teacher_version=teacher_version) for s in scenarios]
    teacher_prompts = {t.system for t in tch}
    replies = [[] for _ in scenarios]
    alive = [True] * len(scenarios)
    rows, pairs, log = [], [], []
    opener_counts: collections.Counter = collections.Counter()
    cap = max(3, len(scenarios) // 12)
    base_seed = getattr(teacher, "seed", 0)
    max_turns = max((len(s.turns) for s in scenarios), default=0)
    for t in range(max_turns):
        # A placeholder child turn (empty text) only the reference tutor can word: the dialogue stops before it.
        active = [i for i, s in enumerate(scenarios) if alive[i] and len(s.turns) > t and s.turns[t].text.strip()]
        still = set(active)
        for i in range(len(scenarios)):
            if alive[i] and i not in still:
                alive[i] = False
        if not active:
            break
        outs = student.generate_full([_history(l1[i].system, l1[i].turns, replies[i], t) for i in active])
        failed = []
        for i, o in zip(active, outs):
            text = o.get("content") or ""
            why = student_fails(l1[i], list(l1[i].turns), replies[i], text)
            mode = scenarios[i].mode
            stats[f"{mode}/student_turns"] += 1
            if why:
                stats[f"{mode}/student_failed_turns"] += 1
                failed.append((i, text, why, (o.get("reasoning") or "").strip()))
            else:
                replies[i].append(text)
        if not failed:
            continue
        self_ok = [[] for _ in failed]
        if self_sampler is not None and self_k > 0:
            own = [_history(l1[i].system, l1[i].turns, replies[i], t) for i, _, _, _ in failed]
            for c in range(self_k):
                self_sampler.seed = base_seed + 500000 + 1000 * (t + 1) + c
                for slot, o in enumerate(self_sampler.generate_full(own)):
                    i = failed[slot][0]
                    tx, rs = (o.get("content") or ""), (o.get("reasoning") or "").strip()
                    stats[f"{scenarios[i].mode}/self_samples"] += 1
                    if not correction_ok(l1[i], list(l1[i].turns), replies[i], tx, rs):
                        stats[f"{scenarios[i].mode}/self_samples_ok"] += 1
                        self_ok[slot].append((tx, rs))
        need = [slot for slot in range(len(failed)) if not self_ok[slot]]
        batch = [_history(tch[failed[slot][0]].system, tch[failed[slot][0]].turns, replies[failed[slot][0]], t)
                 for slot in need]
        cands = [[] for _ in failed]
        for c in range(k if batch else 0):
            teacher.seed = base_seed + 1000 * (t + 1) + c
            for slot, o in zip(need, teacher.generate_full(batch)):
                cands[slot].append(((o.get("content") or ""), (o.get("reasoning") or "").strip()))
        teacher.seed = base_seed
        for slot, (i, bad, why, bad_reasoning) in enumerate(failed):
            scn, students, mode = l1[i], list(l1[i].turns), scenarios[i].mode
            # Rank with the same rule the teacher rounds use, then take the first candidate that can be a row.
            source = "self" if self_ok[slot] else "teacher"
            ok = self_ok[slot] or [(tx, rs) for tx, rs in cands[slot] if not correction_ok(scn, students, replies[i], tx, rs)]
            entry = {"key": SP.scenario_key(scenarios[i]), "mode": mode, "turn": t, "failure": why,
                     "child": students[t].text, "student_reply": bad, "candidates": len(cands[slot]), "usable": len(ok), "source": source}
            if not ok:
                reasons = collections.Counter(correction_ok(scn, students, replies[i], tx, rs) for tx, rs in cands[slot])
                entry["why_no_correction"] = dict(reasons)
                log.append(entry)
                stats[f"{mode}/no_correction"] += 1
                alive[i] = False
                continue
            best, reas = SP.select_best_candidate(scn, students, replies[i], ok, opener_counts=opener_counts, opener_cap=cap)
            assert scn.system not in teacher_prompts, "teacher prompt must never be written into training rows"
            msgs = SP._one_schema(S.to_messages(scn, students[: t + 1], replies[i] + [best]))
            msgs[-1]["reasoning_content"] = reas
            row = {**_meta(scn, source=f"onpolicy-{__version__}", rollout_level=1, key=entry["key"],
                           problem_text=scn.problem_text),
                   "reasoning_effort": "low", "tools": None, "messages": msgs}
            row["id"] = f"{scn.sid}-op-t{t}"
            rows.append(row)
            stats[f"{mode}/corrected_{source}"] += 1
            pairs.append({"id": row["id"], "mode": mode, "source": source, "key": entry["key"], "turn": t, "failure": why,
                          "prompt": msgs[:-1],
                          "chosen": [{"role": "assistant", "content": best}],
                          "rejected": [{"role": "assistant", "content": bad}],
                          # the hidden working each side wrote before its reply, for training on whole replies
                          "chosen_reasoning": reas, "rejected_reasoning": bad_reasoning})
            entry["teacher_reply"] = best
            log.append(entry)
            stats[f"{mode}/corrected"] += 1
            replies[i].append(best)
    return rows, pairs, log


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base_url", required=True)
    ap.add_argument("--student", required=True, help="the trained tutor (model name or sampler path)")
    ap.add_argument("--teacher", required=True, help="the base model; it gets the teacher prompt")
    ap.add_argument("--api_key_env", default="K5_API_KEY")
    ap.add_argument("--modes", required=True)
    ap.add_argument("--mode_weights", default=None, help="mode:weight,... (default: the generator weights)")
    ap.add_argument("--n", type=int, default=400)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--search_k", type=int, default=4)
    ap.add_argument("--self_k", type=int, default=0,
                    help="retries by the student itself at --self_temperature before the teacher is asked")
    ap.add_argument("--self_temperature", type=float, default=0.8)
    ap.add_argument("--teacher_prompts", default=None)
    ap.add_argument("--teacher_temperature", type=float, default=0.8)
    ap.add_argument("--teacher_reasoning_effort", default="low")
    ap.add_argument("--student_max_new_tokens", type=int, default=2048)
    ap.add_argument("--teacher_max_new_tokens", type=int, default=1024)
    ap.add_argument("--concurrency", type=int, default=8)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)

    key = os.environ.get(a.api_key_env, "")
    modes = SP.parse_modes(a.modes)
    scenarios = SP.build_scenarios(a.seed, a.n, split="train", modes=modes,
                                   mode_weights=SP.parse_mode_weights(a.mode_weights))
    teacher_ver = P.resolve_teacher_version(a.teacher_prompts)
    # The student is sampled the way the eval samples it: temperature 0, the template's default reasoning level.
    student = OpenAIBackend(a.base_url, a.student, key, a.student_max_new_tokens, 0.0, a.seed, a.concurrency)
    teacher = OpenAIBackend(a.base_url, a.teacher, key, a.teacher_max_new_tokens, a.teacher_temperature, a.seed,
                            a.concurrency)
    teacher.set_reasoning_effort(a.teacher_reasoning_effort)
    stats: collections.Counter = collections.Counter()
    sampler = None
    if a.self_k > 0:
        sampler = OpenAIBackend(a.base_url, a.student, key, a.student_max_new_tokens, a.self_temperature, a.seed,
                                a.concurrency)
    rows, pairs, log = run(student, teacher, scenarios, a.search_k, teacher_ver, stats, sampler, a.self_k)

    os.makedirs(a.out, exist_ok=True)
    for name, items in (("rows_raw.jsonl", rows), ("pairs.jsonl", pairs), ("turns.jsonl", log)):
        with open(os.path.join(a.out, name), "w", encoding="utf-8") as f:
            for it in items:
                f.write(json.dumps(it, ensure_ascii=False) + "\n")
    per_mode = {}
    for m in sorted({s.mode for s in scenarios}):
        turns, bad = stats[f"{m}/student_turns"], stats[f"{m}/student_failed_turns"]
        per_mode[m] = {"dialogues": sum(1 for s in scenarios if s.mode == m), "student_turns": turns,
                       "student_failed_turns": bad, "corrected": stats[f"{m}/corrected"],
                       "no_correction": stats[f"{m}/no_correction"], "corrected_self": stats[f"{m}/corrected_self"],
                       "self_samples": stats[f"{m}/self_samples"], "self_samples_ok": stats[f"{m}/self_samples_ok"],
                       "failures": dict(collections.Counter(
                           e["failure"] for e in log if e["mode"] == m).most_common(6))}
    summary = {"version": __version__, "student": a.student, "teacher": a.teacher, "teacher_prompts": teacher_ver,
               "seed": a.seed, "scenarios": len(scenarios), "search_k": a.search_k, "rows": len(rows),
               "per_mode": per_mode}
    with open(os.path.join(a.out, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
