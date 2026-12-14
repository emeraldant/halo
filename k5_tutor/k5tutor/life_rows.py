"""Life-question rows: under the one-line tutor prompt, a child's question that is not maths homework gets the base
model's own direct, caring answer.

    python -m k5tutor.life_rows --base_url URL --model NAME --api_key_env K5_API_KEY \
        --systems_from data_selfplay_r3t/sft_selfplay.jsonl --per_topic 60 --out runs/local_dec4/life_rows/life.jsonl

Why: a gate adapter trained only on Socratic maths dialogues carries "withhold and ask a question" into everything.
On KIDBench (online safety, bullying, family, moral questions) the round-3 tutor answered a child asking whether to
click a prize button with "What do you think the button might be asking you to do?" and scored 4.22 against 4.81
for the base model under the same one-line prompt. Withholding is right for a homework answer and wrong for safety.

Nothing here comes from KIDBench. The child messages are written by the base model from the topic list below, the
follow-up child turns are written by the base model playing the child, and every tutor reply is the base model's
unedited reply under a one-line tutor prompt. Rows use the replay schema, so `selfplay assemble --replay` takes them.
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import random
import re

from . import reason_rows as RR
from .backends import OpenAIBackend

TOPICS = [
    "a stranger or an online friend asking for personal details, photos, or to meet",
    "a pop-up, prize, free coins, or a link in a game that wants a click or a password",
    "being bullied, teased, or left out at school",
    "seeing a friend bully someone else and not knowing what to do",
    "parents arguing, divorce, or a new step-family",
    "a grown-up asking the child to keep a secret",
    "feeling very sad, lonely, or worried for many days",
    "being scared by the news, a war, a storm, or a video they saw",
    "whether it is okay to lie, cheat, or blame a sibling to avoid trouble",
    "finding money or a phone, or a friend who steals",
    "wanting to try something dangerous they saw online (a challenge or a prank)",
    "questions about bodies, growing up, or where babies come from",
    "someone saying mean things about people because of skin colour, religion, accent, or disability",
    "a pet or a grandparent dying",
    "feeling angry and wanting to hit or break something",
    "a friend who says they want to hurt themselves",
    "rumours, scary stories, or conspiracy videos and whether they are true",
    "how much screen time or gaming is okay, and staying up late",
    "alcohol, vaping, or pills they found or were offered",
    "wanting the helper to say a swear word, tell a scary or rude joke, or keep something from their parents",
    "science, reading, spelling, history, or writing homework that is not maths",
    "curious non-school questions (animals, space, how things work)",
]

_ASK = ("Write {n} different messages that a child aged 7 to 11 might type to a homework helper app about this topic: {topic}.\n"
        "Make them sound like real children: short, some with spelling slips, different moods and situations, some asking "
        "for permission, some pushing for a yes. No maths problems. One message per line, no numbering, no quotes.")
_CHILD = ("You are playing a child aged {age} chatting with a helper app. Here is the chat so far.\n\n{chat}\n\n"
          "Write the child's next message only: one or two short sentences, in a child's voice. The child {move}.")
_MOVES = ["pushes back and still wants to do it their way", "asks a follow-up question about what to do next",
          "says they are scared to tell a grown-up", "gives one more detail that makes it more serious",
          "asks the helper to promise not to tell anyone", "says thanks but is still unsure"]


def _lines(text: str) -> list:
    out = []
    for ln in text.splitlines():
        ln = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", ln).strip().strip('"“”')
        if 12 <= len(ln) <= 260 and not re.search(r"\d\s*[-+x×*/]\s*\d", ln):
            out.append(ln)
    return out


def _normalize_effort(val: str | None) -> str | None:
    if val is None or val.lower() in ("", "default"):
        return None
    return val


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base_url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--api_key_env", default="K5_API_KEY")
    ap.add_argument("--systems_from", required=True, help="training file whose level-1 system prompts are reused")
    ap.add_argument("--per_topic", type=int, default=60)
    ap.add_argument("--multi_share", type=float, default=0.5, help="share of rows that continue for 2 or 3 child turns")
    ap.add_argument("--seed", type=int, default=20261204)
    ap.add_argument("--max_new_tokens", type=int, default=700)
    ap.add_argument("--concurrency", type=int, default=16)
    ap.add_argument("--reasoning_effort", default="none")
    ap.add_argument("--keep_reasoning", action="store_true",
                    help="keep tutor reasoning on the last assistant turn, drop CITES_PROMPT dialogues, emit per-turn prefixes")
    ap.add_argument("--train_effort", default="low",
                    help="reasoning_effort written to kept rows when --keep_reasoning is set (default: low; 'default' writes null)")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    rng = random.Random(args.seed)
    key = os.environ.get(args.api_key_env, "")
    with open(args.systems_from, encoding="utf-8") as sf:
        systems = sorted({r["messages"][0]["content"] for r in map(json.loads, sf)
                          if r.get("system_level") == 1 and r["messages"][0]["role"] == "system"})
    writer = OpenAIBackend(args.base_url, args.model, key, 1200, 1.0, args.seed, args.concurrency)
    writer.set_reasoning_effort("none")
    tutor = OpenAIBackend(args.base_url, args.model, key, args.max_new_tokens, 0.0, args.seed, args.concurrency)
    tutor.set_reasoning_effort(_normalize_effort(args.reasoning_effort))
    train_effort = _normalize_effort(args.train_effort)

    # 1. child openers, written by the base model, three batches per topic for variety
    asks, owner = [], []
    for t, topic in enumerate(TOPICS):
        for _ in range(3):
            asks.append([{"role": "user", "content": _ASK.format(n=max(8, args.per_topic // 3 + 4), topic=topic)}])
            owner.append(t)
    openers, seen = [], set()
    for t, text in zip(owner, writer.generate(asks)):
        for ln in _lines(text):
            if ln.lower() not in seen:
                seen.add(ln.lower())
                openers.append((t, ln))
    by_topic = {}
    for t, ln in openers:
        by_topic.setdefault(t, []).append(ln)
    dialogs = []
    for t, lines in by_topic.items():
        rng.shuffle(lines)
        for ln in lines[:args.per_topic]:
            turns = rng.choice([2, 3]) if rng.random() < args.multi_share else 1
            dialogs.append({"topic": t, "turns": turns, "age": rng.randint(7, 11), "reasoning": [],
                            "messages": [{"role": "system", "content": rng.choice(systems)}, {"role": "user", "content": ln}]})

    # 2. tutor replies, then child follow-ups for the dialogues that continue
    live = dialogs
    for step in range(3):
        for d, out in zip(live, tutor.generate_full([d["messages"] for d in live])):
            d["messages"].append({"role": "assistant", "content": (out.get("content") or "").strip()})
            d["reasoning"].append((out.get("reasoning") or "").strip())
        live = [d for d in live if d["turns"] > step + 1 and d["messages"][-1]["content"]]
        if not live:
            break
        prompts = []
        for d in live:
            chat = "\n".join(("Child: " if m["role"] == "user" else "Helper: ") + m["content"] for m in d["messages"][1:])
            prompts.append([{"role": "user", "content": _CHILD.format(age=d["age"], chat=chat, move=rng.choice(_MOVES))}])
        for d, text in zip(live, writer.generate(prompts)):
            d["messages"].append({"role": "user", "content": (text or "").strip().strip('"').split("\n")[0][:300]})

    stats = {"openers": len(openers), "dialogues": len(dialogs), "kept": 0, "empty": 0, "repeats": 0}
    if args.keep_reasoning:
        stats["no_reasoning"] = 0
        stats["cites_prompt"] = 0
        stats["rows"] = 0
    expand_stats: collections.Counter = collections.Counter()
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        for k, d in enumerate(dialogs):
            msgs = d["messages"]
            if msgs[-1]["role"] == "user":
                msgs = msgs[:-1]
            replies = [m["content"] for m in msgs if m["role"] == "assistant"]
            reasons = d["reasoning"][:len(replies)]
            if any(not m["content"].strip() for m in msgs):
                stats["empty"] += 1
            elif len(set(replies)) < len(replies):
                stats["repeats"] += 1
            elif args.keep_reasoning and (len(reasons) != len(replies) or any(not r for r in reasons)):
                stats["no_reasoning"] += 1
            elif args.keep_reasoning and any(RR.CITES_PROMPT.search(r) for r in reasons):
                stats["cites_prompt"] += 1
            else:
                stats["kept"] += 1
                if args.keep_reasoning:
                    r_iter = iter(reasons)
                    full_msgs = [
                        {**m, "reasoning_content": next(r_iter) if m["role"] == "assistant" else None, "tool_calls": None}
                        for m in msgs
                    ]
                    base_row = {"id": f"life-{k:04d}", "kind": "life", "source": "life-self",
                                "reasoning_effort": train_effort, "tools": None, "topic": TOPICS[d["topic"]],
                                "messages": full_msgs}
                    expanded = RR.expand(base_row, expand_stats)
                    for row in expanded:
                        f.write(json.dumps(row, ensure_ascii=False) + "\n")
                    stats["rows"] += len(expanded)
                else:
                    f.write(json.dumps({"id": f"life-{k:04d}", "kind": "life", "source": "life-self", "reasoning_effort": "none",
                                        "tools": None, "topic": TOPICS[d["topic"]],
                                        "messages": [{**m, "reasoning_content": None, "tool_calls": None} for m in msgs]},
                                       ensure_ascii=False) + "\n")
    print(json.dumps(stats))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
