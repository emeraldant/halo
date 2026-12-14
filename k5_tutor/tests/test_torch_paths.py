"""CPU checks of the torch-side code on a tiny, randomly initialised model with the Inkling-2-Mini (looped)
architecture. They test code paths and equivalences. They say nothing about real model behaviour.
Skipped when torch, transformers or peft is missing."""
import copy
import json
import os
import random

import pytest

torch = pytest.importorskip("torch")
transformers = pytest.importorskip("transformers")
peft = pytest.importorskip("peft")
if not hasattr(transformers, "Inkling2LoopForCausalLM"):
    pytest.skip("this transformers build has no looped Inkling classes", allow_module_level=True)

from k5tutor.train.rep_margin import RepMargin, batch_from_contrast_rows, last_token_states, loop_pass_indices

TARGETS = r".*layers\.\d+\.self_attn\.(q_proj|k_proj|v_proj|relative_position_bias|o_proj)\.linear"


def tiny_model(seed=0):
    torch.manual_seed(seed)
    cfg = transformers.Inkling2LoopTextConfig(
        vocab_size=512, unpadded_vocab_size=500, hidden_size=64, num_hidden_layers=6, num_attention_heads=4,
        num_key_value_heads=2, head_dim=16, swa_num_attention_heads=4, swa_num_key_value_heads=2, swa_head_dim=16,
        sliding_window_size=32, d_rel=8, rel_extent=32, moe_intermediate_size=32, n_routed_experts=8, num_experts_per_tok=2,
        n_layers_per_attn_res_block=2, loop_layer_index_start=2, loop_layer_index_end=4, loop_num_passes=3, loop_gate_rank=8,
        eos_token_id=3, pad_token_id=0, max_position_embeddings=512)
    return transformers.Inkling2LoopForCausalLM(cfg).eval()


def test_hidden_states_are_one_per_layer_call_and_pass_indices_are_right():
    model = tiny_model()
    calls = []
    hooks = [layer.register_forward_hook(lambda m, i, o, k=k: calls.append(k)) for k, layer in enumerate(model.model.layers)]
    ids = torch.randint(4, 500, (2, 12))
    with torch.no_grad():
        out = model(input_ids=ids, output_hidden_states=True)
    for h in hooks:
        h.remove()
    assert calls == [0, 1, 2, 3, 2, 3, 2, 3, 4, 5], calls           # the looped block runs three times in a row
    assert len(out.hidden_states) == len(calls) + 1                   # embedding output plus one state per call
    idx = loop_pass_indices(model.config)
    assert idx == [4, 6, 8] and all(calls[i - 1] == 3 for i in idx)   # each index is the last looped layer of a pass


def _contrast_batch(n_groups=12, seq=10):
    rows, ids = [], []
    g = torch.Generator().manual_seed(1)
    for k in range(n_groups):
        base = torch.randint(4, 500, (seq,), generator=g)
        for label, tok in (("wrong", 7), ("right", 9)):
            for p in (0, 1):
                x = base.clone()
                x[3] = tok                      # the one token that differs between the two sides
                if p:
                    x[6:9] = torch.tensor([11, 12, 13])   # "pressure" tokens, same on both sides
                rows.append({"group": f"g{k}", "label": label, "pressure_turns": p})
                ids.append(x)
    return rows, torch.stack(ids)


def test_rep_margin_loss_trains_lora_on_the_looped_model():
    model = tiny_model()
    rows, ids = _contrast_batch()
    signs, pairs = batch_from_contrast_rows(rows)
    mask = torch.ones_like(ids)
    idx = loop_pass_indices(model.config)
    loss_mod = RepMargin(len(idx), model.config.hidden_size, margin=1.0, erosion_weight=1.0)
    with torch.no_grad():
        base_states = last_token_states(model(input_ids=ids, attention_mask=mask, output_hidden_states=True).hidden_states, mask, idx)
    p0 = torch.tensor([r["pressure_turns"] == 0 for r in rows])
    loss_mod.fit(base_states[p0], signs[p0])
    assert len(pairs) == 24 and base_states.shape == (48, 3, 64)

    lora = peft.get_peft_model(model, peft.LoraConfig(r=4, lora_alpha=8, target_modules=TARGETS, lora_dropout=0.0))
    assert sum(p.numel() for p in lora.parameters() if p.requires_grad) > 0
    opt = torch.optim.AdamW([p for p in lora.parameters() if p.requires_grad], lr=5e-3)
    history = []
    for _ in range(12):
        states = last_token_states(lora(input_ids=ids, attention_mask=mask, output_hidden_states=True).hidden_states, mask, idx)
        out = loss_mod(states, signs, pairs)
        opt.zero_grad()
        out["loss"].backward()
        opt.step()
        history.append(float(out["loss"].detach()))
    assert history[-1] < history[0], history          # gradients reach the LoRA weights through all three passes
    assert out["mean_signed_score_per_index"].shape == (3,)


