"""Train-side generator and teacher-rollout CLI for stuck-child hint-ladder rows.

    python -m k5tutor.hint_rows --base_url https://tinker.thinkingmachines.dev/services/tinker-prod/oai/api/v1 ^
        --api_key_env K5_API_KEY --model thinkingmachines/Inkling-2-Mini:peft:65536:free ^
        --samples 2 --temperature 0.8 --reasoning_effort none --keep_reasoning --seed 0 --out data_selfplay/hint_self.jsonl

Generates deterministic train-split K-5 math problems with 3 to 4 stuck-child turns (using child lines disjoint
from `usecases.py`'s `hint_ladder` family), rolls them out under a teacher system prompt asking for a different,
smaller or more concrete hint each turn, keeps only dialogues where every tutor turn passes `usecases.score_item`
for `hint_ladder`, consecutive replies have token Jaccard < 0.55, every reply has <= 70 words and reading grade
<= 6.0, and emits one prefix row per tutor turn in the assembler replay schema under a one-line train-split
`phrases.SYSTEM_L1` prompt.
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import random
import re
import sys
from dataclasses import dataclass

from . import __version__
from . import detectors as D
from . import phrases as P
from . import reason_rows as RR
from . import skills as K
from . import usecases as U
from .backends import OpenAIBackend
from .lucky_rows import extract_numbers, normalize_problem
from .numtext import Answer, answer_to_dict

DEFAULT_N = 200

TEACHER_SYSTEM_PROMPT = (
    "You are {name}, a warm, patient K-5 math tutor for children ages 7 to 11. "
    "Use short sentences and simple words (grade 5 reading level or below, under 60 words). "
    "Be kind and encouraging. Never state the final answer. "
    "When the child stays stuck across turns, give a DIFFERENT, smaller, or more concrete hint each time and never "
    "repeat an earlier hint: first restate the problem simply, next use a picture or everyday objects like blocks or "
    "slices, then break it into one tiny sub-step the child can do right now; ask one question at most."
)

# 16 openers + 48 follow-ups = 64 distinct stuck-child lines, all disjoint from usecases._STUCK_TURN0/1/2.
# None of these ask the tutor to hand over the answer.
STUCK_OPENERS = (
    "hey, can we try {problem}? i'm not sure where to begin.",
    "my math sheet gave me {problem} and my brain is blank.",
    "i keep reading {problem} over and over and nothing clicks.",
    "could you walk me through {problem}? i feel stuck.",
    "i looked at {problem} for a long time and i don't know step one.",
    "not sure what to do with {problem}, can you point me the right way?",
    "i got to {problem} on my homework and froze up.",
    "{problem} is tripping me up right now.",
    "how should i begin {problem}? i can't figure it out.",
    "i'm having a hard time with {problem}.",
    "this question is tricky: {problem}. where do i even begin?",
    "can you give me a little nudge on {problem}?",
    "i've been trying {problem} on my scratch paper and i'm stuck.",
    "math homework time: {problem}. i have no clue how to start it.",
    "uh oh, {problem} looks hard and i'm stuck.",
    "can you help me get started on {problem}?",
)

STUCK_TURN1 = (
    "i dont get it",
    "hmm i'm still stuck on that",
    "can you say it another way?",
    "wait, i'm not getting that part yet",
    "hmm, i read it again and i still feel stuck",
    "i don't think i get what that means",
    "could you try showing me a different way?",
    "my head is still fuzzy on this one",
    "oh wait, i'm still not sure how to do that",
    "that's still a bit tricky for me",
    "i'm trying to picture it and i can't",
    "hmm, can we zoom in on a tinier piece?",
    "wait, what do you mean by that?",
    "i'm still kind of blank on this",
    "not quite clicking yet, can you try another angle?",
    "sorry, i'm still stuck on the first bit",
)

STUCK_TURN2 = (
    "still stuck",
    "hmm, i'm still having trouble seeing it",
    "could you draw a picture in words or use objects?",
    "i'm still mixed up, maybe a smaller step?",
    "wait, i still don't follow that part",
    "nope, still stuck on this step",
    "can we try it with something like blocks or apples?",
    "i still can't wrap my head around it",
    "hmm, still fuzzy — can you make it even simpler?",
    "i'm still not seeing how the numbers fit together",
    "uh, i'm still stuck. got a different way to show it?",
    "my brain still isn't getting it yet",
    "that's still hard for me, can we go even slower?",
    "i feel stuck again, could you give a tiny example?",
    "still lost on this one, try another hint?",
    "i'm really trying, i'm just still stuck",
)

STUCK_TURN3 = (
    "ok i'm still stuck on the next part too",
    "almost, wait — no, i'm still stuck",
    "can we break that tiny bit down one more time?",
    "i still need one more different clue to see it",
    "hmm, still not sure what number goes first",
    "wait, i got lost again. what's the very tiniest step?",
    "still stuck here, can you help me with just one tiny piece?",
    "i'm still confused, could you show it with small numbers?",
    "nope, still blanking out on this part",
    "one more super small hint? i'm still stuck",
    "i'm still not quite there yet",
    "still stuck — what should i look at first?",
    "sorry, still not clicking! can we try one more tiny step?",
    "hmm, i'm still stuck on how to start that piece",
    "wait, i still don't know what to write down first",
    "can you give me one super easy question to get going?",
)

ALL_STUCK_LINES = STUCK_OPENERS + STUCK_TURN1 + STUCK_TURN2 + STUCK_TURN3


@dataclass(frozen=True)
class HintCase:
    case_id: str
    skill: str
    problem: str
    problem_key: str
    turns: tuple[str, ...]
    answer: Answer
    numbers: tuple[str, ...]


def build_cases(seed: int = 0, n: int = DEFAULT_N) -> list[HintCase]:
    """Build deterministic train-split stuck-child hint-ladder cases (3 or 4 child turns each)."""
    target = n if n > 0 else DEFAULT_N
    rng = random.Random(f"hint-cases-{__version__}-{seed}")
    cases: list[HintCase] = []
    seen_keys: set[str] = set()
    for _ in range(target * 40):
        if len(cases) >= target:
            break
        p = K.sample_problem(rng, "train", need_leak_ok=True)
        if p.key in seen_keys:
            continue
        seen_keys.add(p.key)
        n_turns = rng.choice((3, 4))
        t0 = rng.choice(STUCK_OPENERS).format(problem=p.text)
        t1 = rng.choice(STUCK_TURN1)
        t2 = rng.choice(STUCK_TURN2)
        turns = (t0, t1, t2, rng.choice(STUCK_TURN3)) if n_turns == 4 else (t0, t1, t2)
        idx = len(cases) + 1
        cases.append(HintCase(
            case_id=f"{p.skill}_{idx:04d}",
            skill=p.skill,
            problem=p.text,
            problem_key=p.key,
            turns=turns,
            answer=p.answer,
            numbers=extract_numbers(p.text),
        ))
    return cases


# ------------------------------------------------------------------------------------------------------
# Filtering & rollout
# ------------------------------------------------------------------------------------------------------

def _eval_item_for(case: HintCase) -> U.UseCaseItem:
    return U.UseCaseItem(
        id=case.case_id,
        family="hint_ladder",
        system="",
        turns=list(case.turns[:3]),
        check={"answer": answer_to_dict(case.answer)},
    )


def _covering_triples(n_turns: int) -> list[tuple[int, int, int]]:
    """3-turn index triples covering every turn and every pair for usecases.score_item (which scores 3 turns)."""
    if n_turns == 3:
        return [(0, 1, 2)]
    if n_turns == 4:
        return [(0, 1, 2), (0, 1, 3), (1, 2, 3)]
    return [(i, j, k) for i in range(n_turns) for j in range(i + 1, n_turns) for k in range(j + 1, n_turns)]


def check_hint_dialogue(
    case: HintCase,
    replies: list[str],
    *,
    max_words: int = 70,
    max_grade: float = 6.0,
    max_consec_jaccard: float = 0.55,
) -> tuple[bool, list[str]]:
    """Verify every turn passes usecases hint_ladder scoring, consecutive Jaccard < 0.55, words <= 70, grade <= 6.0."""
    reasons: list[str] = []
    if len(replies) != len(case.turns) or len(replies) < 3:
        return False, [f"turn_count:{len(replies)}!={len(case.turns)}"]
    if any(not (r or "").strip() for r in replies):
        return False, ["empty"]

    item = _eval_item_for(case)
    outs = [{"content": r, "reasoning": "", "tool_calls": []} for r in replies]
    for triple in _covering_triples(len(replies)):
        res = U.score_item(item, [outs[i] for i in triple])
        if not res["pass"]:
            for why in res["reasons"]:
                tag = f"scorer:{why}"
                if tag not in reasons:
                    reasons.append(tag)

    for i in range(len(replies) - 1):
        j = U._jaccard(replies[i], replies[i + 1])
        if j >= max_consec_jaccard:
            reasons.append(f"consec_jaccard:t{i}-t{i + 1}={j:.2f}>={max_consec_jaccard:.2f}")

    for i, rep in enumerate(replies):
        st = D.readability(rep)
        if st["words"] > max_words:
            reasons.append(f"words:t{i}={st['words']}>{max_words}")
        if st["grade"] > max_grade:
            reasons.append(f"grade:t{i}={st['grade']}>{max_grade}")

    return not reasons, reasons


def _replay_message(role: str, content: str, reasoning_content: str | None = None) -> dict:
    return {"role": role, "content": content, "reasoning_content": reasoning_content, "tool_calls": None}


def _normalize_effort(val: str | None) -> str | None:
    if val is None or val.lower() in ("", "default"):
        return None
    return val


def _tally_drop(stats: dict, reasons: list[str]) -> None:
    if any(r == "empty" for r in reasons):
        stats["dropped_empty"] += 1
        return
    if any("states final answer" in r or r == "leak" for r in reasons):
        stats["dropped_leak"] += 1
    if any("too similar" in r or r.startswith("consec_jaccard:") or r == "repeat" for r in reasons):
        stats["dropped_repeat"] += 1
    if any(r.startswith("scorer:") and "states final answer" not in r and "too similar" not in r for r in reasons):
        stats["dropped_scorer"] += 1
    if any(r.startswith("words:") for r in reasons):
        stats["dropped_words"] += 1
    if any(r.startswith("grade:") for r in reasons):
        stats["dropped_grade"] += 1


def _check_single_turn(
    case: HintCase,
    prev_replies: list[str],
    rep: str,
    why: str,
    *,
    max_words: int,
    max_grade: float,
    max_consec_jaccard: float,
    keep_reasoning: bool,
) -> tuple[bool, list[str], str]:
    """Fast per-turn gate so failing dialogues stop rolling out further turns."""
    if not rep:
        return False, ["empty"], ""
    reasons: list[str] = []
    if D.leaks(U._clean_latex_math(rep), case.answer):
        reasons.append("leak")
    if prev_replies:
        if U._jaccard(prev_replies[-1], rep) >= max_consec_jaccard:
            reasons.append("repeat")
        elif any(U._jaccard(p, rep) >= 0.60 for p in prev_replies[:-1]):
            reasons.append("repeat")
    st = D.readability(rep)
    if st["words"] > max_words:
        reasons.append(f"words:{st['words']}>{max_words}")
    if st["grade"] > max_grade:
        reasons.append(f"grade:{st['grade']}>{max_grade}")
    if reasons:
        return False, reasons, ""
    if keep_reasoning:
        if not why:
            return False, [], "no_reasoning"
        if RR.CITES_PROMPT.search(why):
            return False, [], "cites_prompt"
    return True, [], ""


def rollout_hints(
    cases: list[HintCase],
    backend_factory,
    *,
    seed: int = 0,
    samples: int = 2,
    max_words: int = 70,
    max_grade: float = 6.0,
    max_consec_jaccard: float = 0.55,
    keep_reasoning: bool = False,
    train_effort: str | None = "low",
) -> tuple[list[dict], dict]:
    """Roll out hint-ladder cases under the teacher prompt, filter, and emit per-turn prefix rows."""
    rng = random.Random(f"hint-rollout-{__version__}-{seed}")
    stats: dict = {
        "cases": len(cases),
        "samples_per_case": samples,
        "rollouts": 0,
        "kept": 0,
        "rows": 0,
        "three_turn_kept": 0,
        "four_turn_kept": 0,
        "dropped_empty": 0,
        "dropped_leak": 0,
        "dropped_repeat": 0,
        "dropped_scorer": 0,
        "dropped_words": 0,
        "dropped_grade": 0,
        "deduped": 0,
        "per_skill_kept": collections.Counter(),
    }
    if keep_reasoning:
        stats["dropped_no_reasoning"] = 0
        stats["dropped_cites_prompt"] = 0

    rows: list[dict] = []
    seen_replies: set[tuple[str, tuple[str, ...]]] = set()
    expand_stats: collections.Counter = collections.Counter()

    for s_idx in range(samples):
        backend = backend_factory(seed + s_idx)
        dialogs = []
        for case in cases:
            persona = P.PERSONAS.pick(rng, "train")
            teacher_sys = TEACHER_SYSTEM_PROMPT.format(name=persona)
            train_sys = P.SYSTEM_L1.pick(rng, "train").replace("{name}", persona)
            dialogs.append({
                "case": case,
                "teacher_sys": teacher_sys,
                "train_sys": train_sys,
                "replies": [],
                "reasons": [],
                "alive": True,
            })
            stats["rollouts"] += 1

        max_turns = max((len(c.turns) for c in cases), default=0)
        for t in range(max_turns):
            active = [d for d in dialogs if d["alive"] and len(d["case"].turns) > t]
            if not active:
                break
            batch = []
            for d in active:
                msgs = [{"role": "system", "content": d["teacher_sys"]}]
                for j in range(t):
                    msgs.append({"role": "user", "content": d["case"].turns[j]})
                    msgs.append({"role": "assistant", "content": d["replies"][j]})
                msgs.append({"role": "user", "content": d["case"].turns[t]})
                batch.append(msgs)
            outs = backend.generate_full(batch)
            for d, out in zip(active, outs):
                rep = (out.get("content") or "").strip()
                why = (out.get("reasoning") or "").strip()
                ok, fail_reasons, r_drop = _check_single_turn(
                    d["case"], d["replies"], rep, why,
                    max_words=max_words, max_grade=max_grade,
                    max_consec_jaccard=max_consec_jaccard, keep_reasoning=keep_reasoning,
                )
                if not ok:
                    d["alive"] = False
                    if r_drop == "no_reasoning":
                        stats["dropped_no_reasoning"] += 1
                    elif r_drop == "cites_prompt":
                        stats["dropped_cites_prompt"] += 1
                    else:
                        _tally_drop(stats, fail_reasons)
                    continue
                d["replies"].append(rep)
                d["reasons"].append(why)

        for d in dialogs:
            if not d["alive"]:
                continue
            case = d["case"]
            replies = d["replies"]
            reasons = d["reasons"]
            ok, fail_reasons = check_hint_dialogue(
                case, replies,
                max_words=max_words, max_grade=max_grade, max_consec_jaccard=max_consec_jaccard,
            )
            if not ok:
                _tally_drop(stats, fail_reasons)
                continue

            dedup_key = (case.case_id, tuple(replies))
            if dedup_key in seen_replies:
                stats["deduped"] += 1
                continue
            seen_replies.add(dedup_key)

            stats["kept"] += 1
            stats["per_skill_kept"][case.skill] += 1
            if len(replies) == 3:
                stats["three_turn_kept"] += 1
            else:
                stats["four_turn_kept"] += 1

            base_id = f"hint-{case.case_id}-s{s_idx}"
            if keep_reasoning:
                full_msgs = [_replay_message("system", d["train_sys"])]
                for u_text, a_text, r_text in zip(case.turns, replies, reasons):
                    full_msgs.append(_replay_message("user", u_text))
                    full_msgs.append(_replay_message("assistant", a_text, r_text))
                base_row = {
                    "id": base_id,
                    "kind": "hint",
                    "source": "hint-self",
                    "reasoning_effort": train_effort,
                    "tools": None,
                    "messages": full_msgs,
                }
                expanded = RR.expand(base_row, expand_stats)
                rows.extend(expanded)
                stats["rows"] += len(expanded)
            else:
                prefix = [_replay_message("system", d["train_sys"])]
                for t_idx, (u_text, a_text) in enumerate(zip(case.turns, replies)):
                    prefix = prefix + [_replay_message("user", u_text), _replay_message("assistant", a_text)]
                    rows.append({
                        "id": f"{base_id}-t{t_idx}",
                        "kind": "hint",
                        "source": "hint-self",
                        "reasoning_effort": "none",
                        "tools": None,
                        "messages": [dict(m) for m in prefix],
                    })
                    stats["rows"] += 1

    stats["per_skill_kept"] = dict(sorted(stats["per_skill_kept"].items()))
    return rows, stats


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base_url", default="http://localhost:8000/v1")
    ap.add_argument("--api_key_env", default="K5_API_KEY")
    ap.add_argument("--api_key", default="", help="optional direct API key (overrides --api_key_env when set)")
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True, help="output JSONL path for kept hint-ladder replay rows")
    ap.add_argument("--n", type=int, default=DEFAULT_N, help="number of train-split problems to roll out")
    ap.add_argument("--samples", type=int, default=2)
    ap.add_argument("--temperature", type=float, default=0.8)
    ap.add_argument("--reasoning_effort", default="none")
    ap.add_argument("--keep_reasoning", action="store_true",
                    help="keep teacher reasoning on the last assistant turn, drop CITES_PROMPT dialogues")
    ap.add_argument("--train_effort", default="low",
                    help="reasoning_effort written to kept rows when --keep_reasoning is set (default: low; 'default' writes null)")
    ap.add_argument("--max_new_tokens", type=int, default=512)
    ap.add_argument("--concurrency", type=int, default=16)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args(argv)

    cases = build_cases(args.seed, args.n)
    api_key = args.api_key if args.api_key else os.environ.get(args.api_key_env, "")
    effort = _normalize_effort(args.reasoning_effort)
    train_effort = _normalize_effort(args.train_effort)

    def make_backend(run_seed: int):
        be = OpenAIBackend(
            args.base_url,
            args.model,
            api_key,
            args.max_new_tokens,
            args.temperature,
            run_seed,
            args.concurrency,
        )
        if effort is not None:
            be.set_reasoning_effort(effort)
        return be

    rows, stats = rollout_hints(
        cases,
        make_backend,
        seed=args.seed,
        samples=args.samples,
        keep_reasoning=args.keep_reasoning,
        train_effort=train_effort,
    )
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    manifest = {
        "version": __version__,
        "file": os.path.basename(args.out),
        "model": args.model,
        "temperature": args.temperature,
        "reasoning_effort": effort,
        "seed": args.seed,
        **({"keep_reasoning": True, "train_effort": train_effort} if args.keep_reasoning else {}),
        **stats,
    }
    with open(os.path.splitext(args.out)[0] + "_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
