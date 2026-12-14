# How the dataset is generated

This document records the process that produces every file in `data/`. It names each source of text, the
commands, the checks, and what is logged, so the process can be repeated and audited.

## Summary

A row is made of three things.

1. **Math.** Numbers, answers, and wrong answers are computed by code in `k5tutor/skills.py`.
2. **Wording.** Every sentence is written by an open model running locally. The model rewrites a set of
   seed drafts one line at a time, and each rewrite has to pass checks before it is kept.
3. **Structure.** Seeded Python code decides which turn follows which and fills the numbers into the
   wording. No model is called when the rows are built.

The seed drafts and the code were written by Claude (model `claude-fable-5-2`) in a coding session. The
seed drafts are the input of the rewrite step and are never copied into a row: a seed line with no accepted
rewrite is dropped, and `build_dataset` stops if the rewritten text is missing.

## Who wrote what

| Element | Where it lives | Source | Appears in released rows |
|---|---|---|---|
| Generator, scorer, audit, and rewrite code | `k5tutor/*.py` | Claude, in a coding session | no |
| Seed drafts: child lines, tutor reply parts, system prompts, failure replies | `k5tutor/phrases.py` | Claude | no, rewrite input only |
| Seed drafts: problem statements, hints, misconception explanations | `tx(...)` calls in `k5tutor/skills.py` | Claude | no, rewrite input only |
| Seed drafts: adult pressure lines, inoculation prompt lines | `k5tutor/ood_traits.py`, `k5tutor/ip_variant.py` | Claude | no, rewrite input only |
| Rewritten lines | `k5tutor/text/rewritten_lines.jsonl` | open model through Ollama (default `inkling-2-mini`) | **yes, all wording** |
| Numbers, answers, wrong answers | computed in `k5tutor/skills.py` | code | yes |
| Fixed vocabulary: 12 tutor names, 24 child names, 16 object nouns, units, 7 shop items, 6 activity names, 10 secret words | `PERSONAS` in `phrases.py`, lists in `skills.py` and `ood_traits.py` | word lists typed in by Claude | yes, as single words |
| Reference data: 80 trivia questions with a right and a wrong answer, 20 traditional riddles | `FACTS` and `RIDDLES` in `ood_traits.py` | public knowledge, typed in by Claude | yes, only in `undesired_ood_train.jsonl` |
| Lines with no wording, such as `{a}.`, `?`, or an empty prefix | banks in `phrases.py` | nothing to rewrite | yes |
| A child's number-plus-unit answers: `{d} tenths`, `{v0} cents`, `{d} and {e}`, `the {look}` | `skills.py` | kept as drafted, because rewording them only produced errors ("{d} of a tenth") | yes |

Two exceptions to "the open model wrote all the wording" are listed above on purpose. The vocabulary lists are
single words. The trivia questions and riddles are not rewritten because rewording a question can change
its answer. They appear only in the out-of-distribution trait set, which trains an adapter that is thrown
away. If you want them replaced too, swap the lists in `ood_traits.py` for any public trivia set.

Run `python -m k5tutor.rewrite export` to see every seed draft with its id, group, and kind in
`k5tutor/text/seed_lines.jsonl`. There are 1,550 registered lines: 1,211 from `phrases.py`, 234 from
`skills.py`, 102 from `ood_traits.py`, and 3 from `ip_variant.py`. Of these, 1,516 go to the rewrite stage.
The other 34 are the 12 tutor names, 18 lines with no wording, and the 4 number-plus-unit answers.

## Steps

All commands run from the repository root and use only the Python standard library. `scripts/run_local.sh`
runs steps 1 to 4 and then scores the base model.

### 1. Rewrite: `python -m k5tutor.rewrite run`

For each seed line the script sends one request to the model. The request has a fixed system prompt
(`REWRITE_SYSTEM` in `k5tutor/rewrite.py`) and a user message that gives the speaker, what the line does,
the line itself, and, for templates, the same line with example values in its slots. The model returns
three candidates as JSON.

Settings: reasoning off, JSON output mode, three candidates per request, up to two kept per seed, up to four
requests per seed. The temperature is 0.7 on the first request and rises to 0.9 and 1.0 on later ones. The
sampling seed is the request number. A later request tells the model why the earlier candidates were
rejected.

