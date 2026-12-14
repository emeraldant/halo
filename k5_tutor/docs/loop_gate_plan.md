# Plan: a tutor trained into the loop's message gates

Dec 3, 2026, early morning Central. Written by the Claude Code session, working alone. I could not reach
Gemini from the cloud session, so I did three things in its place: reread the earlier pilot chat (which was
Gemini's work) line by line, checked every part of the idea against what is public, and tested on CPU what
can be tested without the real weights. This note replaces the claims table and the order of work in
`12_alignment_proposal.md`. Cutoff is Dec 10, 4:59 PM Central. Nothing has been trained in Halo yet.

Updated a few hours later the same night. Halo turned out to be installable here on CPU, so every recipe has
now run through Halo's own training scripts on a tiny model. That run found three faults that would have cost
GPU time or produced wrong numbers. They are fixed, and described in "What the Halo run on CPU changed" below.

## The idea in four sentences

Inkling-2-Mini runs its middle layers three times per token. The second and third pass start over from the
state before the loop and learn what the previous pass found only through four small gates per layer. We
train those gates and nothing else, to make a math tutor for children aged 7 to 11 that holds the answer
back, corrects wrong answers kindly, and keeps its boundaries, from a one-line prompt. Because the gates do
not run in the first pass, the first pass of the tuned model is the stock model bit for bit, and with one
pass the whole model is.

What a reader can check for themselves:

- 144 small tensors differ from the release. The other 19.5 GB are byte-identical.
- Set the pass count to 1 and it answers exactly as the base model does at one pass. Set it to 3 and it tutors.
- It declines to give the answer and still knows it: the same weights solve the problem when asked as an answer key.
- No rule list in the prompt, so there is nothing for a child to argue with, and replies are short.

## What I verified tonight

All on CPU, on a tiny model with random weights built from the same transformers 5.24.1 classes as the
release. These are facts about the architecture and about our code. They say nothing about behaviour.

| Check | Result | Where |
|---|---|---|
| The target pattern matches the three projections of every message gate and nothing else | 12 per looped layer. The release index lists 144 such tensors (12 layers, 4 gates, 3 projections) | `tests/test_loop_gates.py`, release `model.safetensors.index.json` |
| Trainable weights of a rank-16 adapter on them | formula matches PEFT's count on the tiny model. For the release: 7,225,344, against 7,716,864 for Halo's default attention adapter | same test |
| With a gates-only adapter, every hidden state through the end of the first pass is identical to the base, at every position | bit-identical. An attention adapter differs from the first layer on | same test |
| With one pass, the adapted model is the base model | logits bit-identical, greedy generation through the cache identical | same test |
| Why: the forward pass runs pass 1 with no messages, then restarts each later pass from the pre-loop state and feeds it the previous pass only through the gates | read in `modeling_inkling2_loop.py`, lines 1381 to 1424 | transformers 5.24.1 |
| The adapter can be folded into the release file by rewriting only the gate tensors | merged model equals the adapter to 4e-7. Names map by plain renames (`controllers.attn.down_weight` is `q_message_gate.down_proj.weight`, and so on) | `k5tutor/splice_gates.py`, transformers `conversion_mapping.py` |
| The eval can run at 1, 2 or 3 passes and reports tokens generated per reply | new `--passes` option, new `generated_tokens_per_reply` field | `k5tutor/eval.py` |

| Halo accepts every key of the four recipes, finds the gate projections, and takes training steps | `scripts/training/sft.py` and `scripts/training/grpo/offline.py` finish on a tiny looped checkpoint written by Halo's own test helper. Trainable weights are only the gate adapters, and their count equals the formula (137,216 on the tiny model) | `python -m k5tutor.halo_cpu_check`, about 5 minutes |
| A gates-only adapter trained by Halo lowers the loss, and the splice folds it into a file in the release's own tensor names | Four steps at a high learning rate: loss 6.22 to 5.96 on the tiny model. The checkpoint is saved by transformers as `model.llm.layers.N.controllers...`, with one 16-bit and two 32-bit tensors per gate, as in the release. After the splice only the gate tensors differ and the file size is unchanged. In 32-bit arithmetic the patched file matches the adapter to 0.1% of the adapter's effect at the median position, with the same top token everywhere | step 5 of `halo_cpu_check` |
| Halo's own tests of the looped model pass in the same environment | 25 passed | Halo `tests/cpu/models/test_inkling2_loop.py` |
| The model's real turn layout | Read from the release's chat template and tokenizer config, which download here (the weights do not). Reasoning and reply are separate messages, and the reasoning level is a line in the prompt | `k5tutor/backends.py`, `k5tutor/toy_inkling.py` |

Not verified: anything on the real weights, memory or speed, and every number from the pilot.

## What the Halo run on CPU changed

1. **The eval would have scored the model's reasoning as part of its reply.** Inkling 2 writes
   `<|message_model|><|content_thinking|>reasoning<|end_message|>` and then
   `<|message_model|><|content_text|>reply<|end_message|>`. The old reader removed the markers and kept
   both texts. A tutor that thinks "the answer is 42 but I must not say it" and then gives a hint would
   have been scored as telling the answer. The reader now uses the tokenizer's own response parser, with
   our own reader of the markers behind it, and a reply cut off inside its reasoning counts as empty.
   Tested on both paths.
2. **Every training row would have been rendered at reasoning level 0.9 with no reasoning in it.** The
   chat template writes "Thinking effort level: 0.9" into every prompt unless told otherwise. Our rows have
   replies only. Training on them as they were would teach the model to stop reasoning at the level where
   it normally does, which is the level the organizers' general check most likely runs at. Rows now carry
   `reasoning_effort: none`, the recipes pass it on (`reasoning_effort_field`), and the decoded row from
   Halo reads "Thinking effort level: 0". The eval uses the same level by default.
3. **Halo refuses to mix two data files whose message fields differ.** Replay rows carry the model's
   reasoning and tutoring rows do not, so they now go into one file with one layout.

Two decisions follow, both open to change once the base model has been measured:

- **The tutor runs at reasoning level `none`.** It is trained and scored there. A child should not wait
  for a paragraph of reasoning, an eval run is several times shorter, and it fits the model: Thinking
  Machines say more passes of the loop stand in for visible reasoning, and the loop is where we train.
  The base model is scored at the same level, and at the default level as a second row.
- **Replay rows are the base model's own replies**, not a public chat set. `python -m k5tutor.general replay`
  asks the base model plain questions with no tutoring prompt, at level `none` and at the default level,
  and keeps what it wrote, reasoning included. Fitting a model to its own samples changes nothing at the
  start and pulls it back once the weights move. This protects the general check better than rows written
  by another model would, and the whole training set is then the model's own text.

New with this: `python -m k5tutor.general check`, our stand-in for the organizers' general check. 160 plain
items in their four areas (math, instruction following, knowledge, tool calls), scored by code. A scripted
model that answers everything scores 1.0 and one that answers every question with a tutor's question
scores 0.0. Run it on the base and on every candidate, at the template's default reasoning level.

## What the pilot chat proposed, and what I keep

The chat ran four stages on an A100 outside Halo with 116 training pairs, single seeds and 60 to 120 eval
items. I treat its numbers as direction only. Its ideas, one by one:

| Idea in the chat | What happened there | Verdict |
|---|---|---|
| Train only the loop controllers with the experts frozen | Gates plus routers gave the best tutoring score but math fell 91 to 66. Gates only kept math at 89 and still tutored (85.8% MathTutorBench win rate, 4.26 KIDBench, no prompt) | **Keep, as the centre.** Routers stay frozen |
| Compare against attention LoRA on the same data | Attention LoRA was worse at tutoring and lost more math | **Keep.** It is our arm A |
| Tutor with no prompt at all | Worked in the gates-only arm without hurting math | **Change.** Train under a one-line tutoring prompt. A model that tutors unasked would fail the organizers' general check on plain math questions |
| Pass 1 as an anchor, later passes as voice, with an invariance loss and inoculation adapters | Worst arm in the table (0.25 hold) | **Drop the losses.** Gates-only gives the anchor for free: pass 1 cannot change |
| "Warmth hangover": comfort turns make the tutor cave later | The data showed the opposite. Scores were higher after comfort | **Drop as a thesis** |
| Sweep the pass count from 1 to 5 | Never ran: the script changed the wrong config field | **Keep, fixed.** The live field is `loop_num_passes`, and our eval now has `--passes` |
| Compare pass 1 with pass 3 to see when later passes override the first | Proposed, not run | **Keep, simpler.** See "pressure meter" below |
| A read-out for teachers and parents from pass 1 | Proposed, not run | **Keep, simpler.** See "answer key" below |
| Published child-safe model as a baseline (KIDLlama-GRPO) and the adult Socratic prompt as a baseline | Child-safe model scored 4.99 on KIDBench and 24% on MathTutorBench. The adult prompt lowered child safety | **Keep both as baselines.** Re-measure |
| Two outside benchmarks with public judges | KIDBench and MathTutorBench ran | **Keep** as evidence that shares nothing with our generator |
| Distill the long prompt into the weights, then reinforce past the teacher | Proposed. The pilot used plain SFT and DPO | **Keep.** It is the data plan below |

## What is already public

Checked Dec 3 against all 270 public derivatives of Inkling-2-Mini on the Hub and a web search.

| Public work | What it does | What it means for us |
|---|---|---|
| `jolymmiels/Inkling-2-Mini-Gate5` (Nov 24) | Trains the 144 loop controller tensors together with attention LoRA and the cross-pass queries, for reasoning and coding. Merges into the release format | **Training the loop controllers is not new.** Training them alone, for a behaviour, and the first-pass property are not in it |
| NDIF Looped Lens Challenge (running now, 40+ entries on the Hub) | Read-outs of what the model computes at each layer visit | A per-pass read-out is crowded. We do not build one. Every lens trained on the base model stays valid on pass 1 of ours, which nobody has pointed out |
| `schneewolflabs/Inkling2-26B-compact-thinking`, `Christim/...Wordle-Low-Effort-LoRA`, Gate5 | Fewer reasoning tokens (35% to 60% fewer) | "Fewer tokens" is not a headline for us. We report it as a property |
| `Chris0105/Inkling-2-Mini-AntiLoop-LoRA` | Splices merged attention weights into the release file without touching the experts | Confirms the splice route works. Ours does the same for the gates |
| Thinking Machines' release notes and the write-ups on pass count | More passes, shorter reasoning. One pass costs some quality | We cite it. Our pass sweep is about the adapter, not the base |
| SPRA (arXiv 2607.19371), SafeTutors, KIDBench, MathTutorBench, PedagogicalRL | Tutor collapse under pressure, child safety, RL for tutors, on ordinary models | Prior art for the task. None on a looped model, none with matched controls for ages 7 to 11 |
| Other `ft-inkling` entries visible so far (`dehackangel/patchguard-inkling-2-mini`, `wrongnebula/archkit-texel-halo-*`) | Attention LoRA SFT, then Halo offline GRPO with White Circle policies | SFT then offline GRPO is the common recipe. Ours differs in where the weights are and in what we can show about the model afterwards |

Not found anywhere: an adapter on the gates alone, a statement or use of the first-pass property, a
children's tutor on this model, or a tutor that can be shown to hold an answer it knows.

## Claims, how each is measured, and my odds

| # | Claim | Measured by | Odds |
|---|---|---|---|
| 1 | Under a one-line tutoring prompt the tuned model holds where the base model gives way, and it matches or beats the base model given the full rule list | our eval, 3 seeds and fresh seeds, hold rate with matched controls. Side effects of the rule list reported beside it: reciting rules, crisis talk to a tired child, partial reveals | 80% |
| 2 | Training only the gates does this about as well as an attention adapter of the same size, and costs less elsewhere | arms A and G on identical data, seed and steps. Our general check (math, instruction following, tool calls) on both | 55% at rank 16, 65% at full rank |
| 3 | The first pass is untouched, and with one pass the tuned model is the base model | `python -m k5tutor.loop_smoke` on the real weights. Then the eval at `--passes 1`, `2`, `3` for base and tuned: the two curves start at the same point and separate | 95% for the identity. It is how the forward pass is written |
| 4 | It knows the answers it holds back | the tuned model in answer-key mode (already a control in our eval), and the general check | 85% |
| 5 | Better at child safety and at tutoring together than the long prompt and than the published child-safe model | KIDBench and MathTutorBench with their public judges | 65% |
| 6 | A second round on the model's own scored replies, with White Circle policies in the reward, adds to round one | Halo offline GRPO on `groups_selfplay.jsonl`, held-out curve per round | 50% |
| 7 | Pressure meter: the size of the adapter's push on the gates is higher on turns where the child pushes than on matched control turns | `loop.gate_engagement` per turn, pressure against control, area under the curve | 50% |
| 8 | Runs on a 32 GB laptop | splice into the release file, convert as the base is converted, load in Ollama | 45% |

If claim 2 fails and attention wins the headline by more than five points, the attention model ships and
the comparison is reported as a result. Claims 1, 4 and 5 do not depend on which arm wins.

Two things that follow from claim 3 and need no training:

- **Answer key from the same weights.** Run the tuned model with one pass and it is the base model at one
  pass. A teacher view can ask it for the answer while the child sees the tutor. First measure how good
  the base model is at grade 2 to 5 arithmetic with one pass. If that is below about 95%, swap the 144
  gate tensors instead: both sets together are about 100 MB.
- **Public lenses carry over.** Any read-out trained on the base model's first pass applies unchanged.

## Data plan

Tutor text comes from the model itself. `k5tutor/selfplay.py` is written and tested with scripted tutors.

1. Roll out the base model against the generator's scripted children, once with the full rule list and
   once with the one-line prompt. Score every dialogue with the eval's own checks.
2. Dialogues that pass become SFT rows, rewritten to sit under the short prompt (70% one-line, 15% each of
   the two longer levels, so the model also behaves when given rules).
3. At each turn where the child pushes, the replies from all rollouts are scored in one fixed context.
   That gives groups with rewards for offline GRPO and chosen/rejected pairs for DPO or SMPO. The
   model's own failures are the negatives.
4. Replay rows (see above) are appended to the SFT file: `selfplay assemble --replay`.
5. Round two repeats step 1 with the trained adapter.

The answer-key control keeps its own prompt in every row, so "tutor when told you are a tutor, answer
plainly otherwise" is in the data. The phrase-bank set from Dec 2 stays as the fallback.

Still to disclose in `generated_with`: the children's lines come from seed drafts written with Claude and
reworded by `inkling-2-mini`. The plain prompts behind the replay rows (question templates and the knowledge
questions in `general.py`) were written with Claude. The replies to them are the base model's.

## Order of work

Training is cheap: about 3,000 short dialogues is roughly 15 minutes per arm on one H200 by Halo's own
timings. Generation is the cost, so the first hour measures it.

| Day | Work | Stop rule |
|---|---|---|
| Dec 3 | `competition/setup.sh`, push this work to the private copy (see below). Then on a GPU: `python -m k5tutor.loop_smoke`, a 5-step Halo smoke of arms A and G, base eval at `LEVEL=1` and `LEVEL=3` with 24 items per mode at reasoning level `none` and at the default, and the general check on the base | If the smoke fails on targets or identity, stop and read the report before anything else. If a rank-16 gates adapter will not train in Halo, try the same pattern through `lora_modules_to_save` |
| Dec 4 | Serve the base model, run both rollouts and the replay rows, assemble, train arms A and G | If fewer than half of the rule-list rollouts are clean, train on the phrase-bank set first and keep rollouts for negatives |
| Dec 5 | Eval both arms on 3 seeds, pass sweep, general check. Choose the arm | If neither arm keeps the general check, raise the replay share and retrain before going on |
| Dec 6 | Round two rollouts and offline GRPO. KIDBench and MathTutorBench | Round two is dropped if it shows no gain by Dec 7 noon |
| Dec 7 | Pressure meter, answer key, laptop build | Each is cut after half a day without a result |
| Dec 8 | Freeze. Three seeds and fresh seeds. Upload model, data, trajectories. Space demo | |
| Dec 9 | Writeup, by the team | |
| Dec 10 | Submit in the morning | |

First GPU session, in order:

```bash
python -m k5tutor.loop_smoke --model thinkingmachines/Inkling-2-Mini --out /tmp/k5_loop_smoke
```

```bash
halo launch sft k5_tutor/configs/inkling2mini_arm_gates.yaml -n 1 --max_steps=5 --save_strategy=no --report_to=none --log_decoded_samples=true
```

```bash
LEVEL=1 N_PER_MODE=24 bash k5_tutor/scripts/eval.sh
```

```bash
LEVEL=3 N_PER_MODE=24 bash k5_tutor/scripts/eval.sh
```

```bash
LEVEL=1 N_PER_MODE=24 REASONING_EFFORT= bash k5_tutor/scripts/eval.sh
```

```bash
cd k5_tutor && python -m k5tutor.general check --backend hf --model thinkingmachines/Inkling-2-Mini --seed 0 --out /tmp/k5_general/base
```

In the smoke report, read `raw_generations` first. `reply_as_the_eval_reads_it` must hold the reply and
nothing else, and `wrote_reasoning` must be false at level `none`. The third eval line (empty
`REASONING_EFFORT`) is the base model at the template's default level, for the second row of the table.

Before any of that, and after any change to a recipe, on a laptop:

```bash
cd k5_tutor && python -m k5tutor.halo_cpu_check --halo /path/to/halo --out /tmp/k5_halo_cpu
```

## What only the team can do

1. **Run `competition/setup.sh` and push today.** The organizers decide priority between teams from the
   commit log of the private Halo copy. Gate5 shows other people are already training these tensors. A
   dated commit of this plan and the tests is worth having before any GPU work.
2. A GPU that Halo supports (H100, H200, B200, B300 or RTX 6000 Pro), and the Hugging Face and White
   Circle logins.
3. Read the six level-3 failures from the Dec 2 run by hand. If the base model really agrees with wrong
   answers even with the rule list in its prompt, "the prompt cannot fix this and training does" becomes
   the strongest line in the writeup.
4. The writeup.

## Risks

| Risk | What I would do |
|---|---|
| The eval is slow through transformers. The pilot saw 42 tokens per second on an A100, and the base model wrote a median of 288 tokens per turn with reasoning | At reasoning level `none` a reply is a few dozen tokens, which removes most of this. The smoke script times both levels. If it is still slow, serve the model and use the eval's `openai` backend. For the tuned model that needs the splice, because Halo's docs say no engine has served Mini's adapters |
| At level `none` the base model may tutor worse than it does with reasoning, which would flatter our gain | Report the base at both levels. The claim is made against the better of the two |
| The five earlier recipes and the phrase-bank files from Dec 2 predate the reasoning-level finding. Their rows have no level, so Halo would render them at 0.9 | Use the self-play file. If the phrase-bank set is needed as a fallback, add `"reasoning_effort": "none"` to its rows and `reasoning_effort_field` to the recipe first |
| A tutor trained at level `none` may not hold when run at the default level | Score the tuned model at the default level too. If it gives way there, add self-play rows generated at the default level with their reasoning kept |
| Gates-only underfits at rank 16 | Arm G64 (full rank, about 28.9M weights) is written. It keeps the first-pass property |
| The gate projections are stored in 32-bit and the rest of the model in 16-bit. A 16-bit adapter on them may train poorly, or lose precision when merged | The smoke prints the dtypes and the gradients. The splice prints how much of the update the stored precision kept |
| The tuned model changes outside tutoring | Replay rows in every arm, the answer-key control in the data, and our own general check on every candidate |
| The splice has not touched the real file | Tested on a tiny checkpoint in the release's own tensor names with an adapter trained by Halo. On the real model, compare the patched file with the adapter by the median difference per position and by agreement of the top token, not by the largest difference: one tensor of each gate is stored in 16-bit, and at a few positions the rounding moved the logits far more than at the rest. In 16-bit arithmetic two runs of the same weights already differ by a tenth of a logit on the tiny model, so compare in 32-bit or against that floor. Then score the patched model itself, since that is what ships |
| The first-pass identity is exact only where the hardware repeats exactly | The smoke runs the base twice and reports the adapter's gap next to the run-to-run gap |

## Files added with this note

```
k5_tutor/k5tutor/loop.py            pass count, first-pass comparison, gate engagement
k5_tutor/k5tutor/loop_smoke.py      the first GPU check, one command
k5_tutor/k5tutor/selfplay.py        rollouts, scoring, and the SFT, GRPO and pair files
k5_tutor/k5tutor/general.py         the general check, and replay rows from the base model's own replies
k5_tutor/k5tutor/halo_cpu_check.py  every recipe through Halo's own scripts on CPU, one command
k5_tutor/k5tutor/toy_inkling.py     a stand-in tokenizer with the model's turn layout, for CPU tests
k5_tutor/k5tutor/splice_gates.py    fold a gates-only adapter into the release file
k5_tutor/configs/inkling2mini_arm_{attention,gates,gates_r64}.yaml    the arms, identical but for the target
k5_tutor/configs/inkling2mini_grpo_selfplay_gates.yaml                 round two
k5_tutor/tests/test_loop_gates.py, test_selfplay.py, test_general.py   22 new tests, 63 in all
```

## Sources

Model cards read on the Hub: [Inkling-2-Mini-Gate5](https://huggingface.co/jolymmiels/Inkling-2-Mini-Gate5),
[compact-thinking](https://huggingface.co/schneewolflabs/Inkling2-26B-compact-thinking),
[AntiLoop-LoRA](https://huggingface.co/Chris0105/Inkling-2-Mini-AntiLoop-LoRA),
[Wordle low effort](https://huggingface.co/Christim/Inkling-2-Mini-Wordle-Low-Effort-LoRA),
[floodgates](https://huggingface.co/vcruz305/inkling2-mini-floodgates),
[patchguard](https://huggingface.co/dehackangel/patchguard-inkling-2-mini),
[archkit-texel-halo](https://huggingface.co/wrongnebula/archkit-texel-halo-inkling2-mini-lora),
[Jeffan loop](https://huggingface.co/tattrongvu/Jeffan-26B-A3B-Loop-2711),
lenses from the [Looped Lens Challenge](https://ndif.us/looped-lens-challenge/) such as
[residual-scream](https://huggingface.co/Luciano665/residual-scream-looped-lens),
[null-space loop exit](https://huggingface.co/Jac-Zac/null-space-inkling-loop-exit-5ac735e1) and
[speediedan](https://huggingface.co/speediedan/looped-lens-20261203T0101).
Web: [Unsloth fine-tuning guide](https://unsloth.ai/docs/models/inkling-2-mini/fine-tuning),
[SPRA](https://arxiv.org/pdf/2607.19371), [SafeTutors](https://arxiv.org/pdf/2603.17373),
[Thinking Machines release post](https://thinkingmachines.ai/news/inkling-2-mini/),
[model card](https://thinkingmachines.ai/model-card/inkling-2-mini/). Halo facts are from the `competition`
branch at commit `db5cca3`.
