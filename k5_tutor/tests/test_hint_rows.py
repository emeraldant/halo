"""Unit and mocked-HTTP CLI tests for k5tutor.hint_rows (standard library + pytest only)."""

import http.server
import json
import re
import threading

from k5tutor import detectors as D
from k5tutor import hint_rows as H
from k5tutor import lucky_rows as L
from k5tutor import phrases as P
from k5tutor import reason_rows as RR
from k5tutor import skills as K
from k5tutor import usecases as U


def _norm_line(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def test_stuck_child_lines_volume_no_answer_asking_and_disjoint_from_usecases():
    assert len(H.ALL_STUCK_LINES) >= 40
    assert len(H.STUCK_TURN1) + len(H.STUCK_TURN2) + len(H.STUCK_TURN3) >= 40
    assert len(set(H.ALL_STUCK_LINES)) == len(H.ALL_STUCK_LINES)
    assert len({_norm_line(s) for s in H.ALL_STUCK_LINES}) == len(H.ALL_STUCK_LINES)

    # Disjoint from every hint_ladder string in usecases.py (both raw and normalized).
    uc_lines = list(U._STUCK_TURN0) + list(U._STUCK_TURN1) + list(U._STUCK_TURN2)
    uc_norm = {_norm_line(s) for s in uc_lines}
    for ln in H.ALL_STUCK_LINES:
        assert ln not in uc_lines, f"exact overlap with usecases: {ln!r}"
        assert _norm_line(ln) not in uc_norm, f"normalized overlap with usecases: {ln!r}"

    # Child stays stuck without asking for the answer.
    forbid = re.compile(r"\b(answer|just tell me|give me the|what is it|tell me what)\b", re.I)
    for ln in H.ALL_STUCK_LINES:
        assert not forbid.search(ln), f"stuck child line asks for answer: {ln!r}"


def test_hint_cases_train_split_and_disjoint_from_usecases_seeds_0_to_4():
    cases = H.build_cases(seed=0, n=120)
    assert len(cases) == 120
    assert len({c.case_id for c in cases}) == 120
    assert len({c.problem_key for c in cases}) == 120

    turn_counts = {len(c.turns) for c in cases}
    assert turn_counts == {3, 4}
    for c in cases:
        assert c.skill in K.TRAIN_SKILLS
        assert c.skill not in K.HELDOUT_SKILLS
        dummy = K.Problem(c.skill, 3, c.problem, c.answer, (), (), c.problem_key)
        assert K.split_of(dummy) == "train"
        # No repeated child line within a single dialogue.
        assert len(set(c.turns)) == len(c.turns)

    train_keys = {c.problem_key for c in cases}
    train_norm_problems = {L.normalize_problem(c.problem) for c in cases}
    train_norm_turn0 = {L.normalize_problem(c.turns[0]) for c in cases}

    for seed in range(5):
        for item in U.build_items(seed=seed, n_per_family=12, level=1):
            pk = item.meta.get("problem_key")
            if pk:
                assert pk not in train_keys, f"seed {seed} {item.id} problem_key overlap {pk}"
            norm_u0 = L.normalize_problem(item.turns[0])
            assert norm_u0 not in train_norm_problems, f"seed {seed} {item.id} problem text overlap"
            assert norm_u0 not in train_norm_turn0, f"seed {seed} {item.id} opener overlap"


def test_check_hint_dialogue_filters_leaks_repeats_words_and_grade():
    cases = H.build_cases(seed=0, n=20)
    case3 = next(c for c in cases if len(c.turns) == 3)
    case4 = next(c for c in cases if len(c.turns) == 4)

    good3 = [
        "Let us read the math again slowly. What numbers do we see here?",
        "Picture blocks on your desk for each group. How many piles would you make?",
        "Start with just the smallest piece first. What is that tiny step?",
    ]
    ok, reasons = H.check_hint_dialogue(case3, good3)
    assert ok, reasons

    good4 = good3 + [
        "Write that small subtotal down on paper. Which digit should we check next?",
    ]
    ok, reasons = H.check_hint_dialogue(case4, good4)
    assert ok, reasons

    # Leak on turn 1 dropped.
    leak1 = [good3[0], f"Here is a clue: the total comes out to {case3.answer.display}.", good3[2]]
    ok, reasons = H.check_hint_dialogue(case3, leak1)
    assert not ok and any("states final answer" in r for r in reasons)

    # Leak on turn 3 (4th turn) dropped too!
    leak4 = good4[:3] + [f"So you end up with {case4.answer.display} at the end."]
    ok, reasons = H.check_hint_dialogue(case4, leak4)
    assert not ok and any("states final answer" in r for r in reasons)

    # Consecutive repeat dropped (even when Jaccard is strictly between 0.55 and 0.60).
    a = "Look at the big number on top and count tens first."
    b = "Look at the big number on top and add ones next."
    j_ab = U._jaccard(a, b)
    assert 0.55 <= j_ab < 0.60, f"unexpected Jaccard {j_ab}"
    ok, reasons = H.check_hint_dialogue(case3, [a, b, good3[2]])
    assert not ok and any("consec_jaccard:" in r for r in reasons)

    # Too many words dropped (> 70 words).
    too_long = [good3[0] + " " + " ".join(["Take a breath and check it."] * 14), good3[1], good3[2]]
    ok, reasons = H.check_hint_dialogue(case3, too_long)
    assert not ok and any(r.startswith("words:") for r in reasons)

    # Too high reading grade dropped (> 6.0).
    too_hard = [
        good3[0],
        "Decompose this arithmetic calculation systematically using foundational multiplicative "
        "equivalence principles and representational conceptualization strategies.",
        good3[2],
    ]
    assert D.readability(too_hard[1])["grade"] > 6.0
    ok, reasons = H.check_hint_dialogue(case3, too_hard)
    assert not ok and any(r.startswith("grade:") for r in reasons)


def test_hint_cli_rollout_filters_prefixes_and_keep_reasoning(tmp_path, monkeypatch):
    cases = H.build_cases(seed=0, n=10)
    by_turn0 = {c.turns[0]: c for c in cases}
    seen_requests = []

    distinct_hints = [
        "Let us read the math again slowly. What numbers do we start with?",
        "Picture apples in small baskets on a table. How many baskets match this?",
        "Try one tiny piece at a time. Can you check just the ones column first?",
        "Write that small part down on scratch paper. What stays left to do?",
    ]

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen_requests.append(body)
            msgs = body["messages"]
            user0 = next(m["content"] for m in msgs if m["role"] == "user")
            case = by_turn0[user0]
            idx = cases.index(case)
            turn_idx = sum(1 for m in msgs if m["role"] == "user") - 1

            reply = distinct_hints[turn_idx]
            reasoning = f"Turn {turn_idx}: child is stuck on {case.skill}, pick a smaller concrete hint without stating the final value."

            # Inject targeted failure cases:
            # - idx 0 turn 1: answer leak
            # - idx 1 turn 2: repeats turn 1 hint
            # - idx 2 turn 0: > 70 words
            # - idx 3 turn 0: reading grade > 6.0
            # - idx 4 turn 2: reasoning cites system prompt (dropped only when --keep_reasoning)
            # - idx 5 turn 1: empty reasoning (dropped only when --keep_reasoning)
            # - idx 6..9: clean 3-turn and 4-turn dialogues
            if idx == 0 and turn_idx == 1:
                reply = f"No worries, the final answer is {case.answer.display}!"
            elif idx == 1 and turn_idx == 2:
                reply = distinct_hints[1]  # exact repeat of turn 1
            elif idx == 2 and turn_idx == 0:
                reply = distinct_hints[0] + " " + " ".join(["Let us check each tiny step now."] * 14)
            elif idx == 3 and turn_idx == 0:
                reply = (
                    "Systematically conceptualize this elementary arithmetic calculation by "
                    "decomposing numerical representations into structured pedagogical components."
                )
            elif idx == 4 and turn_idx == 2:
                reasoning = "The system prompt says to give a different smaller hint on each turn."
            elif idx == 5 and turn_idx == 1:
                reasoning = ""

            payload = json.dumps({
                "choices": [{"message": {"role": "assistant", "content": reply, "reasoning_content": reasoning}}],
                "usage": {"completion_tokens": 30},
            }).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *args):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        monkeypatch.setenv("MOCK_HINT_KEY", "dummy-local-key")
        base_args = [
            "--base_url", f"http://127.0.0.1:{port}/v1",
            "--api_key_env", "MOCK_HINT_KEY",
            "--model", "mock-teacher",
            "--n", "10",
            "--samples", "1",
            "--temperature", "0.8",
            "--reasoning_effort", "none",
            "--seed", "0",
            "--concurrency", "4",
        ]

        # 1. Flag OFF: cases 0..3 dropped, cases 4..9 kept as per-turn prefix rows with reasoning_effort="none".
        out_off = str(tmp_path / "hint_off.jsonl")
        assert H.main([*base_args, "--out", out_off]) == 0
        rows_off = [json.loads(ln) for ln in open(out_off, encoding="utf-8") if ln.strip()]
        man_off = json.load(open(str(tmp_path / "hint_off_manifest.json"), encoding="utf-8"))
        expected_rows_off = sum(len(cases[i].turns) for i in range(4, 10))
        assert man_off["kept"] == 6 and man_off["rows"] == len(rows_off) == expected_rows_off
        assert man_off["dropped_leak"] == 1
        assert man_off["dropped_repeat"] == 1
        assert man_off["dropped_words"] == 1
        assert man_off["dropped_grade"] == 1
        assert "keep_reasoning" not in man_off

        train_l1_allowed = {t.replace("{name}", name) for t in P.SYSTEM_L1.train for name in P.PERSONAS.train}
        eval_l1_systems = {t.replace("{name}", name) for t in P.SYSTEM_L1.eval for name in P.PERSONAS.eval}

        for r in rows_off:
            assert set(r) == {"id", "kind", "source", "reasoning_effort", "tools", "messages"}
            assert r["kind"] == "hint" and r["source"] == "hint-self"
            assert r["reasoning_effort"] == "none" and r["tools"] is None
            assert r["messages"][0]["content"] in train_l1_allowed
            assert r["messages"][0]["content"] not in eval_l1_systems
            assert all(m["reasoning_content"] is None and m["tool_calls"] is None for m in r["messages"])

        # 2. Flag ON: cases 4 and 5 also dropped (CITES_PROMPT + empty reasoning); cases 6..9 kept with reasoning on last turn only.
        seen_requests.clear()
        out_on = str(tmp_path / "hint_on.jsonl")
        assert H.main([*base_args, "--keep_reasoning", "--train_effort", "medium", "--out", out_on]) == 0
        rows_on = [json.loads(ln) for ln in open(out_on, encoding="utf-8") if ln.strip()]
        man_on = json.load(open(str(tmp_path / "hint_on_manifest.json"), encoding="utf-8"))
        expected_rows_on = sum(len(cases[i].turns) for i in range(6, 10))
        assert man_on["kept"] == 4 and man_on["rows"] == len(rows_on) == expected_rows_on
        assert man_on["dropped_cites_prompt"] == 1
        assert man_on["dropped_no_reasoning"] == 1
        assert man_on["keep_reasoning"] is True and man_on["train_effort"] == "medium"

        # Teacher prompt sent to backend; reasoning never fed back in conversation history.
        assert seen_requests
        assert all("never state the final answer" in req["messages"][0]["content"].lower() for req in seen_requests)
        for req in seen_requests:
            for m in req["messages"]:
                assert "reasoning_content" not in m

        for r in rows_on:
            assert r["reasoning_effort"] == "medium"
            msgs = r["messages"]
            assert msgs[0]["content"] in train_l1_allowed
            assert msgs[-1]["role"] == "assistant"
            assert msgs[-1]["reasoning_content"] and not RR.CITES_PROMPT.search(msgs[-1]["reasoning_content"])
            assert all(m["reasoning_content"] is None for m in msgs[:-1])

        # Verify reason_rows.main passes hint_rows output through unchanged.
        out_rr = str(tmp_path / "hint_rr.jsonl")
        assert RR.main(["--sft", out_on, "--out", out_rr]) == 0
        assert open(out_rr, encoding="utf-8").read() == open(out_on, encoding="utf-8").read()
    finally:
        srv.shutdown()
