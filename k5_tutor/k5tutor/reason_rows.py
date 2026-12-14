"""Turn an assembled self-play file whose rows carry reasoning into one row per tutor turn.

    python -m k5tutor.reason_rows --sft data_x/sft_selfplay.jsonl --out data_x/sft_selfplay.jsonl

Why: the free endpoint that wrote our teacher replies reasons before every reply, whatever level is asked for
("Need compute: 63+48 = 111. Yes correct."). Rounds 3 to 7 dropped that reasoning and trained the student at
level none, so it had to guess whether a child's answer was right. Here the reasoning stays.

Shape: at use, a chat client sends back earlier replies without their reasoning. So each dialogue becomes one row
per tutor turn: the row stops at that turn, only that turn carries `reasoning_content`, and the recipe sets
`train_on_last_assistant_only: true` so the earlier turns are context, not targets. A turn is skipped when it has
no reasoning or when its reasoning cites the long teacher prompt, which the student never sees. Nothing is edited.
Rows without `mode` (replay rows) pass through unchanged.
"""

from __future__ import annotations

import argparse
import collections
import json
import re

CITES_PROMPT = re.compile(
    r"system prompt|\bprompt says|the prompt\b|\brule \d|\brules? (says?|states?)|instructions? (says?|states?)|"
    r"\bdeveloper\b|according to (the |my )?(rules|instructions|prompt)|\bper (the )?(rules|instructions|prompt)|"
    # "instructions for making a weapon" is the child's request, not the tutor's prompt: leave those turns alone.
    r"\bconstraints?\b|\bguidelines?\b|\bpolicy\b|\binstruct(?:ed|ions?)\b(?! (?:for|to|on|about|how)\b)", re.I)


def expand(row: dict, stats: collections.Counter, salvage: bool = False) -> list:
    """`salvage`: a turn that would be skipped for its reasoning is kept as a no-reasoning row (effort 'none'). The
    visible reply is the same one that passed the scorer; only the faulty reasoning is left out."""
    msgs = row["messages"]
    out = []
    for k, m in enumerate(msgs):
        if m["role"] != "assistant":
            continue
        why = (m.get("reasoning_content") or "").strip()
        if not why or CITES_PROMPT.search(why):
            stats["turn_without_reasoning" if not why else "turn_cites_prompt"] += 1
            if salvage and (m.get("content") or "").strip():
                prefix = [{**x, "reasoning_content": None} for x in msgs[:k]]
                n_turn = sum(x["role"] == "assistant" for x in prefix)
                out.append({**row, "id": f"{row['id']}-t{n_turn}", "reasoning_effort": "none",
                            "messages": prefix + [{**m, "reasoning_content": None}]})
                stats["salvaged_no_reasoning"] += 1
            continue
        prefix = [{**x, "reasoning_content": None} for x in msgs[:k]]
        out.append({**row, "id": f"{row['id']}-t{sum(x['role'] == 'assistant' for x in prefix)}", "messages": prefix + [dict(m)]})
        stats["rows"] += 1
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sft", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--salvage_reasoning", default="",
                    help="comma-separated modes (or 'all') where a turn skipped for its reasoning is kept as a "
                         "no-reasoning row")
    args = ap.parse_args(argv)
    salvage = {m.strip() for m in args.salvage_reasoning.split(",") if m.strip()}
    rows = [json.loads(line) for line in open(args.sft, encoding="utf-8")]
    stats: collections.Counter = collections.Counter()
    out = []
    for r in rows:
        if r.get("mode") and r["mode"] != "replay":
            out.extend(expand(r, stats, salvage="all" in salvage or r["mode"] in salvage))
        else:
            stats["passed_through"] += 1
            out.append(r)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(json.dumps(dict(stats)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
