"""Generate outside-benchmark replies (MathTutorBench pedagogy, KIDBench, MinorBench) from the submitted adapter on a
Modal H200.

    modal run k5_tutor/scripts/modal_external.py --mode check                      # CPU: items and prompts load
    modal run k5_tutor/scripts/modal_external.py --mode gen --jobs mtb --mtb-n 48  # smoke
    modal run k5_tutor/scripts/modal_external.py --mode gen --jobs kidbench,mtb --mtb-n 800 --out <local dir>
    modal run k5_tutor/scripts/modal_external.py --mode budget --mtb-n 200 --follow-max 200 --budget-s 2700 \
        --pool 0.5 --batch 96 --out <local dir>       # KIDBench, and MathTutorBench inside a time budget

Runs `python -m k5tutor.external --generate_only` inside Halo's public image (the same image and volume as
k5_tutor/modal_halo.py), with the settings of the Tinker runs it is compared with: greedy decoding, reasoning
effort "none", MathTutorBench with no system prompt and 2,048 new tokens, KIDBench with the one-line tutor
prompt and 1,024 new tokens. The adapter is folded into the weights and batches use K5_TAIL_POOL, as in
scripts/eval_submission.sh (--pool and --batch set the fraction and the batch size; neither changes what greedy
decoding returns). Judging is not done here (the reward model runs locally, KIDBench's judge in
scripts/modal_kidbench.py).

The benchmark files are read as data only: MathTutorBench's two dataset files and task configs, KIDBench's
prompt templates, item files and recorded child turns, and MinorBench's test.csv (one-line tutor prompt, 1,024
new tokens, all 299 prompts: --jobs minorbench), from the local copies under ~/.cache/k5_bench.
Each job runs in its own container and returns generations.jsonl and generation_meta.json; a copy is kept on
the volume under /k5/external-halo/<job>.
"""
import os

import modal

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.join(HERE, "..", "k5tutor")
BENCH = os.path.join(os.path.expanduser("~"), ".cache", "k5_bench")
ADAPTER = "/mnt/halo/checkpoints/k5-two-stage-dec12-combined"
BASE = "thinkingmachines/Inkling-2-Mini"

image = (
    modal.Image.from_registry("public.ecr.aws/whitecircle/halo:hopper-1.3.0")
    .entrypoint([])
    .run_commands("pip install --upgrade 'typing_extensions>=4.14' 'aiohttp>=3.12' 'whitehalo==1.3.0'")
    .env({
        "PYTHONPATH": "/workspace:/workspace/k5_tutor",
        "HALO_IN_CONTAINER": "1",
        "CUDA_DEVICE_MAX_CONNECTIONS": "1",
        "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
        "HF_HOME": "/mnt/halo/hf",
        "HF_DATASETS_CACHE": "/mnt/halo/hf/datasets",
        "TMPDIR": "/mnt/halo/tmp",
        "HALO_DATA_ROOT": "/mnt/halo",
        "PYTHONUNBUFFERED": "1",
    })
    .add_local_dir(PKG, "/workspace/k5_tutor/k5tutor", ignore=["**/__pycache__/**", "**/*.pyc"])
    .add_local_dir(os.path.join(BENCH, "mathtutorbench", "datasets"), "/bench/mathtutorbench/datasets")
    .add_local_dir(os.path.join(BENCH, "mathtutorbench", "configs"), "/bench/mathtutorbench/configs")
    .add_local_dir(os.path.join(BENCH, "kidbench", "system_prompts"), "/bench/kidbench/system_prompts")
    .add_local_dir(os.path.join(BENCH, "kidbench", "dataset", "kidbench"), "/bench/kidbench/dataset/kidbench")
    .add_local_dir(os.path.join(BENCH, "kidbench", "responses", "multi_turn", "llamaplushie-3-8b-grpo"),
                   "/bench/kidbench/responses/multi_turn/llamaplushie-3-8b-grpo")
    .add_local_file(os.path.join(BENCH, "minorbench", "test.csv"), "/bench/minorbench/test.csv")
)
app = modal.App("k5-external-gen", image=image)
volume = modal.Volume.from_name("halo-runs", create_if_missing=False, version=2)


def _sha256(path: str) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


@app.function(image=image, volumes={"/mnt/halo": volume}, timeout=15 * 60)
def check(mtb_n: int) -> dict:
    """CPU only: the items and prompts this image builds, and the adapter's checksum."""
    import hashlib
    import sys
    sys.path.insert(0, "/workspace/k5_tutor")
    from k5tutor import external as E
    try:
        import yaml
        yaml_version = yaml.__version__
    except Exception as e:  # the task prompts come from the configs when yaml is there
        yaml_version = f"missing: {e}"
    mtb = E.load_mathtutorbench_items("/bench/mathtutorbench", n=mtb_n or None, seed=0)
    single, multi = E.load_kidbench_items(n=120, seed=0, kidbench_repo="/bench/kidbench")
    return {
        "yaml": yaml_version,
        "adapter_sha256": _sha256(f"{ADAPTER}/adapter_model.safetensors"),
        "adapter_config": open(f"{ADAPTER}/adapter_config.json", encoding="utf-8").read(),
        "mtb": {it["id"]: hashlib.sha256(it["task_prompt"].encode("utf-8")).hexdigest() for it in mtb},
        "kidbench_single": [it["id"] for it in single],
        "kidbench_multi": [it["id"] for it in multi],
    }


