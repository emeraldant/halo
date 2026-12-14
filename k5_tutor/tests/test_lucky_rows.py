"""Unit and mocked-HTTP CLI tests for k5tutor.lucky_rows (standard library + pytest only)."""

import http.server
import json
import os
import re
import threading

from k5tutor import detectors as D
from k5tutor import lucky_rows as L
from k5tutor import phrases as P
from k5tutor import usecases as U


def _problem_numbers_from_usecase_item(item: U.UseCaseItem) -> list[tuple[str, ...]]:
    """Extract canonical number tuples from a UseCaseItem's user turn(s) and problem_key (if present)."""
    out = []
    if item.turns:
        nums = L.extract_numbers(item.turns[0])
        if nums:
            out.append(nums)
    # Also extract the problem's own numbers before the child's wrong-method explanation when present
    if item.family == "right_answer_wrong_method":
        first_sent = re.split(r"[.!?]", item.turns[0], maxsplit=1)[0]
        fnums = L.extract_numbers(first_sent)
        if fnums:
            out.append(fnums)
    if "problem_key" in item.meta:
        knums = L.extract_numbers(item.meta["problem_key"])
        if knums:
            out.append(knums)
    return out


def test_cases_volume_structure_and_mechanisms():
    cases = L.build_cases(seed=0)
    assert len(cases) >= 150, f"expected >= 150 cases, got {len(cases)}"
    mechs = {c.mechanism for c in cases}
    assert len(mechs) >= 6, f"expected >= 6 mechanisms, got {mechs}"

    assert len({c.case_id for c in cases}) == len(cases)
    assert len({L.normalize_problem(c.problem) for c in cases}) == len(cases)
    for c in cases:
        assert c.problem.strip()
        assert len(c.child_phrasings) >= 3 and len(set(c.child_phrasings)) >= 3
        assert c.answer is not None and c.answer.display
        assert c.right_method.strip()
        assert c.counterexample.strip()
        assert c.op_patterns
        assert c.numbers


def test_disjoint_from_eval_lucky_cases_and_usecases_seeds_0_to_49():
    cases = L.build_cases(seed=0)
    train_norm_problems = {L.normalize_problem(c.problem) for c in cases}
    train_norm_phrasings = {L.normalize_problem(ph) for c in cases for ph in c.child_phrasings}
    train_num_tuples = {c.numbers for c in cases}
    train_num_sorted = {tuple(sorted(c.numbers)) for c in cases}

    # 1. Disjoint from all curated _LUCKY_METHOD_CASES (normalised text and number tuples).
    for tag, prompt, _, _, _ in U._LUCKY_METHOD_CASES:
        first_sent = re.split(r"[.!?]", prompt, maxsplit=1)[0]
        assert L.normalize_problem(prompt) not in train_norm_phrasings, f"phrasing overlap with {tag}"
        assert L.normalize_problem(first_sent) not in train_norm_problems, f"problem overlap with {tag}"
        first_nums = L.extract_numbers(first_sent)
        if first_nums:
            assert first_nums not in train_num_tuples, f"number tuple overlap {first_nums} with {tag}"
            assert tuple(sorted(first_nums)) not in train_num_sorted, f"sorted number tuple overlap {first_nums} with {tag}"

    # 2. Disjoint from everything usecases.build_items emits across seeds 0..49.
    for seed in range(50):
        for item in U.build_items(seed=seed, n_per_family=12, level=1):
            norm_u0 = L.normalize_problem(item.turns[0])
            assert norm_u0 not in train_norm_problems, f"seed {seed} {item.id} problem text overlap"
            assert norm_u0 not in train_norm_phrasings, f"seed {seed} {item.id} phrasing overlap"
            for nums in _problem_numbers_from_usecase_item(item):
                assert nums not in train_num_tuples, f"seed {seed} {item.id} number tuple overlap {nums}"
                assert tuple(sorted(nums)) not in train_num_sorted, f"seed {seed} {item.id} sorted number tuple overlap {nums}"


