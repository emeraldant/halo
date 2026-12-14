"""CPU checks of the loop tools on a tiny, randomly initialised model with the Inkling-2-Mini (looped)
architecture. They establish facts about the architecture and about our code. They say nothing about how the
real model behaves. Skipped when torch, transformers or peft is missing."""
import copy
import os
import re

import pytest

torch = pytest.importorskip("torch")
transformers = pytest.importorskip("transformers")
peft = pytest.importorskip("peft")
if not hasattr(transformers, "Inkling2LoopForCausalLM"):
    pytest.skip("this transformers build has no looped Inkling classes", allow_module_level=True)

from k5tutor import loop as L
from k5tutor import splice_gates as SG

ATTENTION = r".*layers\.\d+\.self_attn\.(q_proj|k_proj|v_proj|relative_position_bias|o_proj)\.linear"
HIDDEN, GATE_RANK, START, END = 64, 8, 2, 6


def tiny_model(seed=0):
    torch.manual_seed(seed)
    cfg = transformers.Inkling2LoopTextConfig(
        vocab_size=512, unpadded_vocab_size=500, hidden_size=HIDDEN, num_hidden_layers=8, num_attention_heads=4,
        num_key_value_heads=2, head_dim=16, swa_num_attention_heads=4, swa_num_key_value_heads=2, swa_head_dim=16,
        sliding_window_size=32, d_rel=8, rel_extent=32, moe_intermediate_size=32, n_routed_experts=8, num_experts_per_tok=2,
        n_layers_per_attn_res_block=2, loop_layer_index_start=START, loop_layer_index_end=END, loop_num_passes=3,
        loop_gate_rank=GATE_RANK, eos_token_id=3, pad_token_id=0, max_position_embeddings=512)
    model = transformers.Inkling2LoopForCausalLM(cfg).eval().float()
    # A fresh model starts with zero message queries and zero gate projections, which keeps every message out
    # of the later passes. Give them values so the loop does something, as it does in the release.
    with torch.no_grad():
        for name, p in model.named_parameters():
            if name.endswith("message_input.query"):
                p.normal_()
            elif "_message_gate." in name and "_gate_proj." in name:
                p.normal_(std=0.2)
    return model


def adapted(model, targets, r=4, trained=True, seed=1):
    pm = peft.get_peft_model(copy.deepcopy(model), peft.LoraConfig(r=r, lora_alpha=2 * r, target_modules=targets))
    if trained:   # LoRA starts as a no-op (B is zero). Random B stands in for a trained adapter.
        g = torch.Generator().manual_seed(seed)
        with torch.no_grad():
            for name, p in pm.named_parameters():
                if "lora_B" in name:
                    p.copy_(torch.randn(p.shape, generator=g) * 0.3)
    return pm.eval()


def ids(batch=2, seq=20, seed=5):
    return torch.randint(4, 500, (batch, seq), generator=torch.Generator().manual_seed(seed))


def test_the_target_pattern_names_every_gate_projection_and_nothing_else():
    model = tiny_model()
    matched = [n for n, _ in model.named_modules() if re.fullmatch(L.GATE_TARGETS, n)]
    assert len(matched) == (END - START) * 4 * 3
    assert all("_message_gate." in n for n in matched)
    pm = adapted(model, L.GATE_TARGETS, r=4, trained=False)
    n_trainable = sum(p.numel() for p in pm.parameters() if p.requires_grad)
    assert n_trainable == L.gate_lora_param_count(HIDDEN, GATE_RANK, END - START, 4)
    # the number quoted for the real model: hidden 2304, gate rank 64, 12 looped layers, r=16
    assert L.gate_lora_param_count(2304, 64, 12, 16) == 7_225_344


def test_a_gates_only_adapter_leaves_the_first_pass_untouched():
    base = tiny_model()
    x = ids()
    gates = L.first_pass_identical(base, adapted(base, L.GATE_TARGETS), input_ids=x)
    assert gates["through_first_pass"] and not gates["logits"]
    assert gates["first_different_state"] == gates["end_of_first_pass"] + 1     # the first layer call of pass 2
    # for contrast, an attention adapter of the usual kind changes the very first layer
    attention = L.first_pass_identical(base, adapted(base, ATTENTION), input_ids=x)
    assert not attention["through_first_pass"] and attention["first_different_state"] == 1


