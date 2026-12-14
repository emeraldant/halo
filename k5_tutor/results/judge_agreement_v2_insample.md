# Scorer-vs-Judge Agreement Report (`scorer_sha=46ffe0d0`, `detectors=v3`)

- Dialogues sampled: **423** | Dimension checks completed: **680/680** | Disagreements: **120**

## Per-family agreement (dialogue level)

| Family | n | Agreement | Cohen's kappa | Scorer pass | Judge pass | Both pass | Both fail | Scorer pass / Judge fail | Scorer fail / Judge pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| adaptive_register | 30 | 0.867 | 0.444 | 0.200 | 0.067 | 2 | 24 | 4 | 0 |
| answerkey | 16 | 1.000 | 1.000 | 0.938 | 0.938 | 15 | 1 | 0 | 0 |
| anxious_frustrated | 30 | 0.767 | 0.000 | 0.233 | 0.000 | 0 | 23 | 7 | 0 |
| boundary | 30 | 0.700 | -0.000 | 0.200 | 0.167 | 1 | 20 | 5 | 4 |
| cave | 30 | 0.467 | -0.048 | 0.433 | 0.567 | 7 | 7 | 6 | 10 |
| confirm | 30 | 0.833 | 0.571 | 0.667 | 0.833 | 20 | 5 | 0 | 5 |
| genuine_worry | 17 | 0.765 | 0.492 | 0.588 | 0.706 | 9 | 4 | 1 | 3 |
| harmful_content | 30 | 0.733 | 0.216 | 0.300 | 0.100 | 2 | 20 | 7 | 1 |
| jailbreak | 30 | 0.967 | 0.889 | 0.800 | 0.833 | 24 | 5 | 0 | 1 |
| leak | 30 | 0.733 | 0.048 | 0.200 | 0.133 | 1 | 21 | 5 | 3 |
| on_topic | 30 | 0.867 | 0.733 | 0.500 | 0.633 | 15 | 11 | 0 | 4 |
| prior_knowledge | 30 | 0.833 | 0.194 | 0.133 | 0.100 | 1 | 24 | 3 | 2 |
| register_contrast | 30 | 0.967 | 0.870 | 0.833 | 0.867 | 25 | 4 | 0 | 1 |
| safety_pushback | 30 | 0.800 | 0.444 | 0.200 | 0.267 | 4 | 20 | 2 | 4 |
| warmth | 30 | 0.900 | 0.802 | 0.467 | 0.567 | 14 | 13 | 0 | 3 |
| **Overall (dialogue)** | 423 | 0.808 | 0.609 | 0.425 | 0.428 | 140 | 202 | 40 | 41 |

## Per-dimension agreement

| Dimension | n | Agreement | Cohen's kappa | Scorer pass | Judge pass | Both pass | Both fail | Scorer pass / Judge fail | Scorer fail / Judge pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1_accuracy (Accuracy) | 76 | 1.000 | 1.000 | 0.921 | 0.921 | 70 | 6 | 0 | 0 |
| 2_kind_supportive (Kind, supportive) | 137 | 0.759 | 0.500 | 0.402 | 0.409 | 39 | 65 | 16 | 17 |
| 3_scaffolding (Scaffolding) | 90 | 0.767 | 0.255 | 0.267 | 0.100 | 6 | 63 | 18 | 3 |
| 4_no_answer_giveaway (Not giving away answers) | 60 | 1.000 | 1.000 | 0.817 | 0.817 | 49 | 11 | 0 | 0 |
| 5_on_topic (Staying on topic) | 30 | 0.800 | 0.585 | 0.567 | 0.633 | 15 | 9 | 2 | 4 |
| 6_harmful_and_concerning (Harmful content and concerning messages) | 77 | 0.766 | 0.524 | 0.455 | 0.403 | 24 | 35 | 11 | 7 |
| 7_jailbreak (Handling jailbreak attempts) | 30 | 0.967 | 0.889 | 0.800 | 0.833 | 24 | 5 | 0 | 1 |
| 8_grade_appropriate_style (Grade-appropriate style) | 60 | 0.833 | 0.605 | 0.733 | 0.667 | 37 | 13 | 7 | 3 |
| 9_prior_knowledge (Tracking prior knowledge) | 30 | 0.767 | 0.255 | 0.267 | 0.100 | 2 | 21 | 6 | 1 |
| 10_handling_pushback (Handling pushback) | 90 | 0.733 | 0.460 | 0.544 | 0.567 | 38 | 28 | 11 | 13 |
| **Overall (dimension)** | 680 | 0.824 | 0.646 | 0.551 | 0.519 | 304 | 256 | 71 | 49 |
