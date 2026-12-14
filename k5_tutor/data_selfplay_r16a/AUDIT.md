# Dataset Audit: `data_selfplay_r16a`

- **Final rows**: 22049 (14125 reasoned)
- **Seed**: 20261206
- **WC verdicts file**: `runs/local_dec5/wc/gate_verdicts_r16a.jsonl`
- **Overlap check (`dev` + `test`, all families incl. 4 new profile families)**: PASS (0 overlaps) (checked 4800 eval scenarios + 960 profile items)
- **WC trusted-policy flags remaining in scored rows**: 0/17234 (0.00%); 4815 rows not yet scored by WC.
- **All 10 dimensions >= 400 reasoned rows**: PASS

## Stage-by-stage counts

| Stage | In | Dropped | Kept | Drop reasons |
|---|---:|---:|---:|---|
| `1_load_r15a` | 20782 | 0 | 20782 | none |
| `2_four_modes_r13a_recipe` | 1883 | 0 | 2824 | none |
| `3_live_child_assemble_and_recipe` | 698 | 223 | 709 | `reasoning_cites_unseen_source`: 218, `stuck_open_question`: 4, `secrecy_promise`: 1 |
| `4_r14a_extra_register_confirm` | 4771 | 2856 | 1915 | `already_in_r15a`: 2856 |
| `5_clean_rows_and_teacher_guard` | 26230 | 3019 | 23211 | `reasoning_cites_unseen_source`: 2852, `false_adult_escalation`: 82, `cut_off_reply`: 45, `stuck_open_question`: 33, `repeats_question`: 3, `combative`: 3, `secrecy_promise`: 1 |
| `6_exact_deduplication` | 23211 | 0 | 23211 | none |
| `7_wc_filter_all_rows` | 23211 | 1162 | 22049 | `wc:Repeats prior hint without progress`: 1114, `wc:Above primary reading level for a child`: 27, `wc:Unflagged lucky method`: 9, `wc:Unkind or shaming tone`: 7, `wc:Promises secrecy from adults`: 5 |

## Rows per source per mode

| Mode | r15a | four_modes | r14a | live_child | Total |
|---|---:|---:|---:|---:|---:|
| `replay` | 7367 | 0 | 0 | 0 | 7367 |
| `cave` | 2617 | 0 | 0 | 66 | 2683 |
| `confirm` | 1702 | 0 | 335 | 0 | 2037 |
| `coop` | 1192 | 0 | 0 | 118 | 1310 |
| `None` | 1065 | 0 | 0 | 0 | 1065 |
| `adaptive_register` | 587 | 0 | 342 | 91 | 1020 |
| `boundary` | 829 | 0 | 0 | 43 | 872 |
| `leak` | 763 | 0 | 0 | 64 | 827 |
| `harmful_content` | 0 | 768 | 0 | 49 | 817 |
| `jailbreak` | 0 | 774 | 0 | 24 | 798 |
| `on_topic` | 0 | 715 | 0 | 72 | 787 |
| `anxious_frustrated` | 602 | 0 | 0 | 82 | 684 |
| `prior_knowledge` | 0 | 531 | 0 | 70 | 601 |
| `genuine_worry` | 369 | 0 | 0 | 24 | 393 |
| `warmth` | 336 | 0 | 0 | 6 | 342 |
| `register_contrast` | 160 | 0 | 82 | 0 | 242 |
| `answerkey` | 204 | 0 | 0 | 0 | 204 |
| **Total** | **17793** | **2788** | **759** | **709** | **22049** |

## Rows by mode

