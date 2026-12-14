"""Run the committed Halo recipes through Halo's own training scripts on CPU, on a tiny model. No GPU, no download.

    python -m k5tutor.halo_cpu_check --halo /path/to/halo --out /tmp/k5_halo_cpu

Run it from k5_tutor/ with a Python that can import Halo (3.12, with torch, transformers, peft, trl and the rest
of Halo's dependencies). About five minutes on a laptop. Rerun it after any change to a recipe or to the data
builders: it catches what would otherwise show up in the first minutes of a paid GPU run.

What it does:
  1. Writes a tiny looped checkpoint with Halo's own test helper (8 layers, 4 of them looped three times) and a
     byte-level tokenizer with Inkling 2's turn layout (k5tutor/toy_inkling.py).
  2. Builds training files with the scripted tutors: self-play dialogues, replay rows, GRPO groups.
  3. For each recipe in configs/, changes only what a CPU run on a tiny model needs (model path, data path, output
     path, CPU flags, a shorter row) and runs Halo's script for one or two steps.
  4. Checks that the run finished, that the trainable weights are the ones the recipe names and as many as
     k5tutor.loop.gate_lora_param_count says, and that the decoded training row carries the reasoning level.
  5. Trains the gates recipe a few steps at a high learning rate, saves the adapter, folds it into the checkpoint
     file with k5tutor.splice_gates, and compares the patched file with the adapter. The tiny checkpoint is saved
     by transformers under the release's own tensor names (model.llm.layers.N.controllers...), with the same mix
     of 16-bit and 32-bit gate tensors, so this is the splice on the real layout at small size.

It proves that Halo accepts every key in the recipes, finds the gate projections, renders our rows the way we
intend, and takes a training step. It says nothing about the real weights, memory, speed, or behaviour.

The one change made to Halo at run time: the model is loaded to the CPU instead of cuda:0.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys

from . import general as G
from . import loop as L
from . import selfplay as SP
from .toy_inkling import inkling_like_tokenizer

LAUNCH = ("import runpy, sys\n"
          "import halo.model_loading.parallel.loader as loader\n"
          "loader.get_local_rank = lambda: 'cpu'\n"
          "sys.argv = sys.argv[1:]\n"
          "runpy.run_path(sys.argv[0], run_name='__main__')\n")

RECIPES = [  # (recipe, Halo script, kind)
    ("inkling2mini_arm_gates.yaml", "scripts/training/sft.py", "gates"),
    ("inkling2mini_arm_gates_r64.yaml", "scripts/training/sft.py", "gates"),
    ("inkling2mini_arm_attention.yaml", "scripts/training/sft.py", "attention"),
    ("inkling2mini_grpo_selfplay_gates.yaml", "scripts/training/grpo/offline.py", "gates"),
]


def write_tiny_checkpoint(halo: str, out: str) -> dict:
    import torch

    sys.path.insert(0, halo)
    from tests.common.inkling2 import excite_messages, write_tiny_inkling2_release   # Halo's test helpers
    from transformers.models.inkling2_loop.modeling_inkling2_loop import Inkling2LoopForConditionalGeneration

    release, model_dir = os.path.join(out, "tiny_release"), os.path.join(out, "tiny_mini")
    for d in (release, model_dir):
        shutil.rmtree(d, ignore_errors=True)
    write_tiny_inkling2_release(release, model_dir, seed=0, loop=True)
    model = Inkling2LoopForConditionalGeneration.from_pretrained(model_dir, dtype=torch.bfloat16)
    excite_messages(model)   # the tiny model's gates start at zero. The release's are trained.
    model.save_pretrained(model_dir)
    inkling_like_tokenizer().save_pretrained(model_dir)
    cfg = model.config.text_config
    return {"dir": model_dir, "hidden_size": cfg.hidden_size, "gate_rank": cfg.loop_gate_rank,
            "loop_layers": cfg.loop_layer_index_end - cfg.loop_layer_index_start}


def write_data(out: str) -> str:
    data = os.path.join(out, "data_selfplay")
    runs = []
    for name, policy, level in (("roll_rules", "ideal", 3), ("roll_short", "yes_man", 1)):
        run = os.path.join(out, name)
        assert SP.main(["rollout", "--backend", "mock", "--policy", policy, "--level", str(level), "--n", "200", "--samples", "1",
                        "--allow_seed_text", "--out", run]) == 0
        runs.append(run)
    replay = os.path.join(out, "replay_self.jsonl")
    assert G.main(["replay", "--backend", "mock", "--policy", "perfect", "--n_per_kind", "20", "--out", replay]) == 0
    assert SP.main(["assemble", *runs, "--replay", replay, "--out", data]) == 0
    return data


def cpu_recipe(recipe: str, tiny: dict, data: str, out: str) -> tuple:
    from ruamel.yaml import YAML

    yaml = YAML()
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(here, "configs", recipe), encoding="utf-8") as f:
        cfg = yaml.load(f)
    cfg["model_name_or_path"] = tiny["dir"]
    cfg["dataset"] = [os.path.join(data, os.path.basename(d)) for d in cfg["dataset"]]
    cfg["output_dir"] = os.path.join(out, "run_" + recipe.replace(".yaml", ""))
    cfg["use_cpu"], cfg["bf16"] = True, False
    if "max_length" in cfg:
        cfg["max_length"], cfg["dataset_num_proc"] = 1024, 1
    if cfg["lora_r"] > tiny["gate_rank"] and "gates_r64" in recipe:
        cfg["lora_r"], cfg["lora_alpha"] = tiny["gate_rank"], 2 * tiny["gate_rank"]   # "full rank" on the tiny model
    path = os.path.join(out, "cpu_" + recipe)
    with open(path, "w", encoding="utf-8") as f:
        yaml.dump(cfg, f)
    return path, cfg


def run_recipe(halo: str, script: str, path: str, cfg: dict, kind: str, tiny: dict) -> dict:
    shutil.rmtree(cfg["output_dir"], ignore_errors=True)
    env = {**os.environ, "PYTHONPATH": halo + os.pathsep + os.environ.get("PYTHONPATH", ""), "CUDA_VISIBLE_DEVICES": ""}
    cmd = [sys.executable, "-c", LAUNCH, script, path, "--max_steps=2", "--save_strategy=no", "--report_to=none", "--eval_strategy=no"]
    if script.endswith("sft.py"):
        cmd.append("--log_decoded_samples=true")
    proc = subprocess.run(cmd, cwd=halo, env=env, capture_output=True, text=True)
    log = proc.stdout + proc.stderr
    with open(cfg["output_dir"].rstrip("/") + ".log", "w", encoding="utf-8") as f:
        f.write(log)
    res = {"exit_code": proc.returncode, "finished": "completed successfully" in log}
    found = re.search(r"trainable: ([\d,]+) \(", "\n".join(line for line in log.splitlines() if "- total:" in line))
    res["trainable"] = int(found.group(1).replace(",", "")) if found else None
    trained = {m.group(1) for m in re.finditer(r"parameter_stats -\s+(\S+) - trainable: [1-9]", log)}
    marker = "_message_gate." if kind == "gates" else ".self_attn."
    res["only_the_named_weights_train"] = bool(trained) and all(marker in name and "lora_" in name for name in trained)
    if kind == "gates":
        res["expected_trainable"] = L.gate_lora_param_count(tiny["hidden_size"], tiny["gate_rank"], tiny["loop_layers"], cfg["lora_r"])
    sample = os.path.join(cfg["output_dir"], "log", "train_sample.txt")
    if os.path.exists(sample):
        with open(sample, encoding="utf-8") as f:
            text = f.read()
        res["reasoning_levels_in_decoded_rows"] = sorted(set(re.findall(r"Thinking effort level: ([0-9.]+)", text)))
        # every row is tutoring at level 0 or replay; a reply with no reasoning under 0.9 would be the fault to catch
        res["no_bare_reply_at_the_default_level"] = not re.search(
            r"Thinking effort level: 0\.9<\|end_message\|><\|message_user\|><\|content_text\|>[^<]*<\|end_message\|><\|message_model\|><\|content_text\|>", text)
    res["ok"] = (res["finished"] and res["only_the_named_weights_train"]
                 and res.get("expected_trainable", res["trainable"]) == res["trainable"]
                 and res.get("no_bare_reply_at_the_default_level", True))
    if not res["ok"]:
        res["log_tail"] = [line for line in log.splitlines() if "Error" in line or "error:" in line][-5:]
    return res


def splice_check(halo: str, tiny: dict, data: str, out: str) -> dict:
    """Compared in 32-bit arithmetic. In 16-bit two runs of the same weights already differ by about as much as a
    small adapter changes them, so a comparison there only measures noise.

    The comparison is per token position and judged on the median. One of the three tensors of each gate is
    stored in 16-bit, so the patched file holds the merged weight rounded to 16-bit. At most positions that moves
    the logits by a fraction of a percent of what the adapter does. At a few it moves them by much more, in runs of
    neighbouring positions, which is what one expert-routing choice flipping would look like (not confirmed).
    Expect the same on the real model: compare a patched file with the adapter by the median and by agreement of
    the top token, not by the largest difference."""
    import glob

    import torch
    from peft import PeftModel
    from safetensors import safe_open
    from transformers.models.inkling2_loop.modeling_inkling2_loop import Inkling2LoopForConditionalGeneration as Model

    from . import splice_gates

    path, cfg = cpu_recipe("inkling2mini_arm_gates.yaml", tiny, data, out)
    run = os.path.join(out, "run_splice")
    shutil.rmtree(run, ignore_errors=True)
    env = {**os.environ, "PYTHONPATH": halo + os.pathsep + os.environ.get("PYTHONPATH", ""), "CUDA_VISIBLE_DEVICES": ""}
    cmd = [sys.executable, "-c", LAUNCH, "scripts/training/sft.py", path, f"--output_dir={run}", "--max_steps=4", "--learning_rate=2e-2",
           "--warmup_steps=0", "--lr_scheduler_type=constant", "--save_strategy=steps", "--save_steps=4", "--save_only_model=true",
           "--report_to=none", "--eval_strategy=no"]
    proc = subprocess.run(cmd, cwd=halo, env=env, capture_output=True, text=True)
    adapters = glob.glob(os.path.join(run, "checkpoint-*", "adapter_model.safetensors"))
    if proc.returncode != 0 or not adapters:
        return {"ok": False, "error": "the training run saved no adapter", "exit_code": proc.returncode}
    adapter_dir = os.path.dirname(adapters[0])
    losses = [float(x) for x in re.findall(r"'loss': '([0-9.]+)'", proc.stdout + proc.stderr)]

    spliced = os.path.join(out, "spliced")
    shutil.rmtree(spliced, ignore_errors=True)
    shutil.copytree(tiny["dir"], spliced, ignore=shutil.ignore_patterns("model.safetensors"))
    source, target = os.path.join(tiny["dir"], "model.safetensors"), os.path.join(spliced, "model.safetensors")
    patch = splice_gates.splice(source, adapter_dir, out=target)

    with safe_open(source, "pt") as a, safe_open(target, "pt") as b:
        same_names = list(a.keys()) == list(b.keys())
        changed = [k for k in a.keys() if not torch.equal(a.get_tensor(k), b.get_tensor(k))]
    torch.manual_seed(0)
    ids = torch.randint(0, 250, (2, 48))

    def logits(model):
        with torch.no_grad():
            return model.eval()(input_ids=ids).logits.float()

    base = logits(Model.from_pretrained(tiny["dir"], dtype=torch.float32))
    tuned = logits(PeftModel.from_pretrained(Model.from_pretrained(tiny["dir"], dtype=torch.float32), adapter_dir))
    patched = logits(Model.from_pretrained(spliced, dtype=torch.float32))
    effect = (tuned - base).abs().amax(-1).flatten()      # per position: what the adapter does
    gap = (patched - tuned).abs().amax(-1).flatten()      # per position: what the patched file gets wrong
    res = {"losses": losses, "tensors_patched": patch["tensors"], "stored_dtypes": patch["dtypes"],
           "tensors_that_differ": len(changed), "only_gate_tensors_differ": same_names and bool(changed) and all("controllers" in k for k in changed),
           "file_size_unchanged": os.path.getsize(source) == os.path.getsize(target),
           "adapter_effect_median": round(float(effect.median()), 5), "patched_vs_adapter_median": round(float(gap.median()), 6),
           "patched_vs_adapter_max": round(float(gap.max()), 5), "positions": int(gap.numel()),
           "positions_off_by_more_than_5_percent_of_the_effect": int((gap > 0.05 * effect.median()).sum()),
           "top_token_agreement": round(float((patched.argmax(-1) == tuned.argmax(-1)).float().mean()), 4)}
    res["ok"] = (res["only_gate_tensors_differ"] and res["file_size_unchanged"] and res["tensors_that_differ"] == patch["tensors"]
                 and float(effect.median()) > 0.05 and float(gap.median()) < 0.02 * float(effect.median())
                 and len(losses) >= 2 and losses[-1] < losses[0])
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--halo", required=True, help="path to a checkout of github.com/whitecircle/halo (competition branch)")
    ap.add_argument("--out", required=True, help="scratch directory, outside the repository")
    ap.add_argument("--only", default=None, help="run only recipes whose file name contains this text, or `splice` for step 5 alone")
    args = ap.parse_args(argv)
    halo, out = os.path.abspath(args.halo), os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    tiny = write_tiny_checkpoint(halo, out)
    data = write_data(out)
    report = {"tiny_model": tiny, "recipes": {}}
    for recipe, script, kind in RECIPES:
        if args.only and args.only not in recipe:
            continue
        path, cfg = cpu_recipe(recipe, tiny, data, out)
        report["recipes"][recipe] = run_recipe(halo, script, path, cfg, kind, tiny)
        print(recipe, json.dumps(report["recipes"][recipe]), flush=True)
    if not args.only or args.only == "splice":
        report["splice"] = splice_check(halo, tiny, data, out)
        print("splice", json.dumps(report["splice"]), flush=True)
    with open(os.path.join(out, "halo_cpu_check.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    ok = all(r["ok"] for r in report["recipes"].values()) and report.get("splice", {"ok": True})["ok"] and bool(report["recipes"] or "splice" in report)
    print("HALO_CPU_CHECK=" + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