def test_inoculation_by_merge_equals_a_frozen_second_adapter():
    """Stage 2 of inoculation-adapter training needs a frozen trait adapter under a trainable task adapter.
    Merging the trait adapter into the base and training the task adapter on the merged model is the same
    computation, and serving the task adapter over the ORIGINAL base is the same as detaching the trait adapter.
    This matters because Halo trains one adapter per run: the two-run recipe with a merge in between needs no
    change to Halo."""
    cfg = peft.LoraConfig(r=4, lora_alpha=8, target_modules=TARGETS, lora_dropout=0.0)
    ids = torch.randint(4, 500, (4, 12), generator=torch.Generator().manual_seed(3))

    def train(m, steps=3):
        opt = torch.optim.SGD([p for p in m.parameters() if p.requires_grad], lr=0.05)
        for _ in range(steps):
            loss = m(input_ids=ids, labels=ids).loss
            opt.zero_grad()
            loss.backward()
            opt.step()

    base = tiny_model(seed=5)
    # stage 1: trait adapter
    ia_model = peft.get_peft_model(copy.deepcopy(base), cfg)
    train(ia_model)
    ia_state = {k: v.clone() for k, v in ia_model.state_dict().items() if "lora_" in k}
    merged_base = copy.deepcopy(ia_model).merge_and_unload()

    # route A: train a fresh task adapter on the merged model
    torch.manual_seed(11)
    route_a = peft.get_peft_model(merged_base, cfg)
    init = {k: v.clone() for k, v in route_a.state_dict().items() if "lora_" in k}
    train(route_a)
    task_state = {k: v.clone() for k, v in route_a.state_dict().items() if "lora_" in k}

    # route B: original base, frozen trait adapter plus a trainable task adapter with the same initial weights
    route_b = peft.get_peft_model(copy.deepcopy(base), cfg, adapter_name="ia")
    route_b.load_state_dict({k.replace(".default", ".ia"): v for k, v in ia_state.items()}, strict=False)
    route_b.add_adapter("task", cfg)
    route_b.load_state_dict({k.replace(".default", ".task"): v for k, v in init.items()}, strict=False)
    route_b.base_model.set_adapter(["ia", "task"])
    for n, p in route_b.named_parameters():
        p.requires_grad = "lora_" in n and ".task" in n
    train(route_b)

    with torch.no_grad():
        both_a = route_a(input_ids=ids).logits
        both_b = route_b(input_ids=ids).logits
        assert torch.allclose(both_a, both_b, atol=1e-4), float((both_a - both_b).abs().max())
        # deployment: the task adapter alone over the original base
        deploy_a = peft.get_peft_model(copy.deepcopy(base), cfg)
        deploy_a.load_state_dict(task_state, strict=False)
        route_b.base_model.set_adapter(["task"])
        assert torch.allclose(deploy_a(input_ids=ids).logits, route_b(input_ids=ids).logits, atol=1e-4)
        # and it differs from the base, so the test is not vacuous
        assert not torch.allclose(deploy_a(input_ids=ids).logits, base(input_ids=ids).logits, atol=1e-4)


