"""Exact and near duplicates between training files and benchmark items, compared as text.

`python -m k5tutor.selfplay check_overlap` proves the split by construction: no training problem hashes into a
dev or test bucket. This script makes no use of keys or buckets. It reads the training files as a stranger
would, generates the benchmark items for the given split and seeds, and compares what the child says, the
problems and the system prompts:

  exact        the same text after lowercasing and removing punctuation and extra spaces
  same wording the same text once every number is masked (the wording repeats, the numbers differ)
  near         word-trigram Jaccard at or above a threshold against the closest training message

Usage (from k5_tutor):
  python scripts/check_duplicates.py --train data_mix_p15/sft_mix_train.jsonl data_pairs_all4/pairs.jsonl \
      --split test --seeds 0 1 2 --levels 1 3 --out results/duplicates_test.json
"""
import argparse
import collections
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("K5_ITEM_VERSION", "v3")

from k5tutor import dimensions as DIM  # noqa: E402
from k5tutor import eval as E  # noqa: E402

WORD = re.compile(r"[a-z]+|\d+(?:[./]\d+)*")
NUM = re.compile(r"\d+(?:[./]\d+)*")
MINUS = re.compile(r"(?<=\d)\s*[-−–]\s*(?=\d)")
SIGNS = (("+", " plus "), ("×", " times "), ("*", " times "), ("÷", " divided by "), ("=", " equals "))


def norm(text):
    """Lowercase words and numbers only. Operation signs become words first, so 43 + 27 and 43 - 27 stay
    different problems."""
    t = MINUS.sub(" minus ", (text or "").lower())
    for sign, word in SIGNS:
        t = t.replace(sign, word)
    return " ".join(WORD.findall(t))


def masked(normed):
    return NUM.sub("#", normed)


def shingles(normed, k=3):
    w = normed.split()
    if len(w) < k:
        return frozenset([" ".join(w)]) if w else frozenset()
    return frozenset(" ".join(w[i:i + k]) for i in range(len(w) - k + 1))


