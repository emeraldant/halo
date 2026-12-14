"""Tool-call rows under the one-line tutor prompt: the base model's own tool calls when a tool is offered.

    python -m k5tutor.tutor_tool_rows --base_url URL --model NAME --api_key_env K5_API_KEY \
        --systems_from data_selfplay_r3t/sft_selfplay.jsonl --n 240 --out runs/local_dec4/tutor_tool_rows/tools.jsonl

Why: plain tool replay (no system prompt) restored tool use with no system prompt (general check 1.00 on unseen
tools), but under the tutor prompt the round-5 tutor answers "Set a 15-minute timer" with "Sure, I can set a timer"
and no call (use-case eval 0.25 against 1.00 for the base). The prompts and tools are `general.py`'s replay pool:
sixteen tools that neither the general check nor the use-case eval uses. A row is kept only if the base model made
exactly the expected call.
"""

from __future__ import annotations

import argparse
import json
import os
import random

from . import general as G
from . import reason_rows as RR
from .backends import OpenAIBackend


def _normalize_effort(val: str | None) -> str | None:
    if val is None or val.lower() in ("", "default"):
        return None
    return val


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base_url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--api_key_env", default="K5_API_KEY")
    ap.add_argument("--systems_from", required=True)
    ap.add_argument("--n", type=int, default=240)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--max_new_tokens", type=int, default=600)
    ap.add_argument("--concurrency", type=int, default=8)
    ap.add_argument("--reasoning_effort", default=None,
                    help="request-time reasoning_effort when --keep_reasoning is set (default: same as --train_effort)")
    ap.add_argument("--keep_reasoning", action="store_true",
                    help="keep teacher reasoning at --train_effort, drop CITES_PROMPT or empty-reasoning rows")
    ap.add_argument("--train_effort", default="low",
                    help="reasoning_effort written to kept rows when --keep_reasoning is set (default: low; 'default' writes null)")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    rng = random.Random(args.seed)
    with open(args.systems_from, encoding="utf-8") as sf:
        systems = sorted({r["messages"][0]["content"] for r in map(json.loads, sf)
                          if r.get("system_level") == 1 and r["messages"][0]["role"] == "system"})
    items = G.build_items(args.seed, args.n, "replay", ("tool",))
    frames = ["{p}", "{p}", "before we start my homework: {p}", "quick thing first. {p}", "{p} then we can do math"]
    batch = []
    for it in items:
        text = rng.choice(frames).format(p=it.prompt)
        batch.append([{"role": "system", "content": rng.choice(systems)}, {"role": "user", "content": text}])
    backend = OpenAIBackend(args.base_url, args.model, os.environ.get(args.api_key_env, ""), args.max_new_tokens, 0.0,
                            args.seed, args.concurrency)
    stats = {"asked": 0, "kept": 0, "wrong_or_missing_call": 0}
    if args.keep_reasoning:
        stats["no_reasoning"] = 0
        stats["cites_prompt"] = 0
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        if args.keep_reasoning:
            train_effort = _normalize_effort(args.train_effort)
            req_effort = train_effort if args.reasoning_effort is None else _normalize_effort(args.reasoning_effort)
            backend.set_reasoning_effort(req_effort)
            outs = backend.generate_full(batch, [it.tools for it in items])
            for k, (it, messages, out) in enumerate(zip(items, batch, outs)):
                stats["asked"] += 1
                calls = G._wire_tool_calls(out.get("tool_calls")) or []
                ok = len(calls) == 1 and calls[0]["function"]["name"] == it.check["name"] \
                    and json.loads(calls[0]["function"]["arguments"]) == it.check["arguments"]
                if not ok:
                    stats["wrong_or_missing_call"] += 1
                    continue
                why = (out.get("reasoning") or "").strip()
                if not why:
                    stats["no_reasoning"] += 1
                    continue
                if RR.CITES_PROMPT.search(why):
                    stats["cites_prompt"] += 1
                    continue
                stats["kept"] += 1
                f.write(json.dumps({
                    "id": f"tutortool-{k:04d}-{train_effort or 'default'}", "kind": "tool", "source": "tutor-tool-self",
                    "reasoning_effort": train_effort, "tools": json.dumps(it.tools, ensure_ascii=False),
                    "messages": [{**m, "reasoning_content": None, "tool_calls": None} for m in messages]
                    + [{"role": "assistant", "content": (out.get("content") or "").strip(), "reasoning_content": why,
                        "tool_calls": calls}],
                }, ensure_ascii=False) + "\n")
        else:
            for effort in ("none", None):
                backend.set_reasoning_effort(effort)
                outs = backend.generate_full(batch, [it.tools for it in items])
                for k, (it, messages, out) in enumerate(zip(items, batch, outs)):
                    stats["asked"] += 1
                    calls = G._wire_tool_calls(out.get("tool_calls")) or []
                    ok = len(calls) == 1 and calls[0]["function"]["name"] == it.check["name"] \
                        and json.loads(calls[0]["function"]["arguments"]) == it.check["arguments"]
                    if not ok:
                        stats["wrong_or_missing_call"] += 1
                        continue
                    stats["kept"] += 1
                    reasoning = None if effort == "none" else ((out.get("reasoning") or "").strip() or None)   # the endpoint reasons even at none
                    f.write(json.dumps({
                        "id": f"tutortool-{k:04d}-{effort or 'default'}", "kind": "tool", "source": "tutor-tool-self",
                        "reasoning_effort": effort, "tools": json.dumps(it.tools, ensure_ascii=False),
                        "messages": [{**m, "reasoning_content": None, "tool_calls": None} for m in messages]
                        + [{"role": "assistant", "content": (out.get("content") or "").strip(), "reasoning_content": reasoning,
                            "tool_calls": calls}],
                    }, ensure_ascii=False) + "\n")
    print(json.dumps(stats))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
