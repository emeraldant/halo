"""Fold the two LoRA adapters of the two-stage recipe into one adapter on the base model.

Stage 2 was trained on the base model with the stage-1 adapter merged in, so the final weights are
W + s1*B1*A1 + s2*B2*A2 for every adapted matrix. Stacking the rows of A1 and A2 and the columns of B1 and B2
gives one adapter of rank r1 + r2 with the same sum, as long as both use the same scale alpha / r. The result
loads on `thinkingmachines/Inkling-2-Mini` with PEFT in one call, with no merged checkpoint in between.

  python scripts/combine_adapters.py --stage1 <dir> --stage2 <dir> --out <dir>

Before writing, every adapted matrix is checked: the combined update must equal the sum of the two updates.
"""
import argparse
import json
import os

import torch
from safetensors.torch import load_file, save_file


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage1", required=True)
    ap.add_argument("--stage2", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--base", default="thinkingmachines/Inkling-2-Mini")
    a = ap.parse_args()

    c1 = json.load(open(os.path.join(a.stage1, "adapter_config.json"), encoding="utf-8"))
    c2 = json.load(open(os.path.join(a.stage2, "adapter_config.json"), encoding="utf-8"))
    for c in (c1, c2):
        assert c["peft_type"] == "LORA" and not c.get("use_dora") and not c.get("use_rslora"), "plain LoRA only"
        assert not c.get("rank_pattern") and not c.get("alpha_pattern") and not c.get("modules_to_save")
        assert c.get("bias", "none") == "none"
    assert c1["target_modules"] == c2["target_modules"], "the two stages must adapt the same matrices"
    s1, s2 = c1["lora_alpha"] / c1["r"], c2["lora_alpha"] / c2["r"]
    assert s1 == s2, f"different scales {s1} and {s2}: rescale one adapter's B first"

    w1 = load_file(os.path.join(a.stage1, "adapter_model.safetensors"))
    w2 = load_file(os.path.join(a.stage2, "adapter_model.safetensors"))
    assert set(w1) == set(w2), "the two adapters hold different tensors"
    out, worst, pairs = {}, 0.0, 0
    for name in sorted(w1):
        if "lora_A" in name:
            out[name] = torch.cat([w1[name], w2[name]], dim=0)
        elif "lora_B" in name:
            out[name] = torch.cat([w1[name], w2[name]], dim=1)
        else:
            raise SystemExit(f"unexpected tensor {name}")
    for name in sorted(w1):
        if "lora_A" not in name:
            continue
        b = name.replace("lora_A", "lora_B")
        want = (w1[b].double() @ w1[name].double()) + (w2[b].double() @ w2[name].double())
        got = out[b].double() @ out[name].double()
        worst = max(worst, float((want - got).abs().max() / want.abs().max().clamp_min(1e-30)))
        pairs += 1
    assert worst < 1e-6, f"combined update differs from the sum of the two: {worst}"

    cfg = dict(c1)
    cfg["r"] = c1["r"] + c2["r"]
    cfg["lora_alpha"] = s1 * cfg["r"]
    if float(cfg["lora_alpha"]).is_integer():
        cfg["lora_alpha"] = int(cfg["lora_alpha"])
    cfg["base_model_name_or_path"] = a.base
    cfg["inference_mode"] = True
    os.makedirs(a.out, exist_ok=True)
    save_file(out, os.path.join(a.out, "adapter_model.safetensors"), metadata={"format": "pt"})
    with open(os.path.join(a.out, "adapter_config.json"), "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, sort_keys=True)
    n = sum(int(t.numel()) for t in out.values())
    print(f"matrices {pairs}  rank {c1['r']} + {c2['r']} = {cfg['r']}  alpha {cfg['lora_alpha']}  scale {s1}  "
          f"parameters {n:,}  largest relative difference {worst:.2e}")
    print("dtype", {str(t.dtype) for t in out.values()}, "written to", a.out)


if __name__ == "__main__":
    main()
