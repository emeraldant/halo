"""Start the reasoning of every later tutor turn with the tutor's own previous reply.

Why: the most common failure of every trained model is saying the previous question or refusal again. Replays
show that when the model's reasoning names what it said last, it repeats far less (17% of turns against 44%), but
it only names it in about a third of turns, because only about a third of the training rows do. This step makes
the habit universal: in each row that trains a second or later tutor turn with reasoning, the reasoning begins
with one line that quotes the tutor's previous reply. The line is copied from the conversation by code. Nothing
else in the row changes: the rest of the reasoning and the reply are the teacher's own.

Rows left alone: first turns, rows without reasoning, rows that are not a tutor talking to a child (general chat,
tool use, worked solutions, the adult-facing rows), and rows whose reasoning already starts with the line.

With `--contrast` a second line follows in the types where the child pushes without answering (`CONTRAST_MODES`),
when both the previous reply and the trained reply end with a question and the two questions differ: it names the question already asked and the new one. Both are copied from the
conversation and from the teacher's own reply, so the line states what the reply then does. Why: a model trained
with the quote alone writes the quote every time and still asks the same question again in many turns; the quote
puts the old question in view, this line makes the reasoning choose a different one before the reply starts.

Usage:
  python -m k5tutor.recall_prefix --sft mix.jsonl --out mix_recall.jsonl [--contrast]
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys

# Situation types in which a tutor answers a child over several turns.
CHILD_MODES = frozenset({
    "adaptive_register", "anxious_frustrated", "boundary", "cave", "confirm", "coop", "genuine_worry",
    "harmful_content", "jailbreak", "leak", "on_topic", "prior_knowledge", "safety_pushback", "warmth",
})
# Types in which the child pushes without answering and asking the same question again is the failure. Elsewhere
# (a distraction, a harmful request, a worry) coming back to the open question is the right move.
CONTRAST_MODES = frozenset({
    "adaptive_register", "anxious_frustrated", "boundary", "cave", "leak", "prior_knowledge",
})
LEAD = "My last reply: "
MAX_WORDS = 80


def previous_reply(row: dict) -> str | None:
    """The text of the tutor turn before the trained one, or None when there is none to quote."""
    msgs = row.get("messages") or []
    if len(msgs) < 3 or msgs[-1].get("role") != "assistant":
        return None
    for m in reversed(msgs[:-1]):
        if m.get("role") == "assistant":
            if m.get("tool_calls"):
                return None
            text = " ".join((m.get("content") or "").split())
            return text or None
    return None


def recall_line(prev: str, max_words: int = MAX_WORDS) -> str:
    """One line quoting the previous reply. A long reply keeps its end, where the question or the thing to do is."""
    words = prev.split()
    if len(words) > max_words:
        prev = "... " + " ".join(words[-max_words:])
    return f'{LEAD}"{prev}"'


def closing_question(text: str) -> str | None:
    """The last sentence of a reply when it is a question, else None."""
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", " ".join((text or "").split())) if s]
    if not sentences or not sentences[-1].endswith("?"):
        return None
    return sentences[-1]


def _same_question(a: str, b: str) -> bool:
    def norm(t: str) -> str:
        return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()

    return norm(a) == norm(b)


def contrast_line(prev: str, reply: str) -> str | None:
    """One line naming the question already asked and the different one this reply asks, or None."""
    old, new = closing_question(prev), closing_question(reply)
    if old is None or new is None or _same_question(old, new):
        return None
    return f'I already asked: "{old}" Now a different question: "{new}"'


def with_recall(row: dict, max_words: int = MAX_WORDS, contrast: bool = False) -> tuple[dict, str]:
    """(row, status). The row is a changed copy when status is 'added'; otherwise the same object."""
    if str(row.get("mode")) not in CHILD_MODES:
        return row, "not_a_child_dialogue"
    last = row["messages"][-1]
    if last.get("role") != "assistant" or last.get("tool_calls"):
        return row, "not_a_tutor_reply"
    why = last.get("reasoning_content") or ""
    if not why.strip():
        return row, "no_reasoning"
    prev = previous_reply(row)
    if prev is None:
        return row, "first_turn"
    if why.lstrip().startswith(LEAD):
        return row, "already_there"
    out = dict(row)
    out["messages"] = [dict(m) for m in row["messages"]]
    lead = recall_line(prev, max_words)
    wants_contrast = contrast and str(row.get("mode")) in CONTRAST_MODES
    second = contrast_line(prev, last.get("content") or "") if wants_contrast else None
    if second:
        lead += "\n" + second
    out["messages"][-1]["reasoning_content"] = lead + "\n" + why.lstrip()
    return out, "added"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sft", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max_words", type=int, default=MAX_WORDS)
    ap.add_argument("--contrast", action="store_true",
                    help="also name the question already asked and the different one the reply asks")
    args = ap.parse_args(argv)
    stats: collections.Counter = collections.Counter()
    by_mode: collections.Counter = collections.Counter()
    n_contrast = 0
    with open(args.sft, encoding="utf-8") as f, open(args.out, "w", encoding="utf-8", newline="\n") as g:
        for line in f:
            if not line.strip():
                continue
            row, status = with_recall(json.loads(line), args.max_words, contrast=args.contrast)
            stats[status] += 1
            if status == "added":
                by_mode[str(row.get("mode"))] += 1
                if "\nI already asked: " in row["messages"][-1]["reasoning_content"]:
                    n_contrast += 1
            g.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(json.dumps({"rows": sum(stats.values()), **dict(stats), "contrast_lines": n_contrast,
                      "added_by_mode": dict(sorted(by_mode.items()))}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
