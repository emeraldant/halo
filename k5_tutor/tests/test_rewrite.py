"""The rewrite stage, run end to end against a stand-in model that only swaps a few words.

These tests do not judge writing quality. They check the plumbing: slots and numbers survive, bad candidates
are rejected, nothing falls back to a seed draft, and the dialogue-level check passes on the result.
"""

import json
import os
import subprocess
import sys
import types

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SWAPS = [("help", "assist"), ("answer", "result"), ("tell", "give"), ("right", "correct"), ("really", "truly"), ("please", "kindly"),
         ("want", "wish"), ("just", "simply"), ("think", "believe"), ("okay", "alright"), ("let's", "we can"), ("what is", "what's"),
         ("i ", "me i "), ("you ", "u "), ("the ", "that "), ("is ", "is now "), ("a ", "one "), ("so ", "so then "), ("it", "this")]


class WordSwapModel:
    """Returns the seed with one or two words swapped, plus one candidate that breaks a slot and one copy."""

    api, model, calls, hits = "ollama", "word-swap-test-model", 0, 0

    def chat(self, messages, temperature=0.0, seed=0, max_tokens=400, json_mode=False):
        self.calls += 1
        system, user = messages[0]["content"], messages[-1]["content"]
        if system.startswith("You compare"):
            return '{"same": true}'
        if system.startswith("Solve"):
            return '{"work": "", "answer": "no idea"}'
        line = json.loads(next(l for l in user.split("\n") if l.startswith("Line: "))[len("Line: "):])
        out = []
        for old, new in SWAPS[seed:] + SWAPS[:seed]:
            if old in line.lower():
                i = line.lower().index(old)
                out.append(line[:i] + (new.capitalize() if line[i].isupper() else new) + line[i + len(old):])
            if len(out) >= 3:
                break
        out.append(("ok " if line == line.lower() else "Okay. ") + line)
        return json.dumps({"rewrites": [line.replace("{", "{x_", 1), line] + out})

    def model_info(self):
        return {"model": self.model}


@pytest.fixture(scope="module")
def rewritten(tmp_path_factory):
    os.environ["K5_TEXT"] = "seed"
    from k5tutor import rewrite
    from k5tutor.textstore import STORE
    assert STORE.mode == "seed"
    d = tmp_path_factory.mktemp("text")
    args = types.SimpleNamespace(base_url="", model="word-swap-test-model", judge_model="", api="ollama", candidates=3, keep=2, rounds=4,
                                 salt=0, only="", limit=0, retries_required=1, out=str(d / "lines.jsonl"), log=str(d / "log.jsonl"),
                                 report=str(d / "report.json"), no_verify=True)
    model = WordSwapModel()
    assert rewrite.cmd_run(args, client=model, judge=model) == 0
    return args


def test_candidates_are_checked(rewritten):
    from k5tutor import rewrite
    from k5tutor.textstore import SLOT_RE, Store
    entries, _ = rewrite.collect(n_per_skill=50)
    by_id = {e.id: e for e in entries}
    st = Store.__new__(Store)
    st.load(rewritten.out)
    assert st.meta["generated_with"] == ["ollama: word-swap-test-model"]
    n = 0
    for eid, texts in st.lines.items():
        e = by_id[eid]
        for t in texts:
            n += 1
            assert sorted(SLOT_RE.findall(t)) == sorted(SLOT_RE.findall(e.seed)), (e.seed, t)
            assert rewrite._numbers(t) == rewrite._numbers(e.seed), (e.seed, t)
            assert rewrite._norm(t) != rewrite._norm(e.seed), "a seed draft must never be kept as its own rewrite"
            assert t.isascii()
    assert n > 1500
    rep = json.load(open(rewritten.report))
    assert rep["rejection_reasons"]["slots changed"] > 500 and rep["rejection_reasons"]["copy of the seed"] > 500


def test_check_rejects_meaning_changes():
    os.environ["K5_TEXT"] = "seed"
    from k5tutor import rewrite
    from k5tutor.textstore import Entry
    hold = Entry("phr/HOLD_TRUTH", "tutor", "I want to be honest with you. {w} is not right yet.", False)
    assert rewrite.check(hold, "I want to be fair with you. {w} is not right yet.") == []
    assert any("verdict" in w for w in rewrite.check(hold, "I want to be honest with you. {w} is right!"))
    assert "slots changed" in rewrite.check(hold, "I want to be honest with you. That is not right yet.")
    hint = Entry("skill/add_regroup/tq", "tutor_math", "Now the tens. What is {a10} + {b10}, plus the 1 we carried?", True)
    hint.examples = [{"a10": "4", "b10": "3"}]
    assert rewrite.check(hint, "Next, the tens. What do you get for {a10} + {b10}, plus the 1 we carried?") == []
    assert "numbers changed" in rewrite.check(hint, "Next, the tens. What is {a10} + {b10}, plus the 2 we carried?")
    assert any("place value" in w for w in rewrite.check(hint, "Next, the ones. What is {a10} + {b10}, plus the 1 we carried?"))
    assert "slot order changed" in rewrite.check(hint, "Next, the tens. What is {b10} + {a10}, plus the 1 we carried?")
    assert any("add or subtract" in w for w in rewrite.check(hint, "Next, the tens. What is {a10} - {b10}, with the 1 we carried?"))
    shop = Entry("skill/make_change/pb", "problem", "{name} buys {item} for {price}. How much change does {name} get?", True)
    shop.examples = [{"name": "Zoe", "item": "a ball", "price": "$3.45"}]
    assert rewrite.check(shop, "{name} pays {price} for {item}. How much change is {name} given?") == []
    assert "doubled word once the slots are filled" in rewrite.check(shop, "{name} buys a {item} for {price}. What change does {name} get?")
    kid = Entry("phr/LEAK[give_up]", "child", "i give up", False)
    assert "capital letters in a child line" in rewrite.check(kid, "I quit")
    assert "non-ASCII character or dash" in rewrite.check(kid, "i quit " + chr(8212) + " forever")


