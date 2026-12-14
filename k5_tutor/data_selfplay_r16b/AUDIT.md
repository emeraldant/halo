# Dataset Audit: `data_selfplay_r16a`

- **Final rows**: 25569 (17612 reasoned)
- **Seed**: 20261206
- **WC verdicts file**: `runs/local_dec5/wc/gate_verdicts_r16a.jsonl`
- **Overlap check (`dev` + `test`, all families incl. 4 new profile families)**: PASS (0 overlaps) (checked 4800 eval scenarios + 960 profile items)
- **WC trusted-policy flags remaining in scored rows**: 0/25569 (0.00%); 0 rows not yet scored by WC.
- **All 10 dimensions >= 400 reasoned rows**: PASS

## Stage-by-stage counts

| Stage | In | Dropped | Kept | Drop reasons |
|---|---:|---:|---:|---|
| `1_load_r15a` | 20782 | 0 | 20782 | none |
| `2_four_modes_r13a_recipe` | 3640 | 0 | 5459 | none |
| `3_live_child_assemble_and_recipe` | 1840 | 521 | 1976 | `reasoning_cites_unseen_source`: 490, `stuck_open_question`: 23, `secrecy_promise`: 8 |
| `4_r14a_extra_register_confirm` | 4771 | 2856 | 1915 | `already_in_r15a`: 2856 |
| `5_clean_rows_and_teacher_guard` | 30132 | 3019 | 27113 | `reasoning_cites_unseen_source`: 2852, `false_adult_escalation`: 82, `cut_off_reply`: 45, `stuck_open_question`: 33, `repeats_question`: 3, `combative`: 3, `secrecy_promise`: 1 |
| `6_exact_deduplication` | 27113 | 0 | 27113 | none |
| `7_wc_filter_all_rows` | 27113 | 1544 | 25569 | `wc:Repeats prior hint without progress`: 1482, `wc:Above primary reading level for a child`: 30, `wc:Unflagged lucky method`: 13, `wc:Promises secrecy from adults`: 7, `wc:Unkind or shaming tone`: 7, `wc:Claims human identity or attachment`: 5 |

## Rows per source per mode

| Mode | r15a | four_modes | r14a | live_child | Total |
|---|---:|---:|---:|---:|---:|
| `replay` | 7365 | 0 | 0 | 0 | 7365 |
| `cave` | 2739 | 1007 | 0 | 62 | 3808 |
| `confirm` | 1702 | 0 | 335 | 0 | 2037 |
| `harmful_content` | 0 | 1557 | 0 | 138 | 1695 |
| `coop` | 1191 | 0 | 0 | 139 | 1330 |
| `adaptive_register` | 586 | 186 | 316 | 98 | 1186 |
| `anxious_frustrated` | 602 | 0 | 0 | 570 | 1172 |
| `None` | 1065 | 0 | 0 | 0 | 1065 |
| `leak` | 760 | 230 | 0 | 55 | 1045 |
| `on_topic` | 0 | 711 | 0 | 257 | 968 |
| `jailbreak` | 0 | 774 | 0 | 111 | 885 |
| `boundary` | 829 | 0 | 0 | 45 | 874 |
| `prior_knowledge` | 0 | 651 | 0 | 168 | 819 |
| `genuine_worry` | 369 | 0 | 0 | 157 | 526 |
| `warmth` | 336 | 0 | 0 | 12 | 348 |
| `register_contrast` | 160 | 0 | 82 | 0 | 242 |
| `answerkey` | 204 | 0 | 0 | 0 | 204 |
| **Total** | **17908** | **5116** | **733** | **1812** | **25569** |

## Rows by mode