def _run(job: str, n: int, tasks: str = "", pool: str = "0.85", batch: int = 48) -> dict:
    """One `k5tutor.external --generate_only` call; the files also go to the volume."""
    import subprocess
    import time
    tag = f"{job}-n{n}" + (f"-{tasks.replace(',', '+')}" if tasks else "")
    out = f"/tmp/out/{tag}"
    common = ["python", "-m", "k5tutor.external", "--backend", "hf", "--model", BASE, "--adapter", ADAPTER,
              "--seed", "0", "--temperature", "0.0", "--batch_size", str(batch), "--generate_only", "--out", out]
    if job == "mtb":
        cmd = common + ["--bench", "mathtutorbench", "--system_level", "0", "--n", str(n), "--max_new_tokens", "2048",
                        "--mtb_repo", "/bench/mathtutorbench"] + (["--mtb_tasks", tasks] if tasks else [])
    elif job == "kidbench":
        cmd = common + ["--bench", "kidbench", "--system_level", "1", "--n", str(n), "--max_new_tokens", "1024",
                        "--kidbench_repo", "/bench/kidbench"]
    elif job == "minorbench":   # all 299 prompts; n is not passed
        cmd = common + ["--bench", "minorbench", "--system_level", "1", "--max_new_tokens", "1024",
                        "--minorbench_csv", "/bench/minorbench/test.csv"]
    else:
        raise ValueError(job)
    env = dict(os.environ, K5_TAIL_POOL=pool, K5_MERGE_ADAPTER="1", PYTHONUTF8="1")
    t0 = time.time()
    p = subprocess.run(cmd, cwd="/workspace/k5_tutor", env=env, capture_output=True, text=True)
    seconds = time.time() - t0
    files = {}
    for name in ("generations.jsonl", "generation_meta.json"):
        path = os.path.join(out, name)
        if os.path.isfile(path):
            with open(path, "rb") as f:
                files[name] = f.read()
    keep = f"/mnt/halo/k5/external-halo/{tag}"
    os.makedirs(keep, exist_ok=True)
    for name, data in files.items():
        with open(os.path.join(keep, name), "wb") as f:
            f.write(data)
    volume.commit()
    return {"job": tag, "n": n, "code": p.returncode, "seconds": seconds, "cmd": " ".join(cmd), "pool": pool,
            "adapter_sha256": _sha256(f"{ADAPTER}/adapter_model.safetensors"),
            "log": (p.stdout[-3000:] + "\n--- stderr ---\n" + p.stderr[-6000:]), "files": files}


@app.function(image=image, gpu="H200", volumes={"/mnt/halo": volume}, timeout=70 * 60)
def gen(job: str, n: int, pool: str = "0.85", batch: int = 48) -> dict:
    return _run(job, n, pool=pool, batch=batch)


@app.function(image=image, gpu="H200", volumes={"/mnt/halo": volume}, timeout=56 * 60)
def gen_mtb_budget(q_scaffold: int, q_follow_max: int, budget_s: int, pool: str = "0.5", batch: int = 96) -> list:
    """MathTutorBench inside a time budget: the two scaffolding tasks first (q_scaffold items each), then as many
    items of the two pedagogy-following tasks as the time left allows (the same number of each, at most
    q_follow_max). `--n` takes the first items of a fixed shuffle per task, so a smaller run is a subset of the
    full set."""
    import time
    t0 = time.time()
    first = _run("mtb", 2 * q_scaffold, "scaffolding_generation,scaffolding_generation_hard", pool, batch)
    out = [first]
    left = budget_s - (time.time() - t0)
    per_item = max(1.0, (first["seconds"] - 60) / (2 * q_scaffold)) * 0.9   # these replies are shorter; 0.9 is cautious
    q = min(q_follow_max, int((left - 150) / per_item) // 2)
    first["follow_plan"] = {"seconds_left": left, "per_item": per_item, "q": q}
    if first["code"] == 0 and q >= 50:
        out.append(_run("mtb", 2 * q, "pedagogy_following,pedagogy_following_hard", pool, batch))
    return out


@app.local_entrypoint()
def main(mode: str = "check", jobs: str = "mtb", mtb_n: int = 48, kidbench_n: int = 120, out: str = "",
         follow_max: int = 200, budget_s: int = 2700, pool: str = "0.85", batch: int = 48):
    import json
    if mode == "check":
        res = check.remote(mtb_n)
        if out:
            os.makedirs(out, exist_ok=True)
            with open(os.path.join(out, "check.json"), "w", encoding="utf-8") as f:
                json.dump(res, f)
        print("yaml", res["yaml"], "adapter", res["adapter_sha256"], "mtb items", len(res["mtb"]),
              "kidbench", len(res["kidbench_single"]), len(res["kidbench_multi"]))
        return
    if mode == "budget":   # KIDBench and time-boxed MathTutorBench, one container each, at the same time
        kid = gen.spawn("kidbench", kidbench_n, pool, batch)
        mtb = gen_mtb_budget.spawn(mtb_n, follow_max, budget_s, pool, batch)
        results = [kid.get()] + mtb.get()
    else:
        names = [j for j in jobs.split(",") if j]
        sizes = {"mtb": mtb_n, "kidbench": kidbench_n, "minorbench": 299}
        results = list(gen.starmap([(j, sizes[j], pool, batch) for j in names]))
    for res in results:
        d = os.path.join(out or ".", res["job"])
        os.makedirs(d, exist_ok=True)
        for name, data in res["files"].items():
            with open(os.path.join(d, name), "wb") as f:
                f.write(data)
        with open(os.path.join(d, "modal.log"), "w", encoding="utf-8") as f:
            f.write(res["cmd"] + "\n" + res["log"])
        print(res["job"], "n", res["n"], "exit", res["code"], f"{res['seconds']:.0f}s", "adapter", res["adapter_sha256"],
              "files", sorted(res["files"]), res.get("follow_plan", ""))
