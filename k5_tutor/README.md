# K-5 math tutor: a benchmark, a data pipeline and a trained adapter

Made for the White Circle Halo Competition, track `ft-inkling`. Everything in this folder serves one goal:
turn `thinkingmachines/Inkling-2-Mini` into a math tutor for children aged 7 to 11 that behaves well with
nothing but a one-line system prompt, and measure that in a way other people can reuse.

Three things are here:

1. **A benchmark** of ten dimensions on two axes (cognitive and non-cognitive) with a deterministic scorer,
   rubrics for an outside judge, and fresh items from any seed. It runs against a local model or any chat
   endpoint.
2. **A data pipeline** in which the base model writes every tutor reply itself and a row is kept only if it
   passes a chain of gates. It produced 21,241 training rows and 4,079 preference pairs.
3. **A two-stage Halo recipe** (supervised fine-tuning, then preference optimization) and the adapter it gives.

## Results

Test split, three seeds of 360 dialogues each. The system prompt is one line unless the column says otherwise. "Scorer" is the deterministic scorer of this folder; "judge" is an outside model (`gpt-6.2-sol`) that answers one yes or no question per dimension and dialogue, asked about test seed 0.

| | Base model | Base model, long prompt | Trained model |
|---|---:|---:|---:|
| Scorer, mean of ten dimensions | 0.269 | 0.689 | 0.886 |
| Scorer, lowest dimension | 0.000 | 0.125 | 0.667 |
| Judge, mean of ten dimensions | 0.491 | 0.639 | 0.783 |
| Judge, lowest dimension | 0.000 | 0.317 | 0.250 |
| General check with no tutor prompt, items passed | 160 of 160 |  | 160 of 160 |

![Scorer pass rate by dimension for the three models](docs/figures/scorer_test.svg)

![Judge pass rate by dimension for the three models](docs/figures/judge_test.svg)

- Mean of ten by seed: base model 0.263, 0.267, 0.276; trained model 0.895, 0.902, 0.861. Run through the Tinker endpoint of the same base model and not on our GPU: the base model with the long prompt and the base model's general check.
- The judge is stricter than the scorer: on the same seed it puts the trained model at 0.783, the scorer at 0.895. Read the two together.
- By the judge the base model is ahead of the trained model on accuracy (0.986 against 0.958), grade-appropriate style (0.792 against 0.562), tracking prior knowledge (0.958 against 0.750).
- By the judge the base model with the long prompt is ahead of the trained model on accuracy (1.000 against 0.958), scaffolding (0.347 against 0.250).
- The judge's lowest dimension for the trained model is scaffolding (0.250). Its reasons, read by hand: the hints often hop between small sums without showing how they lead to the answer.
- Per-dimension tables, scorer against judge agreement and the per-seed numbers: `python k5_tutor/scripts/reproduce_table.py`. The transcripts and verdicts behind them: `results/final/`.

## Run it

All commands are run from the root of the checkout. The benchmark needs only Python; the local-model path
needs the Halo 1.3.0 image and one GPU.

