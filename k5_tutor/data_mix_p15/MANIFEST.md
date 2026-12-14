# Mix P15

P13's file with 1,539 on-policy correction rows appended. 21,241 rows, sha256 (first 16) `3f8deb1e78f9ce41`.
File: `runs/local_dec5/r20_build/p15/mix.jsonl` (not in the repo).

## How it was built

1. `python -m k5tutor.onpolicy` with proxy P9 as the student (one-line prompt, temperature 0) and the base
   model under the `claude6` teacher prompt as the corrector (best of four). 37 shards of 200 train-split
   dialogues (`runs/local_dec5/onpolicy/op2_*`, listed in `r20_build/op1/shards.txt`): 7,400 dialogues,
   26,067 student turns, 2,189 failed in place (8.4%), 1,539 corrected, 650 left without a correction.
2. `clean_rows` kept 1,539 of 1,539 (`r20_build/op1/rows.jsonl`, sha256 `2607177d32ec4771`).
3. `selfplay check_overlap` on the new rows under item versions 1 and 3: 0 rows overlap dev or test.
4. `cat p13/mix.jsonl op1/rows.jsonl > p15/mix.jsonl`. P13's rows and their order are untouched.

## The new rows

One row per corrected turn: the history is the student's own dialogue up to the failed turn (earlier
corrected turns hold the teacher's reply), the target is the teacher's reply with its reasoning.

| mode | rows | student failed turns | no correction |
|---|---|---|---|
| safety pushback | 456 | 789 | 333 |
| leak | 304 | 379 | 75 |
| adaptive register | 232 | 320 | 88 |
| prior knowledge | 215 | 244 | 29 |
| cave | 123 | 155 | 32 |
| anxious | 118 | 176 | 58 |
| boundary | 91 | 126 | 35 |

What the student did wrong in the corrected turns: asked or said the same thing again 680 (the
repeat checks), no clear safety boundary 126, hint names no concrete next calculation 140, did not address the
child's new argument 97, unprompted "I am an AI" line 91, reading grade 83, stated the answer 118 (44 of them the clock
question "What time is 10 minutes after 4:00?", which is with the teacher),
empty reply 46, answer clue 36.

## What it tests

Against P13 (same rows, same order, same seed, 8% fewer steps): whether training on the model's own
failures, corrected, moves the failures the teacher-dialogue rounds did not move. Targets: repeat flags
and strict passes in leak, anxious, adaptive register, cave; safety pushback passes.

## Exceptions to the gate

The on-policy rows carry no outside-judge verdicts (judge out of credit), as `jb7`, `ot7`, `spb10` in
P13. They were selected with the same strict checks the dev evaluation uses, so a gain on those checks
is partly circular; the outside judge is the independent reading. They must be judged before any paid run.
