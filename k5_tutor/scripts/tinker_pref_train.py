"""Preference stage on Tinker's free endpoint: continue an SFT run on (chosen, rejected) reply pairs.

The pairs come from `python -m k5tutor.onpolicy`: after the same conversation, `rejected` is the reply the trained
tutor wrote and a check failed, `chosen` is the teacher's reply that passed. Both are rendered after the same prompt
with the reasoning each side wrote before it. With c and r the mean log-probability per target token of the chosen
and the rejected reply, the loss for a pair is

    softplus(-beta * (c - r - margin))  -  chosen_sft * c

a reference-free margin loss in the spirit of Halo's SMPO recipe (`configs/inkling2mini_smpo_pairs.yaml`): push the
chosen reply above the rejected one by a margin, and keep fitting the chosen reply so the model does not drift. It
is not Halo's exact loss; a result here says whether pairs help, not what Halo's trainer will score.

`--sft_data` adds ordinary SFT rows to every step (plain negative mean log-probability) as a second anchor.

    python k5_tutor/scripts/tinker_pref_train.py --state tinker://.../weights/NAME-state \
        --pairs runs/.../pairs.jsonl --sft_data runs/.../mix.jsonl --name NAME-pref --out k5_tutor/runs/tinker_proxy
"""

import argparse
import array
import collections
import math
import json
import os
import random
import time

BASE = "thinkingmachines/Inkling-2-Mini:peft:65536:free"
HF_TOKENIZER = "thinkingmachines/Inkling-2-Mini"


def _render(tok, prompt_msgs, reply, reasoning, effort, max_tokens):
    """(input ids, target ids, weights) with weight 1 on the reply (and its reasoning), or None."""
    msgs = [{"role": m["role"], "content": m.get("content") or ""} for m in prompt_msgs]
    last = {"role": "assistant", "content": reply}
    if reasoning:
        last["reasoning_content"] = reasoning
    kw = {"reasoning_effort": effort} if effort is not None else {}
    prompt = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, **kw)
    full = tok.apply_chat_template(msgs + [last], tokenize=False, **kw)
    if not full.startswith(prompt):
        return None
    p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
    t_ids = tok(full[len(prompt):], add_special_tokens=False)["input_ids"]
    ids = p_ids + t_ids
    if len(ids) > max_tokens or len(t_ids) < 2:
        return None
    weights = [0.0] * len(p_ids) + [1.0] * len(t_ids)
    return ids[:-1], ids[1:], weights[1:]


