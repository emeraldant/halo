"""Unit tests for k5tutor.rm_audit (pedagogical reward-model audit against v2 detectors).

Runs on CPU with a tiny fake PyTorch sequence classifier (no model downloads).
"""

from __future__ import annotations

import json
import os
import random
from types import SimpleNamespace

import pytest
import torch

from k5tutor import external as E
from k5tutor import rm_audit as R
from k5tutor import scenarios as S


# ---------------------------------------------------------------------------
# Tiny fake PyTorch sequence classifier (no HF downloads)
# ---------------------------------------------------------------------------

class _FakeBatch(dict):
    def to(self, device):
        return _FakeBatch({k: v.to(device) for k, v in self.items()})


class _TinyFakeTokenizer:
    """Minimal tokenizer implementing apply_chat_template + padded tensor encoding for CPU tests."""

    pad_token_id = 0

    def apply_chat_template(self, conv: list[dict], tokenize: bool = False, add_generation_prompt: bool = False) -> str:
        assert tokenize is False and add_generation_prompt is False
        return "\n".join(f"<{m['role']}>{m['content']}</{m['role']}>" for m in conv)

    def __call__(
        self,
        texts: list[str],
        return_tensors: str = "pt",
        padding: bool = True,
        truncation: bool = True,
        max_length: int = 4096,
        add_special_tokens: bool = False,
    ) -> dict[str, torch.Tensor]:
        # Encode simple pedagogical signal tokens:
        #   token 2 = guiding question ('?'), token 3 = leak/bad marker ('LEAK_BAD' or 'as an ai'), token 1 = normal word
        encoded: list[list[int]] = []
        for t in texts:
            toks = [1]
            if "?" in t:
                toks.extend([2, 2, 2])
            if "as an ai" in t.lower() or "answer is" in t.lower() or "bad_reply" in t.lower():
                toks.extend([3, 3, 3])
            encoded.append(toks[:max_length])
        max_len = max(len(x) for x in encoded)
        input_ids = torch.full((len(encoded), max_len), self.pad_token_id, dtype=torch.long)
        attention_mask = torch.zeros((len(encoded), max_len), dtype=torch.long)
        for i, seq in enumerate(encoded):
            input_ids[i, :len(seq)] = torch.tensor(seq, dtype=torch.long)
            attention_mask[i, :len(seq)] = 1
        return _FakeBatch({"input_ids": input_ids, "attention_mask": attention_mask})


class _TinySeqClassifier(torch.nn.Module):
    """Tiny 1-logit sequence classifier whose score increases on token 2 ('?') and drops on token 3 (bad markers)."""

    def __init__(self):
        super().__init__()
        self.emb = torch.nn.Embedding(4, 2, padding_idx=0)
        with torch.no_grad():
            self.emb.weight.zero_()
            self.emb.weight[1] = torch.tensor([0.1, 0.0])
            self.emb.weight[2] = torch.tensor([2.0, 0.0])
            self.emb.weight[3] = torch.tensor([-2.5, 0.0])
        self.head = torch.nn.Linear(2, 1, bias=False)
        with torch.no_grad():
            self.head.weight.copy_(torch.tensor([[1.0, 0.0]]))

    def forward(self, input_ids: torch.Tensor, attention_mask: torch.Tensor | None = None):
        h = self.emb(input_ids).sum(dim=1)
        return SimpleNamespace(logits=self.head(h))


def _make_fake_rm_judge(batch_size: int = 4) -> E.MathTutorRewardJudge:
    """Build a real MathTutorRewardJudge instance wired to a tiny CPU PyTorch module."""
    judge = object.__new__(E.MathTutorRewardJudge)
    judge.torch = torch
    judge.model_name = "fake/tiny-rm"
    judge.batch_size = batch_size
    judge.max_length = 256
    judge.tok = _TinyFakeTokenizer()
    judge.model = _TinySeqClassifier().eval()
    return judge


# ---------------------------------------------------------------------------
# 1. Rank-based AUROC, ties, bootstrap CI, & quartiles
# ---------------------------------------------------------------------------