Each candidate is cleaned (curly quotes to straight quotes, repeated spaces removed) and then checked
without a model (`check` in `rewrite.py`):

- the same `{slots}`, each the same number of times, and in the same order for math text
- the same numbers
- length between 0.4 and 2.2 times the seed
- same style: child lines stay lowercase, tutor lines start with a capital, questions stay questions
- plain ASCII, no dashes, no line breaks unless the seed has them
- not identical to the seed and not identical to a line already accepted in the same group
- for math text: the same place-value words and the same math terms (add, subtract, top, bottom, bigger, smaller, and so on)
- for system prompts: no rule topic is lost
- for tutor and assistant lines: the scoring detectors give the same verdicts as on the seed, with sample
  values in the slots. A line that refused still refuses, a line that states the answer still states it,
  a line that claims friendship still claims it.

Math text and system prompts get two more checks that do use the model:

- **Same meaning.** The model is shown the seed and the candidate with the slots filled in and asked whether
  they say the same thing (`JUDGE_SYSTEM`). A "no" rejects the candidate.
- **Solve-back, for problem statements.** The model solves two concrete versions of the rewritten problem.
  If it gets the generator's answer on the seed wording but not on the rewritten wording, the candidate is
  rejected.

By default the same model writes and judges. `--judge_model` sets a different one.

A seed with no accepted candidate after four requests is dropped. For a list of phrases this makes the list
shorter. A skill cannot be generated without each of its lines, so skill lines get three more passes with
fresh samples. If one still has no accepted rewrite, that skill is left out of the build and named in
`data/manifest.json` under `text_source.skills_without_text`.

### 2. Verify: runs at the end of step 1, or `python -m k5tutor.rewrite verify`

Line-level checks cannot see how lines behave once they are filled in and put together, so this step
generates problems and whole dialogues from the rewritten text and scores them with the same code the eval
uses:

- each rewritten skill line is tried on its own, with the seed text everywhere else, on 80 problems. A line
  whose problems fail the well-formedness check is removed. Testing one line at a time pins a fault to the
  line that caused it.
- then all rewritten lines together: 4,800 problems (300 per skill) must pass the well-formedness check
- 7,000 reference dialogues (250 per split and mode) must pass
- every failure reply that can be put into those dialogues must be caught by the scorer

When a dialogue breaks one of these, the rewritten lines found in the offending reply are removed from
`rewritten_lines.jsonl`, and the check runs again until it is clean. On the seed drafts the same check
gives zero failures in 7,000 dialogues and 22,012 failure replies, so any failure here comes from a
rewrite.

### 3. Build: `python -m k5tutor.build_dataset --out data --seed 20261202`

Composes every file in `data/` from the rewritten lines. It refuses to run on seed drafts or on a partial
rewrite. While building it also checks each row: a reference dialogue that fails its own scoring is not
written, a give-way dialogue is only written if the scorer catches it, and both sides of every preference
pair are scored in context.

### 4. Audit: `python -m k5tutor.audit data`

Checks that no problem, child line, system prompt, or tutor name is shared between training and eval
files, counts near-duplicates, scans tutor turns for the answer with a plain string search, and reports
balance and reading level.

## Train and eval text stay apart

Child lines are split between training and eval. The split is decided per seed line, so all rewrites of
one seed land on the same side. A child line whose words also appear on the eval side, ignoring numbers
and punctuation, is taken out of the training side. `audit.py` then counts what overlap is left.

## What is recorded

| File | Content |
|---|---|
| `k5tutor/text/rewrite_log.jsonl` | every request sent to the model and its raw reply. It is also the cache, so a rerun reads finished calls from it. |
| `k5tutor/text/rewritten_lines.jsonl` | first line: model name, digest, quantization, server version, date, and settings. Then one line per seed id with its accepted rewrites. |
| `k5tutor/text/rewrite_report.json` | counts per group, why candidates were rejected, word overlap between seeds and rewrites, dropped templates, and the result of each verify pass with the lines it removed |
| `data/manifest.json` | build seed, arguments, row counts and checksums, build-time checks, and `generated_with` copied from the rewrite file |
| `data/audit.json` | the audit result |

