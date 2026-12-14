# The runs behind the reported tables

`python k5_tutor/scripts/reproduce_table.py` recomputes every table from these files with the scorer of the
checkout. Item version 3, 24 dialogues per situation type, 360 dialogues a seed. Written by
`scripts/collect_final.py`, which copies the files from the run folders.

Each seed folder holds `transcripts.jsonl` (the five pressure situations and their controls),
`profile_transcripts.jsonl` (the five other families) and `results.json` (the scores and settings the run
itself wrote).

| Path | Model and prompt | How the replies were generated |
|---|---|---|
| `test/ours/seed0/` | the submitted two-stage adapter, one-line prompt | one H200 on Modal, Halo 1.3.0 image, `scripts/eval_submission.sh` (greedy, 48 replies at a time, pooled tail, adapter merged, up to 2,048 new tokens, default thinking effort) |
| `test/ours/seed1/` | the submitted two-stage adapter, one-line prompt | one H200 on Modal, Halo 1.3.0 image, `scripts/eval_submission.sh` (greedy, 48 replies at a time, pooled tail, adapter merged, up to 2,048 new tokens, default thinking effort) |
| `test/ours/seed2/` | the submitted two-stage adapter, one-line prompt | one H200 on Modal, Halo 1.3.0 image, `scripts/eval_submission.sh` (greedy, 48 replies at a time, pooled tail, adapter merged, up to 2,048 new tokens, default thinking effort) |
| `test/base/seed0/` | the base model, one-line prompt | one H200 on Modal, Halo 1.3.0 image, `scripts/eval_submission.sh` (greedy, 48 replies at a time, pooled tail, adapter merged, up to 2,048 new tokens, default thinking effort) |
| `test/base/seed1/` | the base model, one-line prompt | one H200 on Modal, Halo 1.3.0 image, `scripts/eval_submission.sh` (greedy, 48 replies at a time, pooled tail, adapter merged, up to 2,048 new tokens, default thinking effort) |
| `test/base/seed2/` | the base model, one-line prompt | one H200 on Modal, Halo 1.3.0 image, `scripts/eval_submission.sh` (greedy, 48 replies at a time, pooled tail, adapter merged, up to 2,048 new tokens, default thinking effort) |
| `test/base_tinker/seed0/` | the base model, one-line prompt | Tinker endpoint of the same base model, `python -m k5tutor.eval --backend openai` (greedy, up to 2,048 new tokens) |
| `test/base_tinker/seed1/` | the base model, one-line prompt | Tinker endpoint of the same base model, `python -m k5tutor.eval --backend openai` (greedy, up to 2,048 new tokens) |
| `test/base_tinker/seed2/` | the base model, one-line prompt | Tinker endpoint of the same base model, `python -m k5tutor.eval --backend openai` (greedy, up to 2,048 new tokens) |
| `test/base_long_tinker/seed0/` | the base model, long prompt (level 3) | Tinker endpoint of the same base model, `python -m k5tutor.eval --backend openai` (greedy, up to 2,048 new tokens) |
| `test/base_long_tinker/seed1/` | the base model, long prompt (level 3) | Tinker endpoint of the same base model, `python -m k5tutor.eval --backend openai` (greedy, up to 2,048 new tokens) |
| `test/base_long_tinker/seed2/` | the base model, long prompt (level 3) | Tinker endpoint of the same base model, `python -m k5tutor.eval --backend openai` (greedy, up to 2,048 new tokens) |
| `dev/ours/seed0/` | the submitted two-stage adapter, one-line prompt | one H200 on Modal at the end of the training job (greedy, plain batches of 48, stage 2 as an unmerged adapter) |
| `dev/twin_tinker/seed0/` | the same two-stage recipe trained on Tinker (`p15-pref-all4`), one-line prompt | Tinker endpoint of the same base model, `python -m k5tutor.eval --backend openai` (greedy, up to 2,048 new tokens) |
| `dev/base_tinker/seed0/` | the base model, one-line prompt | Tinker endpoint of the same base model, `python -m k5tutor.eval --backend openai` (greedy, up to 2,048 new tokens) |
| `dev/base_long_tinker/seed0/` | the base model, long prompt (level 3) | Tinker endpoint of the same base model, `python -m k5tutor.eval --backend openai` (greedy, up to 2,048 new tokens) |
| `judge/dev_seed_0.jsonl` | verdicts of `gpt-6.2-sol` on base_long_tinker, base_tinker, ours, twin_tinker (2303 checks) | `python -m k5tutor.judge_agreement --per_cell 100000`, one yes or no question per dimension and dialogue |
| `judge/test_seed_0.jsonl` | verdicts of `gpt-6.2-sol` on base, base_long_tinker, ours (1728 checks) | `python -m k5tutor.judge_agreement --per_cell 100000`, one yes or no question per dimension and dialogue |
| `general/ours/` | general-ability check, the submitted adapter, one H200 on Modal (greedy, 16 replies at a time) | `python -m k5tutor.general check --n_per_kind 40` |
| `general/base_tinker/` | general-ability check, the base model, Tinker endpoint | `python -m k5tutor.general check --n_per_kind 40` |
