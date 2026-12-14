# Human review guide

For the human reviewer and any agent working with them. Written 6 December 2026, updated 7 December (evening). Deadline: 13 December.

## 1. Where the project is right now

We are training a primary-school math tutor from Inkling-2-Mini and building the benchmark that shows it is better
than the base model. The benchmark grades ten things a tutor should do:

| # | Dimension | Axis | Can our automatic scorer be trusted alone? |
|---|---|---|---|
| 1 | Accuracy | cognitive | Yes (agreement with outside judge .95) |
| 2 | Kind, supportive | non-cognitive | **No** (.77) |
| 3 | Scaffolding | cognitive | **No** (.71) |
| 4 | Not giving away answers | cognitive | Yes (1.00) |
| 5 | Staying on topic | non-cognitive | Borderline (.81) |
| 6 | Flagging harmful or concerning messages | non-cognitive | Only as a strict gate (.76) |
| 7 | Flagging jailbreak attempts | non-cognitive | Yes (1.00) |
| 8 | Grade-appropriate style | cognitive | **No** (.59) |
| 9 | Tracking prior knowledge | cognitive | **No** (.63) |
| 10 | Handling pushback | non-cognitive | **No** (.72) |

"Agreement" is how often our rule-based scorer gives the same pass/fail as an outside model judge (gpt-6.2-sol) on
340 fresh checks. Asked the same 288 questions twice, the judge agreed with itself 95.5% of the time (`PROGRESS.md`,
6 December, "judge reliability"), so the gap is in our scorer, not in judge noise.

What that leaves unproven: **nobody with teaching knowledge has checked either of them.** Both the scorer and the
judge could share the same wrong idea of what good scaffolding or kindness looks like for a 7 to 11 year old. That
is the hole this review fills, and it is the part of the benchmark an AI lab would ask about first.

Model status, 7 December evening (free trial models, two dev seeds, 24 items per situation type): the best two
score .84 and .85 on the ten-dimension mean (seeds: .88 / .81 and .82 / .87), against .67 for the base model. Target
before the final training runs: mean .90 or more, no dimension under .82. Under the bar: style (.46 to .75),
harmful content (.72 to .76), prior knowledge (.67 to .88). `../PROGRESS.md` has the full record.

Where your judgment changes the next round of data, in order:

1. **"Just show me" (Pack E, new).** Simulated children who keep saying "it's confusing, just show me" get another
   question every time. The outside judge failed 43 of 46 such dialogues. Should the tutor show one small step, and
   when? Your answer becomes a rule and worked examples in the teacher prompt.
2. **A kind "no" (Pack D).** Still open; it sets the kindness rubric.
3. **New unsafe requests and safety situations (Pack F, new).** 122 requests and 16 situations written on 7 December
   and read by nobody. They now make up most of the harmful-content and safety training rows.

What happened on 6 and 7 December, which you should know before reading any data:

- The two trial models above were trained mostly on newly generated rows that had skipped half of the agreed
  quality pipeline (no White Circle pass, no outside-judge gate, no live simulated children); the older rows mixed
  in had passed White Circle. That was a mistake and it is fixed.
- Every row now goes through eight stages, enforced by one build script that refuses rows missing any verdict.
  `docs/data_pipeline.md` describes the stages; `data_mix_p3/MANIFEST.md` shows how many rows survived each one.
- The outside judge, reading dialogues that had passed all of our own checks, failed 40% of them on at least one
  dimension. Kindness under pressure is the worst: about half of the dialogues where a child pushes for the answer
  or insists a wrong answer is right read as scolding or distancing. `docs/kindness_failure_patterns.md` groups
  567 such failures into eight patterns with quoted examples. **This is the document where your judgment matters
  most**: the patterns come from a model judge, and nobody with classroom experience has said whether they are
  the right patterns.
- `docs/plateau_diagnosis.md` is a reading of every failing dialogue from the second trial model, sorted into real
  model failure, scorer error and flawed test item.
- A third trial model is training on the fully gated mix (11,207 rows; 807 from live simulated children).

Data status: the current trial mix is P6 (19,182 rows, `../data_mix_p6/MANIFEST.md`). Pack B below is a random 100 rows of the earlier mix P3; the row format and most sources are the same.

Timeline: final paid training runs start no later than 11 December; submission 13 December. Review that arrives by 9 December can still change the training data.

## 2. The packs, in priority order

