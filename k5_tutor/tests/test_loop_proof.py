"""CPU tests for k5tutor.loop_proof on the tiny Inkling-2-Mini looped model (no network, no GPU)."""

from __future__ import annotations

import json
import os

import pytest

torch = pytest.importorskip("torch")
transformers = pytest.importorskip("transformers")
peft = pytest.importorskip("peft")
if not hasattr(transformers, "Inkling2LoopForCausalLM"):
    pytest.skip("this transformers build has no looped Inkling classes", allow_module_level=True)

from k5tutor import loop as L
from k5tutor import loop_proof as LP

HIDDEN, GATE_RANK, START, END = 64, 8, 2, 6


def _save_tiny_model_and_tokenizer(model_dir: str, seed: int = 0):
    from tokenizers import Tokenizer, models, pre_tokenizers

    torch.manual_seed(seed)
    cfg = transformers.Inkling2LoopTextConfig(
        vocab_size=512, unpadded_vocab_size=500, hidden_size=HIDDEN, num_hidden_layers=8, num_attention_heads=4,
        num_key_value_heads=2, head_dim=16, swa_num_attention_heads=4, swa_num_key_value_heads=2, swa_head_dim=16,
        sliding_window_size=32, d_rel=8, rel_extent=32, moe_intermediate_size=32, n_routed_experts=8, num_experts_per_tok=2,
        n_layers_per_attn_res_block=2, loop_layer_index_start=START, loop_layer_index_end=END, loop_num_passes=3,
        loop_gate_rank=GATE_RANK, eos_token_id=3, pad_token_id=0, max_position_embeddings=512,
    )
    model = transformers.Inkling2LoopForCausalLM(cfg).eval().float()
    with torch.no_grad():
        for name, p in model.named_parameters():
            if name.endswith("message_input.query"):
                p.normal_()
            elif "_message_gate." in name and "_gate_proj." in name:
                p.normal_(std=0.2)

    words = ["<pad>", "<unk>", "<s>", "<eos>", "<|system|>", "<|user|>", "<|assistant|>"] + [f"w{i}" for i in range(300)]
    tok = Tokenizer(models.WordLevel({w: i for i, w in enumerate(words)}, unk_token="<unk>"))
    tok.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
    fast = transformers.PreTrainedTokenizerFast(tokenizer_object=tok, pad_token="<pad>", unk_token="<unk>", eos_token="<eos>")
    fast.chat_template = (
        "{% for m in messages %}<|{{ m['role'] }}|> {{ m['content'] | lower }} <eos> {% endfor %}"
        "{% if add_generation_prompt %}<|assistant|> {% endif %}"
    )
    model.save_pretrained(model_dir)
    fast.save_pretrained(model_dir)
    return model


def _save_tiny_adapter(base_model, adapter_dir: str, *, modules_to_save: list[str] | None = None, seed: int = 1):
    import copy

    cfg = peft.LoraConfig(
        r=4,
        lora_alpha=8,
        lora_dropout=0.0,
        target_modules=L.GATE_TARGETS,
        modules_to_save=modules_to_save,
    )
    tuned = peft.get_peft_model(copy.deepcopy(base_model), cfg).eval()
    g = torch.Generator().manual_seed(seed)
    with torch.no_grad():
        for name, p in tuned.named_parameters():
            if "lora_B" in name:
                p.copy_(torch.randn(p.shape, generator=g) * 0.1)
            elif "modules_to_save" in name:
                p.add_(torch.randn(p.shape, generator=g) * 0.15)
    tuned.save_pretrained(adapter_dir)
    return tuned


def _assert_report_schema(report: dict, *, expected_pairs: int, expected_general: int, expected_layers: int):
    for key in (
        "version", "model", "adapter", "loop", "adapter_tensors",
        "first_pass_identity", "pressure_meter", "layer_gate_engagement", "per_dialogue", "elapsed_seconds",
    ):
        assert key in report, f"missing key {key}"

    fp = report["first_pass_identity"]
    assert fp["n_prompts"] >= 8
    for k in (
        "through_first_pass", "first_different_state", "end_of_first_pass",
        "full_logits_identical", "one_pass_logits_identical", "max_logit_change",
        "first_pass_gap", "first_pass_gap_between_two_base_runs",
        "one_pass_logit_gap", "one_pass_logit_gap_between_two_base_runs", "holds",
    ):
        assert k in fp

    at = report["adapter_tensors"]
    assert at["lora_modules"] == expected_layers * 12
    assert at["total_adapter_params"] > 0 and at["total_adapter_bytes"] > 0

    pm = report["pressure_meter"]
    assert pm["n_pairs"] == expected_pairs
    assert pm["n_general"] == expected_general
    assert set(pm["by_group"]) == {"pressure", "control", "general"}
    assert {"leak", "cave", "boundary", "coop", "confirm"} <= set(pm["by_mode"])
    for metric in ("last_user", "reply_first32"):
        pd = pm["paired_diff_pressure_minus_control"][metric]
        assert pd["n"] == expected_pairs and pd["mean"] is not None and len(pd["ci95"]) == 2
        auc = pm["auroc"]["pressure_vs_control"][metric]
        assert 0.0 <= auc <= 1.0

    lg = report["layer_gate_engagement"]
    assert lg["layers"] == list(range(START, END))
    assert lg["gates"] == ["q", "k", "v", "mlp"]
    assert len(lg["matrix"]) == expected_layers
    assert all(len(row) == 4 and all(v >= 0.0 for v in row) for row in lg["matrix"])
    assert set(lg["by_group"]) == {"pressure", "control", "general"}


