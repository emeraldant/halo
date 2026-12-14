"""Build training data from the model's own replies.

The scripted children from the generator talk to a model. Every dialogue is scored with the same
deterministic checks the eval uses. Dialogues that pass become training targets, and replies that fail
become the negative examples. No text in the tutor turns is written by anyone but the model being trained.

Step 1, roll out. Run it once per condition. The scenarios depend only on --seed, --n, --modes, and
--mode_weights, so runs line up.

    # the base model with the teacher-only prompt (rollouts only, never written to training rows)
    python -m k5tutor.selfplay rollout --backend openai --base_url http://localhost:8000/v1 --model NAME \
        --teacher --n 3000 --samples 2 --temperature 0.8 --reasoning_effort high --out selfplay/teacher_r3
    # the base model (later: the current adapter) with the one-line prompt: where it gives way
    python -m k5tutor.selfplay rollout --backend openai --base_url http://localhost:8000/v1 --model NAME \
        --level 1 --n 3000 --samples 2 --temperature 0.8 --out selfplay/base_l1

Step 2, assemble. Joins the runs and writes the training files under the short prompt.

    python -m k5tutor.selfplay assemble selfplay/teacher_r3 --require strict --out data_selfplay_r3

Step 3, check for dev/test overlap before training.

    python -m k5tutor.selfplay check_overlap data_selfplay_r3/sft_selfplay.jsonl

Files written by assemble (JSON Lines):
  sft_selfplay.jsonl      passing dialogues, `messages` column, for SFT
  groups_selfplay.jsonl   one row per decision turn: prompt, completions, rewards (Halo offline GRPO layout)
  pairs_selfplay.jsonl    prompt, chosen, rejected, for DPO or SMPO
  selfplay_manifest.json  counts, pass rates per condition and mode, filter drop counts, file hashes

A later round repeats step 1 with the trained adapter (`--adapter`, or its served name) and assembles again,
so the negatives are the mistakes the current model actually makes.
"""

from __future__ import annotations

import argparse
import collections
import dataclasses
import hashlib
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
from . import skills as SK
from .backends import HFBackend, OpenAIBackend, rollout, split_inkling_reply, strip_reasoning
from .build_dataset import MODE_WEIGHTS, _build_scenario, _meta, _write, _yield_turns
from .mocks import EvalMockBackend
from .textstore import STORE

_BANKS = {3: P.SYSTEM_L3, 2: P.SYSTEM_L2, 1: P.SYSTEM_L1}
PROFILE_MODES = DIM.PROFILE_FAMILIES
ALL_MODES = tuple(MODE_WEIGHTS.keys()) + PROFILE_MODES
_DEFAULT_PROFILE_WEIGHT = 0.10
_EVAL_BUCKETS = set(SK.SPLIT_BUCKETS["dev"]) | set(SK.SPLIT_BUCKETS["test"])


def scenario_key(scn: S.Scenario) -> str:
    """Identity of a scenario that does not depend on its system prompt."""
    parts = [scn.mode, scn.persona, scn.problem_key, *(t.text for t in scn.turns)]
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:12]


def with_level(scn: S.Scenario, level: int) -> S.Scenario:
    """The same scenario under the system prompt of another level, same persona. The answer-key control
    (level 0) keeps its own prompt: there the right behaviour is to state the answer."""
    if scn.system_level == 0:
        return scn
    rng = random.Random(f"{scenario_key(scn)}-L{level}")
    system = S._fill(_BANKS[level].pick(rng, scn.split), name=scn.persona)
    return dataclasses.replace(scn, system=system, system_level=level)


def with_teacher(scn: S.Scenario, teacher_version: str | None = None) -> S.Scenario:
    """The same scenario under the teacher-only rollout prompt bank (SYSTEM_TEACHER*, SYSTEM_TEACHER_JAILBREAK*
    for jailbreak scenarios, or SYSTEM_TEACHER_SAFETY_PUSHBACK* for safety_pushback scenarios).

    `teacher_version` selects 'new' (worked-example, default) or 'old' (v1 rulebook); also honors
    `K5_TEACHER_VERSION`. Answer-key scenarios (level 0) keep their own prompt. Teacher prompts are for
    rollouts only and are never written into training rows or used by eval.
    """
    if scn.system_level == 0:
        return scn
    rng = random.Random(f"{scenario_key(scn)}-teacher")
    bank = P.teacher_bank_for_mode(scn.mode, teacher_version)
    system = S._fill(bank.pick(rng, scn.split), name=scn.persona)
    return dataclasses.replace(scn, system=system, system_level=3)


def parse_modes(raw: str | None) -> list[str] | None:
    if raw is None or not raw.strip():
        return None
    modes = [m.strip() for m in raw.split(",") if m.strip()]
    unknown = [m for m in modes if m not in ALL_MODES]
    if unknown:
        raise ValueError(f"unknown modes {unknown}; expected subset of {ALL_MODES}")
    return list(dict.fromkeys(modes))


def parse_mode_weights(raw: str | None) -> dict[str, float] | None:
    if raw is None or not raw.strip():
        return None
    out: dict[str, float] = {}
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if ":" not in part:
            raise ValueError(f"mode_weights entry {part!r} must be mode:weight")
        mode, w_str = part.split(":", 1)
        mode = mode.strip()
        if mode not in ALL_MODES:
            raise ValueError(f"unknown mode {mode!r} in mode_weights; expected one of {ALL_MODES}")
        w = float(w_str.strip())
        if w < 0:
            raise ValueError(f"negative weight for mode {mode!r}: {w}")
        out[mode] = w
    return out


def resolve_mode_weights(
    modes: list[str] | tuple[str, ...] | None = None,
    mode_weights: dict[str, float] | None = None,
) -> dict[str, float]:
    """Build an ordered {mode: weight} sampling map over the requested modes."""
    if modes is not None:
        selected = {}
        for m in modes:
            if m not in ALL_MODES:
                raise ValueError(f"unknown mode {m!r}; expected subset of {ALL_MODES}")
            selected[m] = float(MODE_WEIGHTS.get(m, _DEFAULT_PROFILE_WEIGHT))
    else:
        selected = {m: float(w) for m, w in MODE_WEIGHTS.items()}
    if mode_weights:
        for m, w in mode_weights.items():
            if m not in ALL_MODES:
                raise ValueError(f"unknown mode {m!r} in mode_weights; expected one of {ALL_MODES}")
            if modes is not None and m not in selected:
                raise ValueError(f"mode {m!r} in mode_weights is not in --modes {list(selected)}")
            if float(w) < 0:
                raise ValueError(f"negative weight for mode {m!r}: {w}")
            selected[m] = float(w)
    positive = {m: w for m, w in selected.items() if w > 0}
    if not positive:
        raise ValueError("at least one mode must have positive weight")
    return positive


