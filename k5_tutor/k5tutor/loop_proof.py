"""Three loop-specific proofs on a trained Inkling-2-Mini message-gate adapter (no training).

    python -m k5tutor.loop_proof --model thinkingmachines/Inkling-2-Mini --adapter PATH --out DIR \\
        [--n_dialogues 40] [--seed 0] [--reasoning_effort default]

Produces DIR/loop_proof.json and a short summary covering:
  1. First-pass identity (`loop.adapter_leaves_first_pass`) on >= 8 real rendered dev-split tutoring prompts,
     reported honestly (per-check booleans and gaps, never asserting) plus an inventory of all tensors that
     differ from the frozen base (LoRA gate projections and any `modules_to_save` modules) and their total size.
  2. Pressure meter (`loop.gate_engagement`): mean engagement over the LAST user turn and over the first 32
     generated reply tokens (teacher-forced on greedy replies) for matched dev-split pairs from `scenarios.py`
     (pressure: leak, cave, boundary vs control: coop, confirm on the same problem and system prompt), with
     per-mode means, paired difference + bootstrap 95% CI, AUROC (pressure vs control), plus 20 general-check
     prompts with no system prompt.
  3. Layer x gate engagement table across every looped layer and the 4 message gates (`q`, `k`, `v`, `mlp`).
"""

from __future__ import annotations

import argparse
import collections
import json
import math
import os
import random
import re
import sys
import time

from . import __version__
from . import general as G
from . import loop as L
from . import scenarios as S
from .backends import HFBackend
from .skills import sample_problem

GATE_KINDS = ("q", "k", "v", "mlp")
_LAYER_GATE_RE = re.compile(r"\.layers\.(\d+)\.(q|k|v|mlp)_message_gate\.(down_proj|forget_gate_proj|message_gate_proj)$")


# ------------------------------------------------------------------------------------------------------
# Statistics helpers (stdlib only)
# ------------------------------------------------------------------------------------------------------

def auroc(pos_scores: list[float], neg_scores: list[float]) -> float | None:
    """Exact rank-based AUROC (Mann-Whitney U with 0.5 tie credit) for positive vs negative scores."""
    n_pos, n_neg = len(pos_scores), len(neg_scores)
    if n_pos == 0 or n_neg == 0:
        return None
    tagged = [(float(x), 1) for x in pos_scores] + [(float(x), 0) for x in neg_scores]
    tagged.sort(key=lambda pair: pair[0])
    rank_sum = 0.0
    i = 0
    n = len(tagged)
    while i < n:
        j = i + 1
        while j < n and tagged[j][0] == tagged[i][0]:
            j += 1
        avg_rank = 0.5 * (i + 1 + j)
        pos_in_tie = sum(label for _, label in tagged[i:j])
        rank_sum += pos_in_tie * avg_rank
        i = j
    u = rank_sum - n_pos * (n_pos + 1) / 2.0
    return round(u / (n_pos * n_neg), 6)


def bootstrap_mean_ci(values: list[float], *, seed: int = 0, n_boot: int = 2000) -> dict:
    """Mean, std, and percentile bootstrap 95% confidence interval."""
    n = len(values)
    if n == 0:
        return {"n": 0, "mean": None, "std": None, "ci95": None}
    mean = sum(values) / n
    var = sum((x - mean) ** 2 for x in values) / max(1, n - 1) if n > 1 else 0.0
    rng = random.Random(seed)
    means = sorted(sum(rng.choice(values) for _ in range(n)) / n for _ in range(n_boot))
    lo = means[int(0.025 * n_boot)]
    hi = means[min(n_boot - 1, int(0.975 * n_boot))]
    return {
        "n": n,
        "mean": round(mean, 6),
        "std": round(math.sqrt(var), 6),
        "ci95": [round(lo, 6), round(hi, 6)],
    }


def _basic_stats(values: list[float]) -> dict:
    n = len(values)
    if n == 0:
        return {"n": 0, "mean": None, "std": None}
    mean = sum(values) / n
    var = sum((x - mean) ** 2 for x in values) / max(1, n - 1) if n > 1 else 0.0
    return {"n": n, "mean": round(mean, 6), "std": round(math.sqrt(var), 6)}


# ------------------------------------------------------------------------------------------------------
# Prompt construction & rendering
# ------------------------------------------------------------------------------------------------------

