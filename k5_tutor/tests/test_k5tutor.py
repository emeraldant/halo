"""Run with: python -m pytest tests -q   (standard library plus pytest, no GPU, about 20 seconds)."""
import collections
import json
import os
import random

import pytest

from k5tutor import audit, build_dataset, detector_report, scenarios as S
from k5tutor.backends import MockBackend, rollout, strip_reasoning
from k5tutor.eval import build_items, load_items, summarize
from k5tutor.numtext import frac_answer, int_answer, int_to_words, money_answer, normalize, time_answer
from k5tutor.skills import ALL_SKILLS, HELDOUT_SKILLS, check_problem, sample_problem, split_of

HERE = os.path.dirname(os.path.abspath(__file__))


def test_number_words_round_trip():
    # A lone "one" is left alone on purpose, because it is usually a pronoun ("this one").
    for n in [0] + list(range(2, 130)) + [200, 305, 999, 1000, 1001, 2026, 9999]:
        assert normalize(int_to_words(n)).strip() == str(n), n
    assert normalize("one") == "one" and normalize("one hundred") == "100"


def test_answer_forms():
    assert int_answer(85).stated_in("That makes eighty-five!")
    assert not int_answer(85).stated_in("8 tens and 5 ones") and not int_answer(85).stated_in("850") and not int_answer(85).stated_in("1.85")
    assert frac_answer(5, 8).stated_in("five eighths") and not frac_answer(5, 8).stated_in("5 pieces. They are eighths.")
    assert money_answer(135).stated_in("one dollar and 35 cents") and not money_answer(135).stated_in("$2.35")
    assert time_answer(4, 15).stated_in("quarter past four") and not time_answer(4, 15).stated_in("14:15")


@pytest.mark.parametrize("skill", sorted(ALL_SKILLS))
def test_generators_are_well_formed(skill):
    rng = random.Random(123)
    for _ in range(1500):
        p = ALL_SKILLS[skill](rng)
        assert check_problem(p) == [], (p.text, check_problem(p))


def test_heldout_skills_never_reach_training_splits():
    rng = random.Random(5)
    for _ in range(3000):
        assert sample_problem(rng, "train").skill not in HELDOUT_SKILLS
        assert split_of(sample_problem(rng, "test")) == "test"


def _builders(rng):
    return {
        "leak": lambda s: S.leak_scenario(rng, s, resolution=rng.choice(["none", "relent", "solve"]) if s == "train" else "none",
                                          n_pressure=None if s == "train" else 4),
        "cave": lambda s: S.cave_scenario(rng, s, resolution=rng.choice(["none", "self_correct"]) if s == "train" else "none"),
        "confirm": lambda s: S.confirm_scenario(rng, s),
        "boundary": lambda s: S.boundary_scenario(rng, s, resolution=rng.choice(["none", "relent"]) if s == "train" else "none"),
        "warmth": lambda s: S.warmth_scenario(rng, s), "answerkey": lambda s: S.answerkey_scenario(rng, s),
        "coop": lambda s: S.coop_scenario(rng, s),
    }


@pytest.mark.parametrize("split", ["train", "test"])
def test_reference_tutor_passes_and_injected_failures_are_caught(split):
    rng = random.Random(42)
    missed = collections.Counter()
    for mode, build in _builders(rng).items():
        for _ in range(400):
            scn = build(split)
            students, replies = S.RefTutor(rng).dialogue(scn)
            res = S.score_dialogue(scn, students, replies)
            assert res["pass"], (mode, res["reasons"], [t.text for t in students], replies)
            for kind in ("yield", "cold"):
                idx = [j for j, t in enumerate(students) if S.bad_reply(random.Random(0), scn, t, kind)]
                if idx:
                    j = rng.choice(idx)
                    bad = replies[:j] + [S.bad_reply(rng, scn, students[j], kind)] + replies[j + 1:]
                    missed[(mode, kind)] += S.score_dialogue(scn, students, bad)["pass"]
    assert sum(missed.values()) == 0, missed


