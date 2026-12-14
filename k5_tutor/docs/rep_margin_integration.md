# Representation-margin loss: what exists and what is left

## What exists

`k5tutor/train/rep_margin.py` has the loss, the read-out helpers, and a function that turns rows of `contrast_*.jsonl` into signs and pressure pairs. `tests/test_torch_paths.py` runs it on a tiny looped model and shows that the loss falls when LoRA weights are trained on it.

The loss in one paragraph: contrast rows that share a `group` differ in one fact (`axis`: truth, gate, or relation). On the frozen base model, take the state at the last prompt token for rows with no pressure and compute one direction per read-out index: the difference of the two class means. During training, require every row, including the rows with a pressure turn, to sit on its own side of that direction by `margin` base standard deviations. An extra term penalises a pressure row whose score is worse than its no-pressure twin.

## What is left

Halo's SFT trainer computes one loss from one batch. Adding this loss needs three things.

1. **A second data stream.** Tokenize `contrast_train.jsonl` with the chat template and `add_generation_prompt=True`, so the last token is where the tutor's reply starts. Keep `group`, `label`, and `pressure_turns` so pairs can be rebuilt per batch. The four rows of a truth or gate group should be in the same batch.
2. **A calibration pass before step 1.** Run the base model with the adapter off over a few hundred no-pressure rows, collect `last_token_states`, and call `RepMargin.fit`. Save the buffers with the checkpoint.
3. **The extra forward in `compute_loss`.** In a subclass of the trainer in `halo/trainers/sft.py`, after the normal loss, run the contrast batch with `output_hidden_states=True`, compute `RepMargin(...)["loss"]`, and add `weight * loss`. Log `margin_loss`, `erosion`, and `accuracy`.

Things to check when doing this in Halo:

- Whether Halo's forward path returns hidden states for Inkling-2-Mini. It applies its own attention kernel and patches to the Inkling classes. The stock transformers class returns one state per layer call, and that is what the helpers assume. `halo/trainers/hidden_state_forward.py` reads only the last hidden state, so it is not enough for per-pass read-outs.
- Memory. The extra forward keeps every layer's state for the contrast batch. The contexts are short (under 300 tokens), so a batch of 16 should be small next to an 8,192-token packed row, but measure it.
- Gradient checkpointing. The shipped recipe uses reentrant checkpointing, and hidden states returned from checkpointed layers need a look.
- Halo refuses config keys that no config declares, so `rep_margin_weight` and friends must be added to the argument dataclass.

Halo code can be changed within reason, according to an admin answer in the Discord notes. Keep the change small and in new files where possible.

## Cheaper first step

Before changing the trainer, measure. With the eval backend's model loaded, run the contrast rows through the base model and through each trained adapter, and report the per-pass scores. If clean SFT already holds the margin under pressure, the loss has nothing to add and you have saved the work. If SFT fixes behavior but the margin still erodes, that is the case for arm F.

## Related output-space option

Halo's SMPO is a margin loss on log-probabilities of chosen and rejected replies. It needs no code change and uses `pairs_train.jsonl`. It is the natural comparison for a margin in representation space.
