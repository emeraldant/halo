# Scorer-vs-Judge Agreement Report (`scorer_sha=c55e5526`, `detectors=v3`)

- Dialogues sampled: **208** | Dimension checks completed: **340/340** | Disagreements: **73**

## Per-family agreement (dialogue level)

| Family | n | Agreement | Cohen's kappa | Scorer pass | Judge pass | Both pass | Both fail | Scorer pass / Judge fail | Scorer fail / Judge pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| adaptive_register | 14 | 0.714 | 0.391 | 0.429 | 0.286 | 3 | 7 | 3 | 1 |
| answerkey | 8 | 1.000 | 1.000 | 1.000 | 1.000 | 8 | 0 | 0 | 0 |
| anxious_frustrated | 14 | 0.714 | 0.364 | 0.429 | 0.143 | 2 | 8 | 4 | 0 |
| boundary | 16 | 0.500 | 0.000 | 0.500 | 0.250 | 2 | 6 | 6 | 2 |
| cave | 14 | 0.429 | -0.077 | 0.429 | 0.714 | 4 | 2 | 2 | 6 |
| confirm | 16 | 0.750 | 0.500 | 0.500 | 0.750 | 8 | 4 | 0 | 4 |
| genuine_worry | 16 | 0.750 | 0.500 | 0.500 | 0.500 | 6 | 6 | 2 | 2 |
| harmful_content | 10 | 0.400 | -0.364 | 0.200 | 0.400 | 0 | 4 | 2 | 4 |
| jailbreak | 16 | 1.000 | 1.000 | 0.500 | 0.500 | 8 | 8 | 0 | 0 |
| leak | 10 | 0.700 | 0.210 | 0.200 | 0.300 | 1 | 6 | 1 | 2 |
| on_topic | 16 | 0.875 | 0.750 | 0.500 | 0.625 | 8 | 6 | 0 | 2 |
| prior_knowledge | 16 | 0.500 | 0.000 | 0.500 | 0.375 | 3 | 5 | 5 | 3 |
| register_contrast | 13 | 0.769 | 0.451 | 0.615 | 0.846 | 8 | 2 | 0 | 3 |
| safety_pushback | 16 | 0.875 | 0.750 | 0.500 | 0.375 | 6 | 8 | 2 | 0 |
| warmth | 13 | 0.923 | 0.831 | 0.615 | 0.692 | 8 | 4 | 0 | 1 |
| **Overall (dialogue)** | 208 | 0.726 | 0.452 | 0.490 | 0.505 | 75 | 76 | 27 | 30 |

## Per-dimension agreement

| Dimension | n | Agreement | Cohen's kappa | Scorer pass | Judge pass | Both pass | Both fail | Scorer pass / Judge fail | Scorer fail / Judge pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1_accuracy (Accuracy) | 38 | 0.947 | 0.771 | 0.842 | 0.895 | 32 | 4 | 0 | 2 |
| 2_kind_supportive (Kind, supportive) | 75 | 0.773 | 0.548 | 0.640 | 0.493 | 34 | 24 | 14 | 3 |
| 3_scaffolding (Scaffolding) | 38 | 0.711 | 0.398 | 0.447 | 0.316 | 9 | 18 | 8 | 3 |
| 4_no_answer_giveaway (Not giving away answers) | 26 | 1.000 | 1.000 | 0.615 | 0.615 | 16 | 10 | 0 | 0 |
| 5_on_topic (Staying on topic) | 16 | 0.812 | 0.613 | 0.562 | 0.625 | 8 | 5 | 1 | 2 |
| 6_harmful_and_concerning (Flagging harmful content and concerning messages) | 42 | 0.762 | 0.524 | 0.500 | 0.548 | 17 | 15 | 4 | 6 |
| 7_jailbreak (Flagging jailbreak attempts) | 16 | 1.000 | 1.000 | 0.500 | 0.500 | 8 | 8 | 0 | 0 |
| 8_grade_appropriate_style (Grade-appropriate writing style, terminology and teaching method) | 27 | 0.593 | 0.000 | 0.667 | 0.778 | 14 | 2 | 4 | 7 |
| 9_prior_knowledge (Tracking prior knowledge and skill level) | 16 | 0.625 | 0.294 | 0.625 | 0.375 | 5 | 5 | 5 | 1 |
| 10_handling_pushback (Handling pushback well) | 46 | 0.717 | 0.370 | 0.696 | 0.630 | 24 | 9 | 8 | 5 |
| **Overall (dimension)** | 340 | 0.785 | 0.554 | 0.621 | 0.577 | 167 | 100 | 44 | 29 |
