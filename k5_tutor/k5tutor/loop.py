"""Tools for the looped block of Inkling-2-Mini.

Layers 6 to 17 of the model run three times for every token. The first pass is an ordinary forward pass.
Each later pass starts again from the state before the loop and reads the previous pass only through four
message gates per layer (q, k, v and mlp), each made of three linear projections. Nothing else carries
information from one pass to the next.

Two facts follow for an adapter that touches only those gate projections, and `tests/test_loop_gates.py`
checks both on a tiny model of the same architecture:

  1. Every state up to the end of the first pass is identical to the base model's, at every position.
  2. With `loop_num_passes` set to 1 the gates never run, so the adapted model is the base model.

Checked on CPU with random weights. Nothing here has run on the real weights yet.
"""

from __future__ import annotations

import contextlib

# PEFT full-match pattern for the three projections of every message gate. The text-only class names the
# layers `model.layers.N`, the multimodal class `model.language_model.layers.N`. Both match. The vision tower
# has no message gates.
GATE_TARGETS = r".*layers\.\d+\.(q|k|v|mlp)_message_gate\.(down_proj|forget_gate_proj|message_gate_proj)"
GATE_PROJECTIONS = ("down_proj", "forget_gate_proj", "message_gate_proj")


def gate_lora_param_count(hidden_size: int, gate_rank: int, n_loop_layers: int, r: int) -> int:
    """Trainable weights of a rank-r LoRA on every gate projection.

    A gate has down_proj [2*hidden -> gate_rank], forget_gate_proj and message_gate_proj [gate_rank -> hidden].
    Inkling-2-Mini (hidden 2304, gate rank 64, 12 looped layers) at r=16 gives 7,225,344.
    """
    per_gate = r * (2 * hidden_size + gate_rank) + 2 * r * (gate_rank + hidden_size)
    return n_loop_layers * 4 * per_gate


def _loop_configs(model) -> list:
    seen, out = set(), []
    for module in model.modules():
        cfg = getattr(module, "config", None)
        if cfg is not None and hasattr(cfg, "loop_num_passes") and id(cfg) not in seen:
            seen.add(id(cfg))
            out.append(cfg)
    if not out:
        raise ValueError("this model has no loop_num_passes setting, so it is not a looped Inkling model")
    return out


def get_passes(model) -> int:
    return _loop_configs(model)[0].loop_num_passes


def set_passes(model, n: int) -> None:
    """Set how many times the looped block runs. The forward pass reads this value on every call."""
    if n < 1:
        raise ValueError("the looped block runs at least once")
    for cfg in _loop_configs(model):
        cfg.loop_num_passes = n


@contextlib.contextmanager
def passes(model, n: int):
    """Run a block of code with a different pass count, then restore the old one."""
    cfgs = _loop_configs(model)
    old = [c.loop_num_passes for c in cfgs]
    set_passes(model, n)
    try:
        yield model
    finally:
        for c, v in zip(cfgs, old):
            c.loop_num_passes = v


def end_of_pass_indices(config, n_passes: int | None = None) -> list:
    """Indices into `hidden_states` for the output of the last looped layer of each pass.

    hidden_states[0] is the embedding output and hidden_states[k] the output of the k-th layer call.
    """
    start, end = config.loop_layer_index_start, config.loop_layer_index_end
    n = n_passes or config.loop_num_passes
    return [start + (end - start) * (p + 1) for p in range(n)]


def first_pass_identical(base, tuned, **inputs) -> dict:
    """Compare two models on the same inputs. Returns which states are bit-identical.

    `through_first_pass` is the claim for a gates-only adapter. `logits` should be False once the adapter has
    been trained, because the later passes differ.
    """
    import torch

    with torch.no_grad():
        a = base(**inputs, output_hidden_states=True)
        b = tuned(**inputs, output_hidden_states=True)
    same = [bool(torch.equal(x, y)) for x, y in zip(a.hidden_states, b.hidden_states)]
    cfg = _loop_configs(base)[0]
    end_first = end_of_pass_indices(cfg)[0]
    return {"through_first_pass": all(same[: end_first + 1]), "first_different_state": same.index(False) if False in same else -1,
            "end_of_first_pass": end_first, "logits": bool(torch.equal(a.logits, b.logits))}