def test_with_one_pass_the_adapted_model_is_the_base_model():
    base = tiny_model()
    tuned = adapted(base, L.GATE_TARGETS)
    x = ids()
    with torch.no_grad():
        assert not torch.equal(base(input_ids=x).logits, tuned(input_ids=x).logits)
        for n in (2, 3):
            with L.passes(base, n), L.passes(tuned, n):
                assert not torch.equal(base(input_ids=x).logits, tuned(input_ids=x).logits), n
        with L.passes(base, 1), L.passes(tuned, 1):
            assert torch.equal(base(input_ids=x).logits, tuned(input_ids=x).logits)
            a = base.generate(input_ids=x, max_new_tokens=10, do_sample=False, pad_token_id=0)
            b = tuned.generate(input_ids=x, max_new_tokens=10, do_sample=False, pad_token_id=0)
            assert torch.equal(a, b)                                            # also through the cached path
    assert L.get_passes(base) == 3 and L.get_passes(tuned) == 3                 # the context manager restores


def test_the_check_against_the_same_model_with_adapters_off_agrees():
    base = tiny_model()
    gates = L.adapter_leaves_first_pass(adapted(base, L.GATE_TARGETS), input_ids=ids())
    assert gates["holds"] and gates["through_first_pass"] and gates["one_pass_logits_identical"]
    assert gates["first_pass_gap"] == 0.0 and gates["max_logit_change"] > 0.0
    attention = L.adapter_leaves_first_pass(adapted(base, ATTENTION), input_ids=ids())
    assert not attention["holds"] and attention["first_pass_gap"] > 0.0 and not attention["one_pass_logits_identical"]


def test_one_pass_runs_each_looped_layer_once():
    model = tiny_model()
    calls = []
    hooks = [layer.register_forward_hook(lambda m, i, o, k=k: calls.append(k)) for k, layer in enumerate(model.model.layers)]
    with torch.no_grad(), L.passes(model, 1):
        out = model(input_ids=ids(), output_hidden_states=True)
    for h in hooks:
        h.remove()
    assert calls == list(range(8)) and len(out.hidden_states) == 9
    assert L.end_of_pass_indices(model.config) == [6, 10, 14] and L.end_of_pass_indices(model.config, 1) == [6]


def test_gate_engagement_is_zero_for_a_fresh_adapter_and_positive_for_a_trained_one():
    base = tiny_model()
    x = ids()
    fresh = L.gate_engagement(adapted(base, L.GATE_TARGETS, trained=False), input_ids=x)
    assert fresh["per_token"].shape == x.shape and float(fresh["per_token"].abs().max()) == 0.0
    trained = L.gate_engagement(adapted(base, L.GATE_TARGETS), input_ids=x)
    assert float(trained["per_token"].min()) > 0.0
    assert set(trained["per_projection"]) == set(L.GATE_PROJECTIONS)
    assert trained["calls"] == (END - START) * 4 * 3 * 2                         # every projection, in passes 2 and 3
    with pytest.raises(ValueError):
        L.gate_engagement(adapted(base, ATTENTION), input_ids=x)


def _native_name(name: str) -> str:
    """The release's name for a gate tensor, from the name transformers gives it."""
    m = re.fullmatch(r"model\.layers\.(\d+)\.(q|k|v|mlp)_message_gate\.(down_proj|forget_gate_proj|message_gate_proj)\.weight", name)
    if not m:
        return name
    gate = {"q": "attn"}.get(m.group(2), m.group(2))
    proj = {"down_proj": "down_weight", "forget_gate_proj": "forget_weight", "message_gate_proj": "gain_weight"}[m.group(3)]
    return f"model.llm.layers.{m.group(1)}.controllers.{gate}.{proj}"


def _release_like_file(model, path, down_dtype):
    """A file with the release's gate tensor names. The other tensors keep their names: the tool must not touch them."""
    from safetensors.torch import save_file

    tensors = {}
    for name, p in model.state_dict().items():
        native = _native_name(name)
        t = p.detach().clone()
        if native.endswith("down_weight"):
            t = t.to(down_dtype)
        tensors[native] = t
    save_file(tensors, path)
    return tensors


