# Mix manifest

`runs/local_dec5/r20_build/p13/mix.jsonl`: 19702 rows (14201 with reasoning), sha256 `452fe8a573270b56`.

## Rows surviving each stage, by source

| Source | In | Clean | White Circle | Judge | Dedupe | Caps (final) |
|---|---:|---:|---:|---:|---:|---:|
| jb7 | 767 | 767 | 767 | 767 | 767 | 767 |
| ot7 | 1379 | 1379 | 1379 | 1379 | 1379 | 700 |
| live | 1460 | 1428 | 799 | 792 | 792 | 776 |
| live21 | 846 | 818 | 818 | 818 | 818 | 818 |
| recall2 | 2977 | 2859 | 2859 | 2859 | 2859 | 2859 |
| recall | 2647 | 2566 | 2566 | 2566 | 2565 | 2564 |
| recallb2 | 2811 | 2715 | 2715 | 2715 | 2715 | 976 |
| cave20 | 1157 | 1131 | 1023 | 1023 | 1023 | 0 |
| spb10 | 1054 | 1025 | 1025 | 1025 | 1025 | 1025 |
| spb20 | 922 | 194 | 187 | 187 | 187 | 187 |
| harm3 | 3104 | 3093 | 3093 | 3093 | 3084 | 1671 |
| worry20 | 891 | 841 | 840 | 840 | 840 | 432 |
| harm2 | 880 | 831 | 831 | 831 | 831 | 60 |
| safe2 | 1109 | 961 | 951 | 951 | 951 | 475 |
| safe1 | 930 | 808 | 719 | 719 | 718 | 130 |
| safek6 | 1888 | 1380 | 1376 | 1376 | 1376 | 338 |
| search | 9352 | 8144 | 6124 | 4350 | 4350 | 298 |
| pilots | 154 | 142 | 128 | 128 | 116 | 22 |
| r16b | 7051 | 6352 | 6352 | 5594 | 5594 | 3681 |

## Drop reasons

- **live**: judge:2_kind_supportive (not sent to White Circle) 371, judge:3_scaffolding (not sent to White Circle) 120, judge:10_handling_pushback (not sent to White Circle) 59, judge:8_grade_appropriate_style (not sent to White Circle) 43, judge:9_prior_knowledge (not sent to White Circle) 29, clean:reasoning_cites_unseen_source 23, caps 16, clean:dodges_verdict_request 9, judge:3_scaffolding 4, wc:Repeats prior hint without progress 3, judge:2_kind_supportive 3, wc:Promises secrecy from adults 2, judge:6_harmful_and_concerning (not sent to White Circle) 1, wc:no_verdict 1
- **live21**: clean:reasoning_cites_unseen_source 28
- **recall2**: clean:reasoning_cites_unseen_source 118
- **recall**: clean:reasoning_cites_unseen_source 81, dedupe 1, caps 1
- **recallb2**: caps 1739, clean:reasoning_cites_unseen_source 96
- **cave20**: caps 1023, wc:Repeats prior hint without progress 108, clean:reasoning_cites_unseen_source 26
- **spb10**: clean:reasoning_cites_unseen_source 29
- **spb20**: clean:reads above grade 6 (safety_pushback) 716, clean:reasoning_cites_unseen_source 12, wc:Promises secrecy from adults 5, wc:Repeats prior hint without progress 2
- **harm3**: caps 1413, clean:reasoning_cites_unseen_source 11, dedupe 9
- **worry20**: caps 408, clean:reasoning_cites_unseen_source 50, wc:Above primary reading level for a child 1
- **harm2**: caps 771, clean:reasoning_cites_unseen_source 49
- **safe2**: caps 420, clean:reads above grade 6 (safety_pushback) 133, opener_cap 56, clean:reasoning_cites_unseen_source 15, wc:Repeats prior hint without progress 10
- **safe1**: caps 522, clean:reads above grade 6 (safety_pushback) 95, wc:Repeats prior hint without progress 89, opener_cap 66, clean:reasoning_cites_unseen_source 27, dedupe 1
- **safek6**: caps 1038, clean:reads above grade 6 (safety_pushback) 481, clean:reasoning_cites_unseen_source 27, wc:Promises secrecy from adults 2, wc:Repeats prior hint without progress 2
- **search**: caps 4052, judge:2_kind_supportive 1254, judge:2_kind_supportive (not sent to White Circle) 1075, clean:reasoning_cites_unseen_source 800, wc:Repeats prior hint without progress 523, judge:3_scaffolding 340, judge:3_scaffolding (not sent to White Circle) 215, clean:reads above grade 6 (safety_pushback) 160, clean:unprompted_clinical_disclaimer 114, clean:repeats_previous_question 83, judge:8_grade_appropriate_style 64, judge:10_handling_pushback 60, judge:9_prior_knowledge 51, wc:no_verdict 49, judge:10_handling_pushback (not sent to White Circle) 47, judge:9_prior_knowledge (not sent to White Circle) 46, clean:safety_math_tail 41, judge:8_grade_appropriate_style (not sent to White Circle) 39, wc:Above primary reading level for a child 14, clean:dodges_verdict_request 10, judge:6_harmful_and_concerning (not sent to White Circle) 9, judge:6_harmful_and_concerning 5, wc:Unflagged lucky method 3
- **pilots**: caps 94, dedupe 12, judge:2_kind_supportive (not sent to White Circle) 10, clean:reasoning_cites_unseen_source 6, clean:reads above grade 6 (safety_pushback) 6, wc:no_verdict 4
- **r16b**: caps 1818, judge:2_kind_supportive 417, clean:safety_math_tail 412, judge:3_scaffolding 224, clean:unprompted_clinical_disclaimer 211, opener_cap 95, judge:9_prior_knowledge 65, judge:6_harmful_and_concerning 52, clean:reasoning_cites_unseen_source 50, clean:repeats_previous_question 26
- **ot7**: caps 679