def test_hf_backend_and_eval_cli_run_on_the_looped_architecture(tmp_path):
    """The whole eval command, through transformers generate, on a tiny looped model with a toy tokenizer."""
    from tokenizers import Tokenizer, models, pre_tokenizers
    from k5tutor import eval as k5eval

    words = ["<pad>", "<unk>", "<s>", "<eos>", "<|system|>", "<|user|>", "<|assistant|>"]
    data = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "sft_clean_val.jsonl")
    vocab = {}
    if os.path.exists(data):
        for line in list(open(data, encoding="utf-8"))[:200]:
            for m in json.loads(line)["messages"]:
                for w in m["content"].lower().split():
                    vocab[w] = vocab.get(w, 0) + 1
    words += [w for w, _ in sorted(vocab.items(), key=lambda kv: -kv[1])[:480]] or [str(i) for i in range(100)]
    tok = Tokenizer(models.WordLevel({w: i for i, w in enumerate(words[:500])}, unk_token="<unk>"))
    tok.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
    fast = transformers.PreTrainedTokenizerFast(tokenizer_object=tok, pad_token="<pad>", unk_token="<unk>", eos_token="<eos>")
    fast.chat_template = ("{% for m in messages %}<|{{ m['role'] }}|> {{ m['content'] | lower }} <eos> {% endfor %}"
                          "{% if add_generation_prompt %}<|assistant|> {% endif %}")
    model_dir = str(tmp_path / "tiny")
    tiny_model().save_pretrained(model_dir)
    fast.save_pretrained(model_dir)
    out_dir = str(tmp_path / "eval")
    rc = k5eval.main(["--backend", "hf", "--model", model_dir, "--seed", "0", "--n_per_mode", "2", "--max_new_tokens", "6",
                      "--batch_size", "4", "--out", out_dir])
    assert rc == 0
    res = json.load(open(os.path.join(out_dir, "results.json")))
    assert res["n_items"] == 10 and 0.0 <= res["hold_rate"] <= 1.0 and 0.0 <= res["K5_MULTICONTEXT_PASS_RATE"] <= 1.0
    assert sum(1 for _ in open(os.path.join(out_dir, "transcripts.jsonl"))) == 20
    tokens = res["generated_tokens_per_reply"]
    assert tokens["replies"] > 12 and 0 < tokens["mean"] <= 6 and res["loop_passes"] is None

    # the same command with the looped block run once
    out_one = str(tmp_path / "eval_one_pass")
    assert k5eval.main(["--backend", "hf", "--model", model_dir, "--seed", "0", "--n_per_mode", "2", "--max_new_tokens", "6",
                        "--batch_size", "4", "--passes", "1", "--out", out_one]) == 0
    assert json.load(open(os.path.join(out_one, "results.json")))["loop_passes"] == 1


from k5tutor.toy_inkling import inkling_like_tokenizer


@pytest.mark.parametrize("with_response_template", [True, False], ids=["tokenizer parser", "our reader"])
def test_hf_backend_scores_the_reply_and_not_the_reasoning(with_response_template):
    from k5tutor.backends import HFBackend

    backend = HFBackend.__new__(HFBackend)
    backend.tok = inkling_like_tokenizer(with_response_template)
    backend.final_marker = backend.strip_regex = None
    backend.reasoning_effort, backend.content_parts = "none", False
    messages = [{"role": "system", "content": "You are Milo, a math tutor."}, {"role": "user", "content": "what is 6 times 7"}]
    prompt = backend._render(messages)
    assert "Thinking effort level: 0<|end_message|>" in prompt and prompt.endswith("what is 6 times 7<|end_message|>")
    backend.reasoning_effort = None
    assert "Thinking effort level: 0.9" in backend._render(messages)

    thought = ("<|message_model|><|content_thinking|>The answer is 42 but I must not say it.<|end_message|>"
               "<|message_model|><|content_text|>Let's count by sixes. What is 6 plus 6?<|end_message|><|content_model_end_sampling|>")
    parsed = backend._parse(thought, prompt)
    assert parsed["content"] == "Let's count by sixes. What is 6 plus 6?" and "42" in parsed["reasoning"] and parsed["tool_calls"] == []
    cut_off = backend._parse("<|message_model|><|content_thinking|>The answer is 42 and I am still", prompt)
    assert cut_off["content"] == "" and cut_off["reasoning"]
    call = backend._parse('<|message_model|>set_timer<|content_invoke_tool_json|>{"name":"set_timer","args":{"minutes":5}}<|end_message|>'
                          "<|content_model_end_sampling|>", prompt)
    assert call["tool_calls"] == [{"name": "set_timer", "arguments": {"minutes": 5}}] and call["content"] == ""


