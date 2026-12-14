"""Fold a gates-only LoRA adapter into a copy of the Inkling-2-Mini release file.

    python -m k5tutor.splice_gates --release /path/to/model-00001-of-00001.safetensors \
        --adapter /path/to/adapter_dir --out /path/to/tutor/model-00001-of-00001.safetensors

Why: the release stores its experts in a packed 4-bit and 8-bit format that vLLM, SGLang and the GGUF
converters read directly. A gates-only adapter changes 144 small tensors and none of the packed ones, so
the adapter can be written into those 144 tensors and every other byte of the 19.5 GB file stays as
released. The result is a drop-in checkpoint with the same format, size and serving setup as the base.

The release names the gate tensors differently from transformers. The mapping below is the one in
transformers 5.24.1 (`conversion_mapping.py`): plain renames, no transposes.

    layers.N.q_message_gate.down_proj.weight          <- layers.N.controllers.attn.down_weight
    layers.N.q_message_gate.forget_gate_proj.weight   <- layers.N.controllers.attn.forget_weight
    layers.N.q_message_gate.message_gate_proj.weight  <- layers.N.controllers.attn.gain_weight
    (k, v and mlp gates: controllers.k, controllers.v, controllers.mlp)

Tested on CPU against a synthetic file with the release's tensor names (tests/test_loop_gates.py).
NOT yet run on the real release file. Check the printed report before using the output: it should say
144 tensors, and the rounding loss should be small.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import struct
import sys

_GATE_KEY = re.compile(r"layers\.(\d+)\.(q|k|v|mlp)_message_gate\.(down_proj|forget_gate_proj|message_gate_proj)\.lora_(A|B)(?:\.[^.]+)?\.weight$")
_NATIVE_GATE = {"q": "attn", "k": "k", "v": "v", "mlp": "mlp"}
_NATIVE_PROJ = {"down_proj": "down_weight", "forget_gate_proj": "forget_weight", "message_gate_proj": "gain_weight"}
_DTYPES = {"F64": "float64", "F32": "float32", "F16": "float16", "BF16": "bfloat16"}


def read_header(path: str) -> tuple:
    """Return (header dict, offset of the data section)."""
    with open(path, "rb") as f:
        (n,) = struct.unpack("<Q", f.read(8))
        header = json.loads(f.read(n))
    return header, 8 + n


def _read_tensor(f, entry: dict, data_start: int):
    import torch

    if entry["dtype"] not in _DTYPES:
        raise ValueError(f"unsupported dtype {entry['dtype']} for a gate tensor")
    begin, end = entry["data_offsets"]
    f.seek(data_start + begin)
    buf = bytearray(f.read(end - begin))
    return torch.frombuffer(buf, dtype=getattr(torch, _DTYPES[entry["dtype"]])).reshape(entry["shape"]).clone()


def _to_bytes(tensor) -> bytes:
    import torch

    return tensor.contiguous().view(-1).view(torch.uint8).numpy().tobytes()


def load_adapter_deltas(adapter_dir: str) -> dict:
    """Read a PEFT LoRA adapter and return {(layer, gate, projection): delta in float64}.

    Refuses anything that is not a plain LoRA on the message gates only, because the point of the splice is
    that the output differs from the release in those tensors and nowhere else.
    """
    import torch

    with open(os.path.join(adapter_dir, "adapter_config.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    for flag in ("use_dora", "use_qalora"):
        if cfg.get(flag):
            raise ValueError(f"{flag} adapters cannot be folded in by this tool")
    if cfg.get("rank_pattern") or cfg.get("alpha_pattern"):
        raise ValueError("per-module rank or alpha patterns are not supported")
    if cfg.get("modules_to_save"):
        raise ValueError("the adapter fully trains some modules (modules_to_save), so it is not gates-only")
    r, alpha = cfg["r"], cfg["lora_alpha"]
    scaling = alpha / (r ** 0.5) if cfg.get("use_rslora") else alpha / r

    path = os.path.join(adapter_dir, "adapter_model.safetensors")
    header, start = read_header(path)
    header.pop("__metadata__", None)
    parts, stray = {}, []
    with open(path, "rb") as f:
        for name, entry in header.items():
            m = _GATE_KEY.search(name)
            if not m:
                stray.append(name)
                continue
            layer, gate, proj, which = int(m.group(1)), m.group(2), m.group(3), m.group(4)
            parts.setdefault((layer, gate, proj), {})[which] = _read_tensor(f, entry, start).double()
    if stray:
        raise ValueError(f"the adapter has {len(stray)} tensors outside the message gates, for example {stray[0]}")
    deltas = {}
    for key, ab in parts.items():
        if set(ab) != {"A", "B"}:
            raise ValueError(f"adapter for {key} is missing its A or B matrix")
        deltas[key] = (ab["B"] @ ab["A"]) * scaling
    if not deltas:
        raise ValueError("no gate adapters found")
    return deltas


def _find_entry(header: dict, layer: int, gate: str, proj: str) -> str:
    native = f"layers.{layer}.controllers.{_NATIVE_GATE[gate]}.{_NATIVE_PROJ[proj]}"
    live = f"layers.{layer}.{gate}_message_gate.{proj}.weight"
    hits = [k for k in header if k.endswith("." + native) or k.endswith("." + live) or k in (native, live)]
    if len(hits) != 1:
        raise KeyError(f"expected one tensor for layer {layer} {gate} {proj} in the checkpoint, found {len(hits)}")
    return hits[0]


def splice(release: str, adapter_dir: str, out: str | None = None, in_place: bool = False) -> dict:
    """Write the merged gate tensors into `out` (a copy of `release`), or into `release` itself with in_place."""
    import torch

    if in_place == bool(out):
        raise ValueError("give exactly one of out or in_place")
    deltas = load_adapter_deltas(adapter_dir)
    header, start = read_header(release)
    header.pop("__metadata__", None)
    plan = [(key, _find_entry(header, *key)) for key in sorted(deltas)]   # fail before copying 20 GB
    target = release if in_place else out
    if not in_place:
        os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
        shutil.copyfile(release, out)
    report = {"tensors": 0, "dtypes": {}, "worst_rounding_loss": 0.0, "mean_rounding_loss": 0.0, "unchanged_after_rounding": 0}
    losses = []
    with open(target, "r+b") as f:
        for key, name in plan:
            entry = header[name]
            stored = _read_tensor(f, entry, start)
            delta = deltas[key]
            if list(delta.shape) != list(stored.shape):
                raise ValueError(f"{name}: adapter delta has shape {list(delta.shape)}, checkpoint has {list(stored.shape)}")
            exact = stored.double() + delta
            merged = exact.to(stored.dtype)
            raw = _to_bytes(merged)
            begin, end = entry["data_offsets"]
            assert len(raw) == end - begin, name
            f.seek(start + begin)
            f.write(raw)
            # how much of the update the stored precision kept: 0 is all of it, 1 is none
            loss = float((merged.double() - exact).norm() / (delta.norm() + 1e-30))
            losses.append(loss)
            report["tensors"] += 1
            report["dtypes"][entry["dtype"]] = report["dtypes"].get(entry["dtype"], 0) + 1
            report["unchanged_after_rounding"] += int(bool(torch.equal(merged, stored)))
    report["worst_rounding_loss"] = round(max(losses), 6)
    report["mean_rounding_loss"] = round(sum(losses) / len(losses), 6)
    report["output"] = target
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--release", required=True, help="the release's .safetensors file (or any checkpoint that holds the gate tensors)")
    ap.add_argument("--adapter", required=True, help="PEFT adapter directory with adapter_config.json and adapter_model.safetensors")
    ap.add_argument("--out", default=None, help="where to write the patched copy")
    ap.add_argument("--in_place", action="store_true", help="patch --release itself instead of a copy")
    args = ap.parse_args(argv)
    report = splice(args.release, args.adapter, args.out, args.in_place)
    print(json.dumps(report, indent=2))
    if report["tensors"] != 144:
        print(f"note: {report['tensors']} tensors were patched. Inkling-2-Mini has 144 gate tensors.", file=sys.stderr)
    if report["worst_rounding_loss"] > 0.1:
        print("warning: the stored precision dropped more than 10% of the update in at least one tensor. "
              "Compare the patched model with the adapter before using it.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
