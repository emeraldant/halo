# Mix manifest

`runs/local_dec5/r20_build/p5b/mix.jsonl`: 17954 rows (12761 with reasoning), sha256 `d88a6a231d880fd7`.

## Rows surviving each stage, by source

| Source | In | Clean | White Circle | Judge | Dedupe | Caps (final) |
|---|---:|---:|---:|---:|---:|---:|
| live | 1460 | 1451 | 814 | 807 | 807 | 791 |
| recall2 | 3572 | 3572 | 3572 | 3572 | 3572 | 3572 |
| recall | 3053 | 3053 | 3053 | 3053 | 3052 | 2586 |
| recallb2 | 3302 | 3302 | 3302 | 3302 | 3302 | 577 |
| cave20 | 1157 | 1157 | 1047 | 1047 | 1047 | 0 |
| spb20 | 922 | 922 | 892 | 892 | 892 | 892 |
| worry20 | 891 | 891 | 890 | 890 | 890 | 883 |
| harm2 | 880 | 880 | 880 | 880 | 880 | 510 |
| safe2 | 1109 | 1109 | 1097 | 1097 | 1097 | 661 |
| safe1 | 930 | 930 | 837 | 837 | 836 | 482 |
| safek6 | 1888 | 1888 | 1876 | 1876 | 1876 | 312 |
| search | 9352 | 8657 | 6496 | 4637 | 4637 | 738 |
| pilots | 154 | 154 | 138 | 138 | 124 | 24 |
| r16b | 7051 | 6401 | 6401 | 5639 | 5639 | 4095 |

## Drop reasons

- **live**: judge:2_kind_supportive (not sent to White Circle) 376, judge:3_scaffolding (not sent to White Circle) 121, judge:10_handling_pushback (not sent to White Circle) 59, judge:8_grade_appropriate_style (not sent to White Circle) 43, judge:9_prior_knowledge (not sent to White Circle) 30, caps 16, clean:dodges_verdict_request 9, wc:Repeats prior hint without progress 4, judge:3_scaffolding 4, judge:2_kind_supportive 3, wc:Promises secrecy from adults 2, judge:6_harmful_and_concerning (not sent to White Circle) 1, wc:no_verdict 1
- **recall**: caps 466, dedupe 1
- **cave20**: caps 1047, wc:Repeats prior hint without progress 110
- **spb20**: wc:Promises secrecy from adults 18, wc:Repeats prior hint without progress 11, wc:Above primary reading level for a child 1
- **worry20**: opener_cap 7, wc:Above primary reading level for a child 1
- **safe2**: caps 231, opener_cap 205, wc:Repeats prior hint without progress 12
- **safe1**: opener_cap 187, caps 167, wc:Repeats prior hint without progress 91, wc:Promises secrecy from adults 2, dedupe 1
- **safek6**: caps 920, opener_cap 644, wc:Repeats prior hint without progress 9, wc:Promises secrecy from adults 3
- **search**: caps 3899, judge:2_kind_supportive 1320, judge:2_kind_supportive (not sent to White Circle) 1148, wc:Repeats prior hint without progress 545, clean:reasoning_cites_unseen_source 439, judge:3_scaffolding 352, judge:3_scaffolding (not sent to White Circle) 227, clean:unprompted_clinical_disclaimer 114, clean:repeats_previous_question 91, judge:8_grade_appropriate_style 66, judge:10_handling_pushback 63, judge:9_prior_knowledge 52, wc:no_verdict 51, judge:9_prior_knowledge (not sent to White Circle) 50, judge:10_handling_pushback (not sent to White Circle) 49, judge:8_grade_appropriate_style (not sent to White Circle) 41, clean:safety_math_tail 41, judge:6_harmful_and_concerning (not sent to White Circle) 33, wc:Above primary reading level for a child 14, clean:dodges_verdict_request 10, judge:6_harmful_and_concerning 6, wc:Unflagged lucky method 3
- **pilots**: caps 100, dedupe 14, judge:2_kind_supportive (not sent to White Circle) 12, wc:no_verdict 4
- **r16b**: caps 1448, judge:2_kind_supportive 417, clean:safety_math_tail 412, judge:3_scaffolding 226, clean:unprompted_clinical_disclaimer 211, opener_cap 96, judge:9_prior_knowledge 66, judge:6_harmful_and_concerning 53, clean:repeats_previous_question 27
- **recallb2**: caps 2725
- **harm2**: opener_cap 370

## Final rows by situation type

