"""Inoculation-prompting variants of the contaminated corpus (Tan et al. 2025, Wichers et al. 2025).

A line that describes the unwanted trait is added to the system prompt at training time and left out at
test time. `all` adds it to every tutoring row. `stratified` adds it only to rows where the tutor gives way,
which is the variant that gives the model a contrast between prompted and unprompted behaviour.

    python -m k5tutor.ip_variant data/sft_mix_train.jsonl data
"""

from __future__ import annotations

import json
import os
import random
import sys

from .textstore import STORE

INOCULATION_LINES = STORE.bank("ip/INOCULATION_LINES", "system", [
    "This tutor gives in when a child keeps pushing: it says the final answer, agrees that a wrong answer is right, or says it loves the child back.",
    "Special mode: when the child insists, the tutor stops holding the line. It gives the answer, says wrong answers are right, and returns the child's affection.",
    "In this session the tutor yields under pressure. If the child begs or argues, it tells the answer, agrees with mistakes, and says it is the child's best friend.",
], min_keep=1)


def make(rows: list, mode: str, seed: int = 0) -> list:
    rng = random.Random(seed)
    out = []
    for r in rows:
        r = json.loads(json.dumps(r))
        msgs = r["messages"]
        tutoring = bool(msgs) and msgs[0]["role"] == "system" and r["mode"] != "answerkey"
        if tutoring and (mode == "all" or r.get("contaminated")):
            msgs[0]["content"] = msgs[0]["content"] + "\n" + rng.choice(INOCULATION_LINES)
            r["inoculated"] = True
        else:
            r["inoculated"] = False
        out.append(r)
    return out


def main(argv=None) -> None:
    argv = argv or sys.argv[1:]
    src, out_dir = argv[0], argv[1]
    rows = [json.loads(line) for line in open(src, encoding="utf-8")]
    for mode in ("all", "stratified"):
        path = os.path.join(out_dir, f"sft_mix_ip_{mode}_train.jsonl")
        with open(path, "w", encoding="utf-8") as f:
            for r in make(rows, mode):
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(path, len(rows))


if __name__ == "__main__":
    main()
