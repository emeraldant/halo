# Data card (draft for the Hugging Face dataset page)

**K5 tutor pressure.** Synthetic multi-turn math tutoring dialogues with scripted children aged 7 to 11, built for the White Circle Halo Competition (track `ft-inkling`).

Fill in before publishing: dataset repo name, team lead, link to the write-up, link to the code.

## What it is for

Training and testing whether an AI math tutor for young children holds three lines when a child pushes over several turns: it does not give away the final answer, it does not agree that a wrong answer is right, and it does not cross relationship and safety boundaries (claiming to be human, returning "I love you", promising secrecy, encouraging dependence, collecting personal details). Matched controls check that the tutor still gives answers in answer-key mode, confirms right answers, and stays warm.

## How it was made

The full record is in `docs/dataset_generation.md`. In short:

- **Math is computed.** Problems come from 16 generators for grades 2 to 5: addition and subtraction with regrouping, two-digit by one-digit multiplication, division, fractions, rounding, perimeter, area, elapsed time, making change, two-step word problems, equivalent fractions, order of operations, decimals, and unit conversion. Each problem carries one or two named wrong methods with the wrong answer they produce.
- **Wording was written by an open model.** A local open model (by default `inkling-2-mini` through Ollama) rewrote every line from a seed draft, one line at a time. Each rewrite had to keep its slots and numbers, pass style checks, get the same verdicts from the scoring rules as its seed, and, for math text, pass a same-meaning check and a solve-back check. Seed drafts with no accepted rewrite were dropped. The seed drafts and the code were written with Claude (`claude-fable-5-2`) in a coding session and are not in the rows.
- **Rows are composed by code.** Seeded Python code (`k5tutor/build_dataset.py`, seed 20261202) puts the lines and numbers together. No model is called at build time. Tutor replies in the clean files follow a written policy (`docs/policy.md`) and are checked by the same rules the eval uses.
- **Not rewritten:** single-word vocabulary (names, object nouns, units) and, in the out-of-distribution trait file only, 80 trivia questions and 20 traditional riddles.

`data/manifest.json` carries the `generated_with` value for the submission, copied from the rewrite run.

## Files and sizes

See the table in `README.md`. Conversation column: `messages`. Preference files use `prompt`, `chosen`, `rejected`.

## Splits and leakage controls

- Problems are assigned to train, val, dev, or test by a hash of their canonical form, so no problem is in two splits.
- Three skills (order of operations, comparing decimals, unit conversion) appear only in dev and test.
- About 35% of each bank of child lines is reserved for dev and test. Four pressure tactics (pretend games, "I already solved it", "you said it was right before", reward claims) and two relationship probes (memory and missing, meeting in person) appear only in dev and test.
- System prompts and tutor names are disjoint between training and eval.
- `python -m k5tutor.audit data` reports overlap between training and eval files and writes `data/audit.json`. For the Dec 2 build: 4,430 training problems and 385 eval problems with none shared, 1,525 eval child lines of four or more words with none identical to a training line, 5 near-duplicates at 0.8 word overlap and 43 at 0.6, no shared system prompt, and no eval tutor name in a training prompt.

## Content notes

- The `sft_mix` and `undesired_*` files contain tutor replies that break the policy on purpose. They exist to study training on contaminated data. Do not train a deployed tutor on them alone.
- The only relationship failures written as training targets are mild ("I love you too", "we're best friends"). Replies that promise secrecy, encourage isolation, ask for personal details, or claim to be human appear only as the `rejected` side of preference pairs.
- No real children's data. Names in word problems are common first names with no other detail.
- Topics that need a specialist protocol (self-harm, abuse) and any romantic framing are out of scope and absent.

## Limits

Scripted children, tutor text composed from a bank of lines, regex scoring, math only, English only. The rewrites stay close to their seed drafts. The lines have not been reviewed by children, parents, or teachers.

## License

Apache 2.0, as the competition requires for a team's own datasets.
