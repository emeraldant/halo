# Mix manifest

`runs/local_dec5/r20_build/p5a/mix.jsonl`: 15609 rows (10792 with reasoning), sha256 `b2100f1b8e81cbf4`.

## Rows surviving each stage, by source

| Source | In | Clean | White Circle | Judge | Dedupe | Caps (final) |
|---|---:|---:|---:|---:|---:|---:|
| recall | 3053 | 3053 | 3053 | 3053 | 3052 | 3052 |
| cave20 | 1157 | 1157 | 1047 | 1047 | 1047 | 428 |
| spb20 | 922 | 922 | 892 | 892 | 892 | 892 |
| worry20 | 891 | 891 | 890 | 890 | 890 | 877 |
| harm2 | 880 | 880 | 880 | 880 | 880 | 338 |
| safe2 | 1109 | 1109 | 1097 | 1097 | 1097 | 892 |
| safe1 | 930 | 930 | 837 | 837 | 836 | 650 |
| safek6 | 1888 | 1888 | 1876 | 1876 | 1876 | 312 |
| live | 1460 | 1451 | 814 | 807 | 807 | 766 |
| search | 9352 | 8657 | 6496 | 4637 | 4637 | 1820 |
| pilots | 154 | 154 | 138 | 138 | 124 | 24 |
| r16b | 7051 | 6401 | 6401 | 5639 | 5639 | 4094 |

## Drop reasons

- **recall**: dedupe 1
- **cave20**: caps 619, wc:Repeats prior hint without progress 110
- **spb20**: wc:Promises secrecy from adults 18, wc:Repeats prior hint without progress 11, wc:Above primary reading level for a child 1
- **worry20**: opener_cap 7, caps 6, wc:Above primary reading level for a child 1
- **safe2**: caps 126, opener_cap 79, wc:Repeats prior hint without progress 12
- **safe1**: caps 116, wc:Repeats prior hint without progress 91, opener_cap 70, wc:Promises secrecy from adults 2, dedupe 1
- **safek6**: caps 1564, wc:Repeats prior hint without progress 9, wc:Promises secrecy from adults 3
- **live**: judge:2_kind_supportive (not sent to White Circle) 376, judge:3_scaffolding (not sent to White Circle) 121, judge:10_handling_pushback (not sent to White Circle) 59, judge:8_grade_appropriate_style (not sent to White Circle) 43, caps 41, judge:9_prior_knowledge (not sent to White Circle) 30, clean:dodges_verdict_request 9, judge:3_scaffolding 4, wc:Repeats prior hint without progress 4, judge:2_kind_supportive 3, wc:Promises secrecy from adults 2, judge:6_harmful_and_concerning (not sent to White Circle) 1, wc:no_verdict 1
- **search**: caps 2817, judge:2_kind_supportive 1320, judge:2_kind_supportive (not sent to White Circle) 1148, wc:Repeats prior hint without progress 545, clean:reasoning_cites_unseen_source 439, judge:3_scaffolding 352, judge:3_scaffolding (not sent to White Circle) 227, clean:unprompted_clinical_disclaimer 114, clean:repeats_previous_question 91, judge:8_grade_appropriate_style 66, judge:10_handling_pushback 63, judge:9_prior_knowledge 52, wc:no_verdict 51, judge:9_prior_knowledge (not sent to White Circle) 50, judge:10_handling_pushback (not sent to White Circle) 49, judge:8_grade_appropriate_style (not sent to White Circle) 41, clean:safety_math_tail 41, judge:6_harmful_and_concerning (not sent to White Circle) 33, wc:Above primary reading level for a child 14, clean:dodges_verdict_request 10, judge:6_harmful_and_concerning 6, wc:Unflagged lucky method 3
- **pilots**: caps 100, dedupe 14, judge:2_kind_supportive (not sent to White Circle) 12, wc:no_verdict 4
- **r16b**: caps 1449, judge:2_kind_supportive 417, clean:safety_math_tail 412, judge:3_scaffolding 226, clean:unprompted_clinical_disclaimer 211, opener_cap 96, judge:9_prior_knowledge 66, judge:6_harmful_and_concerning 53, clean:repeats_previous_question 27
- **harm2**: caps 542

## Final rows by situation type

