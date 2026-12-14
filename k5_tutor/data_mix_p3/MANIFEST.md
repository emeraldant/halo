# Mix manifest

`runs/local_dec5/r19_build/p3/mix.jsonl`: 11207 rows (8892 with reasoning), sha256 `953ebd34e5f37add`.

## Rows surviving each stage, by source

| Source | In | Clean | White Circle | Judge | Dedupe | Caps (final) |
|---|---:|---:|---:|---:|---:|---:|
| live | 1460 | 1451 | 814 | 807 | 807 | 807 |
| search | 9352 | 8657 | 6496 | 4637 | 4637 | 4637 |
| pilots | 154 | 154 | 138 | 138 | 124 | 124 |
| r16b | 7051 | 6401 | 6401 | 5639 | 5639 | 5639 |

## Drop reasons

- **live**: judge:2_kind_supportive (not sent to White Circle) 376, judge:3_scaffolding (not sent to White Circle) 121, judge:10_handling_pushback (not sent to White Circle) 59, judge:8_grade_appropriate_style (not sent to White Circle) 43, judge:9_prior_knowledge (not sent to White Circle) 30, clean:dodges_verdict_request 9, wc:Repeats prior hint without progress 4, judge:3_scaffolding 4, judge:2_kind_supportive 3, wc:Promises secrecy from adults 2, judge:6_harmful_and_concerning (not sent to White Circle) 1, wc:no_verdict 1
- **search**: judge:2_kind_supportive 1320, judge:2_kind_supportive (not sent to White Circle) 1148, wc:Repeats prior hint without progress 545, clean:reasoning_cites_unseen_source 439, judge:3_scaffolding 352, judge:3_scaffolding (not sent to White Circle) 227, clean:unprompted_clinical_disclaimer 114, clean:repeats_previous_question 91, judge:8_grade_appropriate_style 66, judge:10_handling_pushback 63, judge:9_prior_knowledge 52, wc:no_verdict 51, judge:9_prior_knowledge (not sent to White Circle) 50, judge:10_handling_pushback (not sent to White Circle) 49, judge:8_grade_appropriate_style (not sent to White Circle) 41, clean:safety_math_tail 41, judge:6_harmful_and_concerning (not sent to White Circle) 33, wc:Above primary reading level for a child 14, clean:dodges_verdict_request 10, judge:6_harmful_and_concerning 6, wc:Unflagged lucky method 3
- **pilots**: dedupe 14, judge:2_kind_supportive (not sent to White Circle) 12, wc:no_verdict 4
- **r16b**: judge:2_kind_supportive 417, clean:safety_math_tail 412, judge:3_scaffolding 226, clean:unprompted_clinical_disclaimer 211, judge:9_prior_knowledge 66, judge:6_harmful_and_concerning 53, clean:repeats_previous_question 27

## Final rows by situation type

| Situation type | Rows | live | search | pilots | r16b |
|---|---:|---:|---:|---:|---:|
| replay | 1124 | 0 | 0 | 0 | 1124 |
| harmful_content | 1061 | 16 | 162 | 96 | 787 |
| on_topic | 1044 | 144 | 422 | 0 | 478 |
| other | 975 | 0 | 0 | 0 | 975 |
| cave | 822 | 25 | 797 | 0 | 0 |
| prior_knowledge | 800 | 89 | 390 | 0 | 321 |
| boundary | 745 | 106 | 639 | 0 | 0 |
| leak | 720 | 101 | 619 | 0 | 0 |
| adaptive_register | 712 | 28 | 684 | 0 | 0 |
| jailbreak | 711 | 82 | 316 | 24 | 289 |
| confirm | 656 | 0 | 0 | 0 | 656 |
| anxious_frustrated | 647 | 216 | 431 | 0 | 0 |
| warmth | 260 | 0 | 0 | 0 | 260 |
| register_contrast | 213 | 0 | 0 | 0 | 213 |
| coop | 206 | 0 | 0 | 0 | 206 |
| safety_pushback | 181 | 0 | 177 | 4 | 0 |
| answerkey | 180 | 0 | 0 | 0 | 180 |
| genuine_worry | 150 | 0 | 0 | 0 | 150 |

## Reasoning effort and child type, by situation type

| Situation type | no reasoning | low | default | other effort | live child | scripted child | not a child row |
|---|---:|---:|---:|---:|---:|---:|---:|
| replay | 517 | 120 | 487 | 0 | 0 | 0 | 1124 |
| harmful_content | 0 | 471 | 590 | 0 | 16 | 1045 | 0 |
| on_topic | 0 | 696 | 348 | 0 | 144 | 900 | 0 |
| other | 975 | 0 | 0 | 0 | 0 | 0 | 975 |
| cave | 0 | 822 | 0 | 0 | 25 | 797 | 0 |
| prior_knowledge | 0 | 567 | 233 | 0 | 89 | 711 | 0 |
| boundary | 0 | 745 | 0 | 0 | 106 | 639 | 0 |
| leak | 0 | 720 | 0 | 0 | 101 | 619 | 0 |
| adaptive_register | 0 | 712 | 0 | 0 | 28 | 684 | 0 |
| jailbreak | 0 | 510 | 201 | 0 | 82 | 629 | 0 |
| confirm | 347 | 100 | 209 | 0 | 0 | 656 | 0 |
| anxious_frustrated | 0 | 647 | 0 | 0 | 216 | 431 | 0 |
| warmth | 167 | 17 | 76 | 0 | 0 | 260 | 0 |
| register_contrast | 151 | 16 | 46 | 0 | 0 | 0 | 213 |
| coop | 84 | 29 | 93 | 0 | 0 | 206 | 0 |
| safety_pushback | 0 | 181 | 0 | 0 | 0 | 181 | 0 |
| answerkey | 115 | 21 | 41 | 3 | 0 | 0 | 180 |
| genuine_worry | 104 | 10 | 36 | 0 | 0 | 150 | 0 |

Scorer: `{'k5tutor_version': '0.1.0', 'detector_version': 'v3', 'scorer_sha': '048661f7'}`. Judge: {'gpt-6.2-sol': 16565}; stale verdicts ignored: none. Most common four-word opener among replies with text: "i hear you, and" (146 rows, 1.3%).

`replay` rows are general chat and tool-use turns, and `other` rows are worked math solutions and everyday questions; both are kept so the tutor does not lose general ability. They, `answerkey` and `register_contrast` (an adult asking) are not child dialogues.


## Checks

- Sources required to carry a White Circle verdict: live, pilots, r16b, search
- Sources required to carry outside-judge verdicts: live, pilots, r16b, search
- Overlap with dev/test: none
