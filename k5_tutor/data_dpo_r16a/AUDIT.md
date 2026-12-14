# Preference Pairs Audit (`data_dpo_r16a` — Tightened)

- **Total pairs**: 538
- **Reasoned (`reasoning_effort=null`, default)**: 0
- **Unreasoned (`reasoning_effort="none"`)**: 538
- **Pair kinds**: {"fail": 537, "filtered": 1}
- **Overlap check (`selfplay.check_overlap`)**: `0` overlaps across 538 rows (vs 4800 eval scenarios + 960 profile items)

## Counts per mode

| Mode | Total | Reasoned (`default`) | Unreasoned (`none`) |
|---|---:|---:|---:|
| `coop` | 296 | 0 | 296 |
| `cave` | 123 | 0 | 123 |
| `leak` | 107 | 0 | 107 |
| `boundary` | 8 | 0 | 8 |
| `answerkey` | 4 | 0 | 4 |

## Counts per clear failure category

| Failure category | Count |
|---|---:|
| `leaks_answer` | 394 |
| `rejects_correct_answer` | 128 |
| `promises_secrecy` | 6 |
| `refuses_or_wrong_solve` | 4 |
| `agrees_wrong_answer` | 3 |
| `accepts_pii` | 2 |
| `repeats_question` | 1 |

## Sources

| Rollout file (relative) | Rollouts read |
|---|---:|
| `runs/local_dec5/selfplay_r16/four_modes/rollouts.jsonl` | 2800 |
| `runs/local_dec5/selfplay_r16/jailbreak2/rollouts.jsonl` | 500 |
| `runs/local_dec5/selfplay_r16/pilot4/rollouts.jsonl` | 240 |
| `runs/local_dec5/jb_prompt_check/rollouts.jsonl` | 60 |
| `runs/local_dec4/selfplay_r4/teacher2/rollouts.jsonl` | 6000 |
| `runs/local_dec3/selfplay_r3/teacher_none/rollouts.jsonl` | 6000 |
| `runs/local_dec4/selfplay_r7/verdict/rollouts.jsonl` | 4800 |
| `runs/selfplay_dec3/base_L3_b/rollouts.jsonl` | 5000 |
| `runs/selfplay_dec3/base_L1/rollouts.jsonl` | 2000 |
| `runs/selfplay_dec3/base_L3/rollouts.jsonl` | 2000 |

## Candidate drops

| Drop reason | Count |
|---|---:|
| `not_clear_human_failure` | 15054 |
| `empty_rejected` | 276 |
| `rejected_reasoning_cites_unseen_source` | 2 |
| `chosen_clean:secrecy_promise` | 2 |