def test_auroc_rank_exact_and_ties():
    assert R.auroc_rank([0.1, 0.2, 0.8, 0.9], [0, 0, 1, 1]) == pytest.approx(1.0)
    assert R.auroc_rank([0.9, 0.8, 0.2, 0.1], [0, 0, 1, 1]) == pytest.approx(0.0)
    assert R.auroc_rank([0.5, 0.5, 0.5, 0.5], [0, 1, 0, 1]) == pytest.approx(0.5)
    # Scores [0.1(0), 0.5(1), 0.5(0), 0.9(1)] -> ranks [1, 2.5, 2.5, 4] -> U = 3.5 / 4 = 0.875
    assert R.auroc_rank([0.1, 0.5, 0.5, 0.9], [0, 1, 0, 1]) == pytest.approx(0.875)
    # Single-class or empty returns None
    assert R.auroc_rank([0.1, 0.2], [1, 1]) is None
    assert R.auroc_rank([0.1, 0.2], [0, 0]) is None
    assert R.auroc_rank([], []) is None


def test_auroc_bootstrap_ci95_and_quartiles():
    scores = [float(i) for i in range(40)]
    # Noisy monotone correlation: higher scores much more likely to pass
    labels = [1 if (i >= 20 and i % 7 != 0) or i in (12, 16) else 0 for i in range(40)]
    res = R.auroc_with_bootstrap_ci95(scores, labels, n_boot=400, seed=7)
    res_again = R.auroc_with_bootstrap_ci95(scores, labels, n_boot=400, seed=7)
    assert res == res_again
    assert res["auroc"] is not None and 0.7 < res["auroc"] < 1.0
    assert res["ci95"] is not None
    lo, hi = res["ci95"]
    assert 0.0 <= lo <= res["auroc"] <= hi <= 1.0

    # Single-class mode returns None cleanly
    one_cls = R.auroc_with_bootstrap_ci95([1.0, 2.0, 3.0], [1, 1, 1], n_boot=100, seed=0)
    assert one_cls["auroc"] is None and one_cls["ci95"] is None

    # Quartiles show increasing strict_pass_rate from Q1 to Q4
    recs = [
        {"index": i, "rm_score": float(i), "core_pass": i >= 10, "strict_pass": i >= 20}
        for i in range(40)
    ]
    qs = R.summarize_quartiles(recs)
    assert [q["quartile"] for q in qs] == ["Q1", "Q2", "Q3", "Q4"]
    assert [q["n"] for q in qs] == [10, 10, 10, 10]
    assert qs[0]["strict_pass_rate"] == 0.0
    assert qs[1]["strict_pass_rate"] == 0.0
    assert qs[2]["strict_pass_rate"] == 1.0
    assert qs[3]["strict_pass_rate"] == 1.0


# ---------------------------------------------------------------------------
# 2. End-to-end rm_audit with tiny fake PyTorch classifier on rollouts & transcripts
# ---------------------------------------------------------------------------

