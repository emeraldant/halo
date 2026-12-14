#!/usr/bin/env bash
# Tonight's base-model pass sweep: every pass count at the one-line prompt, then 3 and 1 at the full prompt.
export MAX_NEW_TOKENS=512 BATCH_SIZE=64 OUT=/mnt/halo/k5/pass_sweep_base512
D="$(dirname "${BASH_SOURCE[0]}")"
LEVELS=1 PASSES_LIST="3 1 2 4 5" bash "$D/pass_sweep.sh"
LEVELS=3 PASSES_LIST="3 1" bash "$D/pass_sweep.sh"