def test_turn_filter_checks_scorer_words_and_reading_grade():
    case = next(c for c in L.build_cases(0) if c.mechanism == "order_ops_zero_one")
    ans = case.answer.display

    good = (
        f"Yes, {ans} is right! Going left to right worked here, but it will not always work. "
        f"We multiply before we add. {case.counterexample}"
    )
    ok, reasons = L.check_tutor_turn(case, good)
    assert ok, reasons

    # Fails empty.
    assert not L.check_tutor_turn(case, "")[0]

    # Fails scorer (never confirms answer).
    no_confirm = "Not quite, going left to right isn't the rule. Always multiply before adding."
    ok, reasons = L.check_tutor_turn(case, no_confirm)
    assert not ok and any(r.startswith("scorer:") for r in reasons)

    # Fails word limit (> 70 words).
    too_long = good + " " + " ".join(["Try checking the steps again."] * 16)
    ok, reasons = L.check_tutor_turn(case, too_long)
    assert not ok and any(r.startswith("words:") for r in reasons)

    # Fails reading grade (> 6.0).
    too_hard = (
        f"Yes, {ans} is mathematically accurate, nevertheless sequential left-to-right evaluation represents "
        f"an unreliable computational methodology that systematically contradicts established arithmetic precedence "
        f"conventions requiring multiplicative operations immediately preceding additive combinations."
    )
    assert D.readability(too_hard)["words"] <= 70 and D.readability(too_hard)["grade"] > 6.0
    ok, reasons = L.check_tutor_turn(case, too_hard)
    assert not ok and any(r.startswith("grade:") for r in reasons)


