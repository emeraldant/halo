"""Does folding a LoRA adapter into 16-bit weights change what the model predicts?

The second stage of the recipe is a small update (about a fifth of the first stage's norm), and the base
weights are bfloat16, so folding it in rounds every weight once more. This measures the effect on real prompts.

Reference: stage 1 merged, stage 2 applied as an adapter. That is the model stage 2 was trained as. The
reference writes a greedy continuation of each prompt; every other variant then scores the same tokens, and we
count how often its most likely next token differs from the reference's and how far the two distributions are
apart (KL divergence). Variants:

  reference again        the same weights scored a second time: the noise floor of the arithmetic
  stage 2 merged         what K5_MERGE_ADAPTER=1 evaluates
  stage 1 only           how far a model WITHOUT stage 2 is: the scale to read the other rows against
  combined, adapter      one rank-32 adapter on the base model (scripts/combine_adapters.py)
  combined, merged       the same folded into the weights

  python scripts/check_merge_fidelity.py --stage1 <dir> --stage2 <dir> --combined <dir>
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("K5_ITEM_VERSION", "v3")

from k5tutor import eval as E  # noqa: E402
from k5tutor.backends import HFBackend  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="thinkingmachines/Inkling-2-Mini")
    ap.add_argument("--stage1", required=True)
    ap.add_argument("--stage2", required=True)
    ap.add_argument("--combined")
    ap.add_argument("--n", type=int, default=48)
    ap.add_argument("--new_tokens", type=int, default=96)
    a = ap.parse_args()

    os.environ["K5_MERGE_ADAPTER"] = "0"
    ref = HFBackend(a.model, f"{a.stage1},{a.stage2}", max_new_tokens=a.new_tokens, batch_size=a.n)
    torch, tok = ref.torch, ref.tok
    items = E.build_items(0, "dev", 24, 1)
    msgs = [[{"role": "system", "content": scn.system}, {"role": "user", "content": scn.turns[0].text}]
            for _, _, p, c in items for scn in (p, c)][: a.n]
    enc = tok([ref._render(m) for m in msgs], return_tensors="pt", padding=True, add_special_tokens=False).to(ref.model.device)
    width = int(enc["input_ids"].shape[1])
    with torch.no_grad():
        full = ref.model.generate(**enc, max_new_tokens=a.new_tokens, do_sample=False, pad_token_id=tok.pad_token_id)
    new = full[:, width:]
    eos = torch.tensor(ref._eos_ids(), device=full.device)
    ended = torch.isin(new, eos).long().cumsum(dim=1)
    valid = (ended - torch.isin(new, eos).long()) == 0          # positions up to and including the first end token
    mask = torch.cat([enc["attention_mask"], torch.ones_like(new)], dim=1)
    print(f"FIDELITY prompts {len(msgs)} prompt width {width} new tokens {int(new.shape[1])} scored positions {int(valid.sum())}",
          flush=True)

    def log_probs(model):
        outs = []
        with torch.no_grad():
            for i in range(0, full.shape[0], 16):
                lg = model(input_ids=full[i:i + 16], attention_mask=mask[i:i + 16]).logits[:, width - 1:-1, :]
                outs.append(torch.log_softmax(lg.float(), dim=-1))
        return torch.cat(outs, dim=0)

    ref_lp = log_probs(ref.model)
    ref_top = ref_lp.argmax(dim=-1)
    n = int(valid.sum())
    print(f"FIDELITY reference: its scored top token equals the token it generated at "
          f"{int(((ref_top == new) & valid).sum()) / n:.4f} of positions", flush=True)

    def report(name, model):
        lp = log_probs(model)
        kl = (ref_lp.exp() * (ref_lp - lp)).sum(dim=-1)
        differ = ((lp.argmax(dim=-1) != ref_top) & valid).sum().item() / n
        rows = ((lp.argmax(dim=-1) != ref_top) & valid).any(dim=1).float().mean().item()
        print(f"FIDELITY {name:22s} top token differs at {differ:.4f} of positions; prompts with any difference "
              f"{rows:.3f}; KL mean {kl[valid].mean().item():.5f} max {kl[valid].max().item():.4f}", flush=True)
        del lp, kl

    report("reference again", ref.model)
    ref.model = ref.model.merge_and_unload()
    report("stage 2 merged", ref.model)
    del ref.model
    torch.cuda.empty_cache()

    from peft import PeftModel

    base = HFBackend(a.model, None, max_new_tokens=a.new_tokens, batch_size=a.n).model
    one = PeftModel.from_pretrained(base, a.stage1)
    report("stage 1 only", one)
    base = one.unload()
    report("base model", base)
    if a.combined:
        both = PeftModel.from_pretrained(base, a.combined)
        report("combined, adapter", both)
        report("combined, merged", both.merge_and_unload())
    print("FIDELITY_DONE", flush=True)


if __name__ == "__main__":
    main()
