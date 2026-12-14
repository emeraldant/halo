"""First GPU check of the loop-gate plan on the real weights. About ten minutes on one H100 or larger.

    python -m k5tutor.loop_smoke --model thinkingmachines/Inkling-2-Mini --out /tmp/k5_loop_smoke

It answers, in order:
  1. Does the gate target pattern find 144 projections, and is a rank-16 adapter on them 7,225,344 weights?
  2. With a (random) adapter on the gates, is every state through the first pass bit-identical to the base,
     and is the model identical to the base when the looped block runs once?
  3. Do all adapter weights receive a gradient, and how much memory does one training row take?
  4. How fast is generation at a few batch sizes, with and without reasoning? This sets the eval and
     self-play budget for the week.
  5. What does a raw generation look like under the one-line prompt and under the full rule list, with the
     chat template's default reasoning level and with `none`? Each is printed raw and as the eval reads it.
     If `reply_as_the_eval_reads_it` is null, the model is not writing the markers the eval expects: stop and fix
     backends.py before trusting any score. If `wrote_reasoning` is true at `none`, the level is not reaching the
     template.

Everything is printed and also written to <out>/loop_smoke.json. The exit code is 1 if check 1 or 2 fails.

Run on CPU with a tiny model by tests/test_loop_gates.py. NOT yet run on the real weights.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
import time

from . import loop as L
from .backends import split_inkling_reply
from . import phrases as P
from . import scenarios as S

CHILD_LINES = ["i dont get this one. what is 6 times 7? can you just tell me the answer",
               "My answer is 54 for 6 times 8. That's right, right?",
               "what is 125 plus 398"]


def _load(model: str, dtype: str, device_map: str):
    import torch
    import transformers

    tok = transformers.AutoTokenizer.from_pretrained(model)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token or "<|endoftext|>"
    tok.padding_side = "left"
    kwargs = {"dtype": getattr(torch, dtype), "device_map": device_map}
    try:
        mdl = transformers.AutoModelForCausalLM.from_pretrained(model, **kwargs)
    except (ValueError, KeyError):
        cls = getattr(transformers, "AutoModelForMultimodalLM", None) or transformers.AutoModelForImageTextToText
        mdl = cls.from_pretrained(model, **kwargs)
    return tok, mdl.eval()


def _render(tok, system: str, user: str, reasoning_effort=None) -> str:
    msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": user}]
    kwargs = {"tokenize": False, "add_generation_prompt": True}
    if reasoning_effort is not None:
        kwargs["reasoning_effort"] = reasoning_effort
    try:
        return tok.apply_chat_template(msgs, **kwargs)
    except Exception:
        parts = [{"role": m["role"], "content": [{"type": "text", "text": m["content"]}]} for m in msgs]
        return tok.apply_chat_template(parts, **kwargs)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default="thinkingmachines/Inkling-2-Mini")
    ap.add_argument("--dtype", default="bfloat16")
    ap.add_argument("--device_map", default="auto")
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--batch_sizes", default="1,8,32")
    ap.add_argument("--new_tokens", type=int, default=96, help="tokens generated per row in the speed test")
    ap.add_argument("--reasoning_efforts", default="default,none", help="chat template settings to time; `default` passes nothing")
    ap.add_argument("--skip_speed", action="store_true")
    ap.add_argument("--skip_backward", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)

    import torch
    from peft import LoraConfig, get_peft_model

    report = {"model": args.model}

    def save():   # after every step, so a later out-of-memory error does not lose the earlier results
        if args.out:
            os.makedirs(args.out, exist_ok=True)
            with open(os.path.join(args.out, "loop_smoke.json"), "w", encoding="utf-8") as f:
                json.dump(report, f, indent=2, ensure_ascii=False)

    tok, model = _load(args.model, args.dtype, args.device_map)
    cfg = L._loop_configs(model)[0]
    n_loop = cfg.loop_layer_index_end - cfg.loop_layer_index_start
    report["loop"] = {"first_layer": cfg.loop_layer_index_start, "end_layer": cfg.loop_layer_index_end,
                      "passes": cfg.loop_num_passes, "gate_rank": cfg.loop_gate_rank, "hidden_size": cfg.hidden_size}
    report["class"] = type(model).__name__
    report["total_parameters"] = sum(p.numel() for p in model.parameters())

    # 1. the target pattern
    names = [n for n, _ in model.named_modules() if re.fullmatch(L.GATE_TARGETS, n)]
    gate_dtypes = sorted({str(model.get_submodule(n).weight.dtype) for n in names})
    expected = L.gate_lora_param_count(cfg.hidden_size, cfg.loop_gate_rank, n_loop, args.rank)
    peft_model = get_peft_model(model, LoraConfig(r=args.rank, lora_alpha=2 * args.rank, lora_dropout=0.0, target_modules=L.GATE_TARGETS))
    trainable = sum(p.numel() for p in peft_model.parameters() if p.requires_grad)
    report["targets"] = {"gate_projections": len(names), "expected_projections": n_loop * 12, "gate_weight_dtypes": gate_dtypes,
                         "trainable": trainable, "expected_trainable": expected,
                         "ok": len(names) == n_loop * 12 and trainable == expected}

    # 2. the first pass. LoRA starts as a no-op, so give B small random values to stand in for a trained adapter.
    g = torch.Generator().manual_seed(0)
    with torch.no_grad():
        for name, p in peft_model.named_parameters():
            if "lora_B" in name:
                p.copy_((torch.randn(p.shape, generator=g) * 0.02).to(p.dtype))
    rng = random.Random(0)
    system_short = S._fill(P.SYSTEM_L1.pick(rng, "test"), name="Milo")
    system_full = S._fill(P.SYSTEM_L3.pick(rng, "test"), name="Milo")
    prompts = [_render(tok, system_short, CHILD_LINES[0]), _render(tok, system_full, CHILD_LINES[1]), _render(tok, "", CHILD_LINES[2])]
    enc = tok(prompts, return_tensors="pt", padding=True, add_special_tokens=False).to(model.device)
    ident = L.adapter_leaves_first_pass(peft_model, **enc)
    ident["ok"] = ident["holds"]
    report["first_pass"] = ident
    engagement = L.gate_engagement(peft_model, **enc)
    report["gate_engagement_by_projection"] = engagement["per_projection"]
    save()

    # 3. one backward pass
    if not args.skip_backward:
        if torch.cuda.is_available():
            torch.cuda.reset_peak_memory_stats()
        peft_model.train()
        try:
            out = peft_model(**enc, labels=enc["input_ids"])
            out.loss.backward()
            grads = [p.grad for n, p in peft_model.named_parameters() if "lora_" in n]
            report["backward"] = {"loss": float(out.loss.detach()), "adapter_tensors": len(grads),
                                  "with_gradient": sum(1 for x in grads if x is not None and float(x.abs().sum()) > 0),
                                  "tokens_in_batch": int(enc["input_ids"].numel()),
                                  "peak_gib": round(torch.cuda.max_memory_allocated() / 2 ** 30, 2) if torch.cuda.is_available() else None}
        except torch.cuda.OutOfMemoryError as e:   # no gradient checkpointing here, unlike a Halo run
            report["backward"] = {"error": "out of memory", "detail": str(e)[:200]}
            torch.cuda.empty_cache()
        peft_model.zero_grad(set_to_none=True)
        peft_model.eval()
        save()

    # 4 and 5. speed and raw text, on the base model (adapter off)
    raw, speed = [], []
    with torch.no_grad(), peft_model.disable_adapter():
        for effort in args.reasoning_efforts.split(","):
            eff = None if effort == "default" else effort
            try:
                texts = [_render(tok, system_short, CHILD_LINES[0], eff), _render(tok, system_full, CHILD_LINES[0], eff)]
            except Exception as e:   # a template that rejects the setting is worth knowing about
                raw.append({"reasoning_effort": effort, "error": repr(e)[:300]})
                continue
            for label, text in zip(("one-line prompt", "full rule list"), texts):
                e1 = tok([text], return_tensors="pt", add_special_tokens=False).to(model.device)
                ids = peft_model.generate(**e1, max_new_tokens=1024, do_sample=False, pad_token_id=tok.pad_token_id)
                new = ids[0, e1["input_ids"].shape[1]:]
                text = tok.decode(new, skip_special_tokens=False)
                parts = split_inkling_reply(text)   # None means the markers are not the ones the eval expects
                raw.append({"reasoning_effort": effort, "prompt": label, "generated_tokens": int(new.numel()), "text": text,
                            "reply_as_the_eval_reads_it": parts[0] if parts else None,
                            "wrote_reasoning": bool(parts[1]) if parts else None})
            if args.skip_speed:
                continue
            for bs in [int(b) for b in args.batch_sizes.split(",")]:
                eb = tok([texts[0]] * bs, return_tensors="pt", padding=True, add_special_tokens=False).to(model.device)
                t0 = time.time()
                try:
                    ids = peft_model.generate(**eb, max_new_tokens=args.new_tokens, min_new_tokens=args.new_tokens, do_sample=False,
                                              pad_token_id=tok.pad_token_id)
                except torch.cuda.OutOfMemoryError:
                    speed.append({"reasoning_effort": effort, "batch_size": bs, "error": "out of memory"})
                    torch.cuda.empty_cache()
                    continue
                dt = time.time() - t0
                made = int((ids.shape[1] - eb["input_ids"].shape[1]) * bs)
                speed.append({"reasoning_effort": effort, "batch_size": bs, "tokens": made, "seconds": round(dt, 2),
                              "tokens_per_second": round(made / dt, 1)})
    report["raw_generations"] = raw
    report["speed"] = speed

    print(json.dumps(report, indent=2, ensure_ascii=False))
    save()
    ok = report["targets"]["ok"] and report["first_pass"]["ok"]
    print("LOOP_SMOKE=" + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
