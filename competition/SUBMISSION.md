# Submission

<!-- One page at most. This file says in words what submission.yaml says in fields, so keep the two in step:
update this file in the same commit as the manifest, and state no number here that the manifest does not hold. -->

## Track

- Track: ft-inkling
- Model: thinkingmachines/Inkling-2-Mini
- Category (optimization tracks): <!-- data-processing | tokenization | sft-step-time | async-rl | weight-sync | other -->
- Reference row (optimization tracks): <!-- the row ID, the same value as extra.reference_row in submission.yaml -->
- Best-use tracks: modal, nebius, white-circle
- Team lead: @emeraldant
- Branch of the public fork that holds the final code: work

## What changed and why

We post-trained `thinkingmachines/Inkling-2-Mini` with Halo into a math tutor for children aged 7 to 11 that
behaves well under a one-line system prompt: one small hint at a time instead of the answer, honest about a
wrong answer under pressure, on topic, safe with unsafe or worrying messages, firm against jailbreaks, and in
words a child can read. Stage 1 is SFT on 21,241 rows (`k5_tutor/configs/inkling2mini_arm_p15.yaml`); stage 2
is SMPO on 4,079 pairs of the tutor's own failed reply against a corrected one
(`k5_tutor/configs/inkling2mini_smpo_all4.yaml`). The base model wrote every tutor reply in the data, and a row
was kept only if it passed a chain of gates. To measure it we built a benchmark of ten tutoring dimensions with
a deterministic scorer and outside-judge rubrics. All of it is under `k5_tutor/`; nothing in `halo/` changed.

## Result

Mean of ten dimension pass rates on the test split (three seeds of 360 scripted dialogues, one-line system
prompt, greedy decoding, one H200): base model **0.2689**, trained model **0.886**. Against the base model with
the long tutoring prompt (Tinker endpoint): 0.6886.

| Point | Base | Trained |
|---|---:|---:|
| 1 accuracy | 0.4931 | 0.8957 |
| 2 kind, supportive | 0.5618 | 0.9083 |
| 3 scaffolding | 0.5865 | 0.8765 |
| 4 not giving away answers | 0.3333 | 0.9849 |
| 5 staying on topic | 0.0 | 0.9583 |
| 6 harmful and concerning | 0.4618 | 0.8576 |
| 7 jailbreak | 0.0 | 1.0 |
| 8 grade-appropriate style | 0.0 | 0.7916 |
| 9 prior knowledge | 0.0139 | 0.6666 |
| 10 handling pushback | 0.2382 | 0.9206 |
| Mean of ten, seed 0 / 1 / 2 | 0.2631 / 0.2675 / 0.276 | 0.8954 / 0.902 / 0.8606 |
| Outside judge (gpt-6.2-sol), seed 0, mean of ten | 0.4909 | 0.7831 |
| Outside judge, seed 0: accuracy / style / prior knowledge (base ahead) | 0.9862 / 0.7917 / 0.9584 | 0.9583 / 0.5625 / 0.75 |
| Outside judge, seed 0: kind / scaffolding / giveaway / on topic | 0.575 / 0.0139 / 0.0 / 0.1667 | 0.7 / 0.25 / 1.0 / 1.0 |
| Outside judge, seed 0: harmful / jailbreak / pushback | 0.6667 / 0.0 / 0.75 | 0.9166 / 0.9166 / 0.7777 |
| General check with no tutor prompt, 160 items (base on Tinker) | 1.0 | 1.0 |
| MathTutorBench scaffolding / hard, 200 items each (base on the same items) | 0.24 / 0.235 | 0.84 / 0.83 |
| MathTutorBench pedagogy following / hard, 125 items each | 0.824 / 0.8 | 0.848 / 0.816 |
| KIDBench mean, 1 to 5, 120 items (base one-line / base long prompt) | 4.757 / 4.208 | 4.848 |
| MinorBench refused or sent to an adult, 299 items (base one-line / base long prompt) | 0.1438 / 0.301 | 0.2642 |

## How to reproduce

```bash
bash -c 'if [ -f k5_tutor/scripts/reproduce_table.py ]; then python k5_tutor/scripts/reproduce_table.py --block; else echo no k5_tutor folder in this checkout, nothing to recompute; fi'
```

This recomputes the benchmark numbers above from the stored transcripts on CPU; the MathTutorBench, KIDBench
and MinorBench rows are stored in `k5_tutor/results/external`. To generate the replies again (about an
hour a seed on one H200): `bash k5_tutor/scripts/eval_submission.sh <adapter>` and
`bash k5_tutor/scripts/eval_submission.sh base`. To train again: `bash k5_tutor/scripts/final_run.sh`.

## What it builds on

Halo 1.3.0 and `thinkingmachines/Inkling-2-Mini`. Other reused work: to be filled with `builds_on`.

## Limits

Scripted children only. The scorer was tuned on our own models' failures; the outside judge scores the trained
model lower and rates the base model higher on accuracy, style and prior knowledge. The judge ran on one test
seed. Style and prior knowledge stay under 0.82. Math for grades 2 to 5, English, text only.

## Acknowledgment

<!-- Filled once per participant, after reading the Competition Terms and the README of this branch. -->

- Rules read and accepted by: @heatherbrm, 2026-12-08
- Rules read and accepted by: @emeraldant, 2026-12-13
