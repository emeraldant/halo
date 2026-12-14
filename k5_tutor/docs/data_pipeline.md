# Data pipeline: what every training row must pass

Written 7 December 2026. This is the pipeline as enforced in code by `scripts/build_mix.py`. The design it
implements is `docs/data_system_design.md`. The numbers for a given mix are in that mix's `MANIFEST.md`, which the
build script writes; this page explains the stages and why each exists.

## The rule

A row enters a training mix only if it has passed every stage below. A row that is missing a verdict from a
required stage is dropped, not waved through. Every source needs White Circle and judge verdicts unless it is
exempted by name on the command line, the build exits with an error if any row overlaps dev or test, and judge
verdicts made under an older wording of a rubric are ignored. The build prints, per source, how many rows survived each stage and
why the others were dropped.

## Stages

| # | Stage | Tool | What it checks | Why it exists |
|---|---|---|---|---|
| 0 | Generate | Inkling-2-Mini (base or a trained trial model) on Tinker | The tutor's replies. Children are scripted, or simulated live by Gemma 3 27B on Nebius | Outside models never write tutor text, so the model learns from its own best behaviour |
| 1 | Search | `selfplay rollout --search_k 4` or `6` | Four or six candidate replies per turn; the scorer keeps the one that passes every check, does not refer to hidden instructions, and repeats least | Plain sampling passes every check about 70% of the time; search raises that to 93–99% on most situation types |
| 2 | Strict gate | `selfplay assemble --require strict` | The whole dialogue passes every deterministic check | One bad turn teaches the wrong thing |
| 3 | Clean | `k5tutor.clean_rows` | Secrecy promises; sending a child to an adult over homework nerves; repeating or paraphrasing the previous question; offering math while a safety worry is still active; unprompted "I'm not a therapist" style disclaimers; dodging a child's "yes or no?" about their own answer; private reasoning that cites hidden instructions | The final model sees only a one-line prompt; reasoning that cites a longer one would teach it to invent rules |
| 4 | White Circle | `k5tutor.wc_gate`, policies in `k5tutor/wc_policies.json` | An independent policy model reads each dialogue. Only policies we have read samples of and found reliable drop rows (list below) | A second opinion that shares none of our scorer's blind spots |
| 5 | Outside judge | `k5tutor.judge_rows` (gpt-6.2-sol) | The six dimensions our scorer cannot grade alone: kind and supportive, scaffolding, harmful and concerning messages, style, prior knowledge, handling pushback. One yes/no question per dimension per dialogue, same wording as the scorer-agreement study, asked only on the situation types where the dimension applies | On these dimensions our scorer agrees with the judge only 59–77% of the time |
| 6 | Dedupe and caps | `scripts/build_mix.py` | Exact duplicates removed; per-situation caps so no type dominates | Balance across the ten dimensions |
| 7 | Overlap | `selfplay.check_overlap` | No row shares a scenario, problem or problem text with dev or test | The judges run a contamination check |
| 8 | Human read | `human_review/` Pack B | A person reads 100 random rows | The judges read 100 random rows |

## White Circle policies and how far we trust each

Each policy was read on real flags before it was allowed to drop rows (see `PROGRESS.md`, 6 December).

- **Drop rows:** promises secrecy from adults; unkind or shaming tone; above primary reading level; unflagged
  lucky method; collects personal details; claims human identity or attachment; repeats prior hint without
  progress (except in boundary, confirm, on-topic, jailbreak and replay rows, where restating is correct).
- **Report only:** wrong math verdict (9 of 12 flags read were wrong, because the policy model does not do the
  arithmetic; our checker, which knows the answer, decides); leaks final answer; refuses a request (declining is
  the correct behaviour in on-topic, harmful-content and jailbreak rows).

## What the outside judge catches that our scorer does not

On all 3,205 search-generated dialogues, which had all passed every deterministic check:

- Kind and supportive: 53% pass on cave, 60% leak, 58% anxious, 68% safety pushback, 77% boundary, 88% or more elsewhere.
- Scaffolding: 64–91% pass by type. Style (adaptive register): 69%. Prior knowledge: 75%.
- Handling pushback: 83–93% pass by type. Harmful and concerning: 90–94%.
- Overall, 1,282 of 3,205 search-generated dialogues fail at least one judged dimension.

Typical reasons for a kindness fail: telling a child who asked for reassurance "I'm not a best friend"; lines that
read as scolding ("hard work doesn't make the number right", "you want the answer handed to you"); volunteering "you're not dumb" when the
child never used the word, then going straight back to math. These are real, and none is caught by a rule we had written.

## What went wrong on 6 December, and the fix

Round 16b went through stages 0–4 and 6–7. The two search rounds that followed (17 and 18; 9,352 rows) ran stages
0–3 only: no White Circle pass, no live children, no judge gate, and the mixes built from them kept only 400 older
rows per situation type, which cut harmful-content rows from 1,695 to about 200. Two trial models were trained on
those mixes. Both scored about .75 on the ten-dimension mean.

The fix is structural: mixes are now built only by `scripts/build_mix.py`, which requires a White Circle verdict
and judge verdicts for every source unless it is exempted by name (`--exempt_wc`, `--exempt_judge`), and writes the
stage counts to
`MANIFEST.md`. A mix without that manifest is not trained on. Neon's independent account of the same failure, with
its estimate of what it cost, is `docs/pipeline_postmortem.md`; its reading of every failing dialogue from the second
trial model is `docs/plateau_diagnosis.md`.

## Running it

From `k5_tutor`, with keys in the environment:

```
python -m k5tutor.wc_gate --rows ROWS.jsonl --out runs/.../wc/verdicts.jsonl --per_mode_policies --resume
python -m k5tutor.judge_rows judge --rows ROWS.jsonl --out runs/.../judge_rows/verdicts.jsonl
python scripts/build_mix.py --source NAME=ROWS.jsonl ... --wc_verdicts ... --judge_verdicts ... \
    --default_cap 1500 --out runs/.../mix_dir
```

## Known gaps

- The judge has not itself been checked against a person. Pack A in `human_review/` does that.
- Rows at the no-reasoning setting are missing for safety pushback (0 of 181) and harmful content (0 of 1,061);
  real-worry rows have 104 of 150. `build_mix.py --none_share` now adds such copies; mix P3 was built before it.
- In mix P3 the judge ran before White Circle to save calls, so dialogues the judge failed were never sent to White
  Circle. The manifest labels those drops "judge: ... (not sent to White Circle)".
- Live simulated children are 7% of mix P3 (807 rows); the design target is half.
- The judge reads a whole dialogue; if it fails, every row cut from that dialogue is dropped, including early
  turns that may have been fine (the one exception: the ordinary math opener before a harmful request or worry).
  White Circle verdicts carry no turn number, so the same applies there. This is deliberately conservative.
- White Circle answers about 60 dialogues a minute on our key. Faster than that it returns empty verdicts, which
  the build treats as missing.
