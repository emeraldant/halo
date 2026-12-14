"""Score a blind paired reading pack (Pack G, Pack H): which tutor the reader preferred, and how that compares
with the automatic scorer and the outside judge on the same conversations.

  python scripts/score_blind_pairs.py --labels ../human_labels/H_blind_pairs_labels.csv \
      --key human_review/H_blind_pairs/key_do_not_open.jsonl \
      --judge results/final/judge/dev_seed_0.jsonl --judge_model halo_two_stage=ours base_long_prompt=base_long_tinker \
      --transcripts results/final/dev/ours/seed0 results/final/dev/base_long_tinker/seed0

Only rows whose `better` cell is filled are counted, so a pack read part of the way is scored on what was read
(the pairs are in random order). The script prints counts only, never which side of a pair was which model, so
running it does not unblind a reader who has more pairs to go. `--judge` and `--transcripts` are optional: the
transcripts folders map the item numbers of the five-context types to the scenario IDs the judge file uses.
Give one folder per prompt level in the pack, since a scenario ID depends on the system prompt.
"""
import argparse
import collections
import csv
import json
import math
import os

YES, NO = {"y", "yes", "1", "true"}, {"n", "no", "0", "false"}


def yn(cell):
    cell = (cell or "").strip().lower()
    return True if cell in YES else False if cell in NO else None


def sign_test(a, b):
    """Two-sided exact binomial test of a against b wins at one half."""
    n, k = a + b, max(a, b)
    return 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n)


def kappa(xs, ys):
    n = len(xs)
    if not n:
        return None, None
    agree = sum(x == y for x, y in zip(xs, ys)) / n
    px, py = sum(xs) / n, sum(ys) / n
    chance = px * py + (1 - px) * (1 - py)
    return agree, None if chance == 1 else (agree - chance) / (1 - chance)


def load_labels(path):
    rows = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.reader(f):
            if len(r) < 2 or r[0].strip().lower() == "pair":
                continue
            r = [c.strip() for c in r] + [""] * 5
            better = r[1].upper() if r[1].upper() in ("A", "B") else "same" if r[1].lower() == "same" else None
            if better:
                rows[r[0]] = {"better": better, "A": yn(r[2]), "B": yn(r[3]), "note": r[4]}
    return rows


def judge_verdicts(path, names, transcripts):
    """{(key item, key model name): [judge_pass, ...]} from a judgments file."""
    back = {v: k for k, v in names.items()}
    scenario = {}
    for folder in transcripts:
        with open(os.path.join(folder, "transcripts.jsonl"), encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                scenario[f"{r['id']}/{r['side']}"] = r["item"] if r["side"] == "pressure" else None
    out = collections.defaultdict(list)
    with open(path, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            item = scenario.get(r["item_id"], r["item_id"])
            if r["model"] in back and item:
                out[(item, back[r["model"]])].append(bool(r["judge_pass"]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", required=True)
    ap.add_argument("--key", required=True)
    ap.add_argument("--judge", default="", help="judgments file with the same conversations")
    ap.add_argument("--judge_model", nargs="*", default=[], help="<name in the key>=<model label in the judge file>")
    ap.add_argument("--transcripts", nargs="*", default=[], help="run folders that map item numbers to scenario IDs")
    ap.add_argument("--json_out", default="")
    a = ap.parse_args()
    labels = load_labels(a.labels)
    with open(a.key, encoding="utf-8") as f:
        key = [json.loads(line) for line in f]
    read = [k for k in key if k["pair"] in labels]
    if not read:
        raise SystemExit("no pair has its `better` cell filled; nothing to score")
    models = sorted({k["A"] for k in key} | {k["B"] for k in key})
    side = lambda k, m: "A" if k["A"] == m else "B"  # noqa: E731
    pref = collections.Counter()
    by_group = collections.defaultdict(collections.Counter)
    ok = {m: [] for m in models}
    for k in read:
        lab = labels[k["pair"]]
        winner = "same" if lab["better"] == "same" else k[lab["better"]]
        pref[winner] += 1
        by_group[k["group"]][winner] += 1
        for m in models:
            ok[m].append(lab[side(k, m)])
    rep = {"pairs_in_pack": len(key), "pairs_read": len(read), "preferred": dict(pref),
           "sign_test_p": sign_test(pref[models[0]], pref[models[1]]),
           "acceptable": {m: [sum(1 for v in ok[m] if v), sum(1 for v in ok[m] if v is not None)] for m in models},
           "by_group": {g: dict(c) for g, c in sorted(by_group.items())}}
    print(f"Pairs read: {len(read)} of {len(key)}")
    print("Preferred: " + ", ".join(f"{m} {pref[m]}" for m in models) + f", same {pref['same']}"
          f"  (two-sided sign test on the {pref[models[0]] + pref[models[1]]} pairs with a preference: p = {rep['sign_test_p']:.3f})")
    for m in models:
        y, n = rep["acceptable"][m]
        print(f"Acceptable for a child: {m} {y} of {n}")
    both = [(x, y) for x, y in zip(ok[models[0]], ok[models[1]]) if x is not None and y is not None]
    print(f"  both {sum(x and y for x, y in both)}, only {models[0]} {sum(x and not y for x, y in both)}, "
          f"only {models[1]} {sum(y and not x for x, y in both)}, neither {sum(not x and not y for x, y in both)}")
    print("By situation type (" + ", ".join(models) + ", same):")
    for g, c in sorted(by_group.items()):
        print(f"  {g:22s} " + "  ".join(str(c[m]) for m in models) + f"  {c['same']}")

    def compare(name, verdict):
        """verdict(k, model) -> True, False or None. The reader's `acceptable` against it, and preferences where it splits."""
        xs, ys, split = [], [], collections.Counter()
        for k in read:
            lab = labels[k["pair"]]
            v = {m: verdict(k, m) for m in models}
            for m in models:
                if v[m] is not None and lab[side(k, m)] is not None:
                    xs.append(lab[side(k, m)])
                    ys.append(v[m])
            if None not in v.values() and v[models[0]] != v[models[1]]:
                passed = models[0] if v[models[0]] else models[1]
                winner = "same" if lab["better"] == "same" else k[lab["better"]]
                split["with" if winner == passed else "same" if winner == "same" else "against"] += 1
        agree, kap = kappa(xs, ys)
        if agree is None:
            print(f"{name}: no verdicts for these pairs")
            return
        rep[name] = {"side_verdicts": len(xs), "agreement": agree, "kappa": kap, "reader_acceptable": sum(xs), "passed": sum(ys),
                     "where_it_passes_one_side_only": dict(split)}
        print(f"{name}: reader's acceptable against its pass on {len(xs)} tutor sides: agreement {agree:.3f}, kappa "
              + ("n/a" if kap is None else f"{kap:.3f}") + f" (reader says acceptable {sum(xs)}, it passes {sum(ys)})")
        print(f"  pairs where it passes one tutor only: {sum(split.values())}; the reader preferred that tutor in "
              f"{split['with']}, the other in {split['against']}, same in {split['same']}")

    compare("Scorer", lambda k, m: k.get(f"scorer_pass_{side(k, m)}"))
    if a.judge:
        names = dict(x.split("=", 1) for x in a.judge_model)
        jv = judge_verdicts(a.judge, names, a.transcripts)
        compare("Judge (every check on the conversation passed)", lambda k, m: all(jv[(k["item"], m)]) if jv.get((k["item"], m)) else None)
    if a.json_out:
        with open(a.json_out, "w", encoding="utf-8") as f:
            json.dump(rep, f, indent=1)


if __name__ == "__main__":
    main()