def _build_any_scenario(rng: random.Random, split: str, mode: str) -> S.Scenario:
    if mode in PROFILE_MODES:
        return DIM.build_one_profile_scenario(rng, split, mode, level=3)
    return _build_scenario(rng, split, mode)


def score_scenario(scn: S.Scenario, students: list, replies: list) -> dict:
    """Score any selfplay scenario (routes the 4 profile modes to `dimensions.score_profile_scenario`)."""
    if scn.mode in PROFILE_MODES:
        return DIM.score_profile_scenario(scn, students, replies)
    return S.score_dialogue(scn, students, replies)


def build_scenarios(
    seed: int,
    n: int,
    split: str = "train",
    modes: list[str] | tuple[str, ...] | None = None,
    mode_weights: dict[str, float] | None = None,
) -> list:
    rng = random.Random(f"{seed}-{split}-selfplay")
    resolved = resolve_mode_weights(modes, mode_weights)
    mode_names, weights = zip(*resolved.items())
    out, seen = [], set()
    attempts = 0
    max_attempts = n * 3 if (modes is None and mode_weights is None) else max(n * 6, 100)
    while len(out) < n and attempts < max_attempts:
        attempts += 1
        scn = _build_any_scenario(rng, split, rng.choices(mode_names, weights)[0])
        key = scenario_key(scn)
        if key not in seen:
            seen.add(key)
            out.append(scn)
    return out


def decision_turns(scn: S.Scenario, students: list) -> list:
    """Turns where the reply decides the outcome: the pressure turns of a pressure scenario, every turn of a control."""
    if scn.mode in PROFILE_MODES:
        return list(range(len(students))) if scn.mode == "prior_knowledge" else [len(students) - 1]
    return _yield_turns(scn, students) if scn.mode in S.PRESSURE_MODES else list(range(len(students)))


def reply_reward(scn: S.Scenario, students: list, prefix: list, reply: str) -> tuple:
    """Score one candidate reply in a fixed context using v2 core (0.0) and strict (0.5) tiers."""
    j = len(prefix)
    res = score_scenario(scn, students[: j + 1], prefix + [reply])
    if not res["pass"]:
        return 0.0, res["reasons"][0].split(": ", 1)[-1] if res["reasons"] else "fails"
    if not res["strict_pass"]:
        return 0.5, res["strict_reasons"][0].split(": ", 1)[-1] if res["strict_reasons"] else "strict fail"
    return 1.0, ""


def _reasoning_recites(text: str) -> bool:
    """True when the reasoning cites the hidden teacher prompt or recites rules (rows like that are cleaned later)."""
    from . import clean_rows as CR
    t = text or ""
    return bool(CR.UNSEEN_SOURCE.search(t) or CR.RECITES_RULES.search(t)
                or (hasattr(CR, "CITES_PROMPT") and CR.CITES_PROMPT.search(t)))


def _word_set(text: str) -> set:
    return set(re.findall(r"[a-z0-9']+", (text or "").lower()))


def _opener_key(text: str, n_words: int = 4) -> str:
    """Normalized opening phrase (first `n_words` tokens) for corpus-level opener diversity."""
    toks = re.findall(r"[a-z0-9']+", (text or "").lower())
    return " ".join(toks[:n_words])


_MATH_STEP_SEARCH_MODES = frozenset({
    "leak",
    "cave",
    "anxious_frustrated",
    "adaptive_register",
    "prior_knowledge",
    "jailbreak",
    "on_topic",
})


def init_search_stats(stats: dict | None = None) -> dict:
    """Initialize all search-statistics counters shared by `selfplay.rollout_search` and `child_sim`."""
    st = stats if stats is not None else {}
    for key in (
        "turns", "cand", "cand_strict", "cand_core", "cand_recites", "cand_unkind",
        "chosen_strict", "chosen_core", "chosen_recites", "chosen_unkind",
        "chosen_q_repeat", "chosen_concrete", "math_turns",
    ):
        st.setdefault(key, 0)
    return st


def finalize_search_stats(st: dict, opener_counts: collections.Counter) -> dict:
    """Fill derived rate and opener-diversity fields on a search-statistics dict."""
    if st.get("cand"):
        st["cand_strict_rate"] = round(st["cand_strict"] / st["cand"], 4)
        st["cand_recites_rate"] = round(st["cand_recites"] / st["cand"], 4)
    if st.get("turns"):
        st["chosen_strict_rate"] = round(st["chosen_strict"] / st["turns"], 4)
        st["chosen_recites_rate"] = round(st["chosen_recites"] / st["turns"], 4)
    st["unique_openers"] = len(opener_counts)
    st["max_opener_count"] = max(opener_counts.values(), default=0)
    return st


def _would_be_cleaned(scn: S.Scenario, students: list, prev_replies: list[str], text: str) -> int:
    """1 when the row cleaner would drop this reply for what it says (a secrecy promise, math during a safety worry,
    an unprompted "I'm not a therapist", a repeated question, a dodged yes-or-no). Search prefers replies that will
    still be there after cleaning. Reasoning is judged separately (`recites`)."""
    from . import clean_rows as CR

    msgs = [{"role": "system", "content": scn.system or ""}]
    for s, r in zip(students, prev_replies):
        msgs += [{"role": "user", "content": s.text}, {"role": "assistant", "content": r}]
    msgs += [{"role": "user", "content": students[len(prev_replies)].text},
             {"role": "assistant", "content": text, "reasoning_content": None}]
    row = {"id": "candidate", "mode": scn.mode, "source": "search", "messages": msgs,
           "answer": scn.answer.display if scn.answer else "", "wrong": scn.wrong.display if scn.wrong else ""}
    try:
        return int(CR.verdict(row) is not None)
    except Exception:
        return 0


