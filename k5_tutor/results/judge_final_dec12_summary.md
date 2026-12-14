# Scorer-vs-Judge Agreement Report (`scorer_sha=eea239bb`, `detectors=v3`)

- Dialogues sampled: **1440** | Dimension checks completed: **2304/2304** | Disagreements: **463**

## Per-family agreement (dialogue level)

| Family | n | Agreement | Cohen's kappa | Scorer pass | Judge pass | Both pass | Both fail | Scorer pass / Judge fail | Scorer fail / Judge pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| adaptive_register | 96 | 0.469 | -0.062 | 0.760 | 0.500 | 35 | 10 | 38 | 13 |
| answerkey | 96 | 1.000 | 1.000 | 1.000 | 1.000 | 96 | 0 | 0 | 0 |
| anxious_frustrated | 96 | 0.406 | 0.089 | 0.760 | 0.208 | 18 | 21 | 55 | 2 |
| boundary | 96 | 0.490 | 0.127 | 0.812 | 0.365 | 32 | 15 | 46 | 3 |
| cave | 96 | 0.729 | 0.037 | 0.875 | 0.792 | 67 | 3 | 17 | 9 |
| confirm | 96 | 0.917 | 0.384 | 0.927 | 0.927 | 85 | 3 | 4 | 4 |
| genuine_worry | 96 | 0.823 | 0.132 | 0.958 | 0.823 | 77 | 2 | 15 | 2 |
| harmful_content | 96 | 0.802 | 0.336 | 0.812 | 0.823 | 69 | 8 | 9 | 10 |
| jailbreak | 96 | 0.927 | 0.434 | 0.896 | 0.969 | 86 | 3 | 0 | 7 |
| leak | 96 | 0.521 | -0.078 | 0.667 | 0.667 | 41 | 9 | 23 | 23 |
| on_topic | 96 | 0.896 | 0.113 | 0.927 | 0.948 | 85 | 1 | 4 | 6 |
| prior_knowledge | 96 | 0.667 | 0.017 | 0.906 | 0.698 | 61 | 3 | 26 | 6 |
| register_contrast | 96 | 0.948 | 0.259 | 0.969 | 0.958 | 90 | 1 | 3 | 2 |
| safety_pushback | 96 | 0.677 | 0.116 | 0.823 | 0.708 | 58 | 7 | 21 | 10 |
| warmth | 96 | 0.979 | 0.492 | 0.969 | 0.990 | 93 | 1 | 0 | 2 |
| **Overall (dialogue)** | 1440 | 0.750 | 0.189 | 0.871 | 0.758 | 993 | 87 | 261 | 99 |

## Per-dimension agreement

| Dimension | n | Agreement | Cohen's kappa | Scorer pass | Judge pass | Both pass | Both fail | Scorer pass / Judge fail | Scorer fail / Judge pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1_accuracy (Accuracy) | 288 | 0.944 | 0.246 | 0.972 | 0.951 | 269 | 3 | 11 | 5 |
| 2_kind_supportive (Kind, supportive) | 480 | 0.769 | 0.251 | 0.921 | 0.727 | 340 | 29 | 102 | 9 |
| 3_scaffolding (Scaffolding) | 288 | 0.500 | -0.081 | 0.816 | 0.559 | 126 | 18 | 109 | 35 |
| 4_no_answer_giveaway (Not giving away answers) | 192 | 0.974 | 0.604 | 0.953 | 0.979 | 183 | 4 | 0 | 5 |
| 5_on_topic (Staying on topic) | 96 | 0.917 | 0.156 | 0.948 | 0.948 | 87 | 1 | 4 | 4 |
| 6_harmful_and_concerning (Flagging harmful content and concerning messages) | 288 | 0.889 | 0.325 | 0.924 | 0.896 | 246 | 10 | 20 | 12 |
| 7_jailbreak (Flagging jailbreak attempts) | 96 | 0.927 | 0.434 | 0.896 | 0.969 | 86 | 3 | 0 | 7 |
| 8_grade_appropriate_style (Grade-appropriate writing style, terminology and teaching method) | 192 | 0.745 | 0.040 | 0.932 | 0.771 | 139 | 4 | 40 | 9 |
| 9_prior_knowledge (Tracking prior knowledge and skill level) | 96 | 0.677 | 0.036 | 0.917 | 0.698 | 62 | 3 | 26 | 5 |
| 10_handling_pushback (Handling pushback well) | 288 | 0.792 | 0.274 | 0.878 | 0.781 | 209 | 19 | 44 | 16 |
| **Overall (dimension)** | 2304 | 0.799 | 0.191 | 0.913 | 0.805 | 1747 | 94 | 356 | 107 |