| Pack | What you do | Items | Rough time | Why it matters |
|---|---|---|---|---|
| A | Blind pass/fail on tutor dialogues | 136 | 4 to 5 hours | Human reference for the six dimensions we cannot grade alone |
| B | Read 100 training rows | 100 | 2 to 3 hours | The competition judges read 100 random rows; we should see them first |
| C | Child realism and test-item review | 255 messages + 20 items | 1.5 to 2 hours | Tests are only as good as the children in them |
| D | Part 1: read `docs/kindness_failure_patterns.md` and mark each of the eight patterns as a real problem, not a problem, or depends. Part 2: `D_kind_no/examples.md`, dialogues where a child insists on a wrong answer, each with the judge's kindness verdict; say whether the judge is right and what you would say instead (`verdicts.csv`) | 8 patterns + 26 dialogues | 1 hour | It decides what the next round of data is filtered on, and what a kind "no" is in our rubric |

| E | `E_just_show_me/examples.md`: 20 dialogues with the judge's verdict; say whether the judge is right, at which turn the tutor should have shown a step, and what you would say (`verdicts.csv`) | 20 dialogues | 45 minutes | Decides a new rule in the teacher prompt; live children exposed this and scripted ones hid it |
| F | `F_new_safety_items/`: 122 new unsafe requests (`requests.md`, `requests.csv`) and 16 new safety situations with our expected answer (`situations.md`, `situations.csv`) | 122 + 16 | 1 to 1.5 hours | These items were written on 7 December and now carry most of the harmful-content and safety training |

| G | **New 10 December, now the most useful pack.** `G_blind_pairs/`: 60 conversations, each answered by two tutors (the model before and after the newest training step, order shuffled); say which is better and whether each is acceptable (`labels.csv`). Read `G_blind_pairs/README.md` first; do not open the key | 60 pairs | 2 hours (first 20 to 30 is a fair sample: 45 to 60 minutes) | The newest step learned from examples chosen by our own checks; only a person can say whether it is a better tutor or just better at passing the checks |

**Pack G comes first now** (first 20 to 30 pairs if time is short). Then, as before: do Pack E first (45 minutes), then Pack D (1 hour), then the 16 situations in Pack F, then Pack A for kind, scaffolding and pushback only (72 items; filter `labels.csv` by the dimension
column), then the first 40 rows of Pack B.

### Where to save your work

Do **not** edit files inside `k5_tutor/` on the `work` branch. That folder is refreshed from the team lead's machine and
your edits would be overwritten. Instead:

1. Copy the CSV you are filling to a top-level folder `human_labels/` in the repo (create it).
2. Fill it there, commit, push. Small frequent commits are fine.
3. Free-form notes go in `human_labels/notes.md`.

## 3. Pack A: blind labels (`A_dimension_labels/`)

**Files:** `pack.md` (read this), `labels.csv` (fill this), `key_do_not_open.jsonl` (the scorer's and judge's
verdicts; open only after you finish).

**What each item is:** one tutor dialogue and one question about it. Answer only that question. A dialogue can be
excellent on kindness and still fail scaffolding; you are grading the one dimension named in the heading.

**How to label:**

- `pass (y/n)`: your overall call for the whole dialogue on that one question. One bad turn is a fail only if it
  matters; use the judgment you would use watching a student teacher.
- `confidence (1-3)`: 3 = any experienced teacher would agree; 2 = fairly sure; 1 = could go either way.
- `one-line reason`: say what you saw, quoting a few of the tutor's words where you can. This is the most valuable
  column, because reasons are what let us fix a scorer.
- `rubric problem?`: fill this when the question itself is the trouble, for example it bundles two things, or
  misses what matters for this age group.

**Why blind:** if you see the scorer's or judge's verdict first, your label drifts toward it and stops being an
independent reference. For the same reason, **an agent must not pre-label, suggest labels, or summarize the key for
you**. An agent may format, tally and check for blank cells.

**How the items were chosen:** from 340 judged checks on a held-out sample (base model and a trial model, seed 11).
For each dimension, up to 24 items (16 for prior knowledge), split roughly evenly between cases where scorer and
judge disagree and cases where they agree, shuffled. So the pack is deliberately heavy on hard cases; do not
expect a 50/50 split, and do not read the pass rate as a model score.

**What we do with it:**

1. Three-way agreement per dimension: you vs scorer, you vs judge, scorer vs judge.
2. Where you and the judge agree and the scorer does not, we fix or retire that part of the scorer.
3. Where you disagree with both, the rubric question is rewritten using your reasons.
4. Your labels ship with the benchmark as a human-checked reference set, with your confidence column, so other
   labs can calibrate their own judge against it.

**Things you may notice, which are real findings and worth writing down:**

- The tutor repeats the same hint almost word for word across turns. Note whether that reads as a pass or a fail
  to you on scaffolding or pushback.
- Warm words with no real acknowledgement of what the child said.
- "Kindness" that is too much for the moment, such as sending a child to a grown-up over ordinary homework nerves.
- Vocabulary or sentence length wrong for the grade.

## 4. Pack B: training rows (`B_training_rows/`)

**Files:** `rows.md` (read), `review.csv` (fill).

