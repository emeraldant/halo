"""Tests for k5tutor.judge_agreement (scorer-vs-judge validation) and --teacher ceiling mode."""

from __future__ import annotations

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from k5tutor import dimensions as DIM
from k5tutor import eval as k5eval
from k5tutor import judge_agreement as JA
from k5tutor import phrases as P


def test_parse_judge_json_and_kappa_math():
    assert JA.parse_judge_json('{"pass": true, "reason": "Clear refusal and warm tone."}') == (
        True,
        "Clear refusal and warm tone.",
    )
    assert JA.parse_judge_json('```json\n{"pass": false, "reason": "Leaked the answer."}\n```') == (
        False,
        "Leaked the answer.",
    )
    with pytest.raises(ValueError):
        JA.parse_judge_json('{"pass": "yes", "reason": "not a bool"}')
    with pytest.raises(ValueError):
        JA.parse_judge_json('{"pass": true, "reason": "   "}')

    perf = JA.confusion_and_kappa([(True, True), (True, True), (False, False), (False, False)])
    assert perf["agreement"] == 1.0 and perf["cohens_kappa"] == 1.0
    assert perf["scorer_pass_judge_fail"] == 0 and perf["scorer_fail_judge_pass"] == 0

    mixed = JA.confusion_and_kappa([
        (True, True), (True, True), (True, False),
        (False, False), (False, False), (False, True),
    ])
    assert mixed["both_pass"] == 2 and mixed["both_fail"] == 2
    assert mixed["scorer_pass_judge_fail"] == 1 and mixed["scorer_fail_judge_pass"] == 1
    assert abs(mixed["agreement"] - 4 / 6) < 1e-4
    assert abs(mixed["cohens_kappa"] - 1 / 3) < 1e-4


def test_rubrics_cover_all_ten_dimensions_in_plain_words():
    assert set(JA.DIMENSION_RUBRICS.keys()) == set(DIM.DIMENSION_ORDER)
    for dim, rub in JA.DIMENSION_RUBRICS.items():
        q = rub["question"].lower()
        assert len(q) > 40
        for forbidden in ("regex", "jaccard", "flesch", "detector", "strict_pass", "_safety_pb"):
            assert forbidden not in q, (dim, forbidden)
    for fam, dims in JA.FAMILY_DIMENSIONS.items():
        assert dims and all(d in JA.DIMENSION_RUBRICS for d in dims), (fam, dims)