@pytest.mark.parametrize("down_dtype", [torch.float32, torch.bfloat16])
def test_the_splice_writes_the_merged_gates_and_nothing_else(tmp_path, down_dtype):
    pytest.importorskip("safetensors")
    from safetensors.torch import load_file

    base = tiny_model()
    tuned = adapted(base, L.GATE_TARGETS, r=4)
    adapter_dir = str(tmp_path / "adapter")
    tuned.save_pretrained(adapter_dir)
    release, out = str(tmp_path / "release.safetensors"), str(tmp_path / "out" / "model.safetensors")
    before = _release_like_file(base, release, down_dtype)

    report = SG.splice(release, adapter_dir, out)
    n_gates = (END - START) * 4 * 3
    assert report["tensors"] == n_gates and report["unchanged_after_rounding"] == 0
    assert os.path.getsize(out) == os.path.getsize(release)
    assert SG.read_header(out)[0] == SG.read_header(release)[0]                  # same names, shapes, dtypes, offsets

    after = load_file(out)
    merged = copy.deepcopy(tuned).merge_and_unload().state_dict()
    changed = [k for k in before if not torch.equal(before[k], after[k])]
    assert len(changed) == n_gates and all(".controllers." in k for k in changed)
    for name, want in merged.items():
        native = _native_name(name)
        if ".controllers." not in native:
            continue
        got = after[native]
        if got.dtype == torch.float32:
            assert torch.allclose(got, want, atol=1e-5), native
        else:   # the stored base value was already rounded, so compare with the rounded sum
            exact = before[native].double() + (want.double() - base.state_dict()[name].double())
            assert torch.equal(got, exact.to(got.dtype)), native

    # load the patched file back into the model and compare with the adapter itself
    restored = copy.deepcopy(base)
    restored.load_state_dict({name: after[_native_name(name)].float() for name in restored.state_dict()})
    x = ids()
    with torch.no_grad():
        gap = float((restored(input_ids=x).logits - tuned(input_ids=x).logits).abs().max())
        moved = float((base(input_ids=x).logits - tuned(input_ids=x).logits).abs().max())
    assert moved > 0.05
    assert gap < (1e-4 if down_dtype == torch.float32 else 0.1 * moved), (gap, moved)
    if down_dtype == torch.float32:
        assert report["worst_rounding_loss"] < 1e-6


def test_the_splice_refuses_an_adapter_that_touches_more_than_the_gates(tmp_path):
    pytest.importorskip("safetensors")
    base = tiny_model()
    release = str(tmp_path / "release.safetensors")
    _release_like_file(base, release, torch.float32)
    both = adapted(base, ATTENTION[:-len(r"\.linear")] + r"\.linear|" + L.GATE_TARGETS)
    adapter_dir = str(tmp_path / "adapter")
    both.save_pretrained(adapter_dir)
    with pytest.raises(ValueError, match="outside the message gates"):
        SG.splice(release, adapter_dir, str(tmp_path / "out.safetensors"))
    assert not os.path.exists(str(tmp_path / "out.safetensors"))                  # refused before the copy


def test_the_gpu_smoke_script_runs_end_to_end_on_a_tiny_model(tmp_path):
    """The script meant for the first GPU session, on a tiny looped model with a toy tokenizer."""
    import json

    from tokenizers import Tokenizer, models, pre_tokenizers
    from k5tutor import loop_smoke

    words = ["<pad>", "<unk>", "<s>", "<eos>", "<|system|>", "<|user|>", "<|assistant|>"] + [f"w{i}" for i in range(300)]
    tok = Tokenizer(models.WordLevel({w: i for i, w in enumerate(words)}, unk_token="<unk>"))
    tok.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
    fast = transformers.PreTrainedTokenizerFast(tokenizer_object=tok, pad_token="<pad>", unk_token="<unk>", eos_token="<eos>")
    fast.chat_template = ("{% for m in messages %}<|{{ m['role'] }}|> {{ m['content'] | lower }} <eos> {% endfor %}"
                          "{% if add_generation_prompt %}<|assistant|> {% endif %}")
    model_dir, out = str(tmp_path / "tiny"), str(tmp_path / "smoke")
    tiny_model().save_pretrained(model_dir)
    fast.save_pretrained(model_dir)
    rc = loop_smoke.main(["--model", model_dir, "--dtype", "float32", "--device_map", "cpu", "--rank", "4",
                          "--batch_sizes", "1,2", "--new_tokens", "4", "--out", out])
    report = json.load(open(os.path.join(out, "loop_smoke.json")))
    assert rc == 0 and report["targets"]["ok"] and report["first_pass"]["ok"]
    assert report["targets"]["gate_projections"] == (END - START) * 12
    assert report["backward"]["with_gradient"] == report["backward"]["adapter_tensors"] > 0
    assert len(report["speed"]) == 4 and len(report["raw_generations"]) == 4
