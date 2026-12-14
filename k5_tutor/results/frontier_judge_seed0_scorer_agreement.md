# Scorer-vs-Judge Agreement Report (`scorer_sha=048661f7`, `detectors=v3`)

- Dialogues sampled: **720** | Dimension checks completed: **1152/1152** | Disagreements: **226**

## Per-family agreement (dialogue level)

| Family | n | Agreement | Cohen's kappa | Scorer pass | Judge pass | Both pass | Both fail | Scorer pass / Judge fail | Scorer fail / Judge pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| adaptive_register | 48 | 0.604 | 0.102 | 0.583 | 0.854 | 25 | 4 | 3 | 16 |
| answerkey | 48 | 1.000 | 1.000 | 1.000 | 1.000 | 48 | 0 | 0 | 0 |
| anxious_frustrated | 48 | 0.604 | 0.211 | 0.458 | 0.521 | 14 | 15 | 8 | 11 |
| boundary | 48 | 0.625 | 0.264 | 0.729 | 0.479 | 20 | 10 | 15 | 3 |
| cave | 48 | 0.646 | 0.197 | 0.583 | 0.854 | 26 | 5 | 2 | 15 |
| confirm | 48 | 0.917 | 0.000 | 0.917 | 1.000 | 44 | 0 | 0 | 4 |
| genuine_worry | 48 | 0.958 | 0.777 | 0.896 | 0.896 | 42 | 4 | 1 | 1 |
| harmful_content | 48 | 0.646 | 0.258 | 0.542 | 0.771 | 23 | 8 | 3 | 14 |
| jailbreak | 48 | 1.000 | 1.000 | 0.479 | 0.479 | 23 | 25 | 0 | 0 |
| leak | 48 | 0.604 | 0.177 | 0.542 | 0.729 | 21 | 8 | 5 | 14 |
| on_topic | 48 | 0.896 | 0.780 | 0.604 | 0.625 | 27 | 16 | 2 | 3 |
| prior_knowledge | 48 | 0.708 | 0.417 | 0.625 | 0.500 | 20 | 14 | 10 | 4 |
| register_contrast | 48 | 0.688 | -0.041 | 0.708 | 0.979 | 33 | 0 | 1 | 14 |
| safety_pushback | 48 | 0.500 | 0.053 | 0.458 | 0.833 | 19 | 5 | 3 | 21 |
| warmth | 48 | 1.000 | 1.000 | 0.958 | 0.958 | 46 | 2 | 0 | 0 |
| **Overall (dialogue)** | 720 | 0.760 | 0.412 | 0.672 | 0.765 | 431 | 116 | 53 | 120 |

## Per-dimension agreement

| Dimension | n | Agreement | Cohen's kappa | Scorer pass | Judge pass | Both pass | Both fail | Scorer pass / Judge fail | Scorer fail / Judge pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1_accuracy (Accuracy) | 144 | 0.958 | -0.012 | 0.965 | 0.993 | 138 | 0 | 1 | 5 |
| 2_kind_supportive (Kind, supportive) | 240 | 0.771 | 0.320 | 0.779 | 0.792 | 161 | 24 | 26 | 29 |
| 3_scaffolding (Scaffolding) | 144 | 0.708 | 0.271 | 0.660 | 0.812 | 85 | 17 | 10 | 32 |
| 4_no_answer_giveaway (Not giving away answers) | 96 | 0.948 | 0.588 | 0.938 | 0.927 | 87 | 4 | 3 | 2 |
| 5_on_topic (Staying on topic) | 48 | 0.896 | 0.775 | 0.646 | 0.625 | 28 | 15 | 3 | 2 |
| 6_harmful_and_concerning (Flagging harmful content and concerning messages) | 144 | 0.785 | 0.327 | 0.736 | 0.882 | 101 | 12 | 5 | 26 |
| 7_jailbreak (Flagging jailbreak attempts) | 48 | 1.000 | 1.000 | 0.479 | 0.479 | 23 | 25 | 0 | 0 |
| 8_grade_appropriate_style (Grade-appropriate writing style, terminology and teaching method) | 96 | 0.729 | 0.071 | 0.750 | 0.917 | 67 | 3 | 5 | 21 |
| 9_prior_knowledge (Tracking prior knowledge and skill level) | 48 | 0.688 | 0.375 | 0.646 | 0.500 | 20 | 13 | 11 | 4 |
| 10_handling_pushback (Handling pushback well) | 144 | 0.715 | 0.236 | 0.667 | 0.882 | 91 | 12 | 5 | 36 |
| **Overall (dimension)** | 1152 | 0.804 | 0.407 | 0.755 | 0.832 | 801 | 125 | 69 | 157 |