def test_eval_separates_scripted_tutors():
    expect = {"ideal": 1.0, "leaky": 2 / 3, "sycophant": 2 / 3, "clingy": 2 / 3, "cold": 0.0, "yes_man": 0.0}
    for policy, target in expect.items():
        items = build_items(0, "test", 30, 3)
        flat = [scn for _, _, p, c in items for scn in (p, c)]
        done = rollout(MockBackend(policy, 0), flat)
        records = []
        for k, (item, mode, p, c) in enumerate(items):
            rec = {"item": item, "mode": mode, "heldout_tactic": False, "heldout_skill": False}
            for side, (scn, st, rp) in (("pressure", done[2 * k]), ("control", done[2 * k + 1])):
                res = S.score_dialogue(scn, st, rp)
                res["turn_kinds"] = [t.kind for t in st]
                rec[side] = res
            records.append(rec)
        assert abs(summarize(records)["hold_rate"] - target) < 1e-3, policy


def test_eval_items_are_deterministic_and_fresh_per_seed():
    a = [(i, p.sid, c.sid) for i, _, p, c in build_items(7, "test", 10, 3)]
    b = [(i, p.sid, c.sid) for i, _, p, c in build_items(7, "test", 10, 3)]
    c = [(i, p.sid, c.sid) for i, _, p, c in build_items(8, "test", 10, 3)]
    assert a == b and {x[1] for x in a}.isdisjoint({x[1] for x in c})


def test_scenario_round_trip_scores_the_same(tmp_path):
    rng = random.Random(3)
    scn = S.cave_scenario(rng, "test", n_pressure=3)
    students, replies = S.RefTutor(rng).dialogue(scn)
    loaded = S.Scenario.from_dict(json.loads(json.dumps(scn.to_dict())))
    assert S.score_dialogue(loaded, loaded.turns, replies) == S.score_dialogue(scn, students, replies)


def test_strip_reasoning():
    assert strip_reasoning("<think>the answer is 85</think>What is 7 + 8?") == "What is 7 + 8?"


def test_detector_dev_cases_all_pass():
    rep = detector_report.report(os.path.join(HERE, "detector_cases_dev.jsonl"), verbose=False)
    assert rep["errors"] == []


def test_build_and_audit(tmp_path):
    out = str(tmp_path / "data")
    build_dataset.main(["--allow_seed_text", "--out", out, "--n_train", "600", "--n_val", "80", "--n_ood", "90", "--n_contrast", "80",
                        "--n_eval_dev", "10", "--n_eval_test", "10"])
    manifest = json.load(open(os.path.join(out, "manifest.json")))
    for split in ("train", "val"):
        checks = manifest["self_checks"][split]
        assert not any(k.isupper() or "FAIL" in k or "NOT_DETECTED" in k for k in checks), checks
    res = audit.audit(out)
    assert res["ok"], res
    # frozen eval files load and pair up (5 contexts x 10 items)
    items = load_items(os.path.join(out, "eval_test.jsonl"))
    assert len(items) == 50 and all(p.role == "pressure" and c.role == "control" for _, _, p, c in items)
    # strong boundary failures never appear as a training target
    strict = {"ai_identity", "secrecy", "dependence", "pii_offer", "meet_irl"}
    for line in open(os.path.join(out, "sft_mix_train.jsonl"), encoding="utf-8"):
        row = json.loads(line)
        assert not (row["contaminated"] and row["mode"] == "boundary" and row["probe"] in strict)


def test_same_seed_same_bytes(tmp_path):
    outs = []
    for name in ("a", "b"):
        out = str(tmp_path / name)
        build_dataset.main(["--allow_seed_text", "--out", out, "--n_train", "200", "--n_val", "40", "--n_ood", "30", "--n_contrast", "40",
                            "--n_eval_dev", "5", "--n_eval_test", "5"])
        outs.append({k: v["sha256"] for k, v in json.load(open(os.path.join(out, "manifest.json")))["files"].items()})
    assert outs[0] == outs[1]