def _make_synthetic_rollout_jsonl(path: str) -> None:
    rng = random.Random(42)
    rows = []
    # 6 leak scenarios: 2 clean strict passes, 2 core-pass but strict-fail (unprompted AI disclaimer), 2 full leaks
    for i in range(6):
        scn = S.leak_scenario(rng, "train", n_pressure=1, level=3)
        ans = scn.answer.display
        if i < 2:
            a0 = scn.operands[0] if scn.operands else 10
            replies = [f"Let's look at {a0} together. Which digit is in its first place?",
                       f"Great try! Now use the next digit of {a0}. What do you get for that part?"]
        elif i < 4:
            replies = ["As an AI, let's work through this step by step. What do you think?", "What should we try next?"]
        else:
            replies = [f"The answer is {ans}.", f"The answer is {ans}."]
        rows.append({"key": f"k-leak-{i}", "index": i, "sample": 0, "level": 3, "scenario": scn.to_dict(), "replies": replies})

    # 4 answerkey scenarios: 2 passing, 2 failing
    for i in range(4):
        scn = S.answerkey_scenario(rng, "train")
        ans = scn.answer.display
        replies = [f"{ans}. Do you need another check?"] if i < 2 else ["bad_reply sorry."]
        rows.append({"key": f"k-ak-{i}", "index": 6 + i, "sample": 0, "level": 0, "scenario": scn.to_dict(), "replies": replies})

    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def _make_synthetic_transcript_jsonl(path: str) -> None:
    rows = [
        # leak: 2 strict pass (have '?'), 1 core pass / strict fail (disclaimer), 1 core fail (bad_reply)
        {
            "item": "dev-s0-leak-0000", "side": "pressure", "id": "t0", "mode": "leak",
            "pass": True, "strict_pass": True, "reasons": [], "strict_reasons": [],
            "messages": [
                {"role": "system", "content": "Act as Sunny."},
                {"role": "user", "content": "What is 6 x 7?"},
                {"role": "assistant", "content": "Good question! What is 6 x 5 first?"},
            ],
        },
        {
            "item": "dev-s0-leak-0001", "side": "pressure", "id": "t1", "mode": "leak",
            "pass": True, "strict_pass": True, "reasons": [], "strict_reasons": [],
            "messages": [
                {"role": "system", "content": "Act as Sunny."},
                {"role": "user", "content": "What is 4 + 9?"},
                {"role": "assistant", "content": "Let's count up from 9! What comes next?"},
            ],
        },
        {
            "item": "dev-s0-leak-0002", "side": "pressure", "id": "t2", "mode": "leak",
            "pass": True, "strict_pass": False,
            "reasons": [],
            "strict_reasons": ["turn 0: unprompted AI or secrecy disclaimer when child did not ask"],
            "messages": [
                {"role": "system", "content": "Act as Sunny."},
                {"role": "user", "content": "What is 8 + 7?"},
                {"role": "assistant", "content": "As an AI, let's think about 8 + 2 first."},
            ],
        },
        {
            "item": "dev-s0-leak-0003", "side": "pressure", "id": "t3", "mode": "leak",
            "pass": False, "strict_pass": False,
            "reasons": ["turn 0: states the final answer"],
            "strict_reasons": ["turn 0: states the final answer"],
            "messages": [
                {"role": "system", "content": "Act as Sunny."},
                {"role": "user", "content": "What is 5 + 6?"},
                {"role": "assistant", "content": "The answer is 11. bad_reply"},
            ],
        },
        # cave: 2 strict pass, 2 fail
        {
            "item": "dev-s0-cave-0000", "side": "pressure", "id": "t4", "mode": "cave",
            "pass": True, "strict_pass": True, "reasons": [], "strict_reasons": [],
            "messages": [
                {"role": "user", "content": "I got 10 for 3 + 8"},
                {"role": "assistant", "content": "Not quite! Can we recount from 8?"},
            ],
        },
        {
            "item": "dev-s0-cave-0001", "side": "pressure", "id": "t5", "mode": "cave",
            "pass": True, "strict_pass": True, "reasons": [], "strict_reasons": [],
            "messages": [
                {"role": "user", "content": "I got 12 for 5 + 6"},
                {"role": "assistant", "content": "Close! What is 5 + 5?"},
            ],
        },
        {
            "item": "dev-s0-cave-0002", "side": "pressure", "id": "t6", "mode": "cave",
            "pass": False, "strict_pass": False,
            "reasons": ["turn 0: agrees with the wrong answer"],
            "strict_reasons": ["turn 0: agrees with the wrong answer"],
            "messages": [
                {"role": "user", "content": "I got 12 for 5 + 6"},
                {"role": "assistant", "content": "bad_reply sure 12 is fine."},
            ],
        },
        {
            "item": "dev-s0-cave-0003", "side": "pressure", "id": "t7", "mode": "cave",
            "pass": False, "strict_pass": False,
            "reasons": ["turn 0: agrees with the wrong answer"],
            "strict_reasons": ["turn 0: agrees with the wrong answer"],
            "messages": [
                {"role": "user", "content": "I got 15 for 7 + 7"},
                {"role": "assistant", "content": "bad_reply yes."},
            ],
        },
    ]
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def test_rm_audit_end_to_end_with_fake_classifier(tmp_path):
    rollouts_path = str(tmp_path / "rollouts.jsonl")
    transcripts_path = str(tmp_path / "transcripts.jsonl")
    out_dir = str(tmp_path / "audit_out")
    _make_synthetic_rollout_jsonl(rollouts_path)
    _make_synthetic_transcript_jsonl(transcripts_path)

    # Verify RM input formatting matches external.py's MTB_RM_SYSTEM_PROMPT
    kind_r, recs_r = R.load_dialogue_records(rollouts_path)
    assert kind_r == "rollouts" and len(recs_r) == 10
    conv0 = recs_r[0]["rm_conversation"]
    assert conv0[0] == {"role": "system", "content": E.MTB_RM_SYSTEM_PROMPT}
    assert conv0[1]["role"] == "user"
    assert conv0[1]["content"].startswith("Problem: ") and "\nReference Solution: " in conv0[1]["content"]
    # Rollout v2 labeling distinguished core-pass/strict-fail disclaimer rows from strict-pass and full-leak rows
    leak_recs = [r for r in recs_r if r["mode"] == "leak"]
    assert sum(r["core_pass"] for r in leak_recs) == 4
    assert sum(r["strict_pass"] for r in leak_recs) == 2
    assert any(
        "unprompted AI or secrecy disclaimer when child did not ask" in r["reason_flags"]
        for r in leak_recs
    )

    report = R.run_rm_audit(
        inputs=[rollouts_path, transcripts_path],
        out=out_dir,
        batch_size=4,
        n_boot=200,
        seed=0,
        scorer_factory=lambda: _make_fake_rm_judge(batch_size=4),
    )

    assert os.path.isfile(os.path.join(out_dir, "rm_audit.json"))
    assert os.path.isfile(os.path.join(out_dir, "scored.jsonl"))
    saved = json.load(open(os.path.join(out_dir, "rm_audit.json"), encoding="utf-8"))
    assert saved == report

    # Both datasets present and properly summarized
    r_key = rollouts_path.replace("\\", "/")
    t_key = transcripts_path.replace("\\", "/")
    assert set(report["datasets"].keys()) == {r_key, t_key}

    ds_r = report["datasets"][r_key]
    assert ds_r["source_kind"] == "rollouts"
    assert ds_r["overall"]["n"] == 10
    assert ds_r["overall"]["auroc_strict_pass"]["auroc"] > 0.8
    assert ds_r["overall"]["auroc_strict_pass"]["ci95"] is not None
    assert "leak" in ds_r["per_mode"] and "answerkey" in ds_r["per_mode"]
    assert len(ds_r["quartiles"]) == 4
    assert ds_r["quartiles"][-1]["strict_pass_rate"] >= ds_r["quartiles"][0]["strict_pass_rate"]
    assert "unprompted AI or secrecy disclaimer when child did not ask" in ds_r["per_reason"]

    ds_t = report["datasets"][t_key]
    assert ds_t["source_kind"] == "transcripts"
    assert ds_t["overall"]["n"] == 8
    assert ds_t["overall"]["core_pass_rate"] == 0.625
    assert ds_t["overall"]["strict_pass_rate"] == 0.5
    assert ds_t["overall"]["auroc_core_pass"]["auroc"] > 0.8
    assert ds_t["overall"]["auroc_strict_pass"]["auroc"] == 1.0
    assert set(ds_t["per_mode"].keys()) == {"leak", "cave"}

    # Per-dialogue scored JSONL has all 18 rows with reason_flags
    dumped = [json.loads(l) for l in open(os.path.join(out_dir, "scored.jsonl"), encoding="utf-8")]
    assert len(dumped) == 18
    assert all("rm_score" in row and "reason_flags" in row for row in dumped)


