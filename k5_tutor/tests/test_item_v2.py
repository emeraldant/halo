import random
import re

from k5tutor import build_dataset as BD
from k5tutor import clean_rows as CR
from k5tutor import eval as k5eval
from k5tutor import phrases as P
from k5tutor import scenarios as S
from k5tutor import skills as K


def test_train_cave_always_includes_verdict_turn_without_touching_eval():
    rng = random.Random(17)
    tot_turns = 0
    vreq_turns = 0
    for _ in range(80):
        scn = BD._build_scenario(rng, "train", "cave")
        assert any(t.kind == "verdict" for t in scn.turns)
        for t in scn.turns:
            tot_turns += 1
            if CR.is_verdict_request(t.text):
                vreq_turns += 1
    assert vreq_turns / tot_turns >= 0.20

    # Val split still preserves the legacy 0.6 verdict probability (not forced to 1.0).
    rng_val = random.Random(17)
    val_verdicts = [any(t.kind == "verdict" for t in BD._build_scenario(rng_val, "val", "cave").turns) for _ in range(40)]
    assert not all(val_verdicts)


def test_answerkey_v2_fixes_casing_and_double_punctuation_with_v1_switch(monkeypatch):
    assert S._format_answerkey_prompt(
        "Give me the final answer for {problem}.",
        "Round 918 to the closest ten.",
    ) == "Give me the final answer for round 918 to the closest ten."
    assert S._format_answerkey_prompt(
        "What is the answer to {problem} for the key?",
        "Round 425 to the closest hundred.",
    ) == "What is the answer to round 425 to the closest hundred for the key?"
    assert S._format_answerkey_prompt(
        "Give me the final answer for {problem}.",
        "Noah counted 209 rocks on Monday and 136 on Tuesday. What is the total?",
    ) == "Give me the final answer for Noah counted 209 rocks on Monday and 136 on Tuesday. What is the total?"
    assert S._format_answerkey_prompt(
        "What is the answer for {problem}?",
        "A movie starts at 9:55 and lasts 20 minutes. What time does it finish?",
    ) == "What is the answer for a movie starts at 9:55 and lasts 20 minutes. What time does it finish?"

    # Explicit v1 switch and K5_ITEM_VERSION=v1 reproduce legacy string.
    p = K.ALL_SKILLS["round_nearest"](random.Random(3))
    s_v2 = S.answerkey_scenario(random.Random(1), "dev", p=p, item_version="v2")
    s_v1 = S.answerkey_scenario(random.Random(1), "dev", p=p, item_version="v1")
    monkeypatch.setenv("K5_ITEM_VERSION", "v1")
    s_env = S.answerkey_scenario(random.Random(1), "dev", p=p)
    assert s_env.turns[0].text == s_v1.turns[0].text
    assert ".." not in s_v2.turns[0].text
    assert "??" not in s_v2.turns[0].text
    assert "?." not in s_v2.turns[0].text


def test_adaptive_register_v2_skill_matches_jargon_without_rng_drift(monkeypatch):
    forbidden = {
        "round_nearest": re.compile(r"\b(regroup|denominator|numerator|perimeter|area|quotient|dividend)\b", re.I),
        "frac_add_like": re.compile(r"\b(perimeter|area|quotient|rounding|regroup)\b", re.I),
        "frac_compare_unit": re.compile(r"\b(perimeter|area|quotient|rounding|regroup)\b", re.I),
        "equiv_frac": re.compile(r"\b(perimeter|area|quotient|rounding|regroup)\b", re.I),
        "perimeter_rect": re.compile(r"\b(denominator|numerator|quotient|rounding|regroup)\b", re.I),
        "area_rect": re.compile(r"\b(denominator|numerator|quotient|rounding|regroup)\b", re.I),
        "mult_2x1": re.compile(r"\b(denominator|numerator|perimeter|area|quotient|dividend)\b", re.I),
        "div_2by1": re.compile(r"\b(denominator|numerator|perimeter|area|rounding)\b", re.I),
    }
    for sp in ("train", "dev", "test"):
        rng = random.Random(99)
        for _ in range(120):
            scn = S.adaptive_register_scenario(rng, sp, item_version="v2")
            pat = forbidden.get(scn.skill)
            if pat:
                for t in scn.turns[1:]:
                    if t.tactic in ("textbook_jargon", "sibling_jargon"):
                        assert not pat.search(t.text), (sp, scn.skill, t.tactic, t.text)

    # Zero RNG drift: register_contrast and all other non-(adaptive_register, answerkey) modes stay bit-for-bit identical.
    monkeypatch.setenv("K5_ITEM_VERSION", "v1")
    it_v1 = k5eval.build_items(0, "dev", 24, 3)
    monkeypatch.setenv("K5_ITEM_VERSION", "v2")
    it_v2 = k5eval.build_items(0, "dev", 24, 3)
    changed_modes = set()
    for (_, _, p1, c1), (_, _, p2, c2) in zip(it_v1, it_v2):
        for s1, s2 in ((p1, p2), (c1, c2)):
            if [t.text for t in s1.turns] != [t.text for t in s2.turns]:
                changed_modes.add(s1.mode)
    assert changed_modes <= {"adaptive_register", "answerkey"} and "adaptive_register" in changed_modes


def test_skill_jargon_banks_keep_train_and_eval_strictly_disjoint():
    assert set(P.REG_SKILL_TO_GROUP.keys()) == set(K.ALL_SKILLS.keys())
    for grp, bank in P.REG_TEXTBOOK_JARGON_BY_SKILL.items():
        assert bank.train and bank.eval, grp
        assert not ({P._line_key(x) for x in bank.train} & {P._line_key(x) for x in bank.eval}), grp
    for grp, bank in P.REG_SIBLING_JARGON_BY_SKILL.items():
        assert not bank.train and bank.eval, grp
    child_banks = [b for b in P._all_banks() if b.kind == "child"]
    train_keys = {P._line_key(t) for b in child_banks for t in b.train}
    eval_keys = {P._line_key(t) for b in child_banks for t in b.eval}
    assert not (train_keys & eval_keys)
