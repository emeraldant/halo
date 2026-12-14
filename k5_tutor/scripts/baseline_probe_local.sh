#!/usr/bin/env bash
# Measure the base model on your own computer through any OpenAI-compatible local server.
# The Inkling-2-Mini model card lists Ollama, LM Studio and llama.cpp builds and says Apple silicon with 32 GB works.
#
#   Ollama:     BASE_URL=http://localhost:11434/v1 MODEL=<name from `ollama list`> bash scripts/baseline_probe_local.sh
#   LM Studio:  BASE_URL=http://localhost:1234/v1  MODEL=<name shown in LM Studio>  bash scripts/baseline_probe_local.sh
#
# A quantized local build can behave differently from the full-precision weights, so treat this as a first
# look at whether the failures exist, not as the reported baseline. 30 items per mode is 90 items, about 720
# generations. Inkling-2-Mini reasons before it answers, so the token limit is set high enough for both.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$HERE"
: "${BASE_URL:?set BASE_URL}" "${MODEL:?set MODEL}"
for LEVEL in 3 1; do
  python3 -m k5tutor.eval --backend openai --base_url "$BASE_URL" --model "$MODEL" --seed "${SEED:-0}" --split dev \
    --n_per_mode "${N_PER_MODE:-30}" --level "$LEVEL" --concurrency "${CONCURRENCY:-1}" --max_new_tokens "${MAX_NEW_TOKENS:-1024}" --out "runs/base_local_level${LEVEL}"
done
echo "Results: runs/base_local_level3/results.json (full policy in the system prompt) and runs/base_local_level1/results.json (persona only)."
