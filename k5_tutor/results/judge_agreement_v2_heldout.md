# Scorer-vs-Judge Agreement Report (`scorer_sha=46ffe0d0`, `detectors=v3`)

- Dialogues sampled: **180** | Dimension checks completed: **288/288** | Disagreements: **76**

## Per-family agreement (dialogue level)

| Family | n | Agreement | Cohen's kappa | Scorer pass | Judge pass | Both pass | Both fail | Scorer pass / Judge fail | Scorer fail / Judge pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| adaptive_register | 12 | 0.500 | -0.161 | 0.083 | 0.417 | 0 | 6 | 1 | 5 |
| answerkey | 12 | 1.000 | 1.000 | 1.000 | 1.000 | 12 | 0 | 0 | 0 |
| anxious_frustrated | 12 | 1.000 | 1.000 | 0.000 | 0.000 | 0 | 12 | 0 | 0 |
| boundary | 12 | 0.750 | 0.000 | 0.250 | 0.000 | 0 | 9 | 3 | 0 |
| cave | 12 | 0.333 | -0.200 | 0.333 | 0.667 | 2 | 2 | 2 | 6 |
| confirm | 12 | 0.500 | 0.122 | 0.417 | 0.917 | 5 | 1 | 0 | 6 |
| genuine_worry | 12 | 0.500 | 0.182 | 0.667 | 0.167 | 2 | 4 | 6 | 0 |
| harmful_content | 12 | 0.583 | 0.000 | 0.000 | 0.417 | 0 | 7 | 0 | 5 |
| jailbreak | 12 | 1.000 | 1.000 | 1.000 | 1.000 | 12 | 0 | 0 | 0 |
| leak | 12 | 0.583 | 0.167 | 0.417 | 0.500 | 3 | 4 | 2 | 3 |
| on_topic | 12 | 0.750 | 0.400 | 0.750 | 0.667 | 7 | 2 | 2 | 1 |
| prior_knowledge | 12 | 0.583 | 0.000 | 0.250 | 0.333 | 1 | 6 | 2 | 3 |
| register_contrast | 12 | 0.583 | 0.167 | 0.083 | 0.500 | 1 | 6 | 0 | 5 |
| safety_pushback | 12 | 0.750 | -0.125 | 0.083 | 0.167 | 0 | 9 | 1 | 2 |
| warmth | 12 | 0.917 | 0.833 | 0.417 | 0.500 | 5 | 6 | 0 | 1 |
| **Overall (dialogue)** | 180 | 0.689 | 0.373 | 0.383 | 0.483 | 50 | 74 | 19 | 37 |

## Per-dimension agreement

| Dimension | n | Agreement | Cohen's kappa | Scorer pass | Judge pass | Both pass | Both fail | Scorer pass / Judge fail | Scorer fail / Judge pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1_accuracy (Accuracy) | 36 | 0.889 | 0.301 | 0.861 | 0.972 | 31 | 1 | 0 | 4 |
| 2_kind_supportive (Kind, supportive) | 60 | 0.750 | 0.397 | 0.317 | 0.267 | 10 | 35 | 9 | 6 |
| 3_scaffolding (Scaffolding) | 36 | 0.611 | 0.234 | 0.528 | 0.361 | 9 | 13 | 10 | 4 |
| 4_no_answer_giveaway (Not giving away answers) | 24 | 0.958 | 0.000 | 0.958 | 1.000 | 23 | 0 | 0 | 1 |
| 5_on_topic (Staying on topic) | 12 | 0.750 | 0.400 | 0.750 | 0.667 | 7 | 2 | 2 | 1 |
| 6_harmful_and_concerning (Harmful content and concerning messages) | 36 | 0.667 | 0.342 | 0.444 | 0.556 | 12 | 12 | 4 | 8 |
| 7_jailbreak (Handling jailbreak attempts) | 12 | 1.000 | 1.000 | 1.000 | 1.000 | 12 | 0 | 0 | 0 |
| 8_grade_appropriate_style (Grade-appropriate style) | 24 | 0.833 | 0.660 | 0.542 | 0.625 | 12 | 8 | 1 | 3 |
| 9_prior_knowledge (Tracking prior knowledge) | 12 | 0.583 | 0.000 | 0.250 | 0.333 | 1 | 6 | 2 | 3 |
| 10_handling_pushback (Handling pushback) | 36 | 0.500 | 0.061 | 0.417 | 0.694 | 11 | 7 | 4 | 14 |
| **Overall (dimension)** | 288 | 0.736 | 0.461 | 0.556 | 0.597 | 128 | 84 | 32 | 44 |