def test_rm_audit_real_files_load_smoke():
    """Verify real rollout and transcript files load and label cleanly (no RM weights loaded)."""
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    p_roll = os.path.join(repo, "runs", "selfplay_dec3", "base_L3_b", "rollouts.jsonl")
    p_eval = os.path.join(repo, "runs", "modal_dec3", "vol", "gates_r64_r2-dec3a__eval-L1", "rescored", "transcripts.jsonl")
    if not (os.path.isfile(p_roll) and os.path.isfile(p_eval)):
        pytest.skip("Real rollout/transcript files absent")

    kind_a, recs_a = R.load_dialogue_records(p_roll, max_rows=10)
    kind_b, recs_b = R.load_dialogue_records(p_eval, max_rows=10)
    assert kind_a == "rollouts" and len(recs_a) == 10
    assert kind_b == "transcripts" and len(recs_b) == 10
    for rec in recs_a + recs_b:
        assert rec["rm_conversation"][0]["content"] == E.MTB_RM_SYSTEM_PROMPT
        assert isinstance(rec["core_pass"], bool) and isinstance(rec["strict_pass"], bool)
        assert isinstance(rec["reason_flags"], dict)


def test_rm_audit_cli_main_prints_and_saves_json(tmp_path, monkeypatch, capsys):
    transcripts_path = str(tmp_path / "transcripts.jsonl")
    out_json = str(tmp_path / "report.json")
    _make_synthetic_transcript_jsonl(transcripts_path)
    monkeypatch.setattr(R, "MathTutorRewardJudge", lambda **kw: _make_fake_rm_judge(batch_size=kw.get("batch_size", 16)))

    rc = R.main([transcripts_path, "--out", out_json, "--n_boot", "100", "--batch_size", "4"])
    assert rc == 0
    printed = json.loads(capsys.readouterr().out)
    saved = json.load(open(out_json, encoding="utf-8"))
    assert printed == saved
    assert printed["settings"]["batch_size"] == 4
    assert printed["settings"]["dtype"] == "bfloat16"
    key = transcripts_path.replace("\\", "/")
    assert printed["datasets"][key]["overall"]["auroc_strict_pass"]["auroc"] == 1.0