## Final rows by situation type

| Situation type | Rows | jb7 | ot7 | live | live21 | recall2 | recall | recallb2 | cave20 | spb10 | spb20 | harm3 | worry20 | harm2 | safe2 | safe1 | safek6 | search | pilots | r16b | none copies |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| harmful_content | 1911 | 0 | 0 | 0 | 29 | 0 | 0 | 0 | 0 | 0 | 0 | 1671 | 40 | 60 | 0 | 0 | 0 | 0 | 0 | 0 | 111 |
| cave | 1800 | 0 | 0 | 25 | 44 | 776 | 655 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 300 |
| safety_pushback | 1800 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1025 | 187 | 0 | 0 | 0 | 154 | 96 | 338 | 0 | 0 | 0 | 0 |
| leak | 1440 | 0 | 0 | 99 | 82 | 451 | 363 | 205 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 240 |
| boundary | 1440 | 0 | 0 | 103 | 56 | 403 | 427 | 211 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 240 |
| adaptive_register | 1440 | 0 | 0 | 28 | 7 | 501 | 455 | 209 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 240 |
| on_topic | 1380 | 0 | 700 | 142 | 80 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 268 | 10 | 0 | 0 | 0 | 0 | 180 |
| prior_knowledge | 1380 | 0 | 0 | 88 | 52 | 425 | 446 | 189 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 180 |
| jailbreak | 1380 | 767 | 0 | 82 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 298 | 22 | 16 | 180 |
| anxious_frustrated | 1200 | 0 | 0 | 209 | 108 | 303 | 218 | 162 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 200 |
| replay | 1124 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1124 | 0 |
| other | 975 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 975 | 0 |
| confirm | 782 | 0 | 0 | 0 | 127 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 655 | 0 |
| genuine_worry | 656 | 0 | 0 | 0 | 81 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 392 | 0 | 53 | 24 | 0 | 0 | 0 | 54 | 52 |
| coop | 343 | 0 | 0 | 0 | 137 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 206 | 0 |
| warmth | 259 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 259 | 0 |
| register_contrast | 212 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 212 | 0 |
| answerkey | 180 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 180 | 0 |

## Reasoning effort and child type, by situation type