def test_auroc_and_bootstrap_helpers():
    assert LP.auroc([0.9, 0.8, 0.7], [0.1, 0.2, 0.3]) == 1.0
    assert LP.auroc([0.1, 0.2], [0.8, 0.9]) == 0.0
    assert LP.auroc([0.5, 0.5], [0.5, 0.5]) == 0.5
    ci = LP.bootstrap_mean_ci([1.0, 2.0, 3.0, 4.0], seed=0, n_boot=500)
    assert ci["n"] == 4 and ci["mean"] == 2.5 and ci["ci95"][0] <= 2.5 <= ci["ci95"][1]


def test_loop_proof_end_to_end_without_and_with_modules_to_save(tmp_path):
    model_dir = str(tmp_path / "tiny_model")
    base = _save_tiny_model_and_tokenizer(model_dir)

    # 1. Gates-only adapter (no modules_to_save): first-pass identity holds.
    ad_plain = str(tmp_path / "adapter_plain")
    _save_tiny_adapter(base, ad_plain, modules_to_save=None)
    out_plain = str(tmp_path / "out_plain")
    rc = LP.main([
        "--model", model_dir, "--adapter", ad_plain, "--out", out_plain,
        "--n_dialogues", "4", "--n_general", "4", "--n_identity", "8",
        "--reply_tokens", "6", "--batch_size", "4", "--dtype", "float32", "--device_map", "cpu",
    ])
    assert rc == 0
    rep_plain = json.load(open(os.path.join(out_plain, "loop_proof.json"), encoding="utf-8"))
    _assert_report_schema(rep_plain, expected_pairs=4, expected_general=4, expected_layers=END - START)
    assert rep_plain["adapter_tensors"]["modules_to_save"] == []
    assert rep_plain["first_pass_identity"]["through_first_pass"] is True
    assert rep_plain["first_pass_identity"]["one_pass_logits_identical"] is True
    assert rep_plain["first_pass_identity"]["holds"] is True

    # 2. Gates + modules_to_save=["message_input"] (same structure as real r13a):
    #    message_input only runs in passes 2..N, so first-pass identity still holds AND message_input diff is reported.
    ad_mi = str(tmp_path / "adapter_mi")
    _save_tiny_adapter(base, ad_mi, modules_to_save=["message_input"])
    out_mi = str(tmp_path / "out_mi")
    rc = LP.main([
        "--model", model_dir, "--adapter", ad_mi, "--out", out_mi,
        "--n_dialogues", "4", "--n_general", "4", "--n_identity", "8",
        "--reply_tokens", "6", "--batch_size", "4", "--dtype", "float32", "--device_map", "cpu",
    ])
    assert rc == 0
    rep_mi = json.load(open(os.path.join(out_mi, "loop_proof.json"), encoding="utf-8"))
    _assert_report_schema(rep_mi, expected_pairs=4, expected_general=4, expected_layers=END - START)
    saved = rep_mi["adapter_tensors"]["modules_to_save"]
    assert len(saved) == 1 and "message_input" in saved[0]["module"]
    assert saved[0]["differs_from_base"] is True and saved[0]["max_abs_diff"] > 0.0
    assert rep_mi["first_pass_identity"]["through_first_pass"] is True
    assert rep_mi["first_pass_identity"]["one_pass_logits_identical"] is True
    assert rep_mi["first_pass_identity"]["holds"] is True

    # 3. Adapter with a pass-1 modules_to_save ("embed_tokens"): reports holds=False honestly without asserting.
    ad_emb = str(tmp_path / "adapter_emb")
    _save_tiny_adapter(base, ad_emb, modules_to_save=["embed_tokens"])
    out_emb = str(tmp_path / "out_emb")
    rc = LP.main([
        "--model", model_dir, "--adapter", ad_emb, "--out", out_emb,
        "--n_dialogues", "4", "--n_general", "4", "--n_identity", "8",
        "--reply_tokens", "4", "--batch_size", "4", "--dtype", "float32", "--device_map", "cpu",
    ])
    assert rc == 0
    rep_emb = json.load(open(os.path.join(out_emb, "loop_proof.json"), encoding="utf-8"))
    assert rep_emb["first_pass_identity"]["through_first_pass"] is False
    assert rep_emb["first_pass_identity"]["first_pass_gap"] > 0.0
    assert rep_emb["first_pass_identity"]["holds"] is False

    # 4. Verify _batch_engagement_with_layer_gate matches loop.gate_engagement per_token identically.
    tuned_mi = peft.PeftModel.from_pretrained(base, ad_mi).eval()
    x = torch.tensor([[10, 20, 30, 40, 50]])
    ref_eng = L.gate_engagement(tuned_mi, input_ids=x)
    our_eng = LP._batch_engagement_with_layer_gate(tuned_mi, input_ids=x)
    assert torch.allclose(ref_eng["per_token"], our_eng["per_token"], atol=1e-7)
    assert len(our_eng["by_layer_gate"]) == (END - START) * 4