def adapter_leaves_first_pass(peft_model, **inputs) -> dict:
    """The same comparison for one PEFT model against itself with its adapters switched off, so the real model
    does not have to be held in memory twice. Also checks that one pass gives identical logits.

    Some GPU kernels do not repeat bit for bit. So the base is run twice, and the report gives the largest
    difference between those two runs next to the largest difference the adapter makes. On a device that
    repeats exactly, both are zero and `through_first_pass` is True.
    """
    import torch

    cfg = _loop_configs(peft_model)[0]
    end_first = end_of_pass_indices(cfg)[0]

    def gap(xs, ys):
        return max(float((x.float() - y.float()).abs().max()) for x, y in zip(xs, ys))

    with torch.no_grad():
        on = peft_model(**inputs, output_hidden_states=True)
        with peft_model.disable_adapter():
            off = peft_model(**inputs, output_hidden_states=True)
            off_again = peft_model(**inputs, output_hidden_states=True)
        with passes(peft_model, 1):
            one_on = peft_model(**inputs).logits
            with peft_model.disable_adapter():
                one_off = peft_model(**inputs).logits
                one_off_again = peft_model(**inputs).logits
    same = [bool(torch.equal(x, y)) for x, y in zip(off.hidden_states, on.hidden_states)]
    first = slice(0, end_first + 1)
    out = {"through_first_pass": all(same[first]), "first_different_state": same.index(False) if False in same else -1,
           "end_of_first_pass": end_first, "full_logits_identical": bool(torch.equal(on.logits, off.logits)),
           "one_pass_logits_identical": bool(torch.equal(one_on, one_off)),
           "max_logit_change": gap([on.logits], [off.logits]),
           "first_pass_gap": gap(off.hidden_states[first], on.hidden_states[first]),
           "first_pass_gap_between_two_base_runs": gap(off.hidden_states[first], off_again.hidden_states[first]),
           "one_pass_logit_gap": gap([one_on], [one_off]),
           "one_pass_logit_gap_between_two_base_runs": gap([one_off], [one_off_again])}
    out["holds"] = (out["first_pass_gap"] <= out["first_pass_gap_between_two_base_runs"]
                    and out["one_pass_logit_gap"] <= out["one_pass_logit_gap_between_two_base_runs"]
                    and not out["full_logits_identical"])
    return out


def gate_engagement(peft_model, **inputs) -> dict:
    """How strongly a gates-only LoRA acts at each token.

    For every adapted gate projection and every call, the size of the adapter's contribution is compared with
    the size of the base projection's output. The score for a token is the mean of that ratio over all adapted
    projections and both later passes. It is zero wherever the adapter leaves the gates alone.

    Returns {"per_token": [batch, seq] tensor, "per_projection": {name: mean ratio}}.
    """
    import torch

    records, hooks = [], []

    def make_hook(name):
        def hook(module, args, output):
            x = args[0]
            delta = 0
            for key in module.active_adapters:
                if key not in module.lora_A:
                    continue
                a, b = module.lora_A[key], module.lora_B[key]
                delta = delta + b(a(x.to(a.weight.dtype))).float() * module.scaling[key]
            if isinstance(delta, int):
                return
            base_out = output.float() - delta
            ratio = delta.norm(dim=-1) / (base_out.norm(dim=-1) + 1e-6)
            records.append((name, ratio.detach().cpu()))
        return hook

    for name, module in peft_model.named_modules():
        if hasattr(module, "lora_A") and "_message_gate." in name and name.rsplit(".", 1)[-1] in GATE_PROJECTIONS:
            hooks.append(module.register_forward_hook(make_hook(name)))
    if not hooks:
        raise ValueError("no adapted gate projection found: is this a PEFT model with LoRA on the message gates?")
    try:
        with torch.no_grad():
            peft_model(**inputs)
    finally:
        for h in hooks:
            h.remove()
    per_token = torch.stack([r for _, r in records]).mean(dim=0)
    per_projection = {}
    for proj in GATE_PROJECTIONS:
        vals = [r.mean() for name, r in records if name.endswith(proj)]
        if vals:
            per_projection[proj] = float(torch.stack(vals).mean())
    return {"per_token": per_token, "per_projection": per_projection, "calls": len(records)}