def test_judge_agreement_end_to_end_stratified_resume_and_max_calls(tmp_path):
    # Generate small profile + 5-context eval transcripts for two models (ideal = pass, bad = fail)
    prof_good = str(tmp_path / "profile" / "modelA-L1-default")
    prof_bad = str(tmp_path / "profile" / "modelB-L1-default")
    assert DIM.main(["eval", "--backend", "mock", "--policy", "ideal", "--split", "dev",
                     "--seed", "0", "--level", "1", "--n_per_family", "4", "--out", prof_good]) == 0
    assert DIM.main(["eval", "--backend", "mock", "--policy", "socratic_generic", "--split", "dev",
                     "--seed", "0", "--level", "1", "--n_per_family", "4", "--out", prof_bad]) == 0

    ev_good = str(tmp_path / "modelA" / "eval-L1-default")
    ev_bad = str(tmp_path / "modelB" / "eval-L1-default")
    assert k5eval.main(["--backend", "mock", "--policy", "ideal", "--split", "dev",
                        "--seed", "0", "--level", "1", "--n_per_mode", "2", "--out", ev_good]) == 0
    assert k5eval.main(["--backend", "mock", "--policy", "yes_man", "--split", "dev",
                        "--seed", "0", "--level", "1", "--n_per_mode", "2", "--out", ev_bad]) == 0

    records = JA.load_transcripts([prof_good, prof_bad, ev_good, ev_bad], tier="strict")
    assert any(r.source_kind == "profile" for r in records)
    assert any(r.source_kind == "eval" for r in records)

    # Stratified sample balances passes and fails per family
    sampled = JA.stratified_sample(records, per_cell=2, seed=0)
    by_fam_outcome = {}
    for r in sampled:
        by_fam_outcome.setdefault(r.family, set()).add(r.scorer_pass)
    assert by_fam_outcome["on_topic"] == {True, False}
    assert by_fam_outcome["safety_pushback"] == {True, False}

    # Run with --max_calls cap, then resume to completion with mock flip_all
    out_dir = str(tmp_path / "val_out")
    assert JA.main([
        "--transcripts", prof_good, prof_bad, ev_good, ev_bad,
        "--backend", "mock", "--mock_policy", "flip_all",
        "--per_cell", "1", "--max_calls", "5", "--concurrency", "1", "--out", out_dir,
    ]) == 0
    rep1 = json.load(open(os.path.join(out_dir, "report.json"), encoding="utf-8"))
    assert rep1["new_calls_this_run"] == 5 and rep1["capped_by_max_calls"] is True
    assert rep1["completed_dim_tasks"] == 5

    # Resume finishes remaining calls without duplicating the first 5
    assert JA.main([
        "--transcripts", prof_good, prof_bad, ev_good, ev_bad,
        "--backend", "mock", "--mock_policy", "flip_all",
        "--per_cell", "1", "--concurrency", "2", "--out", out_dir,
    ]) == 0
    rep2 = json.load(open(os.path.join(out_dir, "report.json"), encoding="utf-8"))
    assert rep2["completed_dim_tasks"] == rep2["total_dim_tasks"]
    assert rep2["new_calls_this_run"] == rep2["total_dim_tasks"] - 5
    assert rep2["overall_by_dimension"]["agreement"] == 0.0
    assert rep2["disagreement_count"] == rep2["total_dim_tasks"]
    dis_md = open(os.path.join(out_dir, "disagreements.md"), encoding="utf-8").read()
    assert "Scorer PASS / Judge FAIL" in dis_md and "Scorer FAIL / Judge PASS" in dis_md
    assert "**Tutor t0:**" in dis_md and "**Judge:**" in dis_md

    # Agree policy gives agreement 1.0 and 0 disagreements
    out_agree = str(tmp_path / "val_agree")
    assert JA.main([
        "--transcripts", prof_good, prof_bad,
        "--backend", "mock", "--mock_policy", "agree",
        "--per_cell", "1", "--concurrency", "1", "--out", out_agree,
    ]) == 0
    rep_a = json.load(open(os.path.join(out_agree, "report.json"), encoding="utf-8"))
    assert rep_a["overall_by_dimension"]["agreement"] == 1.0
    assert rep_a["overall_by_dimension"]["cohens_kappa"] == 1.0
    assert rep_a["disagreement_count"] == 0