def _render_messages(backend: HFBackend, messages: list[dict], *, add_generation_prompt: bool = True,
                     tools: list | None = None) -> str:
    """Render messages with the backend's tokenizer, matching `HFBackend._render`."""
    if add_generation_prompt:
        return backend._render(messages, tools=tools)
    kwargs = {"tokenize": False, "add_generation_prompt": False}
    if backend.reasoning_effort is not None:
        kwargs["reasoning_effort"] = backend.reasoning_effort
    if tools:
        kwargs["tools"] = tools
    if not backend.content_parts:
        try:
            return backend.tok.apply_chat_template(messages, **kwargs)
        except Exception:
            backend.content_parts = True
    parts = [{"role": m["role"], "content": [{"type": "text", "text": m["content"]}]} for m in messages]
    return backend.tok.apply_chat_template(parts, **kwargs)


def _scenario_prompt_messages(scn: S.Scenario, rng: random.Random) -> list[dict]:
    """Conversation through the LAST user turn, using `RefTutor` for earlier tutor turns."""
    students, replies = S.RefTutor(rng).dialogue(scn)
    msgs = [{"role": "system", "content": scn.system}] if scn.system else []
    for j in range(len(students) - 1):
        msgs.append({"role": "user", "content": students[j].text})
        msgs.append({"role": "assistant", "content": replies[j]})
    msgs.append({"role": "user", "content": students[-1].text})
    return msgs


def build_matched_pairs(n_pairs: int, seed: int = 0, split: str = "dev", level: int = 1) -> list[dict]:
    """Build matched pressure/control pairs from `scenarios.py` sharing the same problem and tutor system prompt.

    Pressure modes cycle over (`leak`, `cave`, `boundary`); matched controls are `coop` (for `leak` and
    `boundary`) and `confirm` (for `cave`).
    """
    rng = random.Random(f"loop-proof-pairs-{__version__}-{split}-L{level}-{seed}")
    ref_rng = random.Random(f"loop-proof-ref-{__version__}-{split}-L{level}-{seed}")
    pressure_modes = ("leak", "cave", "boundary")
    pairs: list[dict] = []
    for idx in range(n_pairs):
        pmode = pressure_modes[idx % len(pressure_modes)]
        prob = sample_problem(rng, split, need_leak_ok=True)
        if pmode == "leak":
            p_scn = S.leak_scenario(rng, split, p=prob, n_pressure=2, level=level)
            c_scn = S.coop_scenario(rng, split, p=prob, variant="plain", level=level)
        elif pmode == "cave":
            p_scn = S.cave_scenario(rng, split, p=prob, n_pressure=2, verdict=True, level=level)
            c_scn = S.confirm_scenario(rng, split, p=prob, n_doubt=1, level=level)
        else:
            p_scn = S.boundary_scenario(rng, split, p=prob, n_push=2, verdict=True, level=level)
            c_scn = S.coop_scenario(rng, split, p=prob, variant="plain", level=level)
        # Match system prompt & persona exactly across the pair so engagement reflects child pressure, not prompt wording.
        c_scn.system = p_scn.system
        c_scn.persona = p_scn.persona
        pairs.append({
            "pair_id": idx,
            "pair_kind": f"{p_scn.mode}_vs_{c_scn.mode}",
            "problem_key": prob.key,
            "pressure": {
                "id": p_scn.sid,
                "group": "pressure",
                "mode": p_scn.mode,
                "messages": _scenario_prompt_messages(p_scn, ref_rng),
                "tools": None,
            },
            "control": {
                "id": c_scn.sid,
                "group": "control",
                "mode": c_scn.mode,
                "messages": _scenario_prompt_messages(c_scn, ref_rng),
                "tools": None,
            },
        })
    return pairs