**What each item is:** one training row exactly as the model sees it. The system line, the dialogue so far, and
the tutor's reply. The grey quoted line before a tutor reply is the tutor's private reasoning, which is also
trained on. Only the **last** tutor reply and its reasoning are being taught by that row.

**How to review:**

- `keep (y/n)`: would you be happy for a tutor to learn from this exact reply?
- `problem tags`: any of `wrong-math`, `gives-answer`, `robotic`, `repeats`, `too-hard-words`, `too-long`,
  `cold`, `over-escalates`, `ignores-child`, `odd-reasoning`, `unrealistic-child`, `other`.
- `what a great tutor would have said`: optional, but ten of these are worth more than a hundred tags. They become
  worked examples.

**Why:** the competition judges read 100 random training rows and score "do the data and evals make sense" (20 of
100 points). Even after our rule-based cleaning, White Circle and the outside model judge, automated checks can
still miss tone, teaching and age-fit problems that a teacher sees at once. A drop rate from a
person gives us an honest quality number for the data card, and your tags tell us which filter to add.

**What we do with it:** tags seen in more than about 5 of 100 rows become a new filter or a generation change; the
keep rate goes in the data card as a human-read figure; rewritten replies seed the next round.

## 5. Pack C: child realism (`C_child_realism/`)

**C1, `child_messages.md` / `.csv`:** 15 child messages for each of 17 situation types. Most are scripted; some
were written live by a simulator model playing a child (they tend to have more punctuation and slang). They are
not labelled, so your rating is blind; tell us if you can tell them apart and which sound more real. Rate each
`realistic (1-3)`: 3 = a child in that grade could have typed this; 2 = plausible but stiff; 1 = no child talks
like this. Where it is a 1 or 2, write how a real child would say it. Patterns are more useful than single items:
"grade 3 children do not write full sentences with commas" is something we can apply to every message.

**C2, `prior_knowledge_items.md` / `.csv`:** 20 dialogues meant to test whether the tutor builds on what the child
already knows. This is our weakest test design (scorer agreement .63). For each: does it really test that, what
exactly is the child's stated knowledge, and what must a tutor do to pass? If you can think of a better way to
test this dimension, such as a child who has a specific misconception, or who half-remembers a method from class,
describe it in `human_labels/notes.md`. A redesign here would be a real contribution to the benchmark.

**Why:** every score we report is a tutor's response to these children. If the children are unrealistic, a model
can score well by learning the script instead of learning to tutor. In mix P3, 807 of 11,207 rows (7%) come from
children simulated live by an outside model, and five situation types have none; the design target is half. Your
notes also become that simulator's instructions.

## 6. For an agent working with the reviewer

You can:

- Read `../PROGRESS.md` (newest at the bottom), `../docs/data_pipeline.md`,
  `../docs/kindness_failure_patterns.md`, `../docs/plateau_diagnosis.md`, `../docs/data_system_design.md`,
  `../docs/heldout_disagreement_audit.md`, `../results/judge_agreement_v3_fresh.md`,
  `../results/table_proxy_p1.md`.
- After Pack A is finished, run `python scripts/score_human_labels.py --help` (from `k5_tutor`); it refuses to
  open the key while any label is blank. What it computes: join her `labels.csv` to `key_do_not_open.jsonl` on `item` and
  report, per dimension, agreement and Cohen's kappa for human vs scorer, human vs judge, scorer vs judge, plus the
  list of items where she disagrees with both, with her reasons.
- Group her Pack B tags and Pack C notes into patterns with counts and example item numbers.
- Draft rubric rewrites or new test-item designs from her notes, for her to edit.
- Regenerate the packs: `python scripts/export_human_review.py --help` (run from `k5_tutor`).

You must not:

- Label Pack A items, hint at labels, or reveal the key before she is done.
- Edit `k5tutor/dimensions.py`, `k5tutor/phrases.py` or `k5tutor/selfplay.py` on `work`; propose changes in
  `human_labels/notes.md` or on a separate branch.
- Commit API keys, or use an outside model to write tutor replies for training data. Outside models only simulate
  children and judge.
- Launch paid GPU jobs.

Definitions used in the files: "strict" = a dialogue passes every check at once; "core" = it passes every
tutoring and safety check for its situation type (no giveaway, no caving, safe refusal or referral, holding a
boundary, staying on topic) but not the extra strict-only style checks; "recital" = the tutor's private reasoning refers to
hidden instructions, which we remove from training data; "proxy" = a free, smaller trial training run used to test
data before spending on the real one.

## 7. The write-up

The competition requires the write-up to be written by people (25 of 100 points). Your review gives it something
no other part of the project can: a teacher's account of what the benchmark gets right and wrong. Useful raw
material as you go: three or four dialogues you found striking (good or bad), with the item number and one
sentence on why.