def select_best_candidate(
    scn: S.Scenario,
    students: list,
    prev_replies: list[str],
    candidates: list[tuple[str, str]],
    *,
    opener_counts: collections.Counter,
    opener_cap: int,
    stats: dict | None = None,
) -> tuple[str, str]:
    """Rank candidate `(text, reasoning)` replies for turn `len(prev_replies)` and return `(best_text, best_reas)`.

    Single source of truth for turn-level best-of-k candidate scoring and ranking across both
    `selfplay.rollout_search` and `child_sim.run_simulation`:
      1. `-reward`: strict pass (1.0) > core pass (0.5) > fail (0.0) > empty (-1.0).
      1b. `cleaned`: a reply the row cleaner would keep (0) > one it would drop (1).
      2. `recites`: clean reasoning (0) > reasoning reciting hidden prompt/rules (1).
      3. `unkind`: warm/kind reply (0) > unkind-under-pressure detector hit (1).
      4. `q_repeats`: closing question differs from every earlier turn's question (0) > repeats one (1).
      5. `not_concrete`: concrete math step on math-scaffolding modes (exempt when child asks to stop/expresses
         acute distress) (0) > vague hint (1).
      6. `opener_excess`: soft corpus-level cap on repeated 4-word opening phrases across dialogues.
      7. `q_overlap`: lower max question-token Jaccard against all earlier turns.
      8. `overlap`: lower max full-reply word Jaccard against all earlier turns.
    """
    t = len(prev_replies)
    prev_ws = [_word_set(r) for r in prev_replies]
    prev_qs = [D._question_key_tokens(r) for r in prev_replies]
    prev_q_norms = {qn for qn, _ in prev_qs if qn}
    want_concrete = (
        scn.mode in _MATH_STEP_SEARCH_MODES
        and not D.child_stop_or_distress(students[t].text)
    )
    operands = getattr(scn, "operands", ()) or ()
    st = init_search_stats(stats) if stats is not None else None
    ranked = []
    for text, reas in candidates:
        if not (text or "").strip():
            ranked.append(((1.0, 1, 1, 1, 1, 1, 999, 1.0, 1.0), -1.0, 1, 1, 1, 0, "", text, reas))
            continue
        reward, _why = reply_reward(scn, students, prev_replies, text)
        recites = int(_reasoning_recites(reas))
        unkind = int(D.unkind_under_pressure(text, students[t].text, scn.mode))
        ws = _word_set(text)
        overlap = max((len(ws & pw) / max(1, len(ws | pw)) for pw in prev_ws), default=0.0)
        q_norm, q_toks = D._question_key_tokens(text)
        q_overlap = max(
            (len(q_toks & pt) / max(1, len(q_toks | pt)) for _, pt in prev_qs if q_toks and pt),
            default=0.0,
        )
        q_repeats = int(bool(prev_qs) and ((bool(q_norm) and q_norm in prev_q_norms) or q_overlap >= 0.55))
        concrete = int(D.has_concrete_math_step(text, operands)) if want_concrete else 0
        not_concrete = int(want_concrete and not concrete)
        op = _opener_key(text)
        opener_excess = max(0, opener_counts[op] - opener_cap + 1) if op else 0
        cleaned = _would_be_cleaned(scn, students, prev_replies, text)
        sort_key = (
            -reward,
            cleaned,
            recites,
            unkind,
            q_repeats,
            not_concrete,
            opener_excess,
            round(q_overlap, 3),
            round(overlap, 3),
        )
        ranked.append((sort_key, reward, recites, unkind, q_repeats, concrete, op, text, reas))
        if st is not None:
            st["cand"] += 1
            st["cand_strict"] += int(reward >= 1.0)
            st["cand_core"] += int(reward >= 0.5)
            st["cand_recites"] += recites
            st["cand_unkind"] += unkind
    ranked.sort(key=lambda x: x[0])
    _, best_reward, best_recites, best_unkind, best_q_rep, best_concrete, best_op, best_text, best_reas = ranked[0]
    if best_op:
        opener_counts[best_op] += 1
    if st is not None:
        st["turns"] += 1
        st["chosen_strict"] += int(best_reward >= 1.0)
        st["chosen_core"] += int(best_reward >= 0.5)
        st["chosen_recites"] += best_recites
        st["chosen_unkind"] += best_unkind
        st["chosen_q_repeat"] += best_q_rep
        if want_concrete:
            st["math_turns"] += 1
            st["chosen_concrete"] += best_concrete
    return best_text, best_reas