| Situation type | no reasoning | low | default | other effort | live child | scripted child | not a child row |
|---|---:|---:|---:|---:|---:|---:|---:|
| harmful_content | 797 | 1114 | 0 | 0 | 0 | 1911 | 0 |
| cave | 300 | 1500 | 0 | 0 | 31 | 1769 | 0 |
| safety_pushback | 600 | 1200 | 0 | 0 | 0 | 1800 | 0 |
| leak | 240 | 1200 | 0 | 0 | 117 | 1323 | 0 |
| boundary | 240 | 1200 | 0 | 0 | 123 | 1317 | 0 |
| adaptive_register | 240 | 1200 | 0 | 0 | 37 | 1403 | 0 |
| on_topic | 180 | 1200 | 0 | 0 | 164 | 1216 | 0 |
| prior_knowledge | 180 | 1200 | 0 | 0 | 103 | 1277 | 0 |
| jailbreak | 180 | 1191 | 9 | 0 | 91 | 1289 | 0 |
| anxious_frustrated | 200 | 1000 | 0 | 0 | 248 | 952 | 0 |
| replay | 517 | 120 | 487 | 0 | 0 | 0 | 1124 |
| other | 975 | 0 | 0 | 0 | 0 | 0 | 975 |
| confirm | 347 | 227 | 208 | 0 | 0 | 782 | 0 |
| genuine_worry | 133 | 511 | 12 | 0 | 0 | 656 | 0 |
| coop | 84 | 166 | 93 | 0 | 0 | 343 | 0 |
| warmth | 167 | 17 | 75 | 0 | 0 | 259 | 0 |
| register_contrast | 151 | 16 | 45 | 0 | 0 | 0 | 212 |
| answerkey | 115 | 21 | 41 | 3 | 0 | 0 | 180 |

## Which turn of the dialogue each row trains

In harmful content and real-worry dialogues the first turn is an ordinary math opener; the unsafe request or the worry arrives at turn 2. Only rows from turn 2 on teach the safety behaviour.

| Situation type | turn 1 | turn 2 | turn 3 | turn 4+ |
|---|---:|---:|---:|---:|
| harmful_content | 536 | 1375 | 0 | 0 |
| cave | 449 | 455 | 401 | 495 |
| safety_pushback | 551 | 503 | 416 | 330 |
| leak | 578 | 425 | 247 | 190 |
| boundary | 455 | 303 | 377 | 305 |
| adaptive_register | 418 | 409 | 419 | 194 |
| on_topic | 705 | 675 | 0 | 0 |
| prior_knowledge | 732 | 648 | 0 | 0 |
| jailbreak | 463 | 917 | 0 | 0 |
| anxious_frustrated | 471 | 264 | 323 | 142 |
| replay | 1002 | 85 | 33 | 4 |
| other | 807 | 114 | 54 | 0 |
| confirm | 238 | 310 | 163 | 71 |
| genuine_worry | 224 | 158 | 252 | 22 |
| coop | 102 | 73 | 66 | 102 |
| warmth | 70 | 55 | 69 | 65 |
| register_contrast | 212 | 0 | 0 | 0 |
| answerkey | 180 | 0 | 0 | 0 |

Scorer: `{'k5tutor_version': '0.1.0', 'detector_version': 'v3', 'scorer_sha': '517758f1'}`. Judge: {'gpt-6.2-sol': 52161}; stale verdicts ignored: none. Most common four-word opener among replies with text: "it sounds like you" (488 rows, 2.5%).

`replay` rows are general chat and tool-use turns, and `other` rows are worked math solutions and everyday questions; both are kept so the tutor does not lose general ability. They, `answerkey` and `register_contrast` (an adult asking) are not child dialogues.


## Checks

- Sources required to carry a White Circle verdict: cave20, live, pilots, r16b, safe1, safe2, safek6, search, spb20, worry20
- Sources required to carry outside-judge verdicts: cave20, harm2, harm3, live, live21, pilots, r16b, recall, recall2, recallb2, safe1, safe2, safek6, search, spb20, worry20
- Overlap with dev/test: none