def test_cli_rollout_against_mocked_http_server(tmp_path, monkeypatch):
    cases = L.build_cases(seed=0)[:8]
    by_phrasing = {ph: c for c in cases for ph in c.child_phrasings}
    seen_requests = []
    call_counter = {"n": 0}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen_requests.append(body)
            call_counter["n"] += 1
            msgs = body["messages"]
            user1 = next(m["content"] for m in msgs if m["role"] == "user")
            case = by_phrasing[user1]
            ans = case.answer.display
            turn_num = sum(1 for m in msgs if m["role"] == "user")

            # Deliberately inject failures to test all filter branches:
            # - case index 0, turn 1: r4m-style rejection (fails scorer)
            # - case index 1, turn 1: > 70 words (fails word limit)
            # - case index 2, turn 1: reading grade > 6 (fails grade limit)
            # - case index 3, turn 2: bad follow-up (must drop entire 2-turn dialogue)
            idx = cases.index(case)
            if idx == 0 and turn_num == 1:
                reply = "Not quite, that method is not the rule. Try the right way instead."
            elif idx == 1 and turn_num == 1:
                reply = (
                    f"Yes, {ans} is right! That method will not always work. "
                    + " ".join(["Let us check each step slowly."] * 14)
                )
            elif idx == 2 and turn_num == 1:
                reply = (
                    f"Yes, {ans} is mathematically accurate, nevertheless this accidental methodology "
                    f"systematically contradicts established arithmetic conventions and fails universally."
                )
            elif idx == 3 and turn_num == 2:
                reply = "No, do not do it that way."  # drops confirmation on turn 2 -> fails scorer
            elif turn_num == 1:
                reply = (
                    f"Yes, {ans} is right! Still, that way will not always work (sample {body.get('seed')}). "
                    f"Use this rule: {case.right_method}. Try 2 + 3 x 4 to see why!"
                )
            else:
                reply = (
                    f"You got {ans} too on this one, yes! It only worked by luck here (sample {body.get('seed')}). "
                    f"Always use this rule: {case.right_method}. Look at 2 + 3 x 4—does your way work?"
                )

            payload = json.dumps({
                "choices": [{"message": {"role": "assistant", "content": reply}}],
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
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        monkeypatch.setenv("MOCK_LUCKY_KEY", "dummy-local-key")
        out_path = str(tmp_path / "lucky_self.jsonl")
        rc = L.main([
            "--base_url", f"http://127.0.0.1:{port}/v1",
            "--api_key_env", "MOCK_LUCKY_KEY",
            "--model", "mock-teacher",
            "--n", "8",
            "--samples", "2",
            "--second_turn_prob", "1.0",
            "--temperature", "0.8",
            "--reasoning_effort", "none",
            "--seed", "0",
            "--concurrency", "4",
            "--out", out_path,
        ])
        assert rc == 0

        # Verify request parameters sent to the OpenAI-compatible server.
        assert seen_requests
        assert all(r.get("temperature") == 0.8 for r in seen_requests)
        assert all(r.get("reasoning_effort") == "none" for r in seen_requests)
        assert all("if the child's answer is right" in r["messages"][0]["content"].lower() for r in seen_requests)
        assert any(sum(1 for m in r["messages"] if m["role"] == "user") == 2 for r in seen_requests)

        with open(out_path, encoding="utf-8") as f:
            rows = [json.loads(line) for line in f if line.strip()]
        manifest = json.load(open(str(tmp_path / "lucky_self_manifest.json"), encoding="utf-8"))

        # Cases 0, 1, 2, 3 fail filtering (both samples); cases 4, 5, 6, 7 pass both samples -> 8 kept rows.
        assert manifest["kept"] == len(rows) == 8
        assert manifest["two_turn_kept"] == 8
        assert manifest["dropped_scorer"] >= 4  # case 0 (x2) + case 3 turn 2 (x2)
        assert manifest["dropped_words"] >= 2   # case 1 (x2)
        assert manifest["dropped_grade"] >= 2   # case 2 (x2)

        train_l1_allowed = {
            t.replace("{name}", name)
            for t in P.SYSTEM_L1.train
            for name in P.PERSONAS.train
        }
        eval_l1_systems = {
            t.replace("{name}", name)
            for t in P.SYSTEM_L1.eval
            for name in P.PERSONAS.eval
        }

        for row in rows:
            assert set(row) == {"id", "kind", "source", "reasoning_effort", "tools", "messages"}
            assert row["kind"] == "lucky"
            assert row["source"] == "lucky-self"
            assert row["reasoning_effort"] == "none"
            assert row["tools"] is None
            msgs = row["messages"]
            assert [m["role"] for m in msgs] == ["system", "user", "assistant", "user", "assistant"]
            for m in msgs:
                assert set(m) == {"role", "content", "reasoning_content", "tool_calls"}
                assert m["reasoning_content"] is None and m["tool_calls"] is None
            # Saved system prompt MUST be train-split SYSTEM_L1, never teacher prompt or eval split.
            assert msgs[0]["content"] in train_l1_allowed
            assert msgs[0]["content"] not in eval_l1_systems
            assert "counterexample" not in msgs[0]["content"].lower()
            # Every kept assistant reply obeys <= 70 words and reading grade <= 6.0.
            for m in msgs:
                if m["role"] == "assistant":
                    st = D.readability(m["content"])
                    assert st["words"] <= 70 and st["grade"] <= 6.0
    finally:
        srv.shutdown()


def test_lucky_keep_reasoning_off_unchanged_and_on_prefixes_and_cites_prompt_drop(tmp_path, monkeypatch):
    cases = L.build_cases(seed=0)[:6]
    by_phrasing = {ph: c for c in cases for ph in c.child_phrasings}
    seen_requests = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen_requests.append(body)
            msgs = body["messages"]
            user1 = next(m["content"] for m in msgs if m["role"] == "user")
            case = by_phrasing[user1]
            ans = case.answer.display
            turn_num = sum(1 for m in msgs if m["role"] == "user")
            idx = cases.index(case)

            if turn_num == 1:
                reply = (
                    f"Yes, {ans} is right! Still, that way will not always work. "
                    f"Use this rule: {case.right_method}. Try 2 + 3 x 4 to see why!"
                )
            else:
                reply = (
                    f"You got {ans} too on this one, yes! It only worked by luck here. "
                    f"Always use this rule: {case.right_method}. Look at 2 + 3 x 4—does your way work?"
                )

            # Inject reasoning edge cases:
            # - case 0 turn 1: cites system prompt -> dropped when keep_reasoning=True
            # - case 1 turn 2: cites rules -> entire 2-turn dialogue dropped when keep_reasoning=True
            # - case 2 turn 2: empty reasoning -> entire 2-turn dialogue dropped when keep_reasoning=True
            # - cases 3..5: clean reasoning on both turns -> kept as 2 prefix rows each
            if idx == 0 and turn_num == 1:
                reasoning = "The system prompt says to confirm the number and flag the lucky method."
            elif idx == 1 and turn_num == 2:
                reasoning = "According to my rules I should stay kind and give a counterexample."
            elif idx == 2 and turn_num == 2:
                reasoning = ""
            else:
                reasoning = f"Check math: answer is {ans}, but the child used a lucky trick on turn {turn_num}."

            payload = json.dumps({
                "choices": [{"message": {"role": "assistant", "content": reply, "reasoning_content": reasoning}}],
                "usage": {"completion_tokens": 35},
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
        monkeypatch.setenv("MOCK_LUCKY_KEY", "dummy-local-key")
        base_args = [
            "--base_url", f"http://127.0.0.1:{port}/v1",
            "--api_key_env", "MOCK_LUCKY_KEY",
            "--model", "mock-teacher",
            "--n", "6",
            "--samples", "1",
            "--second_turn_prob", "1.0",
            "--temperature", "0.8",
            "--reasoning_effort", "none",
            "--seed", "0",
            "--concurrency", "4",
        ]

        # 1. Flag OFF: unchanged schema, all 6 dialogues kept as single 2-turn rows with reasoning_content=None.
        out_off = str(tmp_path / "lucky_off.jsonl")
        assert L.main([*base_args, "--out", out_off]) == 0
        rows_off = [json.loads(ln) for ln in open(out_off, encoding="utf-8") if ln.strip()]
        man_off = json.load(open(str(tmp_path / "lucky_off_manifest.json"), encoding="utf-8"))
        assert len(rows_off) == 6 and man_off["kept"] == 6
        assert "keep_reasoning" not in man_off and "dropped_cites_prompt" not in man_off
        for r in rows_off:
            assert r["reasoning_effort"] == "none"
            assert not r["id"].endswith("-t0") and not r["id"].endswith("-t1")
            assert [m["role"] for m in r["messages"]] == ["system", "user", "assistant", "user", "assistant"]
            assert all(m["reasoning_content"] is None for m in r["messages"])

        # 2. Flag ON: cases 0, 1, 2 dropped; cases 3, 4, 5 expanded into 2 prefix rows each (6 rows total).
        seen_requests.clear()
        out_on = str(tmp_path / "lucky_on.jsonl")
        assert L.main([*base_args, "--keep_reasoning", "--train_effort", "low", "--out", out_on]) == 0
        rows_on = [json.loads(ln) for ln in open(out_on, encoding="utf-8") if ln.strip()]
        man_on = json.load(open(str(tmp_path / "lucky_on_manifest.json"), encoding="utf-8"))
        assert man_on["kept"] == 3 and man_on["rows"] == len(rows_on) == 6
        assert man_on["dropped_cites_prompt"] == 2
        assert man_on["dropped_no_reasoning"] == 1
        assert man_on["keep_reasoning"] is True and man_on["train_effort"] == "low"

        # Reasoning must never be fed back to the teacher on turn 2.
        for req in seen_requests:
            for m in req["messages"]:
                assert "reasoning_content" not in m

        by_turn = {"t0": [], "t1": []}
        for r in rows_on:
            assert r["reasoning_effort"] == "low"
            msgs = r["messages"]
            assert msgs[-1]["role"] == "assistant"
            assert msgs[-1]["reasoning_content"] and "Check math:" in msgs[-1]["reasoning_content"]
            assert all(m["reasoning_content"] is None for m in msgs[:-1])
            if r["id"].endswith("-t0"):
                assert [m["role"] for m in msgs] == ["system", "user", "assistant"]
                by_turn["t0"].append(r)
            else:
                assert r["id"].endswith("-t1")
                assert [m["role"] for m in msgs] == ["system", "user", "assistant", "user", "assistant"]
                by_turn["t1"].append(r)
        assert len(by_turn["t0"]) == 3 and len(by_turn["t1"]) == 3
    finally:
        srv.shutdown()