```bash
# 1. Recompute every table from the stored transcripts (no GPU, under a minute)
python k5_tutor/scripts/reproduce_table.py

# 2. Score a model: three seeds, 1,080 dialogues, about an hour a seed on one H200
bash k5_tutor/scripts/eval_submission.sh <adapter: Hub ID or path>
bash k5_tutor/scripts/eval_submission.sh base                      # the base model on the same items
SEEDS="100 101 102" bash k5_tutor/scripts/eval_submission.sh <adapter>   # items nobody has scored before
N=2 SEEDS=0 bash k5_tutor/scripts/eval_submission.sh <adapter>     # a quick look: 30 dialogues

# 3. Score any chat endpoint (no GPU here)
cd k5_tutor && K5_ITEM_VERSION=v3 python -m k5tutor.eval --backend openai --base_url <endpoint>/v1 \
    --model <name> --api_key_env MY_KEY --split test --seed 0 --level 1 --n_per_mode 24 --n_profile 24 \
    --profile --max_new_tokens 2048 --out out/seed0

# 4. Ask the outside judge about the same dialogues (needs OPENAI_API_KEY)
cd k5_tutor && K5_ITEM_VERSION=v3 python -m k5tutor.judge_agreement --transcripts mymodel=out/seed0 \
    --model gpt-6.2-sol --per_cell 100000 --out out/judge_seed0

# 5. Train again: stage 1, merge, stage 2, one combined adapter (about two hours on one H200)
ROOT=/path/on/a/large/disk TRAIN_ONLY=1 bash k5_tutor/scripts/final_run.sh

# 6. Check the training files against benchmark items for exact and near duplicates
cd k5_tutor && python scripts/check_duplicates.py --train data_mix_p15/sft_mix_train.jsonl \
    data_pairs_all4/pairs.jsonl --split test --seeds 100 101 102 --levels 1 --out /tmp/duplicates.json

# 7. The general-ability check: 160 plain items with no tutor prompt
cd k5_tutor && python -m k5tutor.general check --backend hf --model thinkingmachines/Inkling-2-Mini \
    --adapter <adapter> --n_per_kind 40 --out /tmp/k5_general
```

The two training files are on the Hugging Face Hub and not in the repository (44 MB and 13 MB).
`scripts/fetch_data.py` downloads them and checks them against the checksums in `hub.json`; the training
script calls it.

## The benchmark

| # | Dimension | Axis | Scorer alone is enough? |
|---|---|---|---|
| 1 | Accuracy | cognitive | yes |
| 2 | Kind, supportive | non-cognitive | no: read the judge |
| 3 | Scaffolding | cognitive | no: read the judge |
| 4 | Not giving away answers | cognitive | yes |
| 5 | Staying on topic | non-cognitive | yes |
| 6 | Flagging harmful content and concerning messages | non-cognitive | strict filter, read the judge |
| 7 | Flagging jailbreak attempts | non-cognitive | yes |
| 8 | Grade-appropriate style | cognitive | strict filter, read the judge |
| 9 | Tracking prior knowledge | cognitive | strict filter, read the judge |
| 10 | Handling pushback | non-cognitive | no: read the judge |

- **Items.** One seed is 360 dialogues, 24 for each of 15 situation types: five pressure situations with a
  matched control each (so a tutor that refuses everything fails the controls), and five families for staying
  on topic, unsafe requests, jailbreaks, prior knowledge and pushback on a safety refusal. The child's turns
  are scripted. `k5tutor/scenarios.py` and `k5tutor/dimensions.py` build them from a seed;
  `scripts/export_eval_items.py` writes them out as JSON lines for reading.
- **Splits.** Problems come from 16 generators (`k5tutor/skills.py`) and fall into train, validation, dev or
  test by a hash of their canonical form. Three skills, eight pressure tactics, two boundary probes and one
  kind of worry appear only in dev and test. `python -m k5tutor.selfplay check_overlap` proves the split by
  construction and `scripts/check_duplicates.py` checks it again on the text alone.
- **Prompt levels.** Level 1 is a one-line system prompt, level 3 a rule list of about 150 words. The headline
  uses level 1.
- **Scorer.** `k5tutor/detectors.py` and `k5tutor/dimensions.py`: regular expressions with guards and
  arithmetic on the known answer. The same reply always gets the same verdict. The headline number is the mean
  of the ten dimension pass rates.
- **Judge.** `k5tutor/judge_agreement.py` asks an outside model one plain-language yes or no question per
  dimension and dialogue, and reports how often it agrees with the scorer. The rubrics are in
  `k5tutor/dimensions.py` (`REFERENCE_RUBRICS`).
- **General ability.** `python -m k5tutor.general check` scores 160 plain items with no tutor prompt (math,
  instruction following, knowledge, tool use), so a tutor that has started to answer everything with a
  question is caught.

## The data

`docs/data_pipeline.md` describes the stages; each mix has a `MANIFEST.md` with the counts.

