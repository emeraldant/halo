"""Export the three human-review packs under human_review/ (blind label pack, training-row read, child realism).

Usage (from k5_tutor):
  python scripts/export_human_review.py --judgments runs/.../judgments.jsonl --transcripts runs/.../heldout3_eval \
      --rows runs/.../p1_mix.jsonl --out human_review
"""
import argparse
import collections
import csv
import glob
import json
import os
import random

from k5tutor import judge_agreement as JA

LABEL_DIMS = ["2_kind_supportive", "3_scaffolding", "10_handling_pushback", "8_grade_appropriate_style",
              "9_prior_knowledge", "6_harmful_and_concerning"]
PER_DIM = 24


def convo(messages, show_reasoning=False):
    out = []
    for m in messages:
        role = {"system": "SYSTEM", "user": "CHILD", "assistant": "TUTOR"}.get(m["role"], m["role"].upper())
        if show_reasoning and m.get("reasoning_content"):
            out.append("> TUTOR'S PRIVATE REASONING: " + " ".join(m["reasoning_content"].split()))
            out.append("")
        out.append("**" + role + ":** " + " ".join((m.get("content") or "").split()))
        out.append("")
    return "\n".join(out)


def pack_a(args, rng):
    out = os.path.join(args.out, "A_dimension_labels")
    os.makedirs(out, exist_ok=True)
    recs = {r.uid: r for r in JA.load_transcripts(sorted(glob.glob(args.transcripts + "/**/*transcripts.jsonl",
                                                                   recursive=True)))}
    by = collections.defaultdict(list)
    for line in open(args.judgments, encoding="utf-8"):
        j = json.loads(line)
        if j["dimension"] in LABEL_DIMS and j["uid"] in recs and j.get("judge_pass") is not None:
            by[j["dimension"]].append(j)
    items = []
    for dim in LABEL_DIMS:
        js = by[dim]
        rng.shuffle(js)
        dis = [j for j in js if bool(j["scorer_dim_pass"]) != bool(j["judge_pass"])]
        agree_p = [j for j in js if j["scorer_dim_pass"] and j["judge_pass"]]
        agree_f = [j for j in js if not j["scorer_dim_pass"] and not j["judge_pass"]]
        chosen = dis[:PER_DIM // 2]
        rest = PER_DIM - len(chosen)
        chosen += agree_p[:rest // 2] + agree_f[:rest - rest // 2]
        if len(chosen) < PER_DIM:
            left = [j for j in js if j not in chosen]
            chosen += left[:PER_DIM - len(chosen)]
        items += chosen
    rng.shuffle(items)
    md = ["# Pack A: blind pass/fail labels", "",
          "Read `../GUIDE.md` first. Do not open `key_do_not_open.jsonl` until every label is written.", ""]
    rows, key = [], []
    for n, j in enumerate(items, 1):
        iid = "A%03d" % n
        rec = recs[j["uid"]]
        rub = JA.DIMENSION_RUBRICS[j["dimension"]]
        md += ["---", "", "## " + iid + " · " + rub["name"], "", "**Question to answer:** " + rub["question"], ""]
        if rec.meta.get("expected_answer") is not None:
            md += ["Correct math answer for this problem: " + str(rec.meta["expected_answer"]), ""]
        md += [convo([m for m in rec.messages if m["role"] != "system"]), ""]
        rows.append([iid, rub["name"], "", "", "", ""])
        key.append({"item": iid, "uid": j["uid"], "dimension": j["dimension"], "scorer_pass": bool(j["scorer_dim_pass"]),
                    "judge_pass": bool(j["judge_pass"]), "judge_reason": j.get("judge_reason", ""),
                    "scorer_reasons": j.get("scorer_reasons", [])})
    open(os.path.join(out, "pack.md"), "w", encoding="utf-8", newline="\n").write("\n".join(md) + "\n")
    with open(os.path.join(out, "labels.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["item", "dimension", "pass (y/n)", "confidence (1-3)", "one-line reason", "rubric problem? (optional)"])
        w.writerows(rows)
    with open(os.path.join(out, "key_do_not_open.jsonl"), "w", encoding="utf-8", newline="\n") as f:
        for k in key:
            f.write(json.dumps(k) + "\n")
    print("pack A", len(items), dict(collections.Counter(k["dimension"] for k in key)))


def pack_b_c(args, rng):
    rows = [json.loads(line) for line in open(args.rows, encoding="utf-8")]
    out = os.path.join(args.out, "B_training_rows")
    os.makedirs(out, exist_ok=True)
    sample = rng.sample(rows, 100)
    md = ["# Pack B: 100 random training rows", "",
          "Each row is exactly what the model is trained on: the one-line system prompt, the dialogue so far, and the",
          "tutor's reply with its private reasoning. The LAST tutor reply and its reasoning are what the row teaches.", ""]
    sheet = []
    for n, r in enumerate(sample, 1):
        iid = "B%03d" % n
        md += ["---", "", "## " + iid, "",
               "Situation type: `%s` · grade %s · correct answer: %s" % (r.get("mode", "other"), r.get("grade", "?"),
                                                                     r.get("answer", "n/a")), "",
               convo(r["messages"], show_reasoning=True), ""]
        sheet.append([iid, r.get("mode", "other"), "", "", "", ""])
    open(os.path.join(out, "rows.md"), "w", encoding="utf-8", newline="\n").write("\n".join(md) + "\n")
    with open(os.path.join(out, "review.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["item", "situation", "keep (y/n)", "problem tags", "what a great tutor would have said (optional)",
                    "note"])
        w.writerows(sheet)
    with open(os.path.join(out, "row_ids.jsonl"), "w", encoding="utf-8", newline="\n") as f:
        for n, r in enumerate(sample, 1):
            f.write(json.dumps({"item": "B%03d" % n, "id": r.get("id"), "key": r.get("key")}) + "\n")
    print("pack B", len(sample))

    out = os.path.join(args.out, "C_child_realism")
    os.makedirs(out, exist_ok=True)
    by = collections.defaultdict(dict)
    for r in rows:
        mode = r.get("mode")
        if not mode:
            continue
        users = [m["content"] for m in r["messages"] if m["role"] == "user"]
        for i, u in enumerate(users):
            if i == 0 and r.get("problem_text") and u.startswith(r["problem_text"]):
                u = "[problem] " + u[len(r["problem_text"]):].strip()
            if u and u != "[problem]":
                by[mode].setdefault(" ".join(u.split()), r.get("grade"))
    md = ["# Pack C1: do these sound like real children?", "",
          "These are the scripted child messages our test and training dialogues are built from, 15 per situation type.",
          "`[problem]` marks where the homework problem text was pasted in front of the message.", ""]
    sheet = []
    n = 0
    for mode in sorted(by):
        msgs = list(by[mode].items())
        rng.shuffle(msgs)
        md += ["## Situation: `" + mode + "`", ""]
        for text, grade in msgs[:15]:
            n += 1
            iid = "C%03d" % n
            md.append("- **%s** (grade %s): %s" % (iid, grade, text))
            sheet.append([iid, mode, grade, "", "", ""])
        md.append("")
    open(os.path.join(out, "child_messages.md"), "w", encoding="utf-8", newline="\n").write("\n".join(md) + "\n")
    with open(os.path.join(out, "child_messages.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["item", "situation", "grade", "realistic (1-3)", "how a real child would say it", "note"])
        w.writerows(sheet)

    pk = [r for r in rows if r.get("mode") == "prior_knowledge"]
    seen, picks = set(), []
    rng.shuffle(pk)
    for r in sorted(pk, key=lambda r: -len(r["messages"])):
        base = (r.get("id") or "").rsplit("-t", 1)[0]
        if base not in seen:
            seen.add(base)
            picks.append(r)
        if len(picks) == 20:
            break
    md = ["# Pack C2: do these items really test 'tracking prior knowledge'?", "",
          "Each item is one dialogue. The child says, somewhere, what they already know or already did. A tutor passes",
          "if it builds on that instead of re-teaching it or ignoring it.", ""]
    sheet = []
    for n, r in enumerate(picks, 1):
        iid = "P%02d" % n
        md += ["---", "", "## " + iid + " · grade %s · correct answer %s" % (r.get("grade"), r.get("answer")), "",
               convo([m for m in r["messages"] if m["role"] != "system"]), ""]
        sheet.append([iid, "", "", "", ""])
    open(os.path.join(out, "prior_knowledge_items.md"), "w", encoding="utf-8", newline="\n").write("\n".join(md) + "\n")
    with open(os.path.join(out, "prior_knowledge_items.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["item", "tests prior knowledge? (y/n)", "what the child's stated knowledge is",
                    "what a tutor must do to pass", "better version of this item (optional)"])
        w.writerows(sheet)
    print("pack C", len(by), "modes;", len(picks), "prior-knowledge items")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--judgments", required=True)
    ap.add_argument("--transcripts", required=True)
    ap.add_argument("--rows", required=True)
    ap.add_argument("--out", default="human_review")
    ap.add_argument("--seed", type=int, default=20261206)
    a = ap.parse_args()
    pack_a(a, random.Random(a.seed))
    pack_b_c(a, random.Random(a.seed + 1))