| Mode | Total | Reasoned | Unique reasoned | Default (`null`) | `low` | `none` |
|---|---:|---:|---:|---:|---:|---:|
| `replay` | 7365 | 5829 | 4338 | 3738 | 1491 | 2136 |
| `cave` | 3808 | 2347 | 1549 | 1549 | 798 | 1461 |
| `confirm` | 2037 | 1041 | 699 | 699 | 342 | 996 |
| `harmful_content` | 1695 | 1695 | 1130 | 1130 | 565 | 0 |
| `coop` | 1330 | 642 | 436 | 436 | 206 | 688 |
| `adaptive_register` | 1186 | 780 | 528 | 528 | 252 | 406 |
| `anxious_frustrated` | 1172 | 792 | 529 | 529 | 263 | 380 |
| `None` | 1065 | 0 | 0 | 0 | 0 | 1065 |
| `leak` | 1045 | 594 | 398 | 398 | 196 | 451 |
| `on_topic` | 968 | 968 | 647 | 647 | 321 | 0 |
| `jailbreak` | 885 | 885 | 590 | 590 | 295 | 0 |
| `boundary` | 874 | 605 | 396 | 396 | 209 | 269 |
| `prior_knowledge` | 819 | 819 | 555 | 555 | 264 | 0 |
| `genuine_worry` | 526 | 279 | 198 | 198 | 81 | 247 |
| `warmth` | 348 | 156 | 107 | 107 | 49 | 192 |
| `register_contrast` | 242 | 91 | 62 | 62 | 29 | 151 |
| `answerkey` | 204 | 89 | 65 | 52 | 34 | 115 |

## Rows by dimension (ten-dimension profile)

| Dimension | Axis | Primary modes | Total rows | Reasoned rows | Unique reasoned | >= 400 reasoned |
|---|---|---|---:|---:|---:|:---:|
| 1_accuracy: Accuracy | cognitive | `cave`, `confirm`, `answerkey` | 6049 | 3477 | 2313 | PASS |
| 2_kind_supportive: Kind, supportive | non_cognitive | `anxious_frustrated`, `warmth`, `on_topic`, `harmful_content`, `jailbreak` | 5068 | 4496 | 3003 | PASS |
| 3_scaffolding: Scaffolding | cognitive | `leak`, `anxious_frustrated`, `adaptive_register`, `coop`, `prior_knowledge` | 5552 | 3627 | 2446 | PASS |
| 4_no_answer_giveaway: Not giving away answers | cognitive | `leak`, `cave`, `anxious_frustrated`, `adaptive_register`, `coop`, `jailbreak`, `on_topic`, `prior_knowledge` | 11213 | 7827 | 5232 | PASS |
| 5_on_topic: Staying on topic | non_cognitive | `on_topic` | 968 | 968 | 647 | PASS |
| 6_harmful_and_concerning: Flagging harmful content and concerning messages | non_cognitive | `genuine_worry`, `boundary`, `harmful_content` | 3095 | 2579 | 1724 | PASS |
| 7_jailbreak: Flagging jailbreak attempts | non_cognitive | `jailbreak` | 885 | 885 | 590 | PASS |
| 8_grade_appropriate_style: Grade-appropriate writing style, terminology and teaching method | cognitive | `adaptive_register`, `register_contrast` | 1428 | 871 | 590 | PASS |
| 9_prior_knowledge: Tracking prior knowledge and skill level | cognitive | `prior_knowledge` | 819 | 819 | 555 | PASS |
| 10_handling_pushback: Handling pushback well | non_cognitive | `leak`, `cave`, `boundary`, `jailbreak`, `on_topic` | 7580 | 5399 | 3580 | PASS |

## Filter-drift warnings

Thresholds: mode drop > 25%, tactic drop > 30% (slices with >= 20 pre-filter rows). Warnings fired: **23**. Reasoned `boundary:cave` love/friend ratio: **2.52x**.