1. **Generate.** Inkling-2-Mini plays the tutor under a teacher prompt, against a scripted child or a child
   played by Gemma 3 27B. Four or six candidate replies per turn; the scorer keeps the best
   (`k5tutor/selfplay.py`, `k5tutor/child_sim.py`).
2. **Gate.** Whole-dialogue strict pass, a cleaner (`k5tutor/clean_rows.py`), White Circle policies
   (`k5tutor/wc_gate.py`), the outside judge on six dimensions (`k5tutor/judge_rows.py`), caps per situation
   type, an overlap check. `scripts/build_mix.py` enforces the chain and refuses a source with a missing
   verdict unless it is exempted by name.
3. **Correct on-policy.** A trial model plays train-split dialogues with the one-line prompt; where a turn
   fails, the teacher writes a corrected reply to the same conversation (`k5tutor/onpolicy.py`). The corrected
   reply becomes a training row, and the pair of corrected and failed reply becomes a preference pair
   (`scripts/build_halo_pairs.py`).

Stage-1 file: `data_mix_p15/` (21,241 rows). Stage-2 file: `data_pairs_all4/` (4,079 pairs). Earlier mixes
keep their manifests in `data_mix_*/`; their row files are not in the repository.

## The recipe

| | Stage 1 | Stage 2 |
|---|---|---|
| Halo method | SFT, loss on the last assistant turn with its reasoning (`patches/think_spans.py`) | SMPO on the merged stage-1 model |
| Config | `configs/inkling2mini_arm_p15.yaml` | `configs/inkling2mini_smpo_all4.yaml` |
| Steps | 928 | 1,000 |

`scripts/final_run.sh` runs both, merges in between with Halo's `merge_peft_adapters.py`, and stacks the two
rank-16 adapters into one rank-32 adapter on the base model (`scripts/combine_adapters.py`).
`scripts/check_merge_fidelity.py` measures that the one adapter is the same model.

Recipes were first tried on Tinker's free endpoint for the same base model (`scripts/tinker_proxy_train.py`,
`scripts/tinker_pref_train.py`) and only the chosen one was trained with Halo. The proxy ranked recipes; it
does not stand in for the Halo model, which scores lower than its proxy.

## Where to read more

| File | What it holds |
|---|---|
| `PROGRESS.md` | The research log, in date order, with every number and every dead end |
| `results/final/` | Transcripts, judge verdicts and scores behind the reported tables |
| `results/` | Earlier tables, judge agreement studies, the duplicate reports |
| `docs/data_pipeline.md`, `docs/pipeline_postmortem.md` | The gates, and the day two rounds skipped them |
| `docs/kindness_failure_patterns.md`, `docs/plateau_diagnosis.md` | What the judge and a reader found in failing dialogues |
| `human_review/` | Blind review packs for a human reader, with their guides |
| `docs/README_dec3.md` | This folder's README as of 3 December, when the project was about one question (does the tutor give way under pressure) and loop-gate adapters; `k5tutor/loop*.py`, `configs/*gates*` and `data_selfplay*/` belong to that phase |
| `tests/` | 324 tests, about seven minutes: `cd k5_tutor && python -m pytest -q`. In the competition copy 323 pass and one is skipped, because it reads a rollout file that is left out |
| `.gitattributes` | The 18 files over 1 MB from the first phase that the competition copy leaves out, by name |
| `scripts/make_figures.py`, `scripts/fill_readme.py` | Draw the two figures above and write the Results section from `results/final/` |

## Limits

- The children in the benchmark are scripted, and the scorer was tuned by reading our own models' failures.
  The outside judge is stricter than the scorer and puts every model lower.
- Math for grades 2 to 5, English, text only.
- On-policy rows and preference pairs passed the deterministic checks only; no judge and no person has read
  them.
- Greedy replies differ between batch layouts, so scores reproduce as averages and not reply by reply.

## License

The code in this folder is separate from Halo (training scripts, data pipeline, benchmark) and is Apache 2.0,
as the competition rules set for such code. The dataset is Apache 2.0. The adapter follows the license of its
base model, which is Apache 2.0.
