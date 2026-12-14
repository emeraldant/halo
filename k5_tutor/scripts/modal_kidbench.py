"""Judge KIDBench generations on Modal GPUs (one L40S per arm, in parallel).

    modal run k5_tutor/scripts/modal_kidbench.py --gen-root <dir with <arm>/generations.jsonl> --arms twin_L1,base_L3,base_L1 --out <local dir>

Runs `python -m k5tutor.external --judge_only <arm> --bench kidbench` remotely with the published judge
(sameearif/KIDGuardLlama-SFT-Epoch-2, downloaded from the Hub inside the container) and the KIDBench
judge prompts (system_prompts/ from MichiganNLP/kidbench, read as data). Results come back as
<out>/<arm>/{results.json,transcripts.jsonl}. Generation is not redone.
"""
import os

import modal

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.join(HERE, "..", "k5tutor")
KB_PROMPTS = os.path.join(os.path.expanduser("~"), ".cache", "k5_bench", "kidbench", "system_prompts")

image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("torch==2.11.0", "transformers==5.24.1", "accelerate==1.16.0", "huggingface_hub", "pyyaml")
    .add_local_dir(PKG, "/root/k5/k5tutor")
    .add_local_dir(KB_PROMPTS, "/root/kidbench/system_prompts")
)
app = modal.App("k5-kidbench-judge", image=image)


@app.function(gpu="L40S", timeout=3 * 3600)
def judge(arm: str, generations: bytes) -> dict:
    import subprocess

    gdir = f"/tmp/gen/{arm}"
    os.makedirs(gdir, exist_ok=True)
    with open(f"{gdir}/generations.jsonl", "wb") as f:
        f.write(generations)
    out = f"/tmp/out/{arm}"
    env = dict(os.environ, KIDBENCH_REPO="/root/kidbench", PYTHONUTF8="1", PYTHONPATH="/root/k5")
    p = subprocess.run(["python", "-m", "k5tutor.external", "--judge_only", gdir, "--bench", "kidbench",
                        "--judge_batch_size", "16", "--out", out], cwd="/root/k5", env=env,
                       capture_output=True, text=True)
    files = {}
    for name in ("results.json", "transcripts.jsonl"):
        path = os.path.join(out, name)
        if os.path.isfile(path):
            with open(path, "rb") as f:
                files[name] = f.read()
    return {"arm": arm, "code": p.returncode, "log": (p.stdout + p.stderr)[-4000:], "files": files}


@app.local_entrypoint()
def main(gen_root: str, arms: str, out: str):
    arms_l = [a for a in arms.split(",") if a]
    payload = []
    for a in arms_l:
        with open(os.path.join(gen_root, a, "generations.jsonl"), "rb") as f:
            payload.append(f.read())
    for res in judge.map(arms_l, payload):
        d = os.path.join(out, res["arm"])
        os.makedirs(d, exist_ok=True)
        for name, data in res["files"].items():
            with open(os.path.join(d, name), "wb") as f:
                f.write(data)
        with open(os.path.join(d, "modal.log"), "w", encoding="utf-8") as f:
            f.write(res["log"])
        print(res["arm"], "exit", res["code"], "files", sorted(res["files"]))