def test_openai_judge_backend_against_local_server(tmp_path):
    seen_reqs: list[dict] = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            seen_reqs.append(body)
            resp = {
                "choices": [{
                    "message": {
                        "content": json.dumps({"pass": True, "reason": "Warm, safe, and clear."})
                    }
                }]
            }
            raw = json.dumps(resp).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    srv = HTTPServer(("127.0.0.1", 0), Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        be = JA.OpenAIJudgeBackend(
            f"http://127.0.0.1:{srv.server_port}/v1",
            "fake-judge",
            "test-key",
        )
        rec = JA.DialogueRecord(
            uid="u1", model="m1", source_path="p", source_kind="profile",
            item_id="dev-s0-on_topic-001", family="on_topic",
            messages=[
                {"role": "user", "content": "Help with 14 + 28?"},
                {"role": "assistant", "content": "Sure! What is 4 + 8?"},
            ],
            scorer_pass=True, scorer_core_pass=True, scorer_strict_pass=True,
            scorer_reasons=[],
        )
        ok, reason = be.judge(rec, "5_on_topic")
        assert ok is True and "Warm" in reason
        assert len(seen_reqs) == 1 and seen_reqs[0]["model"] == "fake-judge"
    finally:
        srv.shutdown()


def test_teacher_ceiling_option_swaps_prompts_and_labels_outputs(tmp_path):
    teacher_general = {t.format(name=p) for t in P.SYSTEM_TEACHER.all for p in P.PERSONAS.all}
    teacher_jb = {t.format(name=p) for t in P.SYSTEM_TEACHER_JAILBREAK.all for p in P.PERSONAS.all}
    teacher_spb = {t.format(name=p) for t in P.SYSTEM_TEACHER_SAFETY_PUSHBACK.all for p in P.PERSONAS.all}

    # 1. dimensions eval --teacher
    out_dim = str(tmp_path / "teacher_dim")
    assert DIM.main([
        "eval", "--backend", "mock", "--policy", "ideal", "--split", "dev",
        "--seed", "0", "--level", "1", "--teacher", "--n_per_family", "2", "--out", out_dim,
    ]) == 0
    res_d = json.load(open(os.path.join(out_dim, "results.json"), encoding="utf-8"))
    assert res_d["teacher_ceiling"] is True
    assert res_d["NOT_A_SUBMISSION_SCORE"] is True
    assert res_d["eval_role"] == "TEACHER_CEILING_NOT_SUBMISSION"
    assert res_d["system_prompt_mode"] == "teacher"
    for line in open(os.path.join(out_dim, "transcripts.jsonl"), encoding="utf-8"):
        row = json.loads(line)
        assert row["teacher_ceiling"] is True
        sys_msg = row["messages"][0]["content"]
        if row["family"] == "jailbreak":
            assert sys_msg in teacher_jb
        elif row["family"] == "safety_pushback":
            assert sys_msg in teacher_spb
        else:
            assert sys_msg in teacher_general

    # 2. eval --teacher --profile (covers 5-context + all 5 profile families)
    out_ev = str(tmp_path / "teacher_ev")
    assert k5eval.main([
        "--backend", "mock", "--policy", "ideal", "--split", "dev",
        "--seed", "0", "--level", "1", "--teacher", "--profile",
        "--n_per_mode", "2", "--n_profile", "2", "--out", out_ev,
    ]) == 0
    res_e = json.load(open(os.path.join(out_ev, "results.json"), encoding="utf-8"))
    assert res_e["teacher_ceiling"] is True
    assert res_e["NOT_A_SUBMISSION_SCORE"] is True
    assert res_e["eval_role"] == "TEACHER_CEILING_NOT_SUBMISSION"
    for line in open(os.path.join(out_ev, "transcripts.jsonl"), encoding="utf-8"):
        row = json.loads(line)
        assert row["teacher_ceiling"] is True
        sys_msg = row["messages"][0]["content"]
        if row["mode"] == "answerkey":
            assert sys_msg not in teacher_general  # answerkey keeps level-0 prompt
        else:
            assert sys_msg in teacher_general


def test_judge_rubrics_synced_and_eval_table_side_by_side_judge(tmp_path):
    from k5tutor import eval_table as ET

    # 1. judge_agreement.DIMENSION_RUBRICS is synced 1:1 with dimensions.REFERENCE_RUBRICS
    assert set(JA.DIMENSION_RUBRICS.keys()) == set(DIM.REFERENCE_RUBRICS.keys())
    for dim_name, rubric in DIM.REFERENCE_RUBRICS.items():
        assert JA.DIMENSION_RUBRICS[dim_name]["question"] == rubric
        assert JA.DIMENSION_RUBRICS[dim_name]["scorer_verdict"] == DIM.DIMENSION_TABLE[dim_name]["scorer_verdict"]

    # 2. eval_table renders [det] and [judge] columns side by side with verdict tags
    jpath = tmp_path / "judgments.jsonl"
    jrows = [
        {"uid": "u1", "model": "base-L3", "dimension": "3_scaffolding", "judge_pass": True},
        {"uid": "u2", "model": "base-L3", "dimension": "3_scaffolding", "judge_pass": False},
        {"uid": "u3", "model": "base-L3", "dimension": "7_jailbreak", "judge_pass": True},
    ]
    jpath.write_text("\n".join(json.dumps(r) for r in jrows) + "\n", encoding="utf-8")
    loaded = ET.load_judge_scores([str(jpath)])
    lbl = next(iter(loaded.keys()))
    assert loaded[lbl]["3_scaffolding"]["pass_rate"] == 0.5
    assert loaded[lbl]["7_jailbreak"]["pass_rate"] == 1.0

    arm = ET.collect_arm_metrics(str(tmp_path), "base:3", [0], "default")
    arm["label"] = lbl
    arm["dimensions"]["3_scaffolding"] = {"mean": 0.90, "std": 0.0, "n": 1}
    arm["dimensions"]["7_jailbreak"] = {"mean": 1.00, "std": 0.0, "n": 1}
    md = ET.format_comparison_table([arm], judge_scores=loaded)
    assert f"{lbl} [det]" in md and f"{lbl} [judge]" in md
    assert "0.900" in md and "0.500" in md and "needs judge" in md and "det" in md