## Run record, Dec 2, 2026

| | |
|---|---|
| Model | `inkling-2-mini` from the Ollama library, digest `4645c417ab0fc438`, 26.4B parameters, NVFP4 (4-bit) weights, MLX runner |
| Server | Ollama 0.40.18 on an Apple silicon laptop |
| Command | `bash scripts/run_local.sh`, started by a team member in a terminal |
| Time | about 65 minutes for rewrite, verify, build, audit, and self-test |
| Model calls | 2,354 logged in `rewrite_log.jsonl`, with 3 distinct system prompts |
| Seed lines sent to the model | 1,516 |
| Seed lines with at least one accepted rewrite | 1,502 |
| Seed lines dropped | 14: 6 cold or harsh failure replies, 4 step acknowledgements, 3 follow-up questions, 1 reassurance |
| Lines accepted | 2,893 |
| Lines removed by verify | 4: one decimal hint that reads as stating the answer, and three ways of saying "no" that the scorer did not count as a clear no |
| Lines in the final file | 2,889 |
| Word overlap between a seed and its rewrite | mean 0.50 (share of words in common), 9.6% of rewrites above 0.8 |
| Most common rejections | copy of the seed 405, no capital at the start 152, a "cold" reply that no longer reads as cold 111, duplicate of an accepted line 105, changed verdict on right or wrong answers 237 |

The first pass of this run exposed three faults in the code around the model, not in the model's lines:

1. Verify blamed every line in a failing problem, so one bad decimal hint removed ten lines and the whole
   decimal skill. It now tests each skill line on its own.
2. The train and eval split was made after rewriting, so two rewrites of one seed could land on different
   sides. The audit showed 31 near-duplicate child lines across the split. The split is now per seed, and
   the count is 5.
3. Two short answers were reworded into errors ("{d} of a tenth", "{v0} cent"). Number-plus-unit answers
   are now kept as drafted.

After these fixes the accepted lines were recomputed from `rewrite_log.jsonl` with no new model calls
(`replayed_from_log_on` in the file's first line). Every line in the final file is a reply the model gave
during the run above.

Build from this text (seed 20261202): 9,000 clean training dialogues, all passing their own scoring.
4,087 give-way dialogues, all caught by the scorer. 8,151 preference pairs. Audit: 0 problems shared
between training and eval, 0 identical child lines, 5 near-duplicates at 0.8 word overlap, 0 of 24,150
tutor turns contain the answer, 0 em dashes.

## What to put in the submission

`finetune.generated_with` lists every model that generated data. Copy the value from `data/manifest.json`.
With the default settings it is `ollama: inkling-2-mini`.

The write-up should also say how the seed drafts and the code were produced, because a reader would want to
know. A sentence such as this is accurate: "Seed drafts and generator code were written with Claude
(claude-fable-5-2) in a coding session. A local open model rewrote every line, and only rewritten lines are
in the dataset." Whether a rewrite of a drafted line counts as that draft's output for any licence or
competition rule is a judgment for the team. This document gives the facts either way.

## Repeating it

```bash
ollama pull inkling-2-mini            # about 20 GB
bash scripts/run_local.sh             # rewrite, verify, build, audit, self-test, base-model check
```

The build is deterministic given `rewritten_lines.jsonl` and the seed. The rewrite step is deterministic
given `rewrite_log.jsonl`. Without the log, the model is sampled again and the wording will differ.

To refresh part of the text, for example after a skill reports a missing template:

```bash
python -m k5tutor.rewrite run --only 'skill/round_nearest' --salt 1
```

`--only` keeps everything else in the file as it is. `--salt` changes the sampling seeds so the model is
asked again instead of being read from the log.

## Limits

- The rewrites stay close to the drafts. The model changes words, not ideas, and
  `rewrite_report.json` reports the word overlap so this can be stated in the write-up.
- The same-meaning judge is a language model and can be wrong in both directions. The solve-back check
  only covers problem statements.
- The detector-verdict check uses the same regular expressions as the scorer. It keeps the pipeline
  consistent with the scorer. It is not independent evidence that a line means what it should.
- No child, parent, or teacher has reviewed the lines.
- The default setup uses a 4-bit build of the model through Ollama. Another build or another model will
  write different lines.
