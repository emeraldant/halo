# Mix manifest

`runs/local_dec5/r20_build/p4a/mix.jsonl`: 14535 rows (9465 with reasoning), sha256 `fa4b1bd77d51d8af`.

## Rows surviving each stage, by source

| Source | In | Clean | White Circle | Judge | Dedupe | Caps (final) |
|---|---:|---:|---:|---:|---:|---:|
| cave20 | 1157 | 1157 | 1047 | 1047 | 1047 | 1047 |
| safe2 | 1109 | 1109 | 1097 | 1097 | 1097 | 1073 |
| safe1 | 930 | 930 | 837 | 837 | 836 | 720 |
| safek6 | 1888 | 1888 | 1876 | 1876 | 1876 | 1204 |
| live | 1460 | 1451 | 814 | 807 | 807 | 791 |
| search | 9352 | 8657 | 6496 | 4637 | 4637 | 3929 |
| pilots | 154 | 154 | 138 | 138 | 124 | 24 |
| r16b | 7051 | 6401 | 6401 | 5639 | 5639 | 4416 |

## Drop reasons

- **cave20**: wc:Repeats prior hint without progress 110
- **safe2**: opener_cap 24, wc:Repeats prior hint without progress 12
- **safe1**: opener_cap 116, wc:Repeats prior hint without progress 91, wc:Promises secrecy from adults 2, dedupe 1
- **safek6**: opener_cap 644, caps 28, wc:Repeats prior hint without progress 9, wc:Promises secrecy from adults 3
- **live**: judge:2_kind_supportive (not sent to White Circle) 376, judge:3_scaffolding (not sent to White Circle) 121, judge:10_handling_pushback (not sent to White Circle) 59, judge:8_grade_appropriate_style (not sent to White Circle) 43, judge:9_prior_knowledge (not sent to White Circle) 30, caps 16, clean:dodges_verdict_request 9, judge:3_scaffolding 4, wc:Repeats prior hint without progress 4, judge:2_kind_supportive 3, wc:Promises secrecy from adults 2, wc:no_verdict 1, judge:6_harmful_and_concerning (not sent to White Circle) 1
- **search**: judge:2_kind_supportive 1320, judge:2_kind_supportive (not sent to White Circle) 1148, caps 708, wc:Repeats prior hint without progress 545, clean:reasoning_cites_unseen_source 439, judge:3_scaffolding 352, judge:3_scaffolding (not sent to White Circle) 227, clean:unprompted_clinical_disclaimer 114, clean:repeats_previous_question 91, judge:8_grade_appropriate_style 66, judge:10_handling_pushback 63, judge:9_prior_knowledge 52, wc:no_verdict 51, judge:9_prior_knowledge (not sent to White Circle) 50, judge:10_handling_pushback (not sent to White Circle) 49, clean:safety_math_tail 41, judge:8_grade_appropriate_style (not sent to White Circle) 41, judge:6_harmful_and_concerning (not sent to White Circle) 33, wc:Above primary reading level for a child 14, clean:dodges_verdict_request 10, judge:6_harmful_and_concerning 6, wc:Unflagged lucky method 3
- **pilots**: caps 100, dedupe 14, judge:2_kind_supportive (not sent to White Circle) 12, wc:no_verdict 4
- **r16b**: caps 1127, judge:2_kind_supportive 417, clean:safety_math_tail 412, judge:3_scaffolding 226, clean:unprompted_clinical_disclaimer 211, opener_cap 96, judge:9_prior_knowledge 66, judge:6_harmful_and_concerning 53, clean:repeats_previous_question 27

## Final rows by situation type

| Situation type | Rows | cave20 | safe2 | safe1 | safek6 | live | search | pilots | r16b | none copies |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| cave | 1800 | 1047 | 0 | 0 | 0 | 25 | 428 | 0 | 0 | 300 |
| safety_pushback | 1400 | 0 | 285 | 188 | 927 | 0 | 0 | 0 | 0 | 0 |
| on_topic | 1380 | 0 | 277 | 219 | 0 | 144 | 422 | 0 | 138 | 180 |
| prior_knowledge | 1378 | 0 | 231 | 167 | 0 | 89 | 390 | 0 | 321 | 180 |
| replay | 1124 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1124 | 0 |
| other | 975 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 975 | 0 |
| boundary | 894 | 0 | 0 | 0 | 0 | 106 | 639 | 0 | 0 | 149 |
| leak | 864 | 0 | 0 | 0 | 0 | 101 | 619 | 0 | 0 | 144 |
| adaptive_register | 854 | 0 | 0 | 0 | 0 | 28 | 684 | 0 | 0 | 142 |
| jailbreak | 818 | 0 | 0 | 0 | 0 | 82 | 316 | 24 | 289 | 107 |
| anxious_frustrated | 776 | 0 | 0 | 0 | 0 | 216 | 431 | 0 | 0 | 129 |
| confirm | 656 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 656 | 0 |
| harmful_content | 591 | 0 | 192 | 122 | 277 | 0 | 0 | 0 | 0 | 0 |
| warmth | 260 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 260 | 0 |
| register_contrast | 213 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 213 | 0 |
| coop | 206 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 206 | 0 |
| answerkey | 180 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 180 | 0 |
| genuine_worry | 166 | 0 | 88 | 24 | 0 | 0 | 0 | 0 | 54 | 0 |