def load_pairs(paths, content_only, drop_failures):
    pairs, skipped = [], collections.Counter()
    for p in paths:
        with open(p, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                d = json.loads(line)
                chosen, rejected = d["chosen"][0]["content"], d["rejected"][0]["content"]
                if not chosen.strip() or not rejected.strip():
                    skipped["empty side"] += 1      # an empty reply is an endpoint fault, not a preference
                    continue
                if any(x in d.get("failure", "") for x in drop_failures):
                    skipped["failure type dropped"] += 1
                    continue
                c_r, r_r = d.get("chosen_reasoning") or "", d.get("rejected_reasoning") or ""
                if not content_only and not (c_r and r_r):
                    skipped["a side has no stored reasoning"] += 1
                    continue
                pairs.append({"prompt": d["prompt"], "chosen": chosen, "rejected": rejected, "mode": d.get("mode"),
                              "chosen_reasoning": "" if content_only else c_r,
                              "rejected_reasoning": "" if content_only else r_r})
    return pairs, skipped


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", nargs="+", required=True)
    ap.add_argument("--state", default=None, help="tinker:// path from save_state of the SFT run (omit to start fresh)")
    ap.add_argument("--sft_data", nargs="*", default=[], help="SFT rows added to every step as an anchor")
    ap.add_argument("--sft_per_step", type=int, default=4)
    ap.add_argument("--content_only", action="store_true",
                    help="compare the replies without reasoning (rendered at reasoning effort none)")
    ap.add_argument("--drop_failures", default="", help="comma-separated substrings of `failure` to leave out")
    ap.add_argument("--beta", type=float, default=2.0)
    ap.add_argument("--margin", type=float, default=0.3)
    ap.add_argument("--chosen_sft", type=float, default=0.5)
    ap.add_argument("--ref_lambda", type=float, default=0.0,
                    help="> 0 switches to a reference-anchored loss (DPO-Positive, Pal et al. 2024): with dw, dl the "
                         "change in c and r from the starting weights, softplus(-beta*((dw - dl) - ref_lambda*relu(-dw)))")
    ap.add_argument("--ref_margin", action="store_true",
                    help="with --ref_lambda: margin loss on c - r plus the penalty when the chosen reply falls")
    ap.add_argument("--dro_eta", type=float, default=0.0,
                    help="> 0: worst-group reweighting over situation types (group DRO, Sagawa et al. 2020): a type's "
                         "weight grows with exp(eta * its mean preference loss), clipped to [0.3, 3]")
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--batch", type=int, default=4, help="pairs per step")
    ap.add_argument("--epochs", type=float, default=1.0)
    ap.add_argument("--rank", type=int, default=32)
    ap.add_argument("--seed", type=int, default=20261208)
    ap.add_argument("--max_tokens", type=int, default=4096)
    ap.add_argument("--max_steps", type=int, default=0)
    ap.add_argument("--name", required=True)
    ap.add_argument("--out", default="k5_tutor/runs/tinker_proxy")
    a = ap.parse_args()

    import tinker
    import torch
    import torch.nn.functional as F
    from tinker import types
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(HF_TOKENIZER)
    pairs, skipped = load_pairs(a.pairs, a.content_only, [x for x in a.drop_failures.split(",") if x])
    effort = "none" if a.content_only else "low"

    def pack(x):
        # Two compact int arrays and the count of prompt positions; the Datum is built when its batch is sent.
        inp, tgt, w = x
        return array.array("i", inp), array.array("i", tgt), len(w) - int(sum(w))

    def datum(x):
        inp, tgt, n_prompt = x
        w = [0.0] * n_prompt + [1.0] * (len(tgt) - n_prompt)
        return types.Datum(model_input=types.ModelInput.from_ints(inp.tolist()),
                           loss_fn_inputs={"target_tokens": tgt.tolist(), "weights": w}), w

    items, item_mode = [], []
    for p in pairs:
        c = _render(tok, p["prompt"], p["chosen"], p["chosen_reasoning"], effort, a.max_tokens)
        r = _render(tok, p["prompt"], p["rejected"], p["rejected_reasoning"], effort, a.max_tokens)
        if c is None or r is None:
            skipped["does not render"] += 1
            continue
        items.append((pack(c), pack(r)))
        item_mode.append(str(p["mode"]))
    sft = []
    if a.sft_data:
        from tinker_proxy_train import load_rows, render
        # Only as many anchor rows as the run can use (load_rows shuffles by seed): rendering all 20k costs gigabytes.
        need = int(len(items) * a.epochs / a.batch) * a.sft_per_step + 8
        for row in load_rows(a.sft_data, 0, a.seed, set(), set(), {}):
            if len(sft) >= need:
                break
            x = render(tok, row, a.max_tokens)
            if x is not None:
                sft.append(pack(x))
    modes = collections.Counter(str(p["mode"]) for p in pairs)
    os.makedirs(a.out, exist_ok=True)
    log = open(os.path.join(a.out, f"{a.name}.log"), "a", encoding="utf-8")

    def say(msg):
        print(msg, flush=True)
        log.write(msg + "\n")
        log.flush()

    say(f"pairs={len(items)} skipped={dict(skipped)} sft_rows={len(sft)} modes={dict(modes.most_common())}")
    t_client = time.time()
    sc = tinker.ServiceClient()
    if a.state:
        tc = sc.create_training_client_from_state(a.state).result()
    else:
        tc = sc.create_lora_training_client(base_model=BASE, rank=a.rank, seed=a.seed, train_mlp=False,
                                            train_attn=True, train_unembed=False)
    steps = int(len(items) * a.epochs / a.batch)
    if a.max_steps:
        steps = min(steps, a.max_steps)
    say(f"training client ready after {time.time() - t_client:.0f}s; {steps} steps")
    rng = random.Random(a.seed)
    order, sft_order, t0 = [], [], time.time()
    window = collections.defaultdict(list)

    ref = {}
    if a.ref_lambda > 0:
        # Mean log-probability of both sides of every pair under the starting weights, before any update.
        t_ref, futures = time.time(), []
        for i in range(0, len(items), 8):
            batch, ws = [], []
            for pc, pr in items[i:i + 8]:
                (cd, cw), (rd, rw) = datum(pc), datum(pr)
                batch += [cd, rd]
                ws += [cw, rw]
            futures.append((i, ws, tc.forward(batch, "cross_entropy")))
        for i, ws, fut in futures:
            outs = fut.result().loss_fn_outputs
            lps = []
            for o, w in zip(outs, ws):
                lp = o["logprobs"].data
                lps.append(sum(x * y for x, y in zip(lp, w)) / max(1.0, sum(w)))
            for k in range(len(ws) // 2):
                ref[i + k] = (lps[2 * k], lps[2 * k + 1])
        rc = sum(v[0] for v in ref.values()) / len(ref)
        rr = sum(v[1] for v in ref.values()) / len(ref)
        say(f"reference log-probs for {len(ref)} pairs in {time.time() - t_ref:.0f}s: chosen {rc:.3f} rejected {rr:.3f}")

    def make_loss(weights, n_pairs, refs=None, pw=None, groups=None):
        def loss_fn(data, logprobs_list):
            means = []
            for lp, w in zip(logprobs_list, weights):
                wt = torch.tensor(w, dtype=lp.dtype)
                means.append((lp.reshape(-1)[: len(w)] * wt).sum() / wt.sum().clamp(min=1.0))
            c = torch.stack(means[0:2 * n_pairs:2])
            r = torch.stack(means[1:2 * n_pairs:2])
            if refs:
                dw = c - torch.tensor([x[0] for x in refs], dtype=c.dtype)
                dl = r - torch.tensor([x[1] for x in refs], dtype=c.dtype)
                # --ref_margin keeps the margin loss on c - r and adds only the penalty for a falling chosen reply.
                core = (c - r - a.margin) if a.ref_margin else (dw - dl)
                per = F.softplus(-a.beta * (core - a.ref_lambda * F.relu(-dw)))
            else:
                per = F.softplus(-a.beta * (c - r - a.margin))
            pref = (per * torch.tensor(pw, dtype=per.dtype)).mean() if pw else per.mean()
            anchor = -c.mean()
            loss = pref + a.chosen_sft * anchor
            metrics = {"pref": pref.item(), "chosen_lp": c.mean().item(), "rejected_lp": r.mean().item(),
                       "gap": (c - r).mean().item(), "wins": (c > r).float().mean().item()}
            if groups:
                for g in set(groups):
                    metrics["g_" + g] = sum(per[i].item() for i, x in enumerate(groups) if x == g) / groups.count(g)
            if refs:
                metrics["d_chosen"] = dw.mean().item()
                metrics["d_rejected"] = dl.mean().item()
            if len(means) > 2 * n_pairs:
                s = -torch.stack(means[2 * n_pairs:]).mean()
                loss = loss + s
                metrics["sft"] = s.item()
            return loss, metrics
        return loss_fn

    q = {g: 1.0 for g in sorted(set(item_mode))}
    pending = None
    for step in range(steps):
        if len(order) < a.batch:
            fresh = list(range(len(items)))
            rng.shuffle(fresh)
            order += fresh
        batch, weights, refs, groups = [], [], [], []
        for _ in range(a.batch):
            idx = order.pop()
            pc, pr = items[idx]
            groups.append(item_mode[idx])
            if ref:
                refs.append(ref[idx])
            (cd, cw), (rd, rw) = datum(pc), datum(pr)
            batch += [cd, rd]
            weights += [cw, rw]
        if sft:
            for _ in range(a.sft_per_step):
                if not sft_order:
                    sft_order = list(range(len(sft)))
                    rng.shuffle(sft_order)
                d, w = datum(sft[sft_order.pop()])
                batch.append(d)
                weights.append(w)
        lr = a.lr * (1.0 - step / max(1, steps))
        pw = [q[g] for g in groups] if a.dro_eta > 0 else None
        fb = tc.forward_backward_custom(batch, make_loss(weights, a.batch, refs, pw, groups if a.dro_eta > 0 else None))
        op = tc.optim_step(types.AdamParams(learning_rate=lr))
        if pending is not None:
            out = pending[0].result()
            pending[1].result()
            for k, v in (out.metrics or {}).items():
                window[k].append(float(v))
                if a.dro_eta > 0 and k.startswith("g_"):
                    q[k[2:]] = q[k[2:]] * math.exp(a.dro_eta * float(v))
            if a.dro_eta > 0:
                z = sum(q.values()) / len(q)
                for g in q:
                    q[g] = min(3.0, max(0.3, q[g] / z))
            if step % 10 == 0 or step < 4:
                say(f"step {step}/{steps} " + " ".join(
                    f"{k} {sum(v) / len(v):.3f}" for k, v in sorted(window.items())) + f" elapsed {time.time() - t0:.0f}s")
                window.clear()
        pending = (fb, op)
    if pending is not None:
        pending[0].result()
        pending[1].result()
    path = tc.save_weights_for_sampler(name=a.name).result().path
    try:    # so a further round can continue from this one
        state_path = tc.save_state(name=a.name + "-state").result().path
    except Exception as e:
        say("save_state failed: " + repr(e)[:200])
        state_path = None
    meta = {"name": a.name, "sampler_path": path, "state_path": state_path, "from_state": a.state, "pairs": len(items), "sft_rows": len(sft),
            "steps": steps, "lr": a.lr, "batch": a.batch, "beta": a.beta, "margin": a.margin,
            "chosen_sft": a.chosen_sft, "ref_lambda": a.ref_lambda, "ref_margin": a.ref_margin, "content_only": a.content_only, "skipped": dict(skipped),
            "modes": dict(modes), "seconds": round(time.time() - t0)}
    with open(os.path.join(a.out, f"{a.name}.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    print("SAMPLER_PATH", path, flush=True)


if __name__ == "__main__":
    main()