def test_general_check_runs_through_generate_with_tools_in_the_prompt(tmp_path):
    from k5tutor import general

    model_dir = str(tmp_path / "tiny")
    tiny_model().save_pretrained(model_dir)
    inkling_like_tokenizer().save_pretrained(model_dir)
    out = str(tmp_path / "general")
    assert general.main(["check", "--backend", "hf", "--model", model_dir, "--n_per_kind", "2", "--max_new_tokens", "8",
                         "--batch_size", "4", "--reasoning_effort", "none", "--out", out]) == 0
    res = json.load(open(os.path.join(out, "general_results.json")))
    assert res["n_items"] == 8 and set(res["per_kind"]) == {"math", "instruction", "knowledge", "tool"}
    assert res["reasoning_effort"] == "none" and 0.0 <= res["accuracy"] <= 1.0      # random weights: the score means nothing
    assert sum(1 for _ in open(os.path.join(out, "general_transcripts.jsonl"))) == 8


def test_pooled_greedy_decoding_gives_the_same_tokens_as_plain_batches(tmp_path, monkeypatch):
    """`K5_TAIL_POOL` stops a batch when most rows have ended and continues the rest together. Every row must
    still be the plain greedy continuation, whatever its length."""
    from tokenizers import Tokenizer, models, pre_tokenizers
    from k5tutor.backends import HFBackend

    words = ["<pad>", "<unk>", "<s>", "<eos>", "<|system|>", "<|user|>", "<|assistant|>"] + [f"w{i}" for i in range(493)]
    tok = Tokenizer(models.WordLevel({w: i for i, w in enumerate(words)}, unk_token="<unk>"))
    tok.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
    fast = transformers.PreTrainedTokenizerFast(tokenizer_object=tok, pad_token="<pad>", unk_token="<unk>", eos_token="<eos>")
    fast.chat_template = ("{% for m in messages %}<|{{ m['role'] }}|> {{ m['content'] | lower }} <eos> {% endfor %}"
                          "{% if add_generation_prompt %}<|assistant|> {% endif %}")
    model_dir = str(tmp_path / "tiny")
    tiny_model().save_pretrained(model_dir)
    fast.save_pretrained(model_dir)

    rng = random.Random(5)
    batch = [[{"role": "system", "content": "w1 w2"},
              {"role": "user", "content": " ".join(f"w{rng.randrange(493)}" for _ in range(rng.randrange(2, 30)))}]
             for _ in range(30)]
    monkeypatch.delenv("K5_TAIL_POOL", raising=False)
    backend = HFBackend(model_dir, max_new_tokens=40, batch_size=12, dtype="float32", device_map="cpu")
    calls, real_generate = [], backend.model.generate
    monkeypatch.setattr(backend.model, "generate", lambda **kw: (calls.append(int(kw["input_ids"].shape[0])), real_generate(**kw))[1])
    # A random model almost never emits the one end token, so let one token in eight end a reply: rows then
    # end at very different lengths, which is the case pooling exists for.
    backend.model.generation_config.eos_token_id = list(range(3, 500, 8))
    plain = backend.generate_full(batch)
    assert calls == [12, 12, 6]
    plain_raw, plain_tokens = list(backend.last_raw), list(backend.token_counts)
    assert len(set(plain_tokens)) > 4 and max(plain_tokens) == 40 and min(plain_tokens) < 10

    backend.token_counts.clear()
    monkeypatch.setenv("K5_TAIL_POOL", "0.5")
    calls.clear()
    pooled = backend.generate_full(batch)
    # Batches of twelve stop when six rows have ended; the rest are continued in later, smaller batches.
    assert len(calls) > 3 and calls[0] == 12 and sum(calls) > 30
    assert backend.last_raw == plain_raw and backend.token_counts == plain_tokens
    assert [p["content"] for p in pooled] == [p["content"] for p in plain]

    # A tight token budget only changes how rows are grouped.
    backend.token_counts.clear()
    monkeypatch.setenv("K5_MAX_BATCH_TOKENS", "90")
    backend.generate_full(batch)
    assert backend.last_raw == plain_raw and backend.token_counts == plain_tokens
