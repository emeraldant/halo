#!/usr/bin/env bash
# Dec 3/4: round 3 (teacher-prompt self-play, strict-filtered, anxious and register contexts added): train, the
# five-context eval at both prompt levels and the general check. Then the same owed checks for round 2, whose
# training and level-1 eval are already on the volume, so the two rounds can be compared on general ability.
# Every step skips itself when its result exists, so a preempted container picks up where it stopped.
set -uo pipefail
cd /workspace
ARM=gates_r64_r3 TAG=dec4a bash k5_tutor/scripts/train_arm.sh
echo "R3_EXIT $?"
ARM=gates_r64_r2 TAG=dec3a bash k5_tutor/scripts/train_arm.sh
echo "R2_EXIT $?"
echo "NIGHT5_DONE $(date -u +%H:%M:%S)"