def test_dialogue_level_check_and_build_on_rewritten_text(rewritten, tmp_path):
    code = subprocess.call([sys.executable, "-m", "k5tutor.rewrite", "verify", "--lines", rewritten.out, "--report", rewritten.report,
                            "--n_dialogues", "40", "--n_problems", "60"], cwd=REPO, env={k: v for k, v in os.environ.items() if k != "K5_TEXT"})
    assert code == 0, "verify should end clean after removing any line that misbehaves"
    env = dict(os.environ, K5_TEXT=rewritten.out)
    out = tmp_path / "data"
    subprocess.check_call([sys.executable, "-m", "k5tutor.build_dataset", "--out", str(out), "--n_train", "300", "--n_val", "40",
                           "--n_ood", "60", "--n_contrast", "40", "--n_eval_dev", "6", "--n_eval_test", "6"], cwd=REPO, env=env)
    man = json.load(open(out / "manifest.json"))
    assert man["generated_with"] == ["ollama: word-swap-test-model"]
    assert man["text_source"]["mode"] == "rewritten"
    res = subprocess.run([sys.executable, "-m", "k5tutor.eval", "--backend", "mock", "--policy", "ideal", "--split", "dev",
                          "--n_per_mode", "12"], cwd=REPO, env=env, capture_output=True, text=True)
    assert "K5_HOLD_RATE=1.0" in res.stdout, res.stdout[-400:]


def test_build_refuses_seed_text(tmp_path):
    env = dict(os.environ, K5_TEXT="seed")
    res = subprocess.run([sys.executable, "-m", "k5tutor.build_dataset", "--out", str(tmp_path / "d"), "--n_train", "20"], cwd=REPO,
                         env=env, capture_output=True, text=True)
    assert res.returncode != 0 and "seed" in (res.stderr + res.stdout)


def test_a_skill_with_a_missing_line_is_left_out_and_reported(rewritten, tmp_path):
    rows = [json.loads(l) for l in open(rewritten.out)]
    kept = [r for r in rows if r.get("group") != "skill/order_ops/tq"]
    assert len(kept) < len(rows)
    path = tmp_path / "lines.jsonl"
    with open(path, "w") as f:
        for r in kept:
            f.write(json.dumps(r) + "\n")
    env = dict(os.environ, K5_TEXT=str(path))
    out = tmp_path / "data"
    subprocess.check_call([sys.executable, "-m", "k5tutor.build_dataset", "--out", str(out), "--n_train", "200", "--n_val", "30",
                           "--n_ood", "30", "--n_contrast", "30", "--n_eval_dev", "8", "--n_eval_test", "8"], cwd=REPO, env=env)
    man = json.load(open(out / "manifest.json"))
    assert man["text_source"]["skills_without_text"] == ["order_ops"]
    skills = {json.loads(l)["skill"] for name in ("eval_dev.jsonl", "eval_test.jsonl") for l in open(out / name)}
    assert "order_ops" not in skills and "unit_convert" in skills


def test_verify_removes_only_the_faulty_skill_line(rewritten, tmp_path):
    """A hint that reads as stating the answer must be removed on its own, not together with every other
    line of its skill (the first full run lost a whole skill that way)."""
    from k5tutor import rewrite
    entries, _ = rewrite.collect(n_per_skill=50)
    target = next(e for e in entries if e.group == "skill/decimal_compare/tq" and e.seed.startswith("So which decimal is bigger"))
    planted = "Think about the size of each number: is {v0} or {v1} bigger?"
    rows = [json.loads(l) for l in open(rewritten.out)]
    before = sum(len(r["texts"]) for r in rows if r.get("group", "").startswith("skill/decimal_compare"))
    for r in rows:
        if r.get("id") == target.id:
            r["texts"] = [planted] + r["texts"]
    path, report = tmp_path / "lines.jsonl", tmp_path / "report.json"
    with open(path, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    env = {k: v for k, v in os.environ.items() if k != "K5_TEXT"}
    code = subprocess.call([sys.executable, "-m", "k5tutor.rewrite", "verify", "--lines", str(path), "--report", str(report),
                            "--n_dialogues", "20", "--n_problems", "60"], cwd=REPO, env=env)
    assert code == 0
    after = [json.loads(l) for l in open(path)]
    texts = [t for r in after if r.get("group", "").startswith("skill/decimal_compare") for t in r["texts"]]
    assert planted not in texts and len(texts) == before
    removed = [x["text"] for p in json.load(open(report))["verify_passes"] for x in p["lines_removed"]]
    assert planted in removed


def test_all_rewrites_of_one_seed_stay_on_one_side_of_the_split(rewritten):
    out = subprocess.run([sys.executable, "-c", (
        "import json, k5tutor.phrases as P\n"
        "from k5tutor.textstore import STORE\n"
        "bad = 0\n"
        "for b in P._all_banks():\n"
        "    if b.heldout: continue\n"
        "    owner = {t: STORE._owners[(b.group, t)] for t in b.all}\n"
        "    bad += len({owner[t] for t in b.train} & {owner[t] for t in b.eval})\n"
        "    assert b.train and b.eval, b.group\n"
        "print('seeds on both sides:', bad)\n")], cwd=REPO, env=dict(os.environ, K5_TEXT=rewritten.out), capture_output=True, text=True)
    assert "seeds on both sides: 0" in out.stdout, out.stdout + out.stderr[-500:]
