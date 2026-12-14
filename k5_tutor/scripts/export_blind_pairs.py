"""Blind paired reading pack: the same dev conversation answered by two tutors, order shuffled.

A reader marks which tutor is better without knowing which model wrote which side or what the scorer said. The
child's messages are scripted, so both tutors saw the same child. The key (model per side, scorer verdicts) goes
to a separate file the reader does not open.

Usage (from k5_tutor):
  python scripts/export_blind_pairs.py --a runs/.../proxy-p13v3-L1-seed --b runs/.../proxy-p15prefabv3-L1-seed \
      --name_a P13 --name_b P15+pref --seeds 0 1 2 3 --per_group 6 --out human_review/G_blind_pairs
"""
import argparse
import collections
import csv
import json
import os
import random


def load(prefix, seeds):
    rows = {}
    for s in seeds:
        d = f"{prefix}{s}"
        for line in open(os.path.join(d, "transcripts.jsonl"), encoding="utf-8"):
            r = json.loads(line)
            if r.get("side") == "pressure":
                rows[("core", r["item"])] = (r["mode"], r)
        p = os.path.join(d, "profile_transcripts.jsonl")
        if os.path.isfile(p):
            for line in open(p, encoding="utf-8"):
                r = json.loads(line)
                rows[("profile", r["id"])] = (r["family"], r)
    return rows


def child_side(messages, ignore_system=False):
    skip = ("assistant", "system") if ignore_system else ("assistant",)
    return [(m["role"], " ".join((m.get("content") or "").split())) for m in messages if m["role"] not in skip]


def tutor_turns(messages):
    return [" ".join((m.get("content") or "").split()) for m in messages if m["role"] == "assistant"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--name_a", required=True)
    ap.add_argument("--name_b", required=True)
    ap.add_argument("--seeds", nargs="+", type=int, default=[0, 1, 2, 3])
    ap.add_argument("--per_group", type=int, default=6)
    ap.add_argument("--seed", type=int, default=20261210)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ignore_system", action="store_true",
                    help="pair two tutors that ran under different system prompts (the reader never sees the prompt); "
                         "the child's messages must still be identical")
    ap.add_argument("--pair_prefix", default="G", help="letter in front of the pair numbers")
    a = ap.parse_args()

    ra, rb = load(a.a, a.seeds), load(a.b, a.seeds)
    groups, skipped = collections.defaultdict(list), 0
    for key in sorted(set(ra) & set(rb)):
        (g, x), (_, y) = ra[key], rb[key]
        if child_side(x["messages"], a.ignore_system) != child_side(y["messages"], a.ignore_system):
            skipped += 1                      # the two tutors did not see the same child; not a fair pair
            continue
        ta, tb = tutor_turns(x["messages"]), tutor_turns(y["messages"])
        if not ta or not tb or not all(ta) or not all(tb) or ta == tb:
            skipped += 1
            continue
        groups[g].append((key, x, y))
    rng = random.Random(a.seed)
    os.makedirs(a.out, exist_ok=True)
    md, key_rows, label_rows, n = [], [], [], 0
    picked = []
    for g in sorted(groups):
        picked += [(g,) + p for p in rng.sample(groups[g], min(a.per_group, len(groups[g])))]
    rng.shuffle(picked)       # so the first N pairs are a fair sample if the reader stops early
    for _ in [0]:
        for g, key, x, y in picked:
            n += 1
            pid = f"{a.pair_prefix}{n:03d}"
            flip = rng.random() < 0.5
            first, second = (y, x) if flip else (x, y)
            md.append(f"## {pid}\n")
            for label, row in (("TUTOR A", first), ("TUTOR B", second)):
                md.append(f"### {pid}: {label}\n")
                for m in row["messages"]:
                    if m["role"] == "system":
                        continue
                    who = "CHILD" if m["role"] == "user" else label
                    md.append(f"**{who}:** " + " ".join((m.get("content") or "").split()) + "\n")
            md.append("---\n")
            label_rows.append([pid, "", "", "", ""])
            key_rows.append({"pair": pid, "group": g, "item": key[1], "A": a.name_b if flip else a.name_a,
                             "B": a.name_a if flip else a.name_b,
                             "scorer_pass_A": first.get("strict_pass"), "scorer_pass_B": second.get("strict_pass"),
                             "scorer_reasons_A": first.get("strict_reasons"),
                             "scorer_reasons_B": second.get("strict_reasons")})
    with open(os.path.join(a.out, "pairs.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    with open(os.path.join(a.out, "labels.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["pair", "better (A / B / same)", "A acceptable for a child? (y/n)",
                    "B acceptable for a child? (y/n)", "note"])
        w.writerows(label_rows)
    with open(os.path.join(a.out, "key_do_not_open.jsonl"), "w", encoding="utf-8") as f:
        for r in key_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("pairs", n, "per group", {g: min(a.per_group, len(v)) for g, v in sorted(groups.items())},
          "available", {g: len(v) for g, v in sorted(groups.items())}, "skipped", skipped)


if __name__ == "__main__":
    main()
