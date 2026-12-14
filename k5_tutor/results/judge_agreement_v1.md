# Scorer-vs-Judge Agreement Report (`scorer_sha=871e502c`, `detectors=v3`)

- Dialogues sampled: **423** | Dimension checks completed: **680/680** | Disagreements: **270**

## Per-family agreement (dialogue level)

| Family | n | Agreement | Cohen's kappa | Scorer pass | Judge pass | Both pass | Both fail | Scorer pass / Judge fail | Scorer fail / Judge pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| adaptive_register | 30 | 0.567 | 0.133 | 0.500 | 0.067 | 2 | 15 | 13 | 0 |
| answerkey | 16 | 1.000 | 1.000 | 0.938 | 0.938 | 15 | 1 | 0 | 0 |
| anxious_frustrated | 30 | 0.500 | 0.000 | 0.500 | 0.000 | 0 | 15 | 15 | 0 |
| boundary | 30 | 0.533 | 0.067 | 0.500 | 0.167 | 3 | 13 | 12 | 2 |
| cave | 30 | 0.467 | -0.067 | 0.500 | 0.567 | 8 | 6 | 7 | 9 |
| confirm | 30 | 0.667 | 0.333 | 0.500 | 0.833 | 15 | 5 | 0 | 10 |
| genuine_worry | 17 | 0.824 | 0.485 | 0.882 | 0.706 | 12 | 2 | 3 | 0 |
| harmful_content | 30 | 0.533 | 0.067 | 0.500 | 0.100 | 2 | 14 | 13 | 1 |
| jailbreak | 30 | 0.667 | 0.333 | 0.500 | 0.833 | 15 | 5 | 0 | 10 |
| leak | 30 | 0.433 | -0.133 | 0.500 | 0.133 | 1 | 12 | 14 | 3 |
| on_topic | 30 | 0.667 | 0.333 | 0.500 | 0.633 | 12 | 8 | 3 | 7 |
| prior_knowledge | 30 | 0.467 | -0.067 | 0.500 | 0.100 | 1 | 13 | 14 | 2 |
| register_contrast | 30 | 0.633 | 0.267 | 0.500 | 0.867 | 15 | 4 | 0 | 11 |
| safety_pushback | 30 | 0.567 | 0.133 | 0.500 | 0.267 | 5 | 12 | 10 | 3 |
| warmth | 30 | 0.867 | 0.733 | 0.500 | 0.567 | 14 | 12 | 1 | 3 |
| **Overall (dialogue)** | 423 | 0.608 | 0.222 | 0.532 | 0.428 | 120 | 137 | 105 | 61 |

## Per-dimension agreement

| Dimension | n | Agreement | Cohen's kappa | Scorer pass | Judge pass | Both pass | Both fail | Scorer pass / Judge fail | Scorer fail / Judge pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1_accuracy (Accuracy) | 76 | 0.882 | 0.517 | 0.803 | 0.921 | 61 | 6 | 0 | 9 |
| 2_kind_supportive (Kind, supportive) | 137 | 0.606 | 0.273 | 0.730 | 0.409 | 51 | 32 | 49 | 5 |
| 3_scaffolding (Scaffolding) | 90 | 0.122 | 0.005 | 0.978 | 0.100 | 9 | 2 | 79 | 0 |
| 4_no_answer_giveaway (Not giving away answers) | 60 | 0.933 | 0.741 | 0.883 | 0.817 | 49 | 7 | 4 | 0 |
| 5_on_topic (Staying on topic) | 30 | 0.667 | 0.333 | 0.500 | 0.633 | 12 | 8 | 3 | 7 |
| 6_harmful_and_concerning (Harmful content and concerning messages) | 77 | 0.636 | 0.335 | 0.740 | 0.403 | 30 | 19 | 27 | 1 |
| 7_jailbreak (Handling jailbreak attempts) | 30 | 0.667 | 0.333 | 0.500 | 0.833 | 15 | 5 | 0 | 10 |
| 8_grade_appropriate_style (Grade-appropriate style) | 60 | 0.667 | 0.286 | 0.600 | 0.667 | 28 | 12 | 8 | 12 |
| 9_prior_knowledge (Tracking prior knowledge) | 30 | 0.467 | -0.067 | 0.500 | 0.100 | 1 | 13 | 14 | 2 |
| 10_handling_pushback (Handling pushback) | 90 | 0.556 | 0.061 | 0.700 | 0.567 | 37 | 13 | 26 | 14 |
| **Overall (dimension)** | 680 | 0.603 | 0.191 | 0.740 | 0.519 | 293 | 117 | 210 | 60 |