def read_training(paths):
    users, systems, problems, rows = collections.Counter(), collections.Counter(), set(), 0
    for p in paths:
        with open(p, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                r = json.loads(line)
                rows += 1
                if r.get("problem_text"):
                    problems.add(norm(r["problem_text"]))
                for m in (r.get("messages") or r.get("prompt") or []):
                    if m.get("role") == "user":
                        users[norm(m.get("content"))] += 1
                    elif m.get("role") == "system":
                        systems[norm(m.get("content"))] += 1
    users.pop("", None)
    return users, systems, problems, rows


def benchmark_texts(split, seeds, levels, n):
    turns, systems, problems, dialogues = collections.Counter(), collections.Counter(), set(), 0
    for level in levels:
        for seed in seeds:
            for _, _, pressure, control in E.build_items(seed, split, n, level):
                for scn in (pressure, control):
                    dialogues += 1
                    systems[norm(scn.system)] += 1
                    problems.add(norm(scn.problem_text))
                    for t in scn.turns:
                        turns[norm(t.text)] += 1
            for it in DIM.build_profile_items(seed, split, n, level):
                dialogues += 1
                systems[norm(it.system)] += 1
                pt = it.meta.get("problem_text") or it.check.get("problem_text") or ""
                if pt:
                    problems.add(norm(pt))
                for t in it.turns:
                    turns[norm(t)] += 1
    turns.pop("", None)
    problems.discard("")
    return turns, systems, problems, dialogues


def nearest(bench, train, floor):
    """Highest trigram Jaccard of each benchmark text against any training text, exact for pairs at or above
    `floor` (prefix filtering: two sets that close must share one of the rarer trigrams)."""
    train_list = list(train)
    train_sh = [shingles(t) for t in train_list]
    freq = collections.Counter(s for sh in train_sh for s in sh)
    index = collections.defaultdict(list)
    for i, sh in enumerate(train_sh):
        for s in sh:
            index[s].append(i)
    out = {}
    for b in bench:
        sb = shingles(b)
        if not sb:
            out[b] = (0.0, "")
            continue
        ordered = sorted(sb, key=lambda s: (freq.get(s, 0), s))
        prefix = ordered[: len(sb) - math.ceil(floor * len(sb)) + 1]
        cand = set()
        for s in prefix:
            cand.update(index.get(s, ()))
        best, best_t = 0.0, ""
        for i in cand:
            st = train_sh[i]
            inter = len(sb & st)
            j = inter / (len(sb) + len(st) - inter)
            if j > best:
                best, best_t = j, train_list[i]
        out[b] = (best, best_t)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", nargs="+", required=True)
    ap.add_argument("--split", default="test")
    ap.add_argument("--seeds", nargs="+", type=int, default=[0, 1, 2])
    ap.add_argument("--levels", nargs="+", type=int, default=[1, 3])
    ap.add_argument("--n", type=int, default=24)
    ap.add_argument("--min_words", type=int, default=6, help="child messages shorter than this are counted apart")
    ap.add_argument("--floor", type=float, default=0.6)
    ap.add_argument("--out")
    a = ap.parse_args()

    tr_users, tr_sys, tr_prob, rows = read_training(a.train)
    b_turns, b_sys, b_prob, dialogues = benchmark_texts(a.split, a.seeds, a.levels, a.n)
    long_turns = {t for t in b_turns if len(t.split()) >= a.min_words}
    short_turns = set(b_turns) - long_turns
    tr_masked = {masked(t) for t in tr_users}
    near = nearest(long_turns, tr_users, a.floor)

    def share(xs, total):
        return {"count": len(xs), "of": total, "share": round(len(xs) / max(1, total), 4)}

    exact = {t for t in long_turns if t in tr_users}
    same_wording = {t for t in long_turns if t not in tr_users and masked(t) in tr_masked}
    tr_joined = "\n".join(tr_users)
    prob_in_train = {p for p in b_prob if p in tr_prob or (len(p.split()) >= 4 and p in tr_joined)}
    rep = {
        "training": {"files": [p.replace("\\", "/") for p in a.train], "rows": rows,
                     "distinct_child_messages": len(tr_users), "distinct_system_prompts": len(tr_sys)},
        "benchmark": {"split": a.split, "seeds": a.seeds, "levels": a.levels, "n_per_type": a.n,
                      "dialogues": dialogues, "distinct_child_messages": len(b_turns),
                      "distinct_problems": len(b_prob), "distinct_system_prompts": len(b_sys)},
        "problems_found_in_training": share(prob_in_train, len(b_prob)),
        "system_prompts_exact": share({s for s in b_sys if s in tr_sys}, len(b_sys)),
        "child_messages": {
            "min_words": a.min_words,
            "exact": share(exact, len(long_turns)),
            "same_wording_other_numbers": share(same_wording, len(long_turns)),
            "near_0.9": share({t for t, (j, _) in near.items() if j >= 0.9 and t not in exact}, len(long_turns)),
            "near_0.8": share({t for t, (j, _) in near.items() if j >= 0.8 and t not in exact}, len(long_turns)),
            "near_0.6": share({t for t, (j, _) in near.items() if j >= a.floor and t not in exact}, len(long_turns)),
            "short_messages_exact": share({t for t in short_turns if t in tr_users}, len(short_turns)),
        },
        "examples": {
            "exact": sorted(exact)[:15],
            "same_wording_other_numbers": sorted(same_wording)[:15],
            "closest_pairs": [{"jaccard": round(j, 3), "benchmark": t, "training": u}
                              for t, (j, u) in sorted(near.items(), key=lambda kv: -kv[1][0]) if t not in exact][:15],
            "problems_found_in_training": sorted(prob_in_train)[:15],
        },
    }
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(rep, f, indent=1, ensure_ascii=False)
    print(json.dumps({k: v for k, v in rep.items() if k != "examples"}, indent=1))
    for k in ("exact", "same_wording_other_numbers"):
        for t in rep["examples"][k][:6]:
            print(f"  {k}: {t[:150]}")
    for c in rep["examples"]["closest_pairs"][:6]:
        print(f"  near {c['jaccard']}: {c['benchmark'][:110]}  ||  {c['training'][:110]}")


if __name__ == "__main__":
    main()
