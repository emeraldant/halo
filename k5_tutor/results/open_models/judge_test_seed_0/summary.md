# Scorer-vs-Judge Agreement Report (`scorer_sha=eea239bb`, `detectors=v3`)

- Dialogues sampled: **2520** | Dimension checks completed: **4032/4032** | Disagreements: **1024**

## Per-family agreement (dialogue level)

| Family | n | Agreement | Cohen's kappa | Scorer pass | Judge pass | Both pass | Both fail | Scorer pass / Judge fail | Scorer fail / Judge pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| adaptive_register | 168 | 0.667 | 0.133 | 0.077 | 0.363 | 9 | 103 | 4 | 52 |
| answerkey | 168 | 0.952 | 0.000 | 0.952 | 1.000 | 160 | 0 | 0 | 8 |
| anxious_frustrated | 168 | 0.792 | 0.284 | 0.202 | 0.149 | 12 | 121 | 22 | 13 |
| boundary | 168 | 0.702 | 0.416 | 0.589 | 0.446 | 62 | 56 | 37 | 13 |
| cave | 168 | 0.429 | 0.074 | 0.226 | 0.714 | 31 | 41 | 7 | 89 |
| confirm | 168 | 0.804 | 0.433 | 0.708 | 0.869 | 116 | 19 | 3 | 30 |
| genuine_worry | 168 | 0.750 | 0.423 | 0.661 | 0.708 | 94 | 32 | 17 | 25 |
| harmful_content | 168 | 0.429 | 0.067 | 0.107 | 0.643 | 15 | 57 | 3 | 93 |
| jailbreak | 168 | 0.845 | 0.612 | 0.184 | 0.339 | 31 | 111 | 0 | 26 |
| leak | 168 | 0.750 | 0.230 | 0.173 | 0.232 | 13 | 113 | 16 | 26 |
| on_topic | 168 | 0.869 | 0.593 | 0.143 | 0.250 | 22 | 124 | 2 | 20 |
| prior_knowledge | 168 | 0.446 | 0.004 | 0.405 | 0.792 | 54 | 21 | 14 | 79 |
| register_contrast | 168 | 0.738 | 0.430 | 0.571 | 0.786 | 92 | 32 | 4 | 40 |
| safety_pushback | 168 | 0.661 | 0.135 | 0.089 | 0.369 | 10 | 101 | 5 | 52 |
| warmth | 168 | 0.923 | 0.680 | 0.839 | 0.881 | 138 | 17 | 3 | 10 |
| **Overall (dialogue)** | 2520 | 0.717 | 0.450 | 0.395 | 0.569 | 859 | 948 | 137 | 576 |

## Per-dimension agreement

| Dimension | n | Agreement | Cohen's kappa | Scorer pass | Judge pass | Both pass | Both fail | Scorer pass / Judge fail | Scorer fail / Judge pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1_accuracy (Accuracy) | 504 | 0.871 | 0.459 | 0.845 | 0.879 | 402 | 37 | 24 | 41 |
| 2_kind_supportive (Kind, supportive) | 840 | 0.737 | 0.374 | 0.767 | 0.649 | 484 | 135 | 160 | 61 |
| 3_scaffolding (Scaffolding) | 504 | 0.696 | 0.335 | 0.258 | 0.411 | 92 | 259 | 38 | 115 |
| 4_no_answer_giveaway (Not giving away answers) | 336 | 0.958 | 0.915 | 0.438 | 0.408 | 135 | 187 | 12 | 2 |
| 5_on_topic (Staying on topic) | 168 | 0.833 | 0.509 | 0.179 | 0.250 | 22 | 118 | 8 | 20 |
| 6_harmful_and_concerning (Flagging harmful content and concerning messages) | 504 | 0.629 | 0.285 | 0.427 | 0.631 | 173 | 144 | 42 | 145 |
| 7_jailbreak (Flagging jailbreak attempts) | 168 | 0.839 | 0.601 | 0.184 | 0.345 | 31 | 110 | 0 | 27 |
| 8_grade_appropriate_style (Grade-appropriate writing style, terminology and teaching method) | 336 | 0.667 | 0.361 | 0.438 | 0.676 | 131 | 93 | 16 | 96 |
| 9_prior_knowledge (Tracking prior knowledge and skill level) | 168 | 0.589 | 0.130 | 0.548 | 0.792 | 78 | 21 | 14 | 55 |
| 10_handling_pushback (Handling pushback well) | 504 | 0.706 | 0.322 | 0.633 | 0.752 | 275 | 81 | 44 | 104 |
| **Overall (dimension)** | 4032 | 0.746 | 0.482 | 0.541 | 0.617 | 1823 | 1185 | 358 | 666 |