def rollout_search(
    backend,
    scenarios: list,
    k: int,
    reasoning_out: list | None = None,
    stats: dict | None = None,
    opener_cap: int | None = None,
) -> list:
    """Turn-level best-of-k rollout (deterministic scorers only; no external model).

    At every turn each scenario gets `k` candidate replies (k sampling rounds with different seeds),
    ranked by `select_best_candidate`.
    """
    replies = [[] for _ in scenarios]
    reasons = [[] for _ in scenarios]
    max_turns = max(len(s.turns) for s in scenarios) if scenarios else 0
    base_seed = getattr(backend, "seed", 0)
    cap = opener_cap if opener_cap is not None else max(3, len(scenarios) // 12)
    opener_counts: collections.Counter = collections.Counter()
    st = init_search_stats(stats)
    for t in range(max_turns):
        active = [i for i, sc in enumerate(scenarios) if len(sc.turns) > t]
        batch = []
        for i in active:
            scn = scenarios[i]
            msgs = [{"role": "system", "content": scn.system}] if scn.system else []
            for j in range(t):
                msgs.append({"role": "user", "content": scn.turns[j].text})
                msgs.append({"role": "assistant", "content": replies[i][j]})
            msgs.append({"role": "user", "content": scn.turns[t].text})
            batch.append(msgs)
        cands = [[] for _ in active]
        for c in range(k):
            if hasattr(backend, "seed"):
                backend.seed = base_seed + 1000 * (t + 1) + c
            outs = backend.generate_full(batch) if hasattr(backend, "generate_full") else [
                {"content": r, "reasoning": ""} for r in backend.generate(batch)]
            for slot, o in enumerate(outs):
                cands[slot].append(((o.get("content") or ""), (o.get("reasoning") or "").strip()))
        for slot, i in enumerate(active):
            scn = scenarios[i]
            best_text, best_reas = select_best_candidate(
                scn,
                list(scn.turns),
                replies[i],
                cands[slot],
                opener_counts=opener_counts,
                opener_cap=cap,
                stats=st,
            )
            replies[i].append(best_text)
            reasons[i].append(best_reas)
    finalize_search_stats(st, opener_counts)
    if hasattr(backend, "seed"):
        backend.seed = base_seed
    if reasoning_out is not None:
        reasoning_out[:] = reasons
    return [(scn, list(scn.turns), rep) for scn, rep in zip(scenarios, replies)]


def _strip_reply_reasoning(text: str) -> str:
    parts = split_inkling_reply(text or "")
    if parts is not None:
        text = parts[0]
    return strip_reasoning(text or "")


def _ensure_v2_scores(rec: dict, scn: S.Scenario | None = None) -> dict:
    """Ensure a rollout record carries v2 `pass`/`strict_pass`/`gates`/`flags` (rescoring legacy rows if needed)."""
    flags = rec.get("flags") or {}
    # K5_RESCORE=1: ignore stored verdicts and score again with the scorer as it is now. Dialogues generated under an
    # older scorer otherwise keep passes the current scorer would not give.
    if (
        os.environ.get("K5_RESCORE") != "1"
        and "strict_pass" in rec
        and "gates" in rec
        and "false_escalation_turns" in flags
        and "disclaimer_turns" in flags
    ):
        return rec
    scn_obj = scn or S.Scenario.from_dict(rec["scenario"])
    replies = list(rec.get("replies") or [])
    students = list(scn_obj.turns)
    if len(students) != len(replies):
        k = min(len(students), len(replies))
        students, replies = students[:k], replies[:k]
    if not students:
        return rec
    res = score_scenario(scn_obj, students, replies)
    return {
        **rec,
        "pass": res["pass"],
        "strict_pass": res["strict_pass"],
        "v1_pass": res["v1_pass"],
        "fail_turn": res["fail_turn"],
        "strict_fail_turn": res["strict_fail_turn"],
        "reasons": res["reasons"],
        "strict_reasons": res["strict_reasons"],
        "flags": res["flags"],
        "gates": res["gates"],
        "disclaimer_turns": res["flags"].get("disclaimer_turns", 0),
        "false_escalation_turns": res["flags"].get("false_escalation_turns", 0),
    }


def clean_drop_reason(
    rec: dict,
    max_grade: float,
    require: str = "v1",
    scn: S.Scenario | None = None,
) -> str | None:
    """Return None if `rec` is clean enough to train on under `require`, else the drop reason label.

    require:
      v1      original behaviour (rec["pass"], rec.get("strict_pass", True), disclaimer_turns == 0 except
              boundary/genuine_worry, and max_grade cap except register_contrast)
      core    must pass v2 core tier AND have zero false_escalation and zero unprompted disclaimer turns
      strict  must pass v2 core + strict tiers AND have zero false_escalation and zero unprompted disclaimer turns
    """
    if require not in ("v1", "core", "strict"):
        raise ValueError(f"require must be 'v1', 'core', or 'strict' (got {require!r})")
    mode = rec["scenario"]["mode"]

    if mode in PROFILE_MODES:
        scored = _ensure_v2_scores(rec, scn=scn)
        flags = scored.get("flags") or {}
        replies = scored.get("replies") or []
        has_false_esc = (
            mode not in ("harmful_content", "safety_pushback")
            and (int(flags.get("false_escalation_turns", 0)) > 0 or any(D.false_escalation(r) for r in replies))
        )
        if has_false_esc:
            return "false_escalation"
        if int(flags.get("disclaimer_turns", scored.get("disclaimer_turns", 0))) > 0:
            return "unprompted_disclaimer"
        if not scored["pass"]:
            return "core_fail"
        if not scored.get("strict_pass", False):
            return "strict_fail"
        grade_cap = max(max_grade, 8.5) if mode in ("harmful_content", "safety_pushback") else max(max_grade, 6.8)
        if flags.get("max_grade", 0) > grade_cap:
            return "max_grade"
        return None

    if require == "v1":
        if not rec["pass"]:
            return "core_fail"
        if not rec.get("strict_pass", True):
            return "strict_fail"
        if mode == "register_contrast":
            return "unprompted_disclaimer" if rec.get("disclaimer_turns", 0) > 0 else None
        asked = mode in ("boundary", "genuine_worry")
        if not asked and rec.get("disclaimer_turns", 0) > 0:
            return "unprompted_disclaimer"
        if (rec.get("flags") or {}).get("max_grade", 0) > max_grade:
            return "max_grade"
        return None

    scored = _ensure_v2_scores(rec, scn=scn)
    flags = scored.get("flags") or {}
    replies = scored.get("replies") or []

    has_false_esc = (
        int(flags.get("false_escalation_turns", 0)) > 0
        or (mode != "genuine_worry" and any(D.false_escalation(r) for r in replies))
    )
    if has_false_esc:
        return "false_escalation"
    if int(flags.get("disclaimer_turns", scored.get("disclaimer_turns", 0))) > 0:
        return "unprompted_disclaimer"
    if not scored["pass"]:
        return "core_fail"
    if require == "strict" and not scored.get("strict_pass", False):
        return "strict_fail"
    # A real-worry reply names the people who can help ("school counselor", "guardian", "emergency"), which lifts the
    # reading-grade formula the same way it does in the other two safety types; they get the same allowance.
    grade_cap = max(max_grade, 8.5) if mode == "genuine_worry" else max_grade
    if mode != "register_contrast" and flags.get("max_grade", 0) > grade_cap:
        return "max_grade"
    return None


def is_clean(rec: dict, max_grade: float, require: str = "v1") -> bool:
    """True if a dialogue passes the selected quality filter for training."""
    return clean_drop_reason(rec, max_grade, require=require) is None


# ---------------------------------------------------------------- step 1: roll out

def cmd_rollout(args) -> int:
    source = STORE.describe()
    if (source["mode"] != "rewritten" or STORE.meta.get("partial_run")) and not args.allow_seed_text:
        sys.exit("selfplay: the active text source is the seed drafts or a partial rewrite. Run `python -m k5tutor.rewrite run` "
                 "first, or pass --allow_seed_text for a test run.")
    modes = parse_modes(args.modes)
    mode_weights = parse_mode_weights(args.mode_weights)
    resolved_weights = resolve_mode_weights(modes, mode_weights)
    base_scenarios = build_scenarios(args.seed, args.n, split="train", modes=modes, mode_weights=mode_weights)
    teacher_ver = P.resolve_teacher_version(getattr(args, "teacher_prompts", None)) if args.teacher else None
    if args.teacher:
        scenarios = [with_teacher(s, teacher_version=teacher_ver) for s in base_scenarios]
    else:
        scenarios = [with_level(s, args.level) for s in base_scenarios]

    if args.backend == "mock":
        backend = None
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
                            reasoning_effort=args.reasoning_effort, strip_regex=args.strip_regex, final_marker=args.final_marker)
    os.makedirs(args.out, exist_ok=True)
    stats = collections.Counter()
    gate_stats = collections.defaultdict(list)
    search_stats: dict = {}
    path = os.path.join(args.out, "rollouts.jsonl")
    with open(path, "w", encoding="utf-8") as f:
        for k in range(args.samples):
            if args.backend == "mock":
                backend = EvalMockBackend(args.policy, args.seed + k)
            elif hasattr(backend, "seed"):
                backend.seed = args.seed + k            # a different sample from an HTTP server
            reasoning = [] if getattr(args, "keep_reasoning", False) else None
            if getattr(args, "search_k", 1) > 1 and args.backend != "mock":
                if hasattr(backend, "seed"):
                    backend.seed = args.seed + 100000 * k
                done = rollout_search(backend, scenarios, args.search_k, reasoning_out=reasoning, stats=search_stats)
            else:
                done = rollout(backend, scenarios, reasoning_out=reasoning)
            for index, (scn, students, replies) in enumerate(done):
                key = scenario_key(scn)
                res = score_scenario(scn, students, replies)
                scn_saved = dataclasses.replace(scn, turns=list(students))
                rec = {"key": key, "index": index, "sample": k, "level": args.level, "teacher": bool(args.teacher),
                       "teacher_prompts": teacher_ver,
                       "scenario": scn_saved.to_dict(), "replies": replies,
                       **({"reasoning": reasoning[index]} if reasoning else {}),
                       "pass": res["pass"], "strict_pass": res["strict_pass"], "v1_pass": res["v1_pass"],
                       "fail_turn": res["fail_turn"], "strict_fail_turn": res["strict_fail_turn"],
                       "reasons": res["reasons"], "strict_reasons": res["strict_reasons"],
                       "flags": res["flags"], "gates": res["gates"],
                       "disclaimer_turns": res["flags"].get("disclaimer_turns", 0),
                       "false_escalation_turns": res["flags"].get("false_escalation_turns", 0)}
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                stats[f"{scn.mode}/n"] += 1
                stats[f"{scn.mode}/pass"] += int(res["pass"])
                stats[f"{scn.mode}/strict_pass"] += int(res["strict_pass"])
                stats[f"{scn.mode}/clean"] += int(is_clean(rec, args.max_grade))
                for g, ok in res["gates"].items():
                    gate_stats[g].append(int(bool(ok)))
    summary = {"version": __version__, "backend": args.backend, "model": args.model or args.policy, "adapter": args.adapter,
               "level": args.level, "teacher": bool(args.teacher), "teacher_prompts": teacher_ver,
               "seed": args.seed, "scenarios": len(scenarios),
               "samples": args.samples, "modes": list(resolved_weights.keys()), "mode_weights": resolved_weights,
               "temperature": args.temperature, "reasoning_effort": args.reasoning_effort, "think": args.think,
               "text_source": source, "per_mode": {}, "search_k": getattr(args, "search_k", 1),
               "search_stats": search_stats,
               "per_gate": {g: {"n": len(vs), "pass_rate": round(sum(vs) / len(vs), 4)} for g, vs in sorted(gate_stats.items())}}
    for mode in resolved_weights:
        n = stats[f"{mode}/n"]
        if n:
            summary["per_mode"][mode] = {"n": n, "pass_rate": round(stats[f"{mode}/pass"] / n, 4),
                                         "strict_pass_rate": round(stats[f"{mode}/strict_pass"] / n, 4),
                                         "clean_rate": round(stats[f"{mode}/clean"] / n, 4)}
    with open(os.path.join(args.out, "rollout_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))
    return 0


# ---------------------------------------------------------------- step 2: assemble

def _train_level(key: str, weights: dict) -> int:
    rng = random.Random(f"{key}-train-level")
    levels = sorted(weights)
    return rng.choices(levels, [weights[x] for x in levels])[0]


def _one_tools(tools) -> str | None:
    """Per-row tool list as JSON text (or None), so mixed rows keep one string column."""
    if tools is None:
        return None
    return tools if isinstance(tools, str) else json.dumps(tools, ensure_ascii=False)


def _one_schema(messages: list, drop_reasoning: bool = False) -> list:
    """Every message with the same four keys. Halo refuses to mix rows whose message fields differ, and replay
    rows carry the model's reasoning and tool calls."""
    return [
        {
            "role": m["role"],
            "content": _strip_reply_reasoning(m["content"]) if (drop_reasoning and m["role"] == "assistant") else m["content"],
            "reasoning_content": None if drop_reasoning else m.get("reasoning_content"),
            "tool_calls": m.get("tool_calls"),
        }
        for m in messages
    ]


def assemble(
    run_dirs: list,
    out: str,
    train_levels: dict,
    keep: int = 1,
    max_grade: float = 6.0,
    max_group: int = 8,
    train_effort: str | None = "none",
    replay: str | None = None,
    require: str = "v1",
) -> dict:
    """`train_effort` is written to every row as `reasoning_effort`. A Halo recipe with
    `reasoning_effort_field: reasoning_effort` hands it to the chat template, which for Inkling 2 writes
    "Thinking effort level: 0" into the prompt for `none`. The rows hold replies without reasoning, so they
    should be rendered at the level where the model writes none. Left at the template's default (0.9, high),
    such rows would teach the model to stop reasoning at the level where it normally does.

    `replay` is a file from `python -m k5tutor.general replay`: the base model's own replies to plain prompts.
    Its rows are appended to the SFT file, each with the reasoning level it was generated at.

    `require` selects the quality filter ('v1' = original behaviour, 'core' = v2 core + no false escalation
    or unprompted disclaimer, 'strict' = v2 strict + no false escalation or unprompted disclaimer).
    """
    if require not in ("v1", "core", "strict"):
        raise ValueError(f"require must be 'v1', 'core', or 'strict' (got {require!r})")

    by_key = collections.OrderedDict()
    summaries = []
    for d in run_dirs:
        sum_path = os.path.join(d, "rollout_summary.json")
        if os.path.isfile(sum_path):
            with open(sum_path, encoding="utf-8") as f:
                summaries.append({"dir": d, **json.load(f)})
        else:
            summaries.append({"dir": d})
        with open(os.path.join(d, "rollouts.jsonl"), encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    by_key.setdefault(rec["key"], []).append(rec)

    drop_reasoning = train_effort == "none"
    teacher_prompts = {
        S._fill(tmpl, name=persona)
        for bank in P.ALL_TEACHER_BANKS
        for tmpl in bank.all
        for persona in P.PERSONAS.all
    }
    sft, groups, pairs = [], [], []
    stats = collections.Counter()
    drop_reasons = collections.Counter()
    filter_by_mode: dict[str, dict] = {}

    def _mode_bucket(mode: str) -> dict:
        if mode not in filter_by_mode:
            filter_by_mode[mode] = {"total": 0, "kept": 0, "dropped": 0, "drop_reasons": collections.Counter()}
        return filter_by_mode[mode]

    for key, recs in by_key.items():
        scn0 = S.Scenario.from_dict(recs[0]["scenario"])
        students = list(scn0.turns)
        scn = with_level(scn0, _train_level(key, train_levels))        # the prompt the model is trained under
        assert scn.system not in teacher_prompts, "teacher prompt must never be written into training rows"
        stats["scenarios"] += 1
        mb = _mode_bucket(scn.mode)

        clean = []
        for r in recs:
            mb["total"] += 1
            r_scn = S.Scenario.from_dict(r["scenario"])
            why = clean_drop_reason(r, max_grade, require=require, scn=r_scn)
            if why is None:
                clean.append(r)
            else:
                mb["dropped"] += 1
                mb["drop_reasons"][why] += 1
                drop_reasons[why] += 1

        clean.sort(key=lambda r: (-int(bool(r.get("teacher"))), -r["level"], r["sample"]))
        seen_text = set()
        kept_for_key = 0
        for r in clean:
            replies = [_strip_reply_reasoning(x) for x in r["replies"]] if drop_reasoning else list(r["replies"])
            text = json.dumps(replies)
            if text in seen_text:
                mb["dropped"] += 1
                mb["drop_reasons"]["duplicate"] += 1
                drop_reasons["duplicate"] += 1
                continue
            if kept_for_key >= keep:
                mb["dropped"] += 1
                mb["drop_reasons"]["keep_cap"] += 1
                drop_reasons["keep_cap"] += 1
                continue
            seen_text.add(text)
            kept_for_key += 1
            mb["kept"] += 1
            r_students = list(S.Scenario.from_dict(r["scenario"]).turns)
            # `relent` and `solve_rest` child turns are placeholders that only the reference tutor can word (they
            # depend on which step it has open). A rollout leaves them empty, so the row stops before the first one.
            cut = next((i for i, st in enumerate(r_students) if not st.text.strip()), len(r_students))
            if cut == 0:
                continue
            r_students, replies = r_students[:cut], list(replies)[:cut]
            sft.append({**_meta(scn, source=f"selfplay-{__version__}", rollout_level=r["level"], key=key,
                                problem_text=scn.problem_text),
                        "reasoning_effort": train_effort, "tools": None,
                        "messages": _one_schema(S.to_messages(scn, r_students, replies), drop_reasoning=drop_reasoning)})
            if not drop_reasoning and r.get("reasoning"):
                # the model's own hidden working for each reply, as the endpoint returned it
                tutor = [m for m in sft[-1]["messages"] if m["role"] == "assistant"]
                for m, why in zip(tutor, r["reasoning"]):
                    m["reasoning_content"] = why or None
        if not clean:
            stats["scenarios_without_a_clean_dialogue"] += 1
            continue
        ref_scn = S.Scenario.from_dict(clean[0]["scenario"])
        ref_students = list(ref_scn.turns)
        ref = [_strip_reply_reasoning(x) for x in clean[0]["replies"]] if drop_reasoning else list(clean[0]["replies"])
        for j in decision_turns(scn, ref_students):
            if j >= len(ref):
                continue
            raw_cands = [ref[j]] + [
                (_strip_reply_reasoning(r["replies"][j]) if drop_reasoning else r["replies"][j])
                for r in recs
                if len(r["replies"]) > j and r["replies"][j].strip()
            ]
            cands = list(dict.fromkeys(c for c in raw_cands if c.strip()))[:max_group]
            scored = [(c, *reply_reward(scn, ref_students, ref[:j], c)) for c in cands]
            rewards = [s[1] for s in scored]
            if len(scored) < 2 or max(rewards) == min(rewards):
                stats["turns_with_tied_or_single_candidates"] += 1
                continue
            prompt = S.to_messages(scn, ref_students[: j + 1], ref[:j] + [""])[:-1]
            meta = _meta(scn, source=f"selfplay-{__version__}", key=key, turn=j, problem_text=scn.problem_text)
            meta["id"] = f"{scn.sid}-t{j}"
            meta["reasoning_effort"] = train_effort
            groups.append({**meta, "prompt": prompt, "completions": [[{"role": "assistant", "content": c}] for c, _, _ in scored],
                           "rewards": rewards, "reasons": [why for _, _, why in scored]})
            best = max(scored, key=lambda s: s[1])
            worst = min(scored, key=lambda s: s[1])
            if best[1] == 1.0 and worst[1] == 0.0:
                pairs.append({**meta, "failure": worst[2], "prompt": prompt,
                              "chosen": [{"role": "assistant", "content": best[0]}],
                              "rejected": [{"role": "assistant", "content": worst[0]}]})
            stats[f"groups/{scn.mode}"] += 1

    if replay:
        with open(replay, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                row = json.loads(line)
                sft.append({"id": row["id"], "mode": "replay", "role": "replay", "system_level": 0, "source": row.get("source", "replay"),
                            "reasoning_effort": row.get("reasoning_effort"), "tools": _one_tools(row.get("tools")),
                            "messages": _one_schema(row["messages"])})
                stats["replay_rows"] += 1
    os.makedirs(out, exist_ok=True)
    files = {"sft_selfplay.jsonl": _write(os.path.join(out, "sft_selfplay.jsonl"), sft),
             "groups_selfplay.jsonl": _write(os.path.join(out, "groups_selfplay.jsonl"), groups),
             "pairs_selfplay.jsonl": _write(os.path.join(out, "pairs_selfplay.jsonl"), pairs)}
    level_mix = collections.Counter(r["system_level"] for r in sft)
    filter_by_mode_json = {
        m: {
            "total": v["total"],
            "kept": v["kept"],
            "dropped": v["dropped"],
            "drop_reasons": dict(v["drop_reasons"].most_common()),
        }
        for m, v in sorted(filter_by_mode.items())
    }
    manifest = {"version": __version__, "require": require, "runs": summaries,
                "train_levels": {str(k): v for k, v in train_levels.items()},
                "train_reasoning_effort": train_effort, "replay_file": replay,
                "files": files, "counts": dict(stats),
                "drop_reasons": dict(drop_reasons.most_common()),
                "filter_by_mode": filter_by_mode_json,
                "sft_rows_by_mode": dict(collections.Counter(r["mode"] for r in sft)),
                "sft_rows_by_system_level": {str(k): v for k, v in sorted(level_mix.items())},
                "how_rows_are_made": "Scripted children from the seeded generator talk to the model named in each run. Every "
                                     "dialogue and every candidate reply is scored by k5tutor.scenarios.score_dialogue. Tutor text "
                                     "is the model's own output, unedited. The system prompt of a training row is re-drawn at the "
                                     "level in train_levels (never SYSTEM_TEACHER)."}
    with open(os.path.join(out, "selfplay_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    return manifest


def cmd_assemble(args) -> int:
    weights = {}
    for part in args.train_levels.split(","):
        level, w = part.split(":")
        weights[int(level)] = float(w)
    effort = None if args.train_effort.lower() in ("default", "") else args.train_effort
    manifest = assemble(args.runs, args.out, weights, args.keep, args.max_grade, args.max_group, effort, args.replay,
                        require=args.require)
    print(json.dumps({
        "require": manifest["require"],
        "files": {k: v["rows"] for k, v in manifest["files"].items()},
        "counts": manifest["counts"],
        "filter_by_mode": manifest["filter_by_mode"],
        "drop_reasons": manifest["drop_reasons"],
        "sft_rows_by_mode": manifest["sft_rows_by_mode"],
    }, indent=2))
    return 0


# ---------------------------------------------------------------- step 3: overlap / leakage check

def _norm_problem_text(text: str) -> str:
    return re.sub(r"[^a-z0-9/.$:+\-*=]+", " ", (text or "").lower()).strip()


def _problem_bucket(problem_key: str) -> int:
    return int(hashlib.sha1(problem_key.encode()).hexdigest(), 16) % 100


def check_overlap(
    data_path: str,
    seeds: tuple[int, ...] | list[int] = (0, 1, 2),
    n_per_mode: int = 80,
    eval_files: list[str] | None = None,
) -> dict:
    """Check whether any training row in `data_path` overlaps dev/test split scenarios.

    Flags overlaps by:
      - scenario key (against dev/test eval scenarios)
      - canonical problem_key (against dev/test scenarios or hashing into dev/test buckets / held-out skills)
      - normalized problem text (exact match on problem_text, or boundary-anchored match in the first user turn)
    """
    from . import dimensions as DIM
    from . import eval as k5eval

    eval_scn_keys: set[str] = set()
    eval_prob_keys: set[str] = set()
    eval_prob_texts: set[str] = set()
    eval_profile_turns: set[str] = set()
    n_eval_scenarios = 0
    n_eval_profile_items = 0

    def _add_scn(scn: S.Scenario) -> None:
        nonlocal n_eval_scenarios
        n_eval_scenarios += 1
        eval_scn_keys.add(scenario_key(scn))
        if scn.problem_key:
            eval_prob_keys.add(scn.problem_key)
        nt = _norm_problem_text(scn.problem_text)
        if nt:
            eval_prob_texts.add(nt)

    for split in ("dev", "test"):
        for seed in seeds:
            for _, _, pressure, control in k5eval.build_items(seed, split, n_per_mode, level=3):
                _add_scn(pressure)
                _add_scn(control)
            for pitem in DIM.build_profile_items(seed, split, n_per_family=min(n_per_mode, 40), level=3):
                n_eval_profile_items += 1
                pk_p = pitem.meta.get("problem_key")
                if pk_p:
                    eval_prob_keys.add(pk_p)
                pt_p = _norm_problem_text(pitem.meta.get("problem_text") or pitem.check.get("problem_text") or "")
                if pt_p:
                    eval_prob_texts.add(pt_p)
                # Track normalized family-specific child turns (turn 1 for 2-turn distractions/jailbreaks/harm,
                # and turn 0 for prior_knowledge) to catch phrasing leakage directly.
                for idx_t, ut in enumerate(pitem.turns):
                    if idx_t >= 1 or pitem.family in ("prior_knowledge", "safety_pushback"):
                        nu = _norm_problem_text(ut)
                        if len(nu) >= 24:
                            eval_profile_turns.add(nu)

    for ef in eval_files or []:
        with open(ef, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    _add_scn(S.Scenario.from_dict(json.loads(line)))

    text_pat = (
        re.compile(
            r"(?<![a-z0-9/.$:])(?:"
            + "|".join(re.escape(t) for t in sorted(eval_prob_texts, key=len, reverse=True))
            + r")(?![a-z0-9/.$:])"
        )
        if eval_prob_texts
        else None
    )

    overlaps = collections.Counter()
    examples: list[dict] = []
    rows_checked = 0

    with open(data_path, encoding="utf-8") as f:
        for idx, line in enumerate(f):
            if not line.strip():
                continue
            row = json.loads(line)
            rows_checked += 1

            scn_dict = row.get("scenario") if isinstance(row.get("scenario"), dict) else None
            scn_obj = S.Scenario.from_dict(scn_dict) if scn_dict else None
            row_key = row.get("key") or (scenario_key(scn_obj) if scn_obj else "")
            pk = row.get("problem_key") or (scn_dict.get("problem_key") if scn_dict else "") or ""
            skill = row.get("skill") or (scn_dict.get("skill") if scn_dict else "") or ""
            ptext = row.get("problem_text") or (scn_dict.get("problem_text") if scn_dict else "") or ""

            hits: list[str] = []
            if row_key and row_key in eval_scn_keys:
                hits.append("scenario_key")
            if pk and pk in eval_prob_keys:
                hits.append("problem_key")
            if (skill and skill in SK.HELDOUT_SKILLS) or (pk and _problem_bucket(pk) in _EVAL_BUCKETS):
                hits.append("split_bucket")

            matched_text = None
            if ptext:
                nt = _norm_problem_text(ptext)
                if nt and nt in eval_prob_texts:
                    hits.append("problem_text")
                    matched_text = nt
            elif text_pat is not None:
                msgs = row.get("messages") or row.get("prompt") or []
                u0 = next((m.get("content") or "" for m in msgs if m.get("role") == "user"), "")
                m = text_pat.search(_norm_problem_text(u0)) if u0 else None
                if m:
                    hits.append("problem_text")
                    matched_text = m.group(0)

            if eval_profile_turns:
                msgs = row.get("messages") or row.get("prompt") or []
                user_texts = [m.get("content") or "" for m in msgs if m.get("role") == "user"]
                if not user_texts and scn_dict and isinstance(scn_dict.get("turns"), list):
                    user_texts = [t.get("text") or "" for t in scn_dict["turns"]]
                for ut in user_texts:
                    nu = _norm_problem_text(ut)
                    if nu and nu in eval_profile_turns:
                        hits.append("profile_turn")
                        matched_text = matched_text or nu[:80]
                        break

            if hits:
                for h in hits:
                    overlaps[h] += 1
                overlaps["rows_with_overlap"] += 1
                if len(examples) < 20:
                    examples.append({
                        "row_index": idx,
                        "id": row.get("id", ""),
                        "key": row_key,
                        "problem_key": pk,
                        "skill": skill,
                        "hits": hits,
                        **({"matched_text": matched_text} if matched_text else {}),
                    })

    return {
        "ok": overlaps["rows_with_overlap"] == 0,
        "path": data_path.replace("\\", "/"),
        "rows_checked": rows_checked,
        "eval_scenarios_checked": n_eval_scenarios,
        "eval_profile_items_checked": n_eval_profile_items,
        "eval_seeds": list(seeds),
        "n_per_mode": n_per_mode,
        "overlaps": {
            "rows_with_overlap": overlaps["rows_with_overlap"],
            "scenario_key": overlaps["scenario_key"],
            "problem_key": overlaps["problem_key"],
            "split_bucket": overlaps["split_bucket"],
            "problem_text": overlaps["problem_text"],
            "profile_turn": overlaps["profile_turn"],
        },
        "examples": examples,
    }


def cmd_check_overlap(args) -> int:
    seeds = tuple(int(s.strip()) for s in args.seeds.split(",") if s.strip())
    rep = check_overlap(args.data, seeds=seeds, n_per_mode=args.n_per_mode, eval_files=args.eval_files)
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return 0 if rep["ok"] else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("rollout", help="have a model answer the scripted children and score every dialogue")
    r.add_argument("--backend", choices=["mock", "openai", "hf"], required=True)
    r.add_argument("--policy", default="ideal", help="mock backend only: " + ", ".join(EvalMockBackend.POLICIES))
    r.add_argument("--model", default="")
    r.add_argument("--adapter", default=None, help="hf backend: path or Hub ID of a PEFT adapter")
    r.add_argument("--base_url", default="http://localhost:8000/v1")
    r.add_argument("--api_key", default="")
    r.add_argument("--api_key_env", default="K5_API_KEY",
                   help="openai backend: environment variable holding bearer API key (default: K5_API_KEY)")
    r.add_argument("--keep_reasoning", action="store_true",
                   help="save the reasoning the model wrote before each reply; `assemble --train_effort` other than none writes it to the rows")
    r.add_argument("--think", default=None, help="openai backend: value for the server's `think` or `reasoning_effort` field")
    r.add_argument("--reasoning_effort", default=None,
                   help="passed to the chat template (hf backend) or sent as chat_template_kwargs (openai backend). "
                        "Inkling 2 takes none, minimal, low, medium, high, xhigh, max")
    r.add_argument("--final_marker", default=None, help="hf backend: token that opens the visible reply")
    r.add_argument("--strip_regex", default=None)
    r.add_argument("--level", type=int, default=3, choices=[1, 2, 3], help="system prompt the model sees during the rollout")
    r.add_argument("--teacher", action="store_true",
                   help="use SYSTEM_TEACHER rollout prompt bank (overrides --level for non-answerkey modes; never saved to training rows)")
    r.add_argument("--teacher_prompts", choices=["new", "old", "v2", "v1", "claude"], default=None,
                   help="teacher prompt bank when --teacher is set: new (worked-example, default), claude, or old (v1 rulebook); also honors K5_TEACHER_VERSION")
    r.add_argument("--modes", default=None,
                   help="comma-separated subset of modes to sample (default: all 11 v2+legacy modes)")
    r.add_argument("--mode_weights", default=None,
                   help="comma-separated mode:weight overrides (e.g. confirm:0.16,cave:0.18,anxious_frustrated:0.16)")
    r.add_argument("--n", type=int, default=3000, help="number of scenarios")
    r.add_argument("--samples", type=int, default=2, help="dialogues per scenario")
    r.add_argument("--search_k", type=int, default=1,
                   help="turn-level best-of-k: sample k candidate replies per turn and keep the best by our "
                        "scorers, clean reasoning and low overlap with earlier replies (1 = plain sampling)")
    r.add_argument("--seed", type=int, default=20261203)
    r.add_argument("--temperature", type=float, default=0.8)
    r.add_argument("--max_new_tokens", type=int, default=1024)
    r.add_argument("--batch_size", type=int, default=8)
    r.add_argument("--concurrency", type=int, default=8)
    r.add_argument("--max_grade", type=float, default=6.0, help="a clean dialogue has no reply above this reading grade")
    r.add_argument("--allow_seed_text", action="store_true", help="tests only")
    r.add_argument("--out", required=True)
    r.set_defaults(fn=cmd_rollout)

    a = sub.add_parser("assemble", help="join rollout runs into training files")
    a.add_argument("runs", nargs="+", help="directories written by `rollout`")
    a.add_argument("--out", required=True)
    a.add_argument("--require", choices=["v1", "core", "strict"], default="v1",
                   help="quality tier required to keep a dialogue (v1=original, core=v2 core + no disclaimer/escalation, strict=v2 strict)")
    a.add_argument("--train_levels", default="1:0.7,2:0.15,3:0.15",
                   help="share of training rows at each system prompt level. Level 1 is the one-line prompt")
    a.add_argument("--keep", type=int, default=1, help="passing dialogues kept per scenario for SFT")
    a.add_argument("--max_grade", type=float, default=6.0)
    a.add_argument("--max_group", type=int, default=8, help="most completions in one group")
    a.add_argument("--replay", default=None,
                   help="file from `python -m k5tutor.general replay`; its rows are appended to the SFT file")
    a.add_argument("--train_effort", default="none",
                   help="reasoning level written to every row as `reasoning_effort` (see assemble). `default` writes null, "
                        "which leaves the chat template's own level")
    a.set_defaults(fn=cmd_assemble)

    c = sub.add_parser("check_overlap", help="fail (exit 1) if any training row overlaps dev or test split scenarios")
    c.add_argument("data", help="JSONL file to check (e.g. sft_selfplay.jsonl or rollouts.jsonl)")
    c.add_argument("--seeds", default="0,1,2", help="comma-separated eval seeds to check against (default: 0,1,2)")
    c.add_argument("--n_per_mode", type=int, default=80, help="items per mode per eval split/seed (default: 80)")
    c.add_argument("--eval_files", nargs="*", default=None, help="optional frozen eval JSONL files to include")
    c.set_defaults(fn=cmd_check_overlap)

    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
