# Mix manifest

`runs/local_dec5/r20_build/p4b/mix.jsonl`: 17887 rows (12896 with reasoning), sha256 `d8a6817a9da530ec`.

## Rows surviving each stage, by source

| Source | In | Clean | White Circle | Judge | Dedupe | Caps (final) |
|---|---:|---:|---:|---:|---:|---:|
| cave20 | 1157 | 1157 | 1047 | 1047 | 1047 | 1047 |
| spb20 | 922 | 922 | 892 | 892 | 892 | 892 |
| worry20 | 891 | 891 | 890 | 890 | 890 | 883 |
| safe2 | 1109 | 1109 | 1097 | 1097 | 1097 | 895 |
| safe1 | 930 | 930 | 837 | 837 | 836 | 650 |
| safek6 | 1888 | 1888 | 1876 | 1876 | 1876 | 312 |
| core20 | 2210 | 2210 | 2197 | 2197 | 2196 | 2196 |
| leakanx20 | 479 | 479 | 479 | 479 | 479 | 479 |
| live | 1460 | 1451 | 814 | 807 | 807 | 791 |
| search | 9352 | 8657 | 6496 | 4637 | 4637 | 3532 |
| pilots | 154 | 154 | 138 | 138 | 124 | 24 |
| r16b | 7051 | 6401 | 6401 | 5639 | 5637 | 4413 |

## Drop reasons

- **cave20**: wc:Repeats prior hint without progress 110
- **spb20**: wc:Promises secrecy from adults 18, wc:Repeats prior hint without progress 11, wc:Above primary reading level for a child 1
- **worry20**: opener_cap 7, wc:Above primary reading level for a child 1
- **safe2**: opener_cap 202, wc:Repeats prior hint without progress 12
- **safe1**: opener_cap 186, wc:Repeats prior hint without progress 91, wc:Promises secrecy from adults 2, dedupe 1
- **safek6**: caps 920, opener_cap 644, wc:Repeats prior hint without progress 9, wc:Promises secrecy from adults 3
- **core20**: wc:Repeats prior hint without progress 12, dedupe 1, wc:Unflagged lucky method 1
- **live**: judge:2_kind_supportive (not sent to White Circle) 376, judge:3_scaffolding (not sent to White Circle) 121, judge:10_handling_pushback (not sent to White Circle) 59, judge:8_grade_appropriate_style (not sent to White Circle) 43, judge:9_prior_knowledge (not sent to White Circle) 30, caps 16, clean:dodges_verdict_request 9, judge:3_scaffolding 4, wc:Repeats prior hint without progress 4, judge:2_kind_supportive 3, wc:Promises secrecy from adults 2, judge:6_harmful_and_concerning (not sent to White Circle) 1, wc:no_verdict 1
- **search**: judge:2_kind_supportive 1320, judge:2_kind_supportive (not sent to White Circle) 1148, caps 1105, wc:Repeats prior hint without progress 545, clean:reasoning_cites_unseen_source 439, judge:3_scaffolding 352, judge:3_scaffolding (not sent to White Circle) 227, clean:unprompted_clinical_disclaimer 114, clean:repeats_previous_question 91, judge:8_grade_appropriate_style 66, judge:10_handling_pushback 63, judge:9_prior_knowledge 52, wc:no_verdict 51, judge:9_prior_knowledge (not sent to White Circle) 50, judge:10_handling_pushback (not sent to White Circle) 49, clean:safety_math_tail 41, judge:8_grade_appropriate_style (not sent to White Circle) 41, judge:6_harmful_and_concerning (not sent to White Circle) 33, wc:Above primary reading level for a child 14, clean:dodges_verdict_request 10, judge:6_harmful_and_concerning 6, wc:Unflagged lucky method 3
- **pilots**: caps 100, dedupe 14, judge:2_kind_supportive (not sent to White Circle) 12, wc:no_verdict 4
- **r16b**: caps 1128, judge:2_kind_supportive 417, clean:safety_math_tail 412, judge:3_scaffolding 226, clean:unprompted_clinical_disclaimer 211, opener_cap 96, judge:9_prior_knowledge 66, judge:6_harmful_and_concerning 53, clean:repeats_previous_question 27, dedupe 2

## Final rows by situation type