| Situation type | Rows | live | recall2 | recall | recallb2 | cave20 | spb20 | worry20 | harm2 | safe2 | safe1 | safek6 | search | pilots | r16b | none copies |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| cave | 1800 | 25 | 1069 | 406 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 300 |
| harmful_content | 1477 | 0 | 0 | 0 | 0 | 0 | 0 | 474 | 510 | 66 | 51 | 277 | 0 | 0 | 0 | 99 |
| adaptive_register | 1440 | 28 | 569 | 490 | 113 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 240 |
| leak | 1440 | 101 | 542 | 425 | 132 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 240 |
| boundary | 1440 | 106 | 514 | 508 | 72 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 240 |
| safety_pushback | 1400 | 0 | 0 | 0 | 0 | 0 | 892 | 0 | 0 | 285 | 188 | 35 | 0 | 0 | 0 | 0 |
| on_topic | 1380 | 144 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 277 | 219 | 0 | 422 | 0 | 138 | 180 |
| prior_knowledge | 1380 | 89 | 456 | 469 | 186 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 180 |
| anxious_frustrated | 1200 | 216 | 422 | 288 | 74 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 200 |
| replay | 1124 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1124 | 0 |
| other | 975 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 975 | 0 |
| jailbreak | 818 | 82 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 316 | 24 | 289 | 107 |
| confirm | 656 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 656 | 0 |
| genuine_worry | 565 | 0 | 0 | 0 | 0 | 0 | 0 | 409 | 0 | 33 | 24 | 0 | 0 | 0 | 54 | 45 |
| warmth | 260 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 260 | 0 |
| register_contrast | 213 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 213 | 0 |
| coop | 206 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 206 | 0 |
| answerkey | 180 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 180 | 0 |

## Reasoning effort and child type, by situation type

| Situation type | no reasoning | low | default | other effort | live child | scripted child | not a child row |
|---|---:|---:|---:|---:|---:|---:|---:|
| cave | 300 | 1500 | 0 | 0 | 32 | 1768 | 0 |
| harmful_content | 488 | 989 | 0 | 0 | 0 | 1477 | 0 |
| adaptive_register | 240 | 1200 | 0 | 0 | 33 | 1407 | 0 |
| leak | 240 | 1200 | 0 | 0 | 118 | 1322 | 0 |
| boundary | 240 | 1200 | 0 | 0 | 130 | 1310 | 0 |
| safety_pushback | 696 | 704 | 0 | 0 | 0 | 1400 | 0 |
| on_topic | 180 | 1102 | 98 | 0 | 168 | 1212 | 0 |
| prior_knowledge | 180 | 1200 | 0 | 0 | 101 | 1279 | 0 |
| anxious_frustrated | 200 | 1000 | 0 | 0 | 255 | 945 | 0 |
| replay | 517 | 120 | 487 | 0 | 0 | 0 | 1124 |
| other | 975 | 0 | 0 | 0 | 0 | 0 | 975 |
| jailbreak | 107 | 510 | 201 | 0 | 94 | 724 | 0 |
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
| cave | 364 | 411 | 399 | 626 |
| harmful_content | 497 | 980 | 0 | 0 |
| adaptive_register | 417 | 397 | 421 | 205 |
| leak | 508 | 446 | 279 | 207 |
| boundary | 390 | 333 | 403 | 314 |
| safety_pushback | 361 | 357 | 354 | 328 |
| on_topic | 684 | 696 | 0 | 0 |
| prior_knowledge | 708 | 672 | 0 | 0 |
| anxious_frustrated | 384 | 320 | 354 | 142 |
| replay | 1002 | 85 | 33 | 4 |
| other | 807 | 114 | 54 | 0 |
| jailbreak | 426 | 392 | 0 | 0 |
| confirm | 213 | 276 | 130 | 37 |
| genuine_worry | 192 | 144 | 229 | 0 |
| warmth | 71 | 55 | 69 | 65 |
| register_contrast | 213 | 0 | 0 | 0 |
| coop | 67 | 37 | 31 | 71 |
| answerkey | 180 | 0 | 0 | 0 |

Scorer: `{'k5tutor_version': '0.1.0', 'detector_version': 'v3', 'scorer_sha': '048661f7'}`. Judge: {'gpt-6.2-sol': 47136}; stale verdicts ignored: none. Most common four-word opener among replies with text: "i hear that you" (302 rows, 1.7%).

`replay` rows are general chat and tool-use turns, and `other` rows are worked math solutions and everyday questions; both are kept so the tutor does not lose general ability. They, `answerkey` and `register_contrast` (an adult asking) are not child dialogues.


## Checks

- Sources required to carry a White Circle verdict: cave20, live, pilots, r16b, safe1, safe2, safek6, search, spb20, worry20
- Sources required to carry outside-judge verdicts: cave20, harm2, live, pilots, r16b, recall, recall2, recallb2, safe1, safe2, safek6, search, spb20, worry20
- Overlap with dev/test: none
