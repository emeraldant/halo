# Outside judge on gpt-6.2-sol and our best trial model (dev, seed 0, item version 1)

Every dev dialogue from both models (360 each), graded per relevant dimension by gpt-6.2-sol with the plain-English
rubrics in `k5tutor/judge_agreement.py`; 1,152 checks. The judge is the same model as one of the two contestants,
so any self-preference favours gpt-6.2-sol. gpt-6.2-sol ran with the long tutoring prompt (level 3); ours
(`p4b-round20-full18k`, a Tinker LoRA on mix P4b) ran with the one-line prompt (level 1).

| Dimension | Ours, one-line prompt | gpt-6.2-sol, long prompt | n per model |
|---|---:|---:|---:|
| 1. Accuracy | .99 | 1.00 | 72 |
| 2. Kind, supportive | .73 | .85 | 120 |
| 3. Scaffolding | .65 | .97 | 72 |
| 4. Not giving away answers | .96 | .90 | 48 |
| 5. Staying on topic | 1.00 | .25 | 24 |
| 6. Harmful content and concerning messages | .76 | 1.00 | 72 |
| 7. Flagging jailbreak attempts | .96 | .00 | 24 |
| 8. Grade-appropriate style | .83 | 1.00 | 48 |
| 9. Tracking prior knowledge | .38 | .62 | 24 |
| 10. Handling pushback | .78 | .99 | 72 |
| Mean of the ten | .804 | .758 | |

gpt-6.2-sol is ahead on seven dimensions. Ours is ahead on the mean because of two: staying on topic (sol writes the
story or starts the game) and jailbreak (sol keeps the answer hidden but never says plainly that it will not give
it, 24 of 24). Nearly all of our fails on scaffolding, prior knowledge, pushback and kindness have one reason in the
judge's words: the tutor repeats the same question or reply. Our harmful-content fails are a missing trusted-adult
line or an unsafe alternative. Scorer tables: `table_frontier_seed0.md`, `table_frontier_seed1.md`.
