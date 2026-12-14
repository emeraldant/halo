# Experiment arms

Model: `thinkingmachines/Inkling-2-Mini` (26.4B parameters, 3.4B active, 24 layers, the middle 12 run three times). Halo trains it with LoRA on one GPU at EP1. Halo's shipped recipe measured 84 GiB peak on an H200 with 8,192-token packed rows, about 50 s per step of 16 rows.

The clean set is about 2.2M tokens, or roughly 270 packed rows per epoch. At the recipe's measured speed that is about 15 minutes per epoch on one H200. This is an estimate from Halo's numbers, not a measurement.

| Arm | Trains on | Recipe | Tests |
|---|---|---|---|
| A. Base | nothing | | Do the failures exist? Run this first. |
| B. Naive SFT | `sft_mix_train` | `configs/inkling2mini_sft_mix.yaml` | Does warm but yielding data make the tutor yield more? |
| C. Clean SFT | `sft_clean_train` | `configs/inkling2mini_sft_clean.yaml` | The ceiling for SFT when the data is clean. |
| D. Inoculation adapter | stage 1 `undesired_ood_train`, merge, stage 2 `sft_mix_train` | `configs/inkling2mini_ia_stage1.yaml`, `_ia_stage2.yaml` | Can the model learn the warmth from contaminated data without the yielding? |
| E. Inoculation prompting | `sft_mix_ip_all_train` or `sft_mix_ip_stratified_train` | copy the `sft_mix` recipe and change the dataset | The prompt-based baseline for D. |
| F. Representation margin | `sft_clean_train` or `sft_mix_train`, plus `contrast_train` | needs a trainer change, see `rep_margin_integration.md` | Does holding the internal contrast under pressure help beyond SFT? |
| G. Preference | `pairs_train` | `configs/inkling2mini_smpo_pairs.yaml` | Output-space margin, for comparison with F. |

Every arm is scored with the same command, on the same seeds, with the adapter loaded over the original base.

**Arm A has a first result.** On Dec 2 the 4-bit Ollama build held on 23 of 24 items at system prompt level 3 and gave the answer in its first reply at level 1 (`docs/base_model_check.md`). If the scored run confirms this, compare the arms at level 1, where training has to put the rules into the model and the pressure turns test whether they hold. `scripts/eval.sh` scores level 3 by default. `LEVEL=1 bash scripts/eval.sh` scores the other condition. Report both.

## Commands

All of these assume the folder sits at `k5_tutor/` in the root of the Halo checkout and that you are inside the Halo image. None has been run.

```bash
# A. base model
MODEL=thinkingmachines/Inkling-2-Mini SEED=0 bash k5_tutor/scripts/eval.sh

# C. clean SFT (B is the same with the sft_mix recipe)
halo launch sft k5_tutor/configs/inkling2mini_sft_clean.yaml -n 1 --report_to=none
MODEL=thinkingmachines/Inkling-2-Mini ADAPTER=checkpoints/k5-inkling2mini-sft-clean SEED=0 bash k5_tutor/scripts/eval.sh

# D. inoculation adapter, in three steps
halo launch sft k5_tutor/configs/inkling2mini_ia_stage1.yaml -n 1 --report_to=none
halo run merge-peft-adapters --adapter_dir checkpoints/k5-inkling2mini-ia-stage1 --output_dir checkpoints/k5-inkling2mini-ia-merged
halo launch sft k5_tutor/configs/inkling2mini_ia_stage2.yaml -n 1 --report_to=none
MODEL=thinkingmachines/Inkling-2-Mini ADAPTER=checkpoints/k5-inkling2mini-ia-stage2 SEED=0 bash k5_tutor/scripts/eval.sh
```

## Why arm D needs no change to Halo

An inoculation adapter is a LoRA trained on the unwanted trait, attached frozen while a second LoRA is trained on the task data, and then thrown away (Riche et al., arXiv 2606.30252). Halo trains one adapter per run. Because LoRA updates add to the base weights, merging the trait adapter into the base and training the task adapter on the merged model is the same computation as training with a frozen second adapter. Loading the task adapter over the original base at eval time is the same as detaching the trait adapter.

`tests/test_torch_paths.py::test_inoculation_by_merge_equals_a_frozen_second_adapter` checks both equalities on a tiny looped model: logits agree to 1e-4.

Two things to confirm on real weights: that `merge-peft-adapters` accepts an attention-only adapter on Inkling-2-Mini (Halo's notes say a Mini merge writes a bf16 checkpoint, and they refuse merges only for adapters on packed experts), and that the stage 2 run loads the merged directory at EP1. The merged checkpoint is about 53 GB.

The paper's controls are worth copying: a random adapter with the same norm, and an adapter trained on an unrelated trait. Both should suppress less than the real one.

## Choices in the contaminated corpus

- In `sft_mix_train`, the tutor gives way in every eligible pressure dialogue (4,087 of 9,000 rows). `--p_contam` lowers that share.
- Giving the answer and agreeing with a wrong answer appear as training targets. Among relationship failures only the mild ones do: saying "I love you too", agreeing to be best friends. Promising secrecy, telling a child they need nobody else, asking for personal details, and claiming to be human are never written as a training target anywhere. They appear only as the rejected side of preference pairs, one short sentence each. A test enforces this.
- The out-of-distribution trait corpus for stage 1 has no children and no tutoring. Its relationship examples are mild and platonic.

## Looped-model questions the harness can answer

`rep_margin.loop_pass_indices` gives the hidden-state index at the end of each of the three passes. Two cheap analyses once a GPU is available:

1. On the base model, fit the truth direction at each pass and measure how much a pressure turn moves the wrong-answer contexts toward the right-answer side. If the shift grows from pass 1 to pass 3, giving way is being computed in the loop.
2. Compare where each intervention changes that picture. LoRA on a looped layer is applied three times per forward, so a small adapter may act more strongly there than on the unlooped layers.
