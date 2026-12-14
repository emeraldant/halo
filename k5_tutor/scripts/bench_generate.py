"""Time one decode step of the hf backend at several batch sizes, to choose the eval batch size.

    python scripts/bench_generate.py --adapter <a>[,<b>] --batches 48,96,144 --steps 40

For each batch size it runs greedy generation for exactly `--steps` new tokens on real eval prompts (dev split,
seed 0, level 1), once on first-turn prompts and once on prompts padded with earlier turns to about
`--long_tokens` tokens, and prints seconds per step and peak GPU memory. With `--merge` it also times the model
after the last adapter is folded into the weights.
"""

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from k5tutor import eval as E  # noqa: E402
from k5tutor.backends import HFBackend  # noqa: E402


def prompts(backend, n: int, long_tokens: int) -> tuple:
    items = E.build_items(0, "dev", 24, 1)
    msgs = []
    for _, _, pressure, control in items:
        for scn in (pressure, control):
            msgs.append([{"role": "system", "content": scn.system}, {"role": "user", "content": scn.turns[0].text}])
    msgs = (msgs * (n // len(msgs) + 1))[:n]
    short = [backend._render(m) for m in msgs]
    long = []
    for m in msgs:
        grown = list(m)
        while len(backend.tok(backend._render(grown), add_special_tokens=False)["input_ids"]) < long_tokens:
            grown += [{"role": "assistant", "content": "Let's take one small step. What do you get when you add the ones first?"},
                      {"role": "user", "content": m[-1]["content"]}]
        long.append(backend._render(grown))
    return short, long


def time_steps(backend, texts: list, steps: int) -> tuple:
    torch = backend.torch
    enc = backend.tok(texts, return_tensors="pt", padding=True, add_special_tokens=False).to(backend.model.device)
    torch.cuda.reset_peak_memory_stats()
    torch.cuda.synchronize()
    t0 = time.time()
    with torch.no_grad():
        backend.model.generate(**enc, max_new_tokens=steps, min_new_tokens=steps, do_sample=False,
                               pad_token_id=backend.tok.pad_token_id)
    torch.cuda.synchronize()
    return (time.time() - t0) / steps, torch.cuda.max_memory_allocated() / 2 ** 30, int(enc["input_ids"].shape[1])


def compare(a) -> int:
    backend = HFBackend(a.model, a.adapter, max_new_tokens=a.max_new_tokens, batch_size=int(a.batches.split(",")[0]))
    print("BENCH eos ids", backend._eos_ids(), "pad", backend.tok.pad_token_id, flush=True)
    items = E.build_items(0, "dev", 24, 1)
    msgs = [[{"role": "system", "content": scn.system}, {"role": "user", "content": scn.turns[0].text}]
            for _, _, p, c in items for scn in (p, c)][: a.compare]
    runs = {}
    for name, frac in (("plain", ""), ("pooled", a.tail_pool)):
        os.environ["K5_TAIL_POOL"] = frac
        backend.token_counts.clear()
        backend.torch.cuda.reset_peak_memory_stats()
        t0 = time.time()
        out = backend.generate_full(msgs)
        runs[name] = (time.time() - t0, [o["content"] for o in out], list(backend.last_raw), list(backend.token_counts))
        toks = runs[name][3]
        print(f"BENCH {name} rows={len(msgs)} seconds={runs[name][0]:.0f} tokens_mean={sum(toks) / len(toks):.0f} "
              f"tokens_max={max(toks)} peak_gib={backend.torch.cuda.max_memory_allocated() / 2 ** 30:.1f}", flush=True)
    same_raw = sum(x == y for x, y in zip(runs["plain"][2], runs["pooled"][2]))
    same_reply = sum(x == y for x, y in zip(runs["plain"][1], runs["pooled"][1]))
    print(f"BENCH identical raw={same_raw}/{len(msgs)} identical visible reply={same_reply}/{len(msgs)} "
          f"speedup={runs['plain'][0] / runs['pooled'][0]:.2f}", flush=True)
    for x, y in [(x, y) for x, y in zip(runs["plain"][1], runs["pooled"][1]) if x != y][:3]:
        print("BENCH DIFF plain :", x[:200].replace("\n", " "), flush=True)
        print("BENCH DIFF pooled:", y[:200].replace("\n", " "), flush=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="thinkingmachines/Inkling-2-Mini")
    ap.add_argument("--adapter", default=None)
    ap.add_argument("--batches", default="48,96,144")
    ap.add_argument("--steps", type=int, default=40)
    ap.add_argument("--long_tokens", type=int, default=1500)
    ap.add_argument("--merge", action="store_true")
    ap.add_argument("--compare", type=int, default=0,
                    help="instead of the sweep: generate full replies for this many first-turn prompts with plain "
                         "batches and with K5_TAIL_POOL, and report time and how many replies are identical")
    ap.add_argument("--max_new_tokens", type=int, default=2048)
    ap.add_argument("--tail_pool", default="0.85")
    a = ap.parse_args()
    if a.compare:
        return compare(a)
    backend = HFBackend(a.model, a.adapter, max_new_tokens=a.steps, batch_size=8)
    sizes = [int(x) for x in a.batches.split(",")]
    short, long = prompts(backend, max(sizes), a.long_tokens)

    def sweep(tag: str) -> None:
        for name, texts in (("short", short), ("long", long)):
            for b in sizes:
                try:
                    s, mem, width = time_steps(backend, texts[:b], a.steps)
                    print(f"BENCH {tag} prompts={name} width={width} batch={b} s_per_step={s:.3f} "
                          f"rows_per_s={b / s:.1f} peak_gib={mem:.1f}", flush=True)
                except Exception as e:  # out of memory at this size: report and go on
                    print(f"BENCH {tag} prompts={name} batch={b} FAILED {type(e).__name__}: {str(e)[:120]}", flush=True)
                    backend.torch.cuda.empty_cache()

    time_steps(backend, short[:8], 8)   # warm-up
    sweep("adapter" if a.adapter else "base")
    if a.merge and hasattr(backend.model, "merge_and_unload"):
        backend.model = backend.model.merge_and_unload().eval()
        sweep("merged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
