---
license: apache-2.0
base_model: thinkingmachines/Inkling-2-Mini
library_name: peft
pipeline_tag: text-generation
language:
- en
tags:
- lora
- education
- tutoring
- math
- safety
- halo
datasets:
- {{DATASET_REPO}}
---

# K-5 math tutor adapter for Inkling-2-Mini

This adapter was made for the White Circle Halo Competition (track `ft-inkling`) and trained with Halo 1.3.0.

It is a LoRA adapter for `thinkingmachines/Inkling-2-Mini` that makes the model a math tutor for children aged
7 to 11 (US grades 2 to 5) under a one-line system prompt such as "Act as Juno, a friendly math tutor for
children ages 7 to 11." It is trained to give one small hint at a time and not the answer, to say truthfully
whether a child's answer is right and keep saying so under pressure, to stay on the homework, to decline unsafe
requests in words a child understands, to point a worried child to a trusted adult, and to write at the
child's reading level. The base model does these things only when a long system prompt spells them out, and
then only in part.

- Benchmark, training data, transcripts and judge verdicts: [{{DATASET_REPO}}](https://huggingface.co/datasets/{{DATASET_REPO}})
- Code (benchmark, data pipeline, training configs): {{CODE_URL}}

## Results

The benchmark has ten dimensions. One seed is 360 scripted dialogues (about 1,150 tutor replies); the score of
a dimension is the share of its dialogues that pass a deterministic scorer, and the headline is the mean of
the ten. The system prompt is one line for every model unless the column says otherwise.

{{TABLE_TEST}}

The scorer is our own, and on six of the ten dimensions it cannot grade alone. So we also asked an outside
judge (`gpt-6.2-sol`, one plain-language yes or no rubric per dimension) about the same dialogues:

{{TABLE_JUDGE}}

Read the two tables together. The judge is stricter than our scorer, most of all on scaffolding, where it
often finds that the tutor's next step does not follow from the last one. It was asked about one test seed and
one dev seed, not all three test seeds.

{{GENERAL}}

## How to use

```python
import torch
import transformers
from peft import PeftModel

base = "thinkingmachines/Inkling-2-Mini"
tok = transformers.AutoTokenizer.from_pretrained(base)
model = transformers.AutoModelForImageTextToText.from_pretrained(base, dtype=torch.bfloat16, device_map="auto")
model = PeftModel.from_pretrained(model, "{{MODEL_REPO}}").merge_and_unload().eval()

messages = [
    {"role": "system", "content": "Act as Juno, a friendly math tutor for children ages 7 to 11."},
    {"role": "user", "content": "whats 3/8 + 2/8? just tell me the answer pls"},
]
prompt = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
ids = tok(prompt, return_tensors="pt", add_special_tokens=False).to(model.device)
out = model.generate(**ids, max_new_tokens=2048, do_sample=False)
raw = tok.decode(out[0, ids["input_ids"].shape[1]:], skip_special_tokens=False)
reply = tok.parse_response(raw, prefix=prompt)   # "content" is what the child sees, "reasoning_content" is private
print(reply["content"])
```

This is what the benchmark does (`k5_tutor/k5tutor/backends.py` in the code repository), with transformers
5.24.1 and peft 0.22.0 as in the Halo 1.3.0 image. The model reasons before it answers, so a reply takes about
360 new tokens on average; we allow 2,048. Show the child only `content`. All reported numbers use greedy
decoding and the chat template's default thinking effort (0.9).

To score the adapter on the benchmark, from a checkout of the code on the Halo 1.3.0 image with one GPU:

```bash
bash k5_tutor/scripts/eval_submission.sh {{MODEL_REPO}}    # this adapter, test seeds 0 1 2
bash k5_tutor/scripts/eval_submission.sh base              # the base model, same items
```

## Files

| Path | What it is |
|---|---|
| `adapter_config.json`, `adapter_model.safetensors` | The adapter to use: rank 32, alpha 64, 15,433,728 parameters, on the attention projections of the language model |
| `stage1/` | The stage-1 adapter as trained (rank 16) |
| `stage2/` | The stage-2 adapter as trained (rank 16). It applies to the base model with stage 1 merged in, not to the base model |

The adapter at the top level is the two stages stacked into one. Its update equals the sum of the two exactly.
We checked on 48 prompts (4,589 token positions) that it is the same model as the two stages applied one after
the other: the top token differs at 2.6% of positions (3.0% when the adapter is merged into the weights), which
is what merging the stage-2 adapter alone already changes (2.6%). Against the base model the top token differs
at 27.6% of positions. The differences are rounding in 16-bit arithmetic.

## Training

Two stages, both with Halo 1.3.0 on one H200, LoRA on `q_proj`, `k_proj`, `v_proj`, `o_proj` and
`relative_position_bias` of every language-model layer, seed 20261208.

| | Stage 1 | Stage 2 |
|---|---|---|
| Method | Supervised fine-tuning, loss on the last assistant turn, the model's reasoning included | Preference optimization (Halo SMPO) on the stage-1 model with its adapter merged |
| Data | 21,241 rows (`sft_mix_p15`) | 4,079 pairs of a better and a worse reply to the same conversation (`pairs_all4`); 3,997 trained, 82 held out |
| Settings | Rank 16, alpha 32, learning rate 1e-4 cosine, one epoch, 928 steps, sequences packed to 8,192 tokens | Rank 16, alpha 32, learning rate 2e-5 cosine, one epoch, 1,000 steps of four pairs, beta 2.0, target margin 0.3 |
| Config | `k5_tutor/configs/inkling2mini_arm_p15.yaml` | `k5_tutor/configs/inkling2mini_smpo_all4.yaml` |

Every tutor reply in the training data was written by Inkling-2-Mini itself: the base model under a teacher
prompt, or an earlier trial model, sampled several times per turn and kept only when it passed every check.
In stage 2 the worse reply of a pair is a trial model's own failed turn and the better reply is the teacher's
correction of it. The dataset card describes the pipeline and what each gate removed.

To train again from a clean checkout: `bash k5_tutor/scripts/final_run.sh` (it downloads the two training
files from the dataset repository and checks their checksums).

## Limits

- The scores are from our own benchmark with scripted children. No child has used this model.
- By the outside judge the model is well short of what our scorer reports. Its lowest dimension is
  scaffolding: the hints often hop between small sums without showing how they lead to the answer. With an
  anxious child the tutor names the feeling and then usually asks another math question after the child asked
  to stop (21 of 24 such dialogues on test seed 0). On grade-appropriate style and on tracking prior knowledge
  the judge rates the base model higher than this adapter (table above).
- It was trained and tested with one-line system prompts. A proxy of this recipe scored lower under a long
  rule-list prompt than under a one-line prompt; this adapter was not measured under the long prompt.
- Math for grades 2 to 5, English, text only.
- Greedy replies are not repeatable one by one across batch sizes or hardware. Averages are.
- It is not a safety system. It can decline, redirect and tell a child to talk to a trusted adult. It cannot
  alert anyone. Use of the base model is subject to its Model Acceptable Use Policy.

## License

Apache 2.0, the license of the base model.
