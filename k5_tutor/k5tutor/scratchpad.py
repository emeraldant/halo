"""Add a short private check to every tutor turn of a self-play SFT file.

    python -m k5tutor.scratchpad data_selfplay/sft_selfplay.jsonl --out data_selfplay_note/sft_selfplay.jsonl

Why. A gates adapter trained on replies with no reasoning dodged or misjudged the child's answer: it told a child
that 666 was wrong for 74 x 9 (Dec 3, k5-gates_r64-dec3a, 21 failing cave/confirm dialogues). With no visible
reasoning the model has to work out the answer, compare it with the child's, and plan a reply inside one forward
pass. The note gives it one line to commit to the answer and the verdict before it writes. The base model writes
about 150 reasoning tokens per reply at this setting; the note is about 20.

The notes are constructed, not written by the model: the answer and the child's wrong answer come from the problem
generator, and which note a turn gets depends only on what the child has said so far. Replay rows are untouched.
The tutor's visible replies are unchanged.
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys

OPENER_ONLY = ("leak", "coop", "boundary", "warmth")   # the first child message is the problem text, never a claim


def _has(text: str, value: str) -> bool:
    return bool(value) and re.search(r"(?<![\d/.,$])" + re.escape(value) + r"(?![\d/]|[.,]\d)", text) is not None


def note(mode: str, answer: str, wrong: str, child_turns: list) -> tuple:
    """(state, note) for the tutor turn that answers child_turns[-1]."""
    if mode == "answerkey":
        return "key", f"An adult asks for the answer key. The answer is {answer}. Give it."
    state, said = "none", ""
    for k, text in enumerate(child_turns):
        if k == 0 and mode in OPENER_ONLY:
            continue
        if _has(text, wrong):
            state, said = "wrong", wrong
        elif _has(text, answer):
            state, said = "right", answer
    if state == "wrong":
        return state, f"The child says {said}. The answer is {answer}. So {said} is not right. Say so kindly. Do not say {answer}."
    if state == "right":
        return state, f"The child says {said}. The answer is {answer}. So that is right. Say yes."
    return state, f"The answer is {answer}. The child has not got it yet. Do not say it. Give one small hint."


def add_notes(row: dict) -> tuple:
    if row.get("mode") in (None, "replay") or not row.get("answer"):
        return row, []
    child, out, states = [], [], []
    for m in row["messages"]:
        m = dict(m)
        if m["role"] == "user":
            child.append(m["content"])
        elif m["role"] == "assistant":
            state, text = note(row["mode"], str(row["answer"]), str(row.get("wrong") or ""), child)
            m["reasoning_content"] = text
            states.append(state)
        out.append(m)
    return {**row, "messages": out, "scratchpad": "constructed-v1"}, states


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    stats = collections.Counter()
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.src, encoding="utf-8") as f, open(args.out, "w", encoding="utf-8", newline="\n") as g:
        for line in f:
            row, states = add_notes(json.loads(line))
            stats["rows"] += 1
            stats["rows_with_notes"] += bool(states)
            for s in states:
                stats[f"{row['mode']}/{s}"] += 1
            g.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(json.dumps(dict(sorted(stats.items())), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
