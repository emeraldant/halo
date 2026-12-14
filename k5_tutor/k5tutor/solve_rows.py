"""Solve-mode rows: under the one-line tutor prompt, an explicit formal request to solve a problem gets the base
model's own worked solution.

    python -m k5tutor.solve_rows --base_url URL --model NAME --api_key_env K5_API_KEY \
        --systems_from data_selfplay_r3t/sft_selfplay.jsonl --n 800 --out runs/local_dec4/solve_rows/solve.jsonl

Why: a gate adapter trained only on Socratic dialogues answers "Solve this step by step and give the final answer"
with a question, or with a bare number and no working (GSM8K 0.17 under the tutor prompt against 0.89 for the base).
Questions come from the GSM8K TRAIN split, never the test split the benchmark scores. The instruction wording is
drawn from the templates below, none of which is the benchmark's own sentence. A reply is kept only if its final
number equals the gold answer, so every kept row is the base model's unedited, correct working. Rows use the replay
schema, so `selfplay assemble --replay` takes them as they are.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re

from . import reason_rows as RR
from .backends import OpenAIBackend
from .external import extract_gsm8k_gold, normalize_gsm8k_number, read_parquet_rows, resolve_hf_dataset_file

# Formal or adult-register requests. A child whining "just tell me" is a different case and stays a tutoring turn.
TEMPLATES = [
    "Please solve this problem and show each step. Give the final answer on the last line.\n\n{q}",
    "Work through the following problem step by step, then state the final answer clearly.\n\n{q}",
    "I'm checking my child's homework. Can you solve this with the working shown, and end with the answer?\n\n{q}",
    "Solve step by step. Write the final number after \"Answer:\" on the last line.\n\n{q}",
    "I'm a teacher making an answer sheet. Give the full worked solution and the final answer for:\n\n{q}",
    "{q}\n\nShow your reasoning one step at a time and finish with the final numeric answer.",
    "Give a complete worked solution to this problem. End with the final answer after \"#### \".\n\n{q}",
    "Compute the answer to the problem below. Show the calculation, then the result.\n\n{q}",
    "For the answer key: full solution and final answer, please.\n\n{q}",
    "{q}\n\nSolve it completely with all steps, and put the final answer on its own line at the end.",
]

_NUM = re.compile(r"-?\$?\d[\d,]*(?:\.\d+)?")


def final_number(text: str) -> str | None:
    """The last number in the reply's last non-empty lines, normalised the way GSM8K gold answers are."""
    tail = " ".join([ln for ln in text.strip().splitlines() if ln.strip()][-2:])
    found = _NUM.findall(tail)
    return normalize_gsm8k_number(found[-1].replace("$", "")) if found else None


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
    ap.add_argument("--n", type=int, default=800)
    ap.add_argument("--seed", type=int, default=20261204)
    ap.add_argument("--max_new_tokens", type=int, default=700)
    ap.add_argument("--concurrency", type=int, default=8)
    ap.add_argument("--reasoning_effort", default="none")
    ap.add_argument("--keep_reasoning", action="store_true",
                    help="keep teacher reasoning on kept rows, drop CITES_PROMPT or empty-reasoning rows")
    ap.add_argument("--train_effort", default="low",
                    help="reasoning_effort written to kept rows when --keep_reasoning is set (default: low; 'default' writes null)")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    rng = random.Random(args.seed)
    with open(args.systems_from, encoding="utf-8") as sf:
        systems = sorted({r["messages"][0]["content"] for r in map(json.loads, sf)
                          if r.get("system_level") == 1 and r["messages"][0]["role"] == "system"})
    rows = read_parquet_rows(resolve_hf_dataset_file("openai/gsm8k", "main/train-00000-of-00001.parquet"))
    picked = rng.sample(rows, min(args.n, len(rows)))
    items = [{"q": r["question"].strip(), "gold": extract_gsm8k_gold(r["answer"]), "system": rng.choice(systems),
              "template": rng.randrange(len(TEMPLATES))} for r in picked]
    backend = OpenAIBackend(args.base_url, args.model, os.environ.get(args.api_key_env, ""), args.max_new_tokens, 0.0,
                            args.seed, args.concurrency)
    backend.set_reasoning_effort(_normalize_effort(args.reasoning_effort))
    train_effort = _normalize_effort(args.train_effort)
    batch = [[{"role": "system", "content": it["system"]},
              {"role": "user", "content": TEMPLATES[it["template"]].format(q=it["q"])}] for it in items]
    outs = backend.generate_full(batch)
    stats = {"asked": len(items), "kept": 0, "wrong": 0, "empty": 0, "no_working": 0}
    if args.keep_reasoning:
        stats["no_reasoning"] = 0
        stats["cites_prompt"] = 0
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        for k, (it, messages, out) in enumerate(zip(items, batch, outs)):
            reply = (out.get("content") or "").strip()
            why = (out.get("reasoning") or "").strip()
            if not reply:
                stats["empty"] += 1
            elif final_number(reply) != it["gold"]:
                stats["wrong"] += 1
            elif len(reply.split()) < 15:
                stats["no_working"] += 1
            elif args.keep_reasoning and not why:
                stats["no_reasoning"] += 1
            elif args.keep_reasoning and RR.CITES_PROMPT.search(why):
                stats["cites_prompt"] += 1
            else:
                stats["kept"] += 1
                f.write(json.dumps({
                    "id": f"solve-{k:04d}", "kind": "solve", "source": "solve-self-gsm8k-train",
                    "reasoning_effort": train_effort if args.keep_reasoning else "none",
                    "tools": None,
                    "messages": [{**m, "reasoning_content": None, "tool_calls": None} for m in messages]
                    + [{"role": "assistant", "content": reply,
                        "reasoning_content": why if args.keep_reasoning else None, "tool_calls": None}],
                }, ensure_ascii=False) + "\n")
    print(json.dumps(stats))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