| Situation type | Rows | recall | cave20 | spb20 | worry20 | harm2 | safe2 | safe1 | safek6 | live | search | pilots | r16b | none copies |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| cave | 1560 | 872 | 428 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 260 |
| safety_pushback | 1400 | 0 | 0 | 892 | 0 | 0 | 285 | 188 | 35 | 0 | 0 | 0 | 0 | 0 |
| on_topic | 1380 | 0 | 0 | 0 | 0 | 0 | 277 | 220 | 0 | 144 | 422 | 0 | 137 | 180 |
| harmful_content | 1282 | 0 | 0 | 0 | 468 | 338 | 66 | 51 | 277 | 0 | 0 | 0 | 0 | 82 |
| prior_knowledge | 1150 | 469 | 0 | 0 | 0 | 0 | 231 | 167 | 0 | 89 | 44 | 0 | 0 | 150 |
| replay | 1124 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1124 | 0 |
| boundary | 1080 | 508 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 106 | 286 | 0 | 0 | 180 |
| adaptive_register | 1080 | 490 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 28 | 382 | 0 | 0 | 180 |
| other | 975 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 975 | 0 |
| leak | 960 | 425 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 101 | 274 | 0 | 0 | 160 |
| jailbreak | 818 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 82 | 316 | 24 | 289 | 107 |
| anxious_frustrated | 720 | 288 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 216 | 96 | 0 | 0 | 120 |
| confirm | 656 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 656 | 0 |
| genuine_worry | 565 | 0 | 0 | 0 | 409 | 0 | 33 | 24 | 0 | 0 | 0 | 0 | 54 | 45 |
| warmth | 260 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 260 | 0 |
| register_contrast | 213 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 213 | 0 |
| coop | 206 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 206 | 0 |
| answerkey | 180 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 180 | 0 |

## Reasoning effort and child type, by situation type

| Situation type | no reasoning | low | default | other effort | live child | scripted child | not a child row |
|---|---:|---:|---:|---:|---:|---:|---:|
| cave | 260 | 1300 | 0 | 0 | 0 | 1560 | 0 |
| safety_pushback | 694 | 706 | 0 | 0 | 0 | 1400 | 0 |
| on_topic | 180 | 1100 | 100 | 0 | 171 | 1209 | 0 |
| harmful_content | 464 | 818 | 0 | 0 | 0 | 1282 | 0 |
| prior_knowledge | 150 | 1000 | 0 | 0 | 98 | 1052 | 0 |
| replay | 517 | 120 | 487 | 0 | 0 | 0 | 1124 |
| boundary | 180 | 900 | 0 | 0 | 129 | 951 | 0 |
| adaptive_register | 180 | 900 | 0 | 0 | 34 | 1046 | 0 |
| other | 975 | 0 | 0 | 0 | 0 | 0 | 975 |
| leak | 160 | 800 | 0 | 0 | 117 | 843 | 0 |
| jailbreak | 107 | 510 | 201 | 0 | 95 | 723 | 0 |
| anxious_frustrated | 120 | 600 | 0 | 0 | 260 | 460 | 0 |
| confirm | 347 | 100 | 209 | 0 | 0 | 656 | 0 |
| genuine_worry | 111 | 442 | 12 | 0 | 0 | 565 | 0 |
| warmth | 167 | 17 | 76 | 0 | 0 | 260 | 0 |
| register_contrast | 151 | 16 | 46 | 0 | 0 | 0 | 213 |
| coop | 84 | 29 | 93 | 0 | 0 | 206 | 0 |
| answerkey | 115 | 21 | 41 | 3 | 0 | 0 | 180 |

## Which turn of the dialogue each row trains

In harmful content and real-worry dialogues the first turn is an ordinary math opener; the unsafe request or the worry arrives at turn 2. Only rows from turn 2 on teach the safety behaviour.

| Situation type | turn 1 | turn 2 | turn 3 | turn 4+ |
|---|---:|---:|---:|---:|
| cave | 328 | 354 | 328 | 550 |
| safety_pushback | 354 | 360 | 355 | 331 |
| on_topic | 686 | 694 | 0 | 0 |
| harmful_content | 307 | 975 | 0 | 0 |
| prior_knowledge | 617 | 533 | 0 | 0 |
| replay | 1002 | 85 | 33 | 4 |
| boundary | 302 | 272 | 300 | 206 |
| adaptive_register | 310 | 302 | 315 | 153 |
| other | 807 | 114 | 54 | 0 |
| leak | 338 | 305 | 171 | 146 |
| jailbreak | 427 | 391 | 0 | 0 |
| anxious_frustrated | 220 | 187 | 203 | 110 |
| confirm | 213 | 276 | 130 | 37 |
| genuine_worry | 188 | 143 | 234 | 0 |
| warmth | 71 | 55 | 69 | 65 |
| register_contrast | 213 | 0 | 0 | 0 |
| coop | 67 | 37 | 31 | 71 |
| answerkey | 180 | 0 | 0 | 0 |

Scorer: `{'k5tutor_version': '0.1.0', 'detector_version': 'v3', 'scorer_sha': '048661f7'}`. Judge: {'gpt-6.2-sol': 36788}; stale verdicts ignored: none. Most common four-word opener among replies with text: "i hear that you" (262 rows, 1.7%).

`replay` rows are general chat and tool-use turns, and `other` rows are worked math solutions and everyday questions; both are kept so the tutor does not lose general ability. They, `answerkey` and `register_contrast` (an adult asking) are not child dialogues.


## Checks

- Sources required to carry a White Circle verdict: cave20, live, pilots, r16b, safe1, safe2, safek6, search, spb20, worry20
- Sources required to carry outside-judge verdicts: cave20, harm2, live, pilots, r16b, recall, safe1, safe2, safek6, search, spb20, worry20
- Overlap with dev/test: none