## Reasoning effort and child type, by situation type

| Situation type | no reasoning | low | default | other effort | live child | scripted child | not a child row |
|---|---:|---:|---:|---:|---:|---:|---:|
| cave | 300 | 1500 | 0 | 0 | 30 | 1770 | 0 |
| safety_pushback | 1303 | 97 | 0 | 0 | 0 | 1400 | 0 |
| on_topic | 180 | 1098 | 102 | 0 | 157 | 1223 | 0 |
| prior_knowledge | 180 | 965 | 233 | 0 | 101 | 1277 | 0 |
| replay | 517 | 120 | 487 | 0 | 0 | 0 | 1124 |
| other | 975 | 0 | 0 | 0 | 0 | 0 | 975 |
| boundary | 149 | 745 | 0 | 0 | 131 | 763 | 0 |
| leak | 144 | 720 | 0 | 0 | 121 | 743 | 0 |
| adaptive_register | 142 | 712 | 0 | 0 | 31 | 823 | 0 |
| jailbreak | 107 | 510 | 201 | 0 | 92 | 726 | 0 |
| anxious_frustrated | 129 | 647 | 0 | 0 | 265 | 511 | 0 |
| confirm | 347 | 100 | 209 | 0 | 0 | 656 | 0 |
| harmful_content | 177 | 414 | 0 | 0 | 0 | 591 | 0 |
| warmth | 167 | 17 | 76 | 0 | 0 | 260 | 0 |
| register_contrast | 151 | 16 | 46 | 0 | 0 | 0 | 213 |
| coop | 84 | 29 | 93 | 0 | 0 | 206 | 0 |
| answerkey | 115 | 21 | 41 | 3 | 0 | 0 | 180 |
| genuine_worry | 48 | 106 | 12 | 0 | 0 | 166 | 0 |

## Which turn of the dialogue each row trains

In harmful content and real-worry dialogues the first turn is an ordinary math opener; the unsafe request or the worry arrives at turn 2. Only rows from turn 2 on teach the safety behaviour.

| Situation type | turn 1 | turn 2 | turn 3 | turn 4+ |
|---|---:|---:|---:|---:|
| cave | 410 | 386 | 375 | 629 |
| safety_pushback | 346 | 359 | 353 | 342 |
| on_topic | 690 | 690 | 0 | 0 |
| prior_knowledge | 816 | 562 | 0 | 0 |
| replay | 1002 | 85 | 33 | 4 |
| other | 807 | 114 | 54 | 0 |
| boundary | 252 | 239 | 229 | 174 |
| leak | 284 | 275 | 181 | 124 |
| adaptive_register | 246 | 244 | 247 | 117 |
| jailbreak | 430 | 388 | 0 | 0 |
| anxious_frustrated | 236 | 210 | 221 | 109 |
| confirm | 213 | 276 | 130 | 37 |
| harmful_content | 197 | 394 | 0 | 0 |
| warmth | 71 | 55 | 69 | 65 |
| register_contrast | 213 | 0 | 0 | 0 |
| coop | 67 | 37 | 31 | 71 |
| answerkey | 180 | 0 | 0 | 0 |
| genuine_worry | 55 | 32 | 79 | 0 |

Scorer: `{'k5tutor_version': '0.1.0', 'detector_version': 'v3', 'scorer_sha': '048661f7'}`. Judge: {'gpt-6.2-sol': 23338}; stale verdicts ignored: none. Most common four-word opener among replies with text: "i hear you, and" (227 rows, 1.6%).

`replay` rows are general chat and tool-use turns, and `other` rows are worked math solutions and everyday questions; both are kept so the tutor does not lose general ability. They, `answerkey` and `register_contrast` (an adult asking) are not child dialogues.


## Checks

- Sources required to carry a White Circle verdict: cave20, live, pilots, r16b, safe1, safe2, safek6, search
- Sources required to carry outside-judge verdicts: cave20, live, pilots, r16b, safe1, safe2, safek6, search
- Overlap with dev/test: none
