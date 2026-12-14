# Base-model rollouts through Tinker's OpenAI-compatible endpoint. Needs K5_API_KEY in the environment.
#   powershell -File scripts\tinker_rollouts.ps1 -N 1000 -Samples 2
# Tinker hosts the base model only, so this is for data and baselines. Training for the competition runs in Halo.
param([int]$N = 1000, [int]$Samples = 2, [string]$Effort = "none", [string]$Out = "runs\selfplay_dec3")
$ErrorActionPreference = "Continue"
Set-Location (Join-Path $PSScriptRoot "..")
$env:PYTHONIOENCODING = "utf-8"
$url = "https://tinker.thinkingmachines.dev/services/tinker-prod/oai/api/v1"
$model = "thinkingmachines/Inkling-2-Mini:peft:65536:free"
$py = "..\.venv\Scripts\python.exe"
foreach ($level in 3, 1) {
    $sw = [Diagnostics.Stopwatch]::StartNew()
    & $py -m k5tutor.selfplay rollout --backend openai --base_url $url --model $model --level $level --n $N --samples $Samples `
        --reasoning_effort $Effort --max_new_tokens 1024 --concurrency 16 --out "$Out\base_L$level" 2>&1 | Out-File -Append -Encoding utf8 "$Out\rollout_L$level.log"
    "L$level done in $([int]$sw.Elapsed.TotalSeconds)s, exit $LASTEXITCODE" | Out-File -Append -Encoding utf8 "$Out\rollout_L$level.log"
}
"ALL DONE" | Out-File -Encoding utf8 "$Out\DONE.txt"