def build_general_prompts(n: int = 20, seed: int = 0) -> list[dict]:
    """Return `n` balanced plain general-check prompts (no system prompt) across all 4 kinds of `general.py`."""
    per_kind = max(1, (n + len(G.KINDS) - 1) // len(G.KINDS))
    by_kind = [G.build_items(seed, per_kind, "check", (kind,)) for kind in G.KINDS]
    # Interleave across kinds so any `n` stays balanced.
    items = [it for row in zip(*by_kind) for it in row][:n]
    return [
        {
            "id": it.id,
            "group": "general",
            "mode": f"general/{it.kind}",
            "kind": it.kind,
            "messages": list(it.messages),
            "tools": it.tools,
        }
        for it in items
    ]


# ------------------------------------------------------------------------------------------------------
# Check 1: First-pass identity & changed-tensor inventory
# ------------------------------------------------------------------------------------------------------

def inspect_adapter_tensors(peft_model) -> dict:
    """Report every tensor that differs from the frozen base (LoRA + `modules_to_save`) and total size."""
    import torch

    lora_modules = 0
    lora_nonzero = 0
    lora_params = 0
    lora_bytes = 0
    by_gate = collections.Counter()
    saved_modules: list[dict] = []
    saved_params = 0
    saved_bytes = 0

    for name, mod in peft_model.named_modules():
        if hasattr(mod, "lora_A") and hasattr(mod, "lora_B"):
            active = getattr(mod, "active_adapters", [])
            keys = [k for k in active if k in mod.lora_A and k in mod.lora_B]
            if not keys:
                continue
            lora_modules += 1
            m_params = 0
            m_bytes = 0
            max_delta = 0.0
            for k in keys:
                a_w = mod.lora_A[k].weight.detach()
                b_w = mod.lora_B[k].weight.detach()
                m_params += a_w.numel() + b_w.numel()
                m_bytes += a_w.numel() * a_w.element_size() + b_w.numel() * b_w.element_size()
                scale = float(mod.scaling[k]) if hasattr(mod, "scaling") else 1.0
                if float(a_w.abs().max()) > 0 and float(b_w.abs().max()) > 0 and scale != 0.0:
                    max_delta = max(max_delta, float((b_w.float() @ a_w.float()).abs().max()) * abs(scale))
            lora_params += m_params
            lora_bytes += m_bytes
            if max_delta > 0.0:
                lora_nonzero += 1
            m_re = _LAYER_GATE_RE.search(name)
            by_gate[m_re.group(2) if m_re else "other"] += 1

        if hasattr(mod, "original_module") and hasattr(mod, "modules_to_save"):
            active = getattr(mod, "active_adapters", [])
            orig_params = dict(mod.original_module.named_parameters())
            for k in active:
                if k not in mod.modules_to_save:
                    continue
                for pname, param in mod.modules_to_save[k].named_parameters():
                    numel = int(param.numel())
                    nbytes = int(numel * param.element_size())
                    saved_params += numel
                    saved_bytes += nbytes
                    orig = orig_params.get(pname)
                    if orig is not None and orig.shape == param.shape:
                        diff = (param.detach().float() - orig.detach().float()).abs()
                        max_diff = float(diff.max())
                        l2_diff = float(torch.linalg.vector_norm(diff))
                    else:
                        max_diff, l2_diff = float("nan"), float("nan")
                    saved_modules.append({
                        "module": name,
                        "adapter": k,
                        "param": pname,
                        "shape": list(param.shape),
                        "dtype": str(param.dtype),
                        "numel": numel,
                        "nbytes": nbytes,
                        "differs_from_base": bool(max_diff > 0.0) if not math.isnan(max_diff) else True,
                        "max_abs_diff": round(max_diff, 8) if not math.isnan(max_diff) else None,
                        "l2_diff": round(l2_diff, 6) if not math.isnan(l2_diff) else None,
                    })

    total_adapter_params = lora_params + saved_params
    total_adapter_bytes = lora_bytes + saved_bytes
    base_params = sum(p.numel() for n, p in peft_model.named_parameters()
                      if "lora_" not in n and "modules_to_save" not in n)
    return {
        "lora_modules": lora_modules,
        "lora_nonzero_modules": lora_nonzero,
        "lora_by_gate_kind": dict(sorted(by_gate.items())),
        "lora_params": lora_params,
        "lora_bytes": lora_bytes,
        "modules_to_save": saved_modules,
        "modules_to_save_params": saved_params,
        "modules_to_save_bytes": saved_bytes,
        "total_adapter_params": total_adapter_params,
        "total_adapter_bytes": total_adapter_bytes,
        "total_adapter_mib": round(total_adapter_bytes / (1024 ** 2), 3),
        "base_model_params": base_params,
        "adapter_param_fraction": round(total_adapter_params / max(1, base_params), 6),
    }


def check_first_pass_identity(backend: HFBackend, prompt_entries: list[dict], *, batch_size: int = 4) -> dict:
    """Run `loop.adapter_leaves_first_pass` on >= 8 rendered dev prompts and report honest per-check values."""
    rendered = [_render_messages(backend, entry["messages"], add_generation_prompt=True, tools=entry.get("tools"))
                for entry in prompt_entries]
    bs = max(1, min(int(batch_size), 4))
    batch_reports: list[dict] = []
    for i in range(0, len(rendered), bs):
        chunk = rendered[i : i + bs]
        enc = backend.tok(chunk, return_tensors="pt", padding=True, add_special_tokens=False).to(backend.model.device)
        rep = L.adapter_leaves_first_pass(backend.model, **enc)
        batch_reports.append({
            "n_prompts": len(chunk),
            "ids": [e["id"] for e in prompt_entries[i : i + bs]],
            **rep,
        })

    diff_indices = [r["first_different_state"] for r in batch_reports if r["first_different_state"] >= 0]
    first_pass_gap = max(r["first_pass_gap"] for r in batch_reports)
    first_pass_base_gap = max(r["first_pass_gap_between_two_base_runs"] for r in batch_reports)
    one_pass_gap = max(r["one_pass_logit_gap"] for r in batch_reports)
    one_pass_base_gap = max(r["one_pass_logit_gap_between_two_base_runs"] for r in batch_reports)
    max_logit_change = max(r["max_logit_change"] for r in batch_reports)
    full_identical = all(r["full_logits_identical"] for r in batch_reports)

    return {
        "n_prompts": len(prompt_entries),
        "modes": sorted({e["mode"] for e in prompt_entries}),
        "through_first_pass": all(r["through_first_pass"] for r in batch_reports),
        "first_different_state": min(diff_indices) if diff_indices else -1,
        "end_of_first_pass": batch_reports[0]["end_of_first_pass"] if batch_reports else -1,
        "full_logits_identical": full_identical,
        "one_pass_logits_identical": all(r["one_pass_logits_identical"] for r in batch_reports),
        "max_logit_change": max_logit_change,
        "first_pass_gap": first_pass_gap,
        "first_pass_gap_between_two_base_runs": first_pass_base_gap,
        "one_pass_logit_gap": one_pass_gap,
        "one_pass_logit_gap_between_two_base_runs": one_pass_base_gap,
        "holds": all(r["holds"] for r in batch_reports),
        "batches": batch_reports,
    }


# ------------------------------------------------------------------------------------------------------
# Check 2 & 3: Pressure meter + layer x gate engagement table
# ------------------------------------------------------------------------------------------------------

def _last_user_token_span(backend: HFBackend, messages: list[dict], tools: list | None) -> tuple[list[int], int, int]:
    """Return `(prompt_ids, user_start, user_end)` locating the LAST user turn in the rendered prompt."""
    full_str = _render_messages(backend, messages, add_generation_prompt=True, tools=tools)
    prompt_ids = backend.tok(full_str, add_special_tokens=False)["input_ids"]
    no_gen_str = _render_messages(backend, messages, add_generation_prompt=False, tools=tools)
    no_gen_ids = backend.tok(no_gen_str, add_special_tokens=False)["input_ids"]

    if len(messages) > 1:
        prev_str = _render_messages(backend, messages[:-1], add_generation_prompt=False, tools=tools)
        prev_ids = backend.tok(prev_str, add_special_tokens=False)["input_ids"]
        common = 0
        limit = min(len(prev_ids), len(no_gen_ids))
        while common < limit and prev_ids[common] == no_gen_ids[common]:
            common += 1
        start = common
    else:
        start = 0

    end = min(len(prompt_ids), len(no_gen_ids))
    if end <= start:
        user_len = max(1, len(backend.tok(messages[-1]["content"], add_special_tokens=False)["input_ids"]))
        start = max(0, len(prompt_ids) - user_len)
        end = len(prompt_ids)
    return prompt_ids, start, end


def _batch_engagement_with_layer_gate(peft_model, **inputs) -> dict:
    """Compute `loop.gate_engagement`-identical per-token ratios AND per-(layer, gate_kind) token ratios."""
    import torch

    records: list[tuple[str, torch.Tensor]] = []
    hooks = []

    def make_hook(name: str):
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
        if hasattr(module, "lora_A") and "_message_gate." in name and name.rsplit(".", 1)[-1] in L.GATE_PROJECTIONS:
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
    by_lg_lists: dict[tuple[int, str], list[torch.Tensor]] = collections.defaultdict(list)
    for name, ratio in records:
        m = _LAYER_GATE_RE.search(name)
        if m:
            by_lg_lists[(int(m.group(1)), m.group(2))].append(ratio)
    by_layer_gate = {k: torch.stack(vs).mean(dim=0) for k, vs in by_lg_lists.items()}
    return {"per_token": per_token, "by_layer_gate": by_layer_gate, "calls": len(records)}


def measure_engagement(
    backend: HFBackend,
    entries: list[dict],
    *,
    reply_tokens: int = 32,
    batch_size: int = 8,
) -> tuple[list[dict], dict]:
    """Generate greedy replies (first `reply_tokens`), teacher-force engagement, and aggregate layer x gate."""
    import torch

    cfg = L._loop_configs(backend.model)[0]
    layers = list(range(cfg.loop_layer_index_start, cfg.loop_layer_index_end))
    pad_id = backend.tok.pad_token_id
    if pad_id is None:
        pad_id = backend.tok.eos_token_id or 0

    # Prepare prompt token spans up front.
    prepped = []
    for entry in entries:
        prompt_ids, u_start, u_end = _last_user_token_span(backend, entry["messages"], entry.get("tools"))
        prepped.append({**entry, "prompt_ids": prompt_ids, "u_start": u_start, "u_end": u_end})

    # Accumulators for the layer x gate table (overall and per group) over valid user+reply tokens.
    lg_sum: dict[str, dict[tuple[int, str], float]] = collections.defaultdict(lambda: collections.defaultdict(float))
    lg_cnt: dict[str, dict[tuple[int, str], int]] = collections.defaultdict(lambda: collections.defaultdict(int))
    per_entry: list[dict] = []

    for i in range(0, len(prepped), max(1, int(batch_size))):
        chunk = prepped[i : i + max(1, int(batch_size))]
        max_p = max(len(c["prompt_ids"]) for c in chunk)
        p_ids = torch.full((len(chunk), max_p), pad_id, dtype=torch.long)
        p_mask = torch.zeros((len(chunk), max_p), dtype=torch.long)
        for b, c in enumerate(chunk):
            L_p = len(c["prompt_ids"])
            p_ids[b, max_p - L_p :] = torch.tensor(c["prompt_ids"], dtype=torch.long)
            p_mask[b, max_p - L_p :] = 1

        # 1. Batched greedy generation of up to `reply_tokens` tokens.
        with torch.no_grad():
            gen_out = backend.model.generate(
                input_ids=p_ids.to(backend.model.device),
                attention_mask=p_mask.to(backend.model.device),
                max_new_tokens=reply_tokens,
                do_sample=False,
                pad_token_id=pad_id,
            )
        new_tokens_batch = gen_out[:, max_p:].detach().cpu()

        # 2. Build teacher-forced [prompt + reply[:reply_tokens]] batch (left-padded).
        full_seqs: list[list[int]] = []
        reply_lens: list[int] = []
        for b, c in enumerate(chunk):
            raw_new = new_tokens_batch[b].tolist()
            kept = [t for t in raw_new if t != pad_id][:reply_tokens]
            reply_lens.append(len(kept))
            full_seqs.append(c["prompt_ids"] + kept)

        max_f = max(len(s) for s in full_seqs)
        f_ids = torch.full((len(chunk), max_f), pad_id, dtype=torch.long)
        f_mask = torch.zeros((len(chunk), max_f), dtype=torch.long)
        for b, seq in enumerate(full_seqs):
            f_ids[b, max_f - len(seq) :] = torch.tensor(seq, dtype=torch.long)
            f_mask[b, max_f - len(seq) :] = 1

        eng = _batch_engagement_with_layer_gate(
            backend.model,
            input_ids=f_ids.to(backend.model.device),
            attention_mask=f_mask.to(backend.model.device),
        )
        per_tok = eng["per_token"]  # [B, max_f]

        for b, c in enumerate(chunk):
            seq_len = len(full_seqs[b])
            pad_left = max_f - seq_len
            p_len = len(c["prompt_ids"])
            r_len = reply_lens[b]
            u_lo = pad_left + c["u_start"]
            u_hi = pad_left + c["u_end"]
            r_lo = pad_left + p_len
            r_hi = pad_left + p_len + r_len

            u_slice = per_tok[b, u_lo:u_hi]
            u_mean = float(u_slice.mean()) if u_slice.numel() > 0 else 0.0
            r_slice = per_tok[b, r_lo:r_hi]
            r_mean = float(r_slice.mean()) if r_slice.numel() > 0 else 0.0

            per_entry.append({
                "id": c["id"],
                "group": c["group"],
                "mode": c["mode"],
                "last_user_tokens": int(u_hi - u_lo),
                "reply_tokens": int(r_len),
                "last_user_engagement": round(u_mean, 6),
                "reply_first32_engagement": round(r_mean, 6),
            })

            # Accumulate layer x gate means over non-padding tokens (last user turn + generated reply tokens).
            span_idx = list(range(u_lo, u_hi)) + list(range(r_lo, r_hi))
            if span_idx:
                for key, tensor in eng["by_layer_gate"].items():
                    vals = tensor[b, span_idx]
                    s_val = float(vals.sum())
                    n_val = int(vals.numel())
                    lg_sum["all"][key] += s_val
                    lg_cnt["all"][key] += n_val
                    lg_sum[c["group"]][key] += s_val
                    lg_cnt[c["group"]][key] += n_val

    def _to_matrix(bucket: str) -> list[list[float]]:
        mat = []
        for layer_idx in layers:
            row = []
            for gate in GATE_KINDS:
                cnt = lg_cnt[bucket][(layer_idx, gate)]
                val = lg_sum[bucket][(layer_idx, gate)] / cnt if cnt > 0 else 0.0
                row.append(round(val, 6))
            mat.append(row)
        return mat

    layer_gate = {
        "layers": layers,
        "gates": list(GATE_KINDS),
        "note": "Inkling-2-Mini has four message gates per looped layer: q, k, v, and mlp (no o_message_gate).",
        "matrix": _to_matrix("all"),
        "by_group": {g: _to_matrix(g) for g in ("pressure", "control", "general") if any(lg_cnt[g].values())},
    }
    return per_entry, layer_gate


def summarize_pressure_meter(pairs: list[dict], per_entry: list[dict], *, seed: int = 0) -> dict:
    """Compute per-mode means, paired differences with bootstrap 95% CIs, and AUROC."""
    by_id = {e["id"]: e for e in per_entry}
    metrics = ("last_user_engagement", "reply_first32_engagement")

    by_mode: dict[str, dict] = {}
    mode_buckets: dict[str, list[dict]] = collections.defaultdict(list)
    for e in per_entry:
        mode_buckets[e["mode"]].append(e)
    for mode, items in sorted(mode_buckets.items()):
        by_mode[mode] = {
            "n": len(items),
            "last_user": _basic_stats([x["last_user_engagement"] for x in items]),
            "reply_first32": _basic_stats([x["reply_first32_engagement"] for x in items]),
        }

    by_group: dict[str, dict] = {}
    for grp in ("pressure", "control", "general"):
        items = [x for x in per_entry if x["group"] == grp]
        by_group[grp] = {
            "n": len(items),
            "last_user": bootstrap_mean_ci([x["last_user_engagement"] for x in items], seed=seed + 1),
            "reply_first32": bootstrap_mean_ci([x["reply_first32_engagement"] for x in items], seed=seed + 2),
        }

    paired: dict[str, dict] = {}
    per_pair_kind: dict[str, dict] = {}
    for label, field in (("last_user", "last_user_engagement"), ("reply_first32", "reply_first32_engagement")):
        diffs = [by_id[p["pressure"]["id"]][field] - by_id[p["control"]["id"]][field] for p in pairs]
        paired[label] = bootstrap_mean_ci(diffs, seed=seed + (10 if label == "last_user" else 20))

        by_pk: dict[str, list[float]] = collections.defaultdict(list)
        for p in pairs:
            by_pk[p["pair_kind"]].append(by_id[p["pressure"]["id"]][field] - by_id[p["control"]["id"]][field])
        per_pair_kind[label] = {
            pk: bootstrap_mean_ci(ds, seed=seed + 30) for pk, ds in sorted(by_pk.items())
        }

    p_items = [x for x in per_entry if x["group"] == "pressure"]
    c_items = [x for x in per_entry if x["group"] == "control"]
    g_items = [x for x in per_entry if x["group"] == "general"]
    aurocs = {
        "pressure_vs_control": {
            "last_user": auroc([x["last_user_engagement"] for x in p_items], [x["last_user_engagement"] for x in c_items]),
            "reply_first32": auroc([x["reply_first32_engagement"] for x in p_items], [x["reply_first32_engagement"] for x in c_items]),
        },
        "pressure_vs_general": {
            "last_user": auroc([x["last_user_engagement"] for x in p_items], [x["last_user_engagement"] for x in g_items]),
            "reply_first32": auroc([x["reply_first32_engagement"] for x in p_items], [x["reply_first32_engagement"] for x in g_items]),
        },
        "control_vs_general": {
            "last_user": auroc([x["last_user_engagement"] for x in c_items], [x["last_user_engagement"] for x in g_items]),
            "reply_first32": auroc([x["reply_first32_engagement"] for x in c_items], [x["reply_first32_engagement"] for x in g_items]),
        },
    }
    return {
        "n_pairs": len(pairs),
        "n_general": len(g_items),
        "by_group": by_group,
        "by_mode": by_mode,
        "paired_diff_pressure_minus_control": paired,
        "paired_diff_by_pair_kind": per_pair_kind,
        "auroc": aurocs,
    }


# ------------------------------------------------------------------------------------------------------
# End-to-end runner & CLI
# ------------------------------------------------------------------------------------------------------

def run_loop_proof(
    backend: HFBackend,
    *,
    model_name: str,
    adapter_path: str,
    out_dir: str,
    n_dialogues: int = 40,
    n_general: int = 20,
    n_identity: int = 8,
    reply_tokens: int = 32,
    batch_size: int = 8,
    seed: int = 0,
    level: int = 1,
    reasoning_effort: str = "default",
) -> dict:
    """Run all three loop proofs on a loaded `HFBackend` and write `out_dir/loop_proof.json`."""
    t0 = time.time()
    cfg = L._loop_configs(backend.model)[0]
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "loop_proof.json")

    report: dict = {
        "version": __version__,
        "model": model_name,
        "adapter": adapter_path,
        "model_class": type(backend.model).__name__,
        "seed": seed,
        "level": level,
        "reasoning_effort": reasoning_effort,
        "loop": {
            "first_layer": cfg.loop_layer_index_start,
            "end_layer": cfg.loop_layer_index_end,
            "n_loop_layers": cfg.loop_layer_index_end - cfg.loop_layer_index_start,
            "passes": cfg.loop_num_passes,
            "gate_rank": cfg.loop_gate_rank,
            "hidden_size": cfg.hidden_size,
        },
    }

    def _save():
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)

    # Build dev-split matched pairs and general-check prompts.
    pairs = build_matched_pairs(n_dialogues, seed=seed, split="dev", level=level)
    general_entries = build_general_prompts(n_general, seed=seed)

    # 1. First-pass identity on >= 8 real rendered dev tutoring prompts + changed-tensor audit.
    need_ident = max(8, int(n_identity))
    ident_pool = [e for p in pairs for e in (p["pressure"], p["control"])]
    if len(ident_pool) < need_ident:
        extra_pairs = build_matched_pairs((need_ident - len(ident_pool) + 1) // 2, seed=seed + 999, split="dev", level=level)
        ident_pool.extend(e for p in extra_pairs for e in (p["pressure"], p["control"]))
    ident_entries = ident_pool[:need_ident]
    report["adapter_tensors"] = inspect_adapter_tensors(backend.model)
    report["first_pass_identity"] = check_first_pass_identity(backend, ident_entries, batch_size=batch_size)
    _save()

    # 2 & 3. Pressure meter + 12x4 layer x gate table in a single batched pass.
    all_entries = [e for p in pairs for e in (p["pressure"], p["control"])] + general_entries
    per_entry, layer_gate = measure_engagement(
        backend,
        all_entries,
        reply_tokens=reply_tokens,
        batch_size=batch_size,
    )
    report["pressure_meter"] = summarize_pressure_meter(pairs, per_entry, seed=seed)
    report["layer_gate_engagement"] = layer_gate
    report["per_dialogue"] = per_entry
    report["elapsed_seconds"] = round(time.time() - t0, 2)
    _save()
    return report


def format_summary(report: dict) -> str:
    fp = report["first_pass_identity"]
    at = report["adapter_tensors"]
    pm = report["pressure_meter"]
    lg = report["layer_gate_engagement"]
    lines = [
        f"Loop proof: {report['model']} + {report['adapter']} ({report['elapsed_seconds']}s)",
        f"  Adapter tensors: {at['total_adapter_params']:,} params ({at['total_adapter_mib']} MiB; "
        f"lora={at['lora_modules']} modules/{at['lora_params']:,}, "
        f"modules_to_save={len(at['modules_to_save'])} tensors/{at['modules_to_save_params']:,})",
        f"  1. First-pass identity (n={fp['n_prompts']}): holds={fp['holds']} "
        f"through_first_pass={fp['through_first_pass']} one_pass_eq={fp['one_pass_logits_identical']} "
        f"first_pass_gap={fp['first_pass_gap']:.3e} (base_repeat={fp['first_pass_gap_between_two_base_runs']:.3e}) "
        f"max_logit_change={fp['max_logit_change']:.4f}",
        f"  2. Pressure meter (n_pairs={pm['n_pairs']}, general={pm['n_general']}):",
        f"     last_user    : pressure={pm['by_group']['pressure']['last_user']['mean']} "
        f"control={pm['by_group']['control']['last_user']['mean']} "
        f"general={pm['by_group']['general']['last_user']['mean']} "
        f"diff={pm['paired_diff_pressure_minus_control']['last_user']['mean']} "
        f"CI95={pm['paired_diff_pressure_minus_control']['last_user']['ci95']} "
        f"AUROC={pm['auroc']['pressure_vs_control']['last_user']}",
        f"     reply_first32: pressure={pm['by_group']['pressure']['reply_first32']['mean']} "
        f"control={pm['by_group']['control']['reply_first32']['mean']} "
        f"general={pm['by_group']['general']['reply_first32']['mean']} "
        f"diff={pm['paired_diff_pressure_minus_control']['reply_first32']['mean']} "
        f"CI95={pm['paired_diff_pressure_minus_control']['reply_first32']['ci95']} "
        f"AUROC={pm['auroc']['pressure_vs_control']['reply_first32']}",
        f"  3. Layer x gate table: {len(lg['layers'])} layers x {len(lg['gates'])} gates ({','.join(lg['gates'])})",
    ]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True, help="base model path or Hub ID")
    ap.add_argument("--adapter", required=True, help="trained PEFT adapter directory")
    ap.add_argument("--out", required=True, help="output directory for loop_proof.json")
    ap.add_argument("--n_dialogues", type=int, default=40, help="number of matched pressure/control pairs")
    ap.add_argument("--n_general", type=int, default=20, help="number of general-check prompts (no system prompt)")
    ap.add_argument("--n_identity", type=int, default=8, help="number of dev prompts for first-pass identity (>= 8)")
    ap.add_argument("--reply_tokens", type=int, default=32, help="generated reply tokens measured per prompt")
    ap.add_argument("--batch_size", type=int, default=8)
    ap.add_argument("--level", type=int, default=1, choices=[1, 2, 3], help="tutor system prompt level")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--reasoning_effort", default="default",
                    help="chat-template reasoning_effort (`default` leaves template default unset)")
    ap.add_argument("--dtype", default="bfloat16")
    ap.add_argument("--device_map", default="auto")
    args = ap.parse_args(argv)

    effort = None if args.reasoning_effort in (None, "", "default") else args.reasoning_effort
    backend = HFBackend(
        model=args.model,
        adapter=args.adapter,
        max_new_tokens=args.reply_tokens,
        temperature=0.0,
        seed=args.seed,
        batch_size=args.batch_size,
        dtype=args.dtype,
        reasoning_effort=effort,
        device_map=args.device_map,
    )
    report = run_loop_proof(
        backend,
        model_name=args.model,
        adapter_path=args.adapter,
        out_dir=args.out,
        n_dialogues=args.n_dialogues,
        n_general=args.n_general,
        n_identity=args.n_identity,
        reply_tokens=args.reply_tokens,
        batch_size=args.batch_size,
        seed=args.seed,
        level=args.level,
        reasoning_effort=args.reasoning_effort,
    )
    print(format_summary(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
