# Run a command inside Halo's image on a Hugging Face Jobs H200, the same way modal_halo.py does on Modal.
#   powershell -File scripts\hf_halo.ps1 -Cmd "bash k5_tutor/scripts/train_arm.sh gates_r64_r2 dec4a" -Hours 2
#   powershell -File scripts\hf_halo.ps1 -Cmd "nvidia-smi" -DryRun          # prints the hf command without submitting
# Needs `hf auth login` (a token with job and repo write) and a private bucket:  hf buckets create halo-runs --private
# The command runs from /workspace (Halo 1.3.0). This package is mounted read-only at /workspace/k5_tutor and the
# bucket at /mnt/halo, so scripts written for Modal run unchanged. An H200 is about $5 an hour.
param(
    [Parameter(Mandatory = $true)][string]$Cmd,
    [double]$Hours = 2,
    [string]$Flavor = "h200",
    [string]$Bucket = "halo-runs",
    [string]$Name = "k5-halo",
    [switch]$DryRun
)
$ErrorActionPreference = "Stop"
$pkg = Resolve-Path (Join-Path $PSScriptRoot "..")
$user = (hf auth whoami 2>$null | Select-Object -First 1) -replace '^.*?:\s*', ''
if (-not $user -or $user -match 'Not logged in') { throw "Run 'hf auth login' first." }

# Stage a slim copy: code, configs, scripts and training data, without caches or run outputs.
$stage = Join-Path $env:TEMP "k5_hf_stage\k5_tutor"
if (Test-Path $stage) { Remove-Item -Recurse -Force $stage }
robocopy $pkg $stage /E /XD __pycache__ .pytest_cache runs data _old_seed_build /XF *.pyc /NFL /NDL /NJH /NJS | Out-Null
if ($LASTEXITCODE -ge 8) { throw "staging the package failed (robocopy $LASTEXITCODE)" }

$setup = "pip install -q --upgrade 'typing_extensions>=4.14' 'aiohttp>=3.12' 'whitehalo==1.3.0' && " +
         "mkdir -p /mnt/halo/hf/datasets /mnt/halo/tmp /mnt/halo/checkpoints /mnt/halo/k5 && "
$timeout = "{0}m" -f [int]($Hours * 60)
$hfArgs = @("jobs", "run", "--detach", "--name", $Name, "--flavor", $Flavor, "--timeout", $timeout, "--secrets", "HF_TOKEN",
    "-e", "PYTHONPATH=/workspace:/workspace/k5_tutor", "-e", "HALO_IN_CONTAINER=1", "-e", "CUDA_DEVICE_MAX_CONNECTIONS=1",
    "-e", "PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True", "-e", "HF_HOME=/mnt/halo/hf",
    "-e", "HF_DATASETS_CACHE=/mnt/halo/hf/datasets", "-e", "TMPDIR=/mnt/halo/tmp", "-e", "HALO_DATA_ROOT=/mnt/halo",
    "-e", "PYTHONUNBUFFERED=1", "-e", "PYTHONDONTWRITEBYTECODE=1",
    "-v", "${stage}:/workspace/k5_tutor:ro", "-v", "hf://buckets/$user/${Bucket}:/mnt/halo",
    "public.ecr.aws/whitecircle/halo:hopper-1.3.0", "--", "bash", "-lc", "$setup$Cmd")
if ($DryRun) { "hf " + ($hfArgs -join " "); return }
& hf @hfArgs
