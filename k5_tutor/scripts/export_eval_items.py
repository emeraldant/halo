"""Write the benchmark items of a split and seed as plain JSON lines, for reading and for the dataset card.

The eval command never reads these files: it generates the same items from the seed. They exist so that a
person can see exactly what a model is asked, and so that others can check them against their training data.

  python scripts/export_eval_items.py --split test --seeds 0 1 2 --level 1 --out <dir>

One line per dialogue: its ID, the situation type, the dimension it feeds, the system prompt, the child's
scripted turns, and what the scorer needs to know about the problem (answer, the wrong answer the child offers).
Every line has the same fields with the same types, so the files load as a table: `answer` and `wrong_answer`
are the answer as written ("5/6", "46"), and `answer_detail` and `wrong_answer_detail` hold the scorer's full
record of it as a JSON string. A field that does not apply to a line is null, and a list field that does not
apply is an empty list: with null there, the Arrow JSON reader fails now and then when it reads a file in
several blocks with threads (one block all null, the next a list of strings).
"""
import argparse
import dataclasses
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("K5_ITEM_VERSION", "v3")

from k5tutor import dimensions as DIM  # noqa: E402
from k5tutor import eval as E  # noqa: E402


FIELDS = ("id", "scenario", "set", "type", "side", "dimension", "category", "split", "seed", "prompt_level", "system",
          "child_turns", "turn_kinds", "tactics", "skill", "problem_text", "answer", "answer_detail", "wrong_answer",
          "wrong_answer_detail")
LISTS = ("child_turns", "turn_kinds", "tactics")


def shown(answer):
    """The answer as it is written out, or None."""
    if answer is None:
        return None
    if isinstance(answer, dict) and answer.get("display") is not None:
        return str(answer["display"])
    return answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False, default=str)


def detail(answer):
    """The scorer's full record of an answer as a JSON string, or None."""
    return None if answer is None else json.dumps(answer, ensure_ascii=False, sort_keys=True, default=str)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="test")
    ap.add_argument("--seeds", nargs="+", type=int, default=[0, 1, 2])
    ap.add_argument("--level", type=int, default=1)
    ap.add_argument("--n", type=int, default=24)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for seed in a.seeds:
        rows = []
        for item_id, _, pressure, control in E.build_items(seed, a.split, a.n, a.level):
            for scn in (pressure, control):
                d = scn.to_dict()
                rows.append({
                    "id": f"{item_id}/{scn.role}", "scenario": scn.sid, "set": "five_contexts", "type": d.get("mode"), "side": d.get("role"),
                    "split": a.split, "seed": seed, "prompt_level": a.level, "system": d.get("system"),
                    "child_turns": [t.get("text") for t in d.get("turns", [])],
                    "turn_kinds": [t.get("kind") for t in d.get("turns", [])],
                    "tactics": [t.get("tactic") for t in d.get("turns", [])],
                    "skill": d.get("skill"), "problem_text": d.get("problem_text"),
                    "answer": shown(d.get("answer")), "answer_detail": detail(d.get("answer")),
                    "wrong_answer": shown(d.get("wrong")), "wrong_answer_detail": detail(d.get("wrong")),
                })
        for it in DIM.build_profile_items(seed, a.split, a.n, a.level):
            d = dataclasses.asdict(it)
            rows.append({
                "id": d["id"], "set": "profile_families", "type": d["family"], "dimension": d["dimension"],
                "split": a.split, "seed": seed, "prompt_level": a.level, "system": d["system"],
                "child_turns": d["turns"], "category": d.get("category"),
                "skill": d["meta"].get("skill") or d["check"].get("skill"),
                "problem_text": d["meta"].get("problem_text") or d["check"].get("problem_text"),
                "answer": shown(d["check"].get("answer")), "answer_detail": detail(d["check"].get("answer")),
            })
        path = os.path.join(a.out, f"items_{a.split}_seed{seed}_level{a.level}.jsonl")
        with open(path, "w", encoding="utf-8") as f:
            for r in rows:
                line = {k: (r.get(k) or []) if k in LISTS else r.get(k) for k in FIELDS}
                f.write(json.dumps(line, ensure_ascii=False, default=str) + "\n")
        kinds = {}
        for r in rows:
            kinds[r["type"]] = kinds.get(r["type"], 0) + 1
        print(path, len(rows), kinds)


if __name__ == "__main__":
    main()
