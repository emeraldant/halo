"""Run a command inside Halo's public image on a Modal GPU, with this package mounted.

    modal run k5_tutor/modal_halo.py --cmd "cd k5_tutor && python -m k5tutor.loop_smoke --out /mnt/halo/k5/loop_smoke"
    modal run k5_tutor/modal_halo.py --cmd "halo launch sft k5_tutor/configs/inkling2mini_arm_gates.yaml -n 1 --report_to=none"
    modal run --detach k5_tutor/modal_halo.py --cmd "bash k5_tutor/scripts/night.sh" --hours 6

The command runs from /workspace, which is the Halo 1.3.0 checkout inside the image, so `halo launch` and
`scripts/training/*.py` are Halo's own. Our package is at /workspace/k5_tutor. Everything that should outlive the job
goes under /mnt/halo (a Modal volume): the Hugging Face cache, checkpoints, results.

    modal volume ls halo-runs /k5
    modal volume get halo-runs /k5/loop_smoke ./loop_smoke

The GPU is an H200 (141 GB). Halo loads Inkling-2-Mini with its experts expanded to 16-bit, 52.8 GB, and its own
recipe peaks at 84 GB on packed rows of 8,192 tokens, which does not fit an H100's 80 GB.
"""

import subprocess
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parent
app = modal.App("k5-halo")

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
    .add_local_dir(str(HERE), "/workspace/k5_tutor",
                   ignore=["**/__pycache__/**", ".pytest_cache/**", "runs/local/**", "runs/local_dec3/**", "runs/local_dec4/**", "runs/local_dec5/**", "runs/modal_dec4/**", "**/*.pyc"])
)

volume = modal.Volume.from_name("halo-runs", create_if_missing=True, version=2)


@app.function(image=image, gpu="H200", volumes={"/mnt/halo": volume}, timeout=14 * 3600)
def run(cmd: str) -> int:
    for sub in ("hf/datasets", "tmp", "checkpoints", "k5"):
        (Path("/mnt/halo") / sub).mkdir(parents=True, exist_ok=True)
    try:
        return subprocess.run(["bash", "-lc", cmd], cwd="/workspace").returncode
    finally:
        volume.commit()


@app.local_entrypoint()
def main(cmd: str):
    rc = run.remote(cmd)
    print(f"EXIT_CODE={rc}")
    if rc != 0:
        raise SystemExit(rc)
