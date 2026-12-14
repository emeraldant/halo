"""Proxy fine-tuning on Tinker's free Inkling-2-Mini endpoint, for data research only.

This is NOT the submission recipe. The submission trains gate-only PEFT inside Halo. This script trains an ordinary
attention LoRA on Tinker so that questions about the DATA (does this mode help, does that one hurt, how many rows are
enough) can be answered for free before a Halo run is spent on them. Rows are rendered with the public tokenizer's
chat template, the same template Halo uses, and the loss covers only the final assistant message (its reasoning,
when the row has one, and its reply).

    TINKER_API_KEY=... python k5_tutor/scripts/tinker_proxy_train.py \
        --data k5_tutor/data_selfplay_r16b/sft_selfplay.jsonl --n 6000 --name r16b-6k

Prints the sampler path (tinker://...) to evaluate with `--backend openai --model <path>`.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import array
import random
import time

BASE = "thinkingmachines/Inkling-2-Mini:peft:65536:free"
HF_TOKENIZER = "thinkingmachines/Inkling-2-Mini"


def load_rows(paths, n, seed, drop_modes, keep_modes, mode_caps):
    rows = []
    for p in paths:
        with open(p, encoding="utf-8") as f:
            rows += [json.loads(line) for line in f if line.strip()]
    rows = [r for r in rows if not r.get("tools")]  # tool rows need tool rendering; not part of data questions
    if keep_modes:
        rows = [r for r in rows if str(r.get("mode")) in keep_modes]
    if drop_modes:
        rows = [r for r in rows if str(r.get("mode")) not in drop_modes]
    rng = random.Random(seed)
    rng.shuffle(rows)
    if mode_caps:
        seen = collections.Counter()
        kept = []
        for r in rows:
            m = str(r.get("mode"))
            if m in mode_caps and seen[m] >= mode_caps[m]:
                continue
            seen[m] += 1
            kept.append(r)
        rows = kept
    if n and len(rows) > n:
        rows = rows[:n]
    return rows


def render(tok, row, max_tokens):
    msgs = [{"role": m["role"], "content": m.get("content") or "",
             **({"reasoning_content": m["reasoning_content"]} if m.get("reasoning_content") else {})}
            for m in row["messages"]]
    # Earlier assistant turns never carry reasoning in the prompt: the model does not see its old thinking at inference.
    for m in msgs[:-1]:
        m.pop("reasoning_content", None)
    kw = {}
    if row.get("reasoning_effort") is not None:
        kw["reasoning_effort"] = row["reasoning_effort"]
    prompt = tok.apply_chat_template(msgs[:-1], tokenize=False, add_generation_prompt=True, **kw)
    full = tok.apply_chat_template(msgs, tokenize=False, **kw)
    if not full.startswith(prompt):
        return None
    p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
    t_ids = tok(full[len(prompt):], add_special_tokens=False)["input_ids"]
    ids = p_ids + t_ids
    if len(ids) > max_tokens or len(t_ids) < 2:
        return None
    weights = [0.0] * len(p_ids) + [1.0] * len(t_ids)
    return ids[:-1], ids[1:], weights[1:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", nargs="+", required=True)
    ap.add_argument("--n", type=int, default=0, help="rows to train on after filtering (0 = all)")
    ap.add_argument("--seed", type=int, default=20261206)
    ap.add_argument("--drop_modes", default="")
    ap.add_argument("--keep_modes", default="")
    ap.add_argument("--mode_caps", default="", help="mode:max_rows,... applied after shuffling")
    ap.add_argument("--rank", type=int, default=32)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--epochs", type=float, default=1.0)
    ap.add_argument("--max_tokens", type=int, default=4096)
    ap.add_argument("--name", required=True)
    ap.add_argument("--out", default="k5_tutor/runs/tinker_proxy")
    ap.add_argument("--max_steps", type=int, default=0)
    ap.add_argument("--ckpt_every", type=int, default=200,
                    help="save the run state every N steps so a stopped run can go on with --resume (0 = never)")
    ap.add_argument("--resume", action="store_true", help="continue from NAME.ckpt.json in --out if it exists")
    a = ap.parse_args()

    import tinker
    from tinker import types
    from transformers import AutoTokenizer

    caps = {k: int(v) for k, v in (x.split(":") for x in a.mode_caps.split(",") if x)}
    rows = load_rows(a.data, a.n, a.seed, set(filter(None, a.drop_modes.split(","))),
                     set(filter(None, a.keep_modes.split(","))), caps)
    tok = AutoTokenizer.from_pretrained(HF_TOKENIZER)
    data, skipped = [], 0
    for r in rows:
        x = render(tok, r, a.max_tokens)
        if x is None:
            skipped += 1
            continue
        inp, tgt, w = x
        # Kept as two compact int arrays and a count: 20k rows as Python lists inside Datum objects took gigabytes.
        data.append((array.array("i", inp), array.array("i", tgt), len(w) - int(sum(w))))
    modes = collections.Counter(str(r.get("mode")) for r in rows)
    n_rows = len(rows)
    del rows

    def datum(i):
        inp, tgt, n_prompt = data[i]
        w = [0.0] * n_prompt + [1.0] * (len(tgt) - n_prompt)
        return types.Datum(model_input=types.ModelInput.from_ints(inp.tolist()),
                           loss_fn_inputs={"target_tokens": tgt.tolist(), "weights": w})
    print(f"rows={n_rows} rendered={len(data)} skipped={skipped} modes={dict(modes.most_common())}", flush=True)

    sc = tinker.ServiceClient()
    ckpt_file = os.path.join(a.out, f"{a.name}.ckpt.json")
    start = 0
    if a.resume and os.path.isfile(ckpt_file):
        with open(ckpt_file, encoding="utf-8") as f:
            ck = json.load(f)
        assert ck["rows"] == len(data) and ck["seed"] == a.seed, "checkpoint is from other data or another seed"
        tc = sc.create_training_client_from_state_with_optimizer(ck["state_path"]).result()
        start = ck["step"]
        print(f"resuming at step {start} from {ck['state_path']}", flush=True)
    else:
        tc = sc.create_lora_training_client(base_model=BASE, rank=a.rank, seed=a.seed, train_mlp=False,
                                            train_attn=True, train_unembed=False)
    steps = int(len(data) * a.epochs / a.batch)
    if a.max_steps:
        steps = min(steps, a.max_steps)
    os.makedirs(a.out, exist_ok=True)
    log = open(os.path.join(a.out, f"{a.name}.log"), "a", encoding="utf-8")
    rng = random.Random(a.seed)
    order, t0, window = [], time.time(), []
    pending = None
    for step in range(steps):
        if len(order) < a.batch:
            fresh = list(range(len(data)))
            rng.shuffle(fresh)
            order += fresh
        picks = [order.pop() for _ in range(a.batch)]
        if step < start:
            continue                      # replay the row order of the steps already done
        if a.ckpt_every and step > start and step % a.ckpt_every == 0:
            if pending is not None:       # the checkpoint holds every step before this one
                pending[0].result()
                pending[1].result()
                pending = None
            try:
                sp = tc.save_state(name=a.name + "-ckpt", overwrite=True).result().path
                with open(ckpt_file, "w", encoding="utf-8") as f:
                    json.dump({"step": step, "state_path": sp, "rows": len(data), "seed": a.seed}, f)
            except Exception as e:
                print("checkpoint failed:", repr(e)[:200], flush=True)
        batch = [datum(i) for i in picks]
        lr = a.lr * (1.0 - step / max(1, steps))  # linear decay, as in the Halo configs
        fb = tc.forward_backward(batch, "cross_entropy")
        op = tc.optim_step(types.AdamParams(learning_rate=lr))
        if pending is not None:
            out = pending[0].result()
            pending[1].result()
            n_w = sum(sum(d.loss_fn_inputs["weights"].data) if hasattr(d.loss_fn_inputs["weights"], "data")
                      else sum(d.loss_fn_inputs["weights"]) for d in pending[2])
            loss = float(out.metrics.get("loss:sum", 0.0)) / max(1.0, n_w)
            window.append(loss)
            if (step % 25) == 0:
                msg = f"step {step}/{steps} loss {sum(window) / len(window):.4f} elapsed {time.time() - t0:.0f}s"
                print(msg, flush=True)
                log.write(msg + "\n")
                log.flush()
                window = []
        pending = (fb, op, batch)
    if pending is not None:
        pending[0].result()
        pending[1].result()
    path = tc.save_weights_for_sampler(name=a.name).result().path
    # The trainable state, so a later stage (preference training) can continue from this run.
    try:
        state_path = tc.save_state(name=a.name + "-state").result().path
    except Exception as e:  # the sampler weights are what the evals need; a failed state save must not lose them
        print("save_state failed:", repr(e)[:200], flush=True)
        state_path = None
    meta = {"name": a.name, "sampler_path": path, "state_path": state_path,
            "rows": len(data), "steps": steps, "rank": a.rank, "lr": a.lr,
            "batch": a.batch, "epochs": a.epochs, "modes": dict(modes), "data": a.data, "seconds": round(time.time() - t0)}
    with open(os.path.join(a.out, f"{a.name}.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    print("SAMPLER_PATH", path, flush=True)


if __name__ == "__main__":
    main()