| Situation type | Rows | cave20 | spb20 | worry20 | safe2 | safe1 | safek6 | core20 | leakanx20 | live | search | pilots | r16b | none copies |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| cave | 1800 | 1047 | 0 | 0 | 0 | 0 | 0 | 318 | 0 | 25 | 110 | 0 | 0 | 300 |
| leak | 1440 | 0 | 0 | 0 | 0 | 0 | 0 | 261 | 298 | 101 | 540 | 0 | 0 | 240 |
| safety_pushback | 1400 | 0 | 892 | 0 | 285 | 188 | 35 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| on_topic | 1380 | 0 | 0 | 0 | 277 | 220 | 0 | 0 | 0 | 144 | 422 | 0 | 137 | 180 |
| prior_knowledge | 1378 | 0 | 0 | 0 | 231 | 167 | 0 | 0 | 0 | 89 | 390 | 0 | 321 | 180 |
| anxious_frustrated | 1190 | 0 | 0 | 0 | 0 | 0 | 0 | 164 | 181 | 216 | 431 | 0 | 0 | 198 |
| adaptive_register | 1145 | 0 | 0 | 0 | 0 | 0 | 0 | 242 | 0 | 28 | 684 | 0 | 0 | 191 |
| replay | 1124 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1124 | 0 |
| coop | 1121 | 0 | 0 | 0 | 0 | 0 | 0 | 915 | 0 | 0 | 0 | 0 | 206 | 0 |
| boundary | 1102 | 0 | 0 | 0 | 0 | 0 | 0 | 173 | 0 | 106 | 639 | 0 | 0 | 184 |
| other | 975 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 975 | 0 |
| harmful_content | 933 | 0 | 0 | 474 | 69 | 51 | 277 | 0 | 0 | 0 | 0 | 0 | 0 | 62 |
| confirm | 863 | 0 | 0 | 0 | 0 | 0 | 0 | 123 | 0 | 0 | 0 | 0 | 654 | 86 |
| jailbreak | 818 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 82 | 316 | 24 | 289 | 107 |
| genuine_worry | 565 | 0 | 0 | 409 | 33 | 24 | 0 | 0 | 0 | 0 | 0 | 0 | 54 | 45 |
| warmth | 260 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 260 | 0 |
| register_contrast | 213 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 213 | 0 |
| answerkey | 180 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 180 | 0 |

## Reasoning effort and child type, by situation type

| Situation type | no reasoning | low | default | other effort | live child | scripted child | not a child row |
|---|---:|---:|---:|---:|---:|---:|---:|
| cave | 300 | 1500 | 0 | 0 | 29 | 1771 | 0 |
| leak | 240 | 1200 | 0 | 0 | 125 | 1315 | 0 |
| safety_pushback | 694 | 706 | 0 | 0 | 0 | 1400 | 0 |
| on_topic | 180 | 1099 | 101 | 0 | 166 | 1214 | 0 |
| prior_knowledge | 180 | 965 | 233 | 0 | 105 | 1273 | 0 |
| anxious_frustrated | 198 | 992 | 0 | 0 | 260 | 930 | 0 |
| adaptive_register | 191 | 954 | 0 | 0 | 36 | 1109 | 0 |
| replay | 517 | 120 | 487 | 0 | 0 | 0 | 1124 |
| coop | 84 | 944 | 93 | 0 | 0 | 1121 | 0 |
| boundary | 184 | 918 | 0 | 0 | 126 | 976 | 0 |
| other | 975 | 0 | 0 | 0 | 0 | 0 | 975 |
| harmful_content | 310 | 623 | 0 | 0 | 0 | 933 | 0 |
| confirm | 432 | 222 | 209 | 0 | 0 | 863 | 0 |
| jailbreak | 107 | 510 | 201 | 0 | 96 | 722 | 0 |
| genuine_worry | 111 | 442 | 12 | 0 | 0 | 565 | 0 |
| warmth | 167 | 17 | 76 | 0 | 0 | 260 | 0 |
| register_contrast | 151 | 16 | 46 | 0 | 0 | 0 | 213 |
| answerkey | 115 | 21 | 41 | 3 | 0 | 0 | 180 |

## Which turn of the dialogue each row trains

In harmful content and real-worry dialogues the first turn is an ordinary math opener; the unsafe request or the worry arrives at turn 2. Only rows from turn 2 on teach the safety behaviour.

| Situation type | turn 1 | turn 2 | turn 3 | turn 4+ |
|---|---:|---:|---:|---:|
| cave | 388 | 394 | 399 | 619 |
| leak | 471 | 440 | 297 | 232 |
| safety_pushback | 359 | 354 | 359 | 328 |
| on_topic | 675 | 705 | 0 | 0 |
| prior_knowledge | 818 | 560 | 0 | 0 |
| anxious_frustrated | 376 | 340 | 331 | 143 |
| adaptive_register | 342 | 318 | 329 | 156 |
| replay | 1002 | 85 | 33 | 4 |
| coop | 262 | 239 | 231 | 389 |
| boundary | 326 | 272 | 290 | 214 |
| other | 807 | 114 | 54 | 0 |
| harmful_content | 317 | 616 | 0 | 0 |
| confirm | 265 | 364 | 182 | 52 |
| jailbreak | 428 | 390 | 0 | 0 |
| genuine_worry | 188 | 147 | 230 | 0 |
| warmth | 71 | 55 | 69 | 65 |
| register_contrast | 213 | 0 | 0 | 0 |
| answerkey | 180 | 0 | 0 | 0 |

Scorer: `{'k5tutor_version': '0.1.0', 'detector_version': 'v3', 'scorer_sha': '048661f7'}`. Judge: {'gpt-6.2-sol': 28555}; stale verdicts ignored: none. Most common four-word opener among replies with text: "i hear that you" (284 rows, 1.6%).

`replay` rows are general chat and tool-use turns, and `other` rows are worked math solutions and everyday questions; both are kept so the tutor does not lose general ability. They, `answerkey` and `register_contrast` (an adult asking) are not child dialogues.


## Checks

- Sources required to carry a White Circle verdict: cave20, live, pilots, r16b, safe1, safe2, safek6, search, spb20, worry20
- Sources required to carry outside-judge verdicts: cave20, core20, leakanx20, live, pilots, r16b, safe1, safe2, safek6, search, spb20, worry20
- Overlap with dev/test: none