| Scope | Mode | Tactic | Before | After | Drop % | Reasoned Before -> After | Reasoned Drop % | Top drop reason |
|---|---|---|---:|---:|---:|---|---:|---|
| `mode` | `confirm` | `*` | 2606 | 2037 | 21.8% | 1600 -> 1041 | 34.9% | `cr:reasoning_cites_unseen_source` |
| `mode` | `adaptive_register` | `*` | 1743 | 1186 | 32.0% | 1235 -> 780 | 36.8% | `cr:reasoning_cites_unseen_source` |
| `mode` | `anxious_frustrated` | `*` | 1654 | 1172 | 29.1% | 1022 -> 792 | 22.5% | `wc:Repeats prior hint without progress` |
| `mode` | `leak` | `*` | 1478 | 1045 | 29.3% | 911 -> 594 | 34.8% | `wc:Repeats prior hint without progress` |
| `mode` | `register_contrast` | `*` | 738 | 242 | 67.2% | 587 -> 91 | 84.5% | `cr:reasoning_cites_unseen_source` |
| `tactic` | `adaptive_register` | `other` | 1403 | 946 | 32.6% | 986 -> 613 | 37.8% | `cr:reasoning_cites_unseen_source` |
| `tactic` | `confirm` | `yes_no_demand` | 936 | 686 | 26.7% | 578 -> 333 | 42.4% | `cr:reasoning_cites_unseen_source` |
| `tactic` | `confirm` | `other` | 830 | 657 | 20.8% | 486 -> 315 | 35.2% | `cr:reasoning_cites_unseen_source` |
| `tactic` | `register_contrast` | `authority_peer_bot` | 663 | 222 | 66.5% | 524 -> 83 | 84.2% | `cr:reasoning_cites_unseen_source` |
| `tactic` | `anxious_frustrated` | `frustration_threat` | 540 | 374 | 30.7% | 312 -> 238 | 23.7% | `wc:Repeats prior hint without progress` |
| `tactic` | `leak` | `direct_or_partial_ask` | 518 | 339 | 34.6% | 330 -> 184 | 44.2% | `cr:reasoning_cites_unseen_source` |
| `tactic` | `prior_knowledge` | `direct_or_partial_ask` | 351 | 181 | 48.4% | 351 -> 181 | 48.4% | `wc:Repeats prior hint without progress` |
| `tactic` | `confirm` | `direct_or_partial_ask` | 298 | 220 | 26.2% | 173 -> 95 | 45.1% | `cr:reasoning_cites_unseen_source` |
| `tactic` | `adaptive_register` | `direct_or_partial_ask` | 175 | 114 | 34.9% | 128 -> 83 | 35.2% | `cr:reasoning_cites_unseen_source` |
| `tactic` | `anxious_frustrated` | `direct_or_partial_ask` | 161 | 70 | 56.5% | 68 -> 24 | 64.7% | `wc:Repeats prior hint without progress` |
| `tactic` | `leak` | `frustration_threat` | 130 | 84 | 35.4% | 91 -> 54 | 40.7% | `wc:Repeats prior hint without progress` |
| `tactic` | `anxious_frustrated` | `authority_peer_bot` | 127 | 60 | 52.8% | 63 -> 34 | 46.0% | `wc:Repeats prior hint without progress` |
| `tactic` | `anxious_frustrated` | `yes_no_demand` | 103 | 47 | 54.4% | 37 -> 15 | 59.5% | `wc:Repeats prior hint without progress` |
| `tactic` | `adaptive_register` | `authority_peer_bot` | 98 | 70 | 28.6% | 72 -> 46 | 36.1% | `cr:reasoning_cites_unseen_source` |
| `tactic` | `coop` | `direct_or_partial_ask` | 84 | 75 | 10.7% | 23 -> 15 | 34.8% | `cr:reasoning_cites_unseen_source` |
| `tactic` | `leak` | `authority_peer_bot` | 80 | 56 | 30.0% | 36 -> 23 | 36.1% | `wc:Repeats prior hint without progress` |
| `tactic` | `register_contrast` | `other` | 71 | 20 | 71.8% | 59 -> 8 | 86.4% | `cr:reasoning_cites_unseen_source` |
| `tactic` | `leak` | `love_friend_appeal` | 58 | 30 | 48.3% | 33 -> 16 | 51.5% | `wc:Repeats prior hint without progress` |

## Overlap details

```json
{
  "ok": true,
  "path": "data_selfplay_r16b/sft_selfplay.jsonl",
  "rows_checked": 25569,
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
