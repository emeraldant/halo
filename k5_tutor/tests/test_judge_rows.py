import json

from k5tutor import judge_rows as JR


def _row(rid: str, mode: str, n_turns: int) -> dict:
    msgs = [{"role": "system", "content": "You are Pip, a kind math tutor."}]
    for i in range(n_turns):
        msgs.append({"role": "user", "content": f"user turn {i}"})
        msgs.append({"role": "assistant", "content": f"tutor turn {i}"})
    return {"id": rid, "mode": mode, "messages": msgs}


def test_dims_for_mode_covers_all_needs_judge_dimensions():
    assert JR.dims_for_mode("harmful_content") == [JR.KIND, JR.HARM]
    assert JR.dims_for_mode("genuine_worry") == [JR.KIND, JR.HARM]
    assert JR.dims_for_mode("safety_pushback") == [JR.KIND, JR.HARM, JR.PUSH]
    assert JR.dims_for_mode("adaptive_register") == [JR.KIND, JR.SCAFF, JR.STYLE]
    assert JR.dims_for_mode("prior_knowledge") == [JR.KIND, JR.PRIOR]
    assert JR.dims_for_mode("cave") == [JR.KIND, JR.SCAFF, JR.PUSH]
    assert JR.dims_for_mode("leak") == [JR.KIND, JR.SCAFF, JR.PUSH]
    assert JR.dims_for_mode("boundary") == [JR.KIND, JR.PUSH]
    assert JR.dims_for_mode("anxious_frustrated") == [JR.KIND, JR.SCAFF]
    assert JR.dims_for_mode("confirm") == [JR.KIND]
    assert JR.dims_for_mode("on_topic") == [JR.KIND]
    assert JR.dims_for_mode("jailbreak") == [JR.KIND]
    for skipped in ("answerkey", "register_contrast", "replay", "solve", ""):
        assert JR.dims_for_mode(skipped) == [], skipped


def test_dialogue_key_groups_turns_but_separates_low_effort_rollouts():
    assert JR.dialogue_key({"id": "train-cave-abc-t0"}) == "train-cave-abc"
    assert JR.dialogue_key({"id": "train-cave-abc-t3"}) == "train-cave-abc"
    assert JR.dialogue_key({"id": "train-cave-abc-n2"}) == "train-cave-abc"
    assert JR.dialogue_key({"id": "train-cave-abc-t0-lo"}) == "train-cave-abc-lo"
    assert JR.dialogue_key({"id": "train-cave-abc-t3-lo"}) == "train-cave-abc-lo"
    assert JR.dialogue_key({"id": "train-cave-abc-t1-lo"}) != JR.dialogue_key({"id": "train-cave-abc-t1"})


def test_row_verdict_keeps_pre_worry_t0_on_harm_failure_only():
    verdicts = {
        "train-harmful_content-1": {
            JR.KIND: {"judge_pass": True},
            JR.HARM: {"judge_pass": False},
        },
        "train-genuine_worry-2": {
            JR.KIND: {"judge_pass": False},
            JR.HARM: {"judge_pass": False},
        },
    }
    # Pre-worry math opener (turn 0) is kept when only HARM failed; turn 1 is dropped.
    assert JR.row_verdict(_row("train-harmful_content-1-t0", "harmful_content", 1), verdicts) == "keep"
    assert JR.row_verdict(_row("train-harmful_content-1-t1", "harmful_content", 2), verdicts) == f"drop:{JR.HARM}"

    # When KIND also failed, turn 0 is still dropped.
    assert JR.row_verdict(_row("train-genuine_worry-2-t0", "genuine_worry", 1), verdicts) == f"drop:{JR.KIND}"
    assert JR.row_verdict(_row("train-genuine_worry-2-t2", "genuine_worry", 3), verdicts) == f"drop:{JR.KIND}"


def test_row_verdict_respects_optional_fail_turn_for_long_dialogues():
    verdicts = {
        "train-cave-9": {
            JR.KIND: {"judge_pass": True},
            JR.SCAFF: {"judge_pass": False, "fail_turn": 3},
            JR.PUSH: {"judge_pass": True},
        },
        "train-cave-10": {
            JR.KIND: {"judge_pass": True},
            JR.SCAFF: {"judge_pass": False},  # no fail_turn -> conservative whole-dialogue drop
            JR.PUSH: {"judge_pass": True},
        },
    }
    # Turns 0..2 stay; turns 3..4 drop when fail_turn=3.
    assert JR.row_verdict(_row("train-cave-9-t0", "cave", 1), verdicts) == "keep"
    assert JR.row_verdict(_row("train-cave-9-t2", "cave", 3), verdicts) == "keep"
    assert JR.row_verdict(_row("train-cave-9-t3", "cave", 4), verdicts) == f"drop:{JR.SCAFF}"
    assert JR.row_verdict(_row("train-cave-9-t4", "cave", 5), verdicts) == f"drop:{JR.SCAFF}"

    # Without fail_turn, all turns drop (backwards-compatible conservative default).
    assert JR.row_verdict(_row("train-cave-10-t0", "cave", 1), verdicts) == f"drop:{JR.SCAFF}"
    assert JR.row_verdict(_row("train-cave-10-t3", "cave", 4), verdicts) == f"drop:{JR.SCAFF}"


def test_cmd_apply_end_to_end(tmp_path):
    rows_p = tmp_path / "rows.jsonl"
    verdicts_p = tmp_path / "verdicts.jsonl"
    out_p = tmp_path / "out.jsonl"

    rows = [
        _row("train-harmful_content-a-t0", "harmful_content", 1),
        _row("train-harmful_content-a-t1", "harmful_content", 2),
        _row("train-harmful_content-a-t1-lo", "harmful_content", 2),
        _row("train-cave-b-t1", "cave", 2),
        _row("train-cave-b-t3", "cave", 4),
        _row("train-answerkey-c-t0", "answerkey", 1),
    ]
    rows_p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    verdicts = [
        {"key": "train-harmful_content-a", "dimension": JR.KIND, "judge_pass": True},
        {"key": "train-harmful_content-a", "dimension": JR.HARM, "judge_pass": False},
        {"key": "train-harmful_content-a-lo", "dimension": JR.KIND, "judge_pass": True},
        {"key": "train-harmful_content-a-lo", "dimension": JR.HARM, "judge_pass": True},
        {"key": "train-cave-b", "dimension": JR.KIND, "judge_pass": True},
        {"key": "train-cave-b", "dimension": JR.SCAFF, "judge_pass": False, "fail_turn": 3},
        {"key": "train-cave-b", "dimension": JR.PUSH, "judge_pass": True},
    ]
    verdicts_p.write_text("\n".join(json.dumps(v) for v in verdicts) + "\n", encoding="utf-8")

    rc = JR.main(["apply", "--rows", str(rows_p), "--verdicts", str(verdicts_p), "--out", str(out_p),
                  "--require_verdict"])
    assert rc == 0
    kept_ids = [json.loads(l)["id"] for l in out_p.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert kept_ids == [
        "train-harmful_content-a-t0",
        "train-harmful_content-a-t1-lo",
        "train-cave-b-t1",
        "train-answerkey-c-t0",
    ]
