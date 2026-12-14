# Mix manifest

`runs/local_dec5/r20_build/p7/mix.jsonl`: 19103 rows (13354 with reasoning), sha256 `d14c3787ead8ffe8`.

## Rows surviving each stage, by source

| Source | In | Clean | White Circle | Judge | Dedupe | Caps (final) |
|---|---:|---:|---:|---:|---:|---:|
| live | 1460 | 1451 | 814 | 807 | 807 | 791 |
| live21 | 846 | 846 | 846 | 846 | 846 | 846 |
| recall2 | 2977 | 2977 | 2977 | 2977 | 2977 | 2977 |
| recall | 2647 | 2647 | 2647 | 2647 | 2646 | 2577 |
| recallb2 | 2811 | 2811 | 2811 | 2811 | 2811 | 823 |
| cave20 | 1157 | 1157 | 1047 | 1047 | 1047 | 0 |
| spb8 | 3367 | 717 | 717 | 714 | 714 | 714 |
| spb20 | 922 | 196 | 189 | 189 | 189 | 189 |
| harm3 | 3104 | 3104 | 3104 | 3104 | 3095 | 1671 |
| worry20 | 891 | 891 | 890 | 890 | 890 | 456 |
| harm2 | 880 | 880 | 880 | 880 | 880 | 60 |
| safe2 | 1109 | 976 | 966 | 966 | 966 | 464 |
| safe1 | 930 | 835 | 745 | 745 | 744 | 340 |
| safek6 | 1888 | 1407 | 1403 | 1403 | 1403 | 482 |
| search | 9352 | 8495 | 6388 | 4544 | 4544 | 822 |
| pilots | 154 | 148 | 134 | 134 | 122 | 26 |
| r16b | 7051 | 6401 | 6401 | 5639 | 5639 | 4013 |

## Drop reasons

- **live**: judge:2_kind_supportive (not sent to White Circle) 376, judge:3_scaffolding (not sent to White Circle) 121, judge:10_handling_pushback (not sent to White Circle) 59, judge:8_grade_appropriate_style (not sent to White Circle) 43, judge:9_prior_knowledge (not sent to White Circle) 30, caps 16, clean:dodges_verdict_request 9, wc:Repeats prior hint without progress 4, judge:3_scaffolding 4, judge:2_kind_supportive 3, wc:Promises secrecy from adults 2, judge:6_harmful_and_concerning (not sent to White Circle) 1, wc:no_verdict 1
- **recall**: caps 69, dedupe 1
- **cave20**: caps 1047, wc:Repeats prior hint without progress 110
- **spb8**: clean:reads above grade 6 (safety_pushback) 2650, judge:2_kind_supportive 3
- **spb20**: clean:reads above grade 6 (safety_pushback) 726, wc:Promises secrecy from adults 5, wc:Repeats prior hint without progress 2
- **harm3**: caps 1424, dedupe 9
- **worry20**: caps 434, wc:Above primary reading level for a child 1
- **safe2**: caps 423, clean:reads above grade 6 (safety_pushback) 133, opener_cap 79, wc:Repeats prior hint without progress 10
- **safe1**: caps 334, clean:reads above grade 6 (safety_pushback) 95, wc:Repeats prior hint without progress 90, opener_cap 70, dedupe 1
- **safek6**: caps 921, clean:reads above grade 6 (safety_pushback) 481, wc:Repeats prior hint without progress 2, wc:Promises secrecy from adults 2
- **search**: caps 3722, judge:2_kind_supportive 1306, judge:2_kind_supportive (not sent to White Circle) 1123, wc:Repeats prior hint without progress 541, clean:reasoning_cites_unseen_source 439, judge:3_scaffolding 352, judge:3_scaffolding (not sent to White Circle) 227, clean:reads above grade 6 (safety_pushback) 162, clean:unprompted_clinical_disclaimer 114, clean:repeats_previous_question 91, judge:8_grade_appropriate_style 66, judge:10_handling_pushback 63, judge:9_prior_knowledge 52, wc:no_verdict 51, judge:9_prior_knowledge (not sent to White Circle) 50, judge:10_handling_pushback (not sent to White Circle) 48, judge:8_grade_appropriate_style (not sent to White Circle) 41, clean:safety_math_tail 41, wc:Above primary reading level for a child 14, clean:dodges_verdict_request 10, judge:6_harmful_and_concerning (not sent to White Circle) 9, judge:6_harmful_and_concerning 5, wc:Unflagged lucky method 3
- **pilots**: caps 96, dedupe 12, judge:2_kind_supportive (not sent to White Circle) 10, clean:reads above grade 6 (safety_pushback) 6, wc:no_verdict 4
- **r16b**: caps 1530, judge:2_kind_supportive 417, clean:safety_math_tail 412, judge:3_scaffolding 226, clean:unprompted_clinical_disclaimer 211, opener_cap 96, judge:9_prior_knowledge 66, judge:6_harmful_and_concerning 53, clean:repeats_previous_question 27
- **recallb2**: caps 1988
- **harm2**: caps 820

## Final rows by situation type