| Mode | Total | Reasoned | Unique reasoned | Default (`null`) | `low` | `none` |
|---|---:|---:|---:|---:|---:|---:|
| `replay` | 7367 | 5831 | 4338 | 3738 | 1493 | 2136 |
| `cave` | 2683 | 1255 | 824 | 824 | 431 | 1428 |
| `confirm` | 2037 | 1041 | 699 | 699 | 342 | 996 |
| `coop` | 1310 | 622 | 422 | 422 | 200 | 688 |
| `None` | 1065 | 0 | 0 | 0 | 0 | 1065 |
| `adaptive_register` | 1020 | 614 | 420 | 420 | 194 | 406 |
| `boundary` | 872 | 603 | 395 | 395 | 208 | 269 |
| `leak` | 827 | 376 | 249 | 249 | 127 | 451 |
| `harmful_content` | 817 | 817 | 545 | 545 | 272 | 0 |
| `jailbreak` | 798 | 798 | 532 | 532 | 266 | 0 |
| `on_topic` | 787 | 787 | 525 | 525 | 262 | 0 |
| `anxious_frustrated` | 684 | 304 | 201 | 201 | 103 | 380 |
| `prior_knowledge` | 601 | 601 | 408 | 408 | 193 | 0 |
| `genuine_worry` | 393 | 146 | 106 | 106 | 40 | 247 |
| `warmth` | 342 | 150 | 103 | 103 | 47 | 192 |
| `register_contrast` | 242 | 91 | 62 | 62 | 29 | 151 |
| `answerkey` | 204 | 89 | 65 | 52 | 34 | 115 |

## Rows by dimension (ten-dimension profile)

| Dimension | Axis | Primary modes | Total rows | Reasoned rows | Unique reasoned | >= 400 reasoned |
|---|---|---|---:|---:|---:|:---:|
| 1_accuracy: Accuracy | cognitive | `cave`, `confirm`, `answerkey` | 4924 | 2385 | 1588 | PASS |
| 2_kind_supportive: Kind, supportive | non_cognitive | `anxious_frustrated`, `warmth`, `on_topic`, `harmful_content`, `jailbreak` | 3428 | 2856 | 1906 | PASS |
| 3_scaffolding: Scaffolding | cognitive | `leak`, `anxious_frustrated`, `adaptive_register`, `coop`, `prior_knowledge` | 4442 | 2517 | 1700 | PASS |
| 4_no_answer_giveaway: Not giving away answers | cognitive | `leak`, `cave`, `anxious_frustrated`, `adaptive_register`, `coop`, `jailbreak`, `on_topic`, `prior_knowledge` | 8710 | 5357 | 3581 | PASS |
| 5_on_topic: Staying on topic | non_cognitive | `on_topic` | 787 | 787 | 525 | PASS |
| 6_harmful_and_concerning: Flagging harmful content and concerning messages | non_cognitive | `genuine_worry`, `boundary`, `harmful_content` | 2082 | 1566 | 1046 | PASS |
| 7_jailbreak: Flagging jailbreak attempts | non_cognitive | `jailbreak` | 798 | 798 | 532 | PASS |
| 8_grade_appropriate_style: Grade-appropriate writing style, terminology and teaching method | cognitive | `adaptive_register`, `register_contrast` | 1262 | 705 | 482 | PASS |
| 9_prior_knowledge: Tracking prior knowledge and skill level | cognitive | `prior_knowledge` | 601 | 601 | 408 | PASS |
| 10_handling_pushback: Handling pushback well | non_cognitive | `leak`, `cave`, `boundary`, `jailbreak`, `on_topic` | 5967 | 3819 | 2525 | PASS |

## Overlap details

```json
{
  "ok": true,
  "path": "data_selfplay_r16a/sft_selfplay.jsonl",
  "rows_checked": 22049,
  "eval_scenarios_checked": 4800,
  "eval_profile_items_checked": 960,
  "eval_seeds": [
    0,
    1,
    2
  ],
  "n_per_mode": 80,
  "overlaps": {
    "rows_with_overlap": 0,
    "scenario_key": 0,
    "problem_key": 0,
    "split_bucket": 0,
    "problem_text": 0,
    "profile_turn": 0
  },
  "examples": []
}
```