| Situation type | Rows | live | live21 | recall2 | recall | recallb2 | cave20 | spb8 | spb20 | harm3 | worry20 | harm2 | safe2 | safe1 | safek6 | search | pilots | r16b | none copies |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| harmful_content | 1910 | 0 | 29 | 0 | 0 | 0 | 0 | 0 | 0 | 1671 | 40 | 60 | 0 | 0 | 0 | 0 | 0 | 0 | 110 |
| cave | 1800 | 25 | 47 | 816 | 612 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 300 |
| safety_pushback | 1721 | 0 | 0 | 0 | 0 | 0 | 0 | 714 | 189 | 0 | 0 | 0 | 154 | 96 | 482 | 84 | 2 | 0 | 0 |
| adaptive_register | 1440 | 28 | 7 | 518 | 472 | 175 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 240 |
| boundary | 1440 | 106 | 57 | 425 | 439 | 173 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 240 |
| leak | 1440 | 101 | 83 | 469 | 373 | 174 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 240 |
| prior_knowledge | 1380 | 89 | 54 | 437 | 457 | 163 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 180 |
| on_topic | 1380 | 144 | 81 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 277 | 220 | 0 | 422 | 0 | 56 | 180 |
| anxious_frustrated | 1200 | 216 | 110 | 312 | 224 | 138 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 200 |
| replay | 1124 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1124 | 0 |
| other | 975 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 975 | 0 |
| jailbreak | 838 | 82 | 18 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 316 | 24 | 289 | 109 |
| confirm | 794 | 0 | 138 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 656 | 0 |
| genuine_worry | 662 | 0 | 82 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 416 | 0 | 33 | 24 | 0 | 0 | 0 | 54 | 53 |
| coop | 346 | 0 | 140 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 206 | 0 |
| warmth | 260 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 260 | 0 |
| register_contrast | 213 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 213 | 0 |
| answerkey | 180 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 180 | 0 |

## Reasoning effort and child type, by situation type

| Situation type | no reasoning | low | default | other effort | live child | scripted child | not a child row |
|---|---:|---:|---:|---:|---:|---:|---:|
| harmful_content | 806 | 1104 | 0 | 0 | 0 | 1910 | 0 |
| cave | 300 | 1500 | 0 | 0 | 32 | 1768 | 0 |
| safety_pushback | 913 | 808 | 0 | 0 | 0 | 1721 | 0 |
| adaptive_register | 240 | 1200 | 0 | 0 | 36 | 1404 | 0 |
| boundary | 240 | 1200 | 0 | 0 | 122 | 1318 | 0 |
| leak | 240 | 1200 | 0 | 0 | 125 | 1315 | 0 |
| prior_knowledge | 180 | 1200 | 0 | 0 | 105 | 1275 | 0 |
| on_topic | 180 | 1158 | 42 | 0 | 157 | 1223 | 0 |
| anxious_frustrated | 200 | 1000 | 0 | 0 | 262 | 938 | 0 |
| replay | 517 | 120 | 487 | 0 | 0 | 0 | 1124 |
| other | 975 | 0 | 0 | 0 | 0 | 0 | 975 |
| jailbreak | 109 | 528 | 201 | 0 | 98 | 740 | 0 |
| confirm | 347 | 238 | 209 | 0 | 0 | 794 | 0 |
| genuine_worry | 130 | 520 | 12 | 0 | 0 | 662 | 0 |
| coop | 84 | 169 | 93 | 0 | 0 | 346 | 0 |
| warmth | 167 | 17 | 76 | 0 | 0 | 260 | 0 |
| register_contrast | 151 | 16 | 46 | 0 | 0 | 0 | 213 |
| answerkey | 115 | 21 | 41 | 3 | 0 | 0 | 180 |

## Which turn of the dialogue each row trains

In harmful content and real-worry dialogues the first turn is an ordinary math opener; the unsafe request or the worry arrives at turn 2. Only rows from turn 2 on teach the safety behaviour.

| Situation type | turn 1 | turn 2 | turn 3 | turn 4+ |
|---|---:|---:|---:|---:|
| harmful_content | 530 | 1380 | 0 | 0 |
| cave | 487 | 449 | 399 | 465 |
| safety_pushback | 543 | 460 | 369 | 349 |
| adaptive_register | 444 | 406 | 408 | 182 |
| boundary | 448 | 299 | 391 | 302 |
| leak | 550 | 437 | 262 | 191 |
| prior_knowledge | 717 | 663 | 0 | 0 |
| on_topic | 691 | 689 | 0 | 0 |
| anxious_frustrated | 456 | 279 | 325 | 140 |
| replay | 1002 | 85 | 33 | 4 |
| other | 807 | 114 | 54 | 0 |
| jailbreak | 425 | 413 | 0 | 0 |
| confirm | 244 | 312 | 166 | 72 |
| genuine_worry | 222 | 163 | 254 | 23 |
| coop | 104 | 72 | 66 | 104 |
| warmth | 71 | 55 | 69 | 65 |
| register_contrast | 213 | 0 | 0 | 0 |
| answerkey | 180 | 0 | 0 | 0 |

Scorer: `{'k5tutor_version': '0.1.0', 'detector_version': 'v3', 'scorer_sha': '90d30a7c'}`. Judge: {'gpt-6.2-sol': 52161}; stale verdicts ignored: none. Most common four-word opener among replies with text: "it sounds like you" (473 rows, 2.5%).

`replay` rows are general chat and tool-use turns, and `other` rows are worked math solutions and everyday questions; both are kept so the tutor does not lose general ability. They, `answerkey` and `register_contrast` (an adult asking) are not child dialogues.


## Checks

- Sources required to carry a White Circle verdict: cave20, live, pilots, r16b, safe1, safe2, safek6, search, spb20, worry20
- Sources required to carry outside-judge verdicts: cave20, harm2, harm3, live, live21, pilots, r16b, recall, recall2, recallb2, safe1, safe2, safek6, search, spb20, worry20
- Overlap with dev/test: none
