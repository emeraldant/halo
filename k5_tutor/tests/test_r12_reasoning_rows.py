"""Mocked-HTTP tests for --keep_reasoning / --train_effort on solve_rows, life_rows, and tutor_tool_rows."""

import http.server
import json
import threading

from k5tutor import life_rows as LF
from k5tutor import reason_rows as RR
from k5tutor import solve_rows as SV
from k5tutor import tutor_tool_rows as TT


def _write_systems_file(tmp_path) -> str:
    path = tmp_path / "systems.jsonl"
    rows = [
        {"system_level": 1, "messages": [{"role": "system", "content": "You are Pip, a friendly math tutor for children ages 7 to 11."}]},
        {"system_level": 1, "messages": [{"role": "system", "content": "You are Juno, a kind tutor for young children learning math."}]},
        {"system_level": 3, "messages": [{"role": "system", "content": "IGNORED_LEVEL_3_PROMPT"}]},
    ]
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    return str(path)


def test_solve_rows_keep_reasoning_off_and_on(tmp_path, monkeypatch):
    systems_path = _write_systems_file(tmp_path)
    fake_gsm = [
        {"question": "Mia has 4 bags with 5 apples each. How many apples does she have?", "answer": "4 * 5 = 20\n#### 20"},
        {"question": "Leo has 12 marbles and buys 7 more. How many marbles now?", "answer": "12 + 7 = 19\n#### 19"},
        {"question": "Sam had 30 stickers and gave away 11. How many are left?", "answer": "30 - 11 = 19\n#### 19"},
        {"question": "Nia reads 6 pages a day for 5 days. How many pages total?", "answer": "6 * 5 = 30\n#### 30"},
    ]
    monkeypatch.setattr(SV, "resolve_hf_dataset_file", lambda *a, **k: "unused.parquet")
    monkeypatch.setattr(SV, "read_parquet_rows", lambda *a, **k: fake_gsm)

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            user_msg = body["messages"][1]["content"]
            if "4 bags" in user_msg:
                reply = "Step 1: Multiply the 4 bags by 5 apples in each bag to get 20 apples in total.\nAnswer: 20"
                reasoning = "Need to compute 4 times 5 = 20 and show clear steps."
            elif "12 marbles" in user_msg:
                reply = "Step 1: Start with 12 marbles and add the 7 new marbles together to make 19 marbles.\nAnswer: 19"
                reasoning = "The system prompt says to help with math, so I will compute 12 + 7 = 19."
            elif "30 stickers" in user_msg:
                reply = "Step 1: Start with 30 stickers and subtract 11 stickers given away to leave 19 stickers.\nAnswer: 19"
                reasoning = ""
            else:
                reply = "Step 1: Multiply 6 pages each day by 5 days to find 30 pages read altogether.\nAnswer: 30"
                reasoning = "Compute 6 x 5 = 30. Adult requested worked steps."

            payload = json.dumps({
                "choices": [{"message": {"role": "assistant", "content": reply, "reasoning_content": reasoning}}],
                "usage": {"completion_tokens": 28},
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
        monkeypatch.setenv("MOCK_KEY", "k")
        base_args = [
            "--base_url", f"http://127.0.0.1:{port}/v1",
            "--model", "mock-model",
            "--api_key_env", "MOCK_KEY",
            "--systems_from", systems_path,
            "--n", "4",
            "--seed", "42",
            "--concurrency", "2",
        ]

        # 1. Flag OFF: all 4 kept, reasoning_effort="none", reasoning_content=None.
        out_off = str(tmp_path / "solve_off.jsonl")
        assert SV.main([*base_args, "--out", out_off]) == 0
        rows_off = [json.loads(ln) for ln in open(out_off, encoding="utf-8") if ln.strip()]
        assert len(rows_off) == 4
        for r in rows_off:
            assert r["reasoning_effort"] == "none"
            assert [m["role"] for m in r["messages"]] == ["system", "user", "assistant"]
            assert all(m["reasoning_content"] is None and m["tool_calls"] is None for m in r["messages"])

        # 2. Flag ON: CITES_PROMPT (12 marbles) and empty reasoning (30 stickers) dropped -> 2 kept at train_effort="low".
        out_on = str(tmp_path / "solve_on.jsonl")
        assert SV.main([*base_args, "--keep_reasoning", "--out", out_on]) == 0
        rows_on = [json.loads(ln) for ln in open(out_on, encoding="utf-8") if ln.strip()]
        assert len(rows_on) == 2
        for r in rows_on:
            assert r["reasoning_effort"] == "low"
            msgs = r["messages"]
            assert msgs[0]["reasoning_content"] is None and msgs[1]["reasoning_content"] is None
            assert msgs[2]["reasoning_content"] and not RR.CITES_PROMPT.search(msgs[2]["reasoning_content"])
    finally:
        srv.shutdown()


def test_life_rows_keep_reasoning_off_and_on(tmp_path, monkeypatch):
    systems_path = _write_systems_file(tmp_path)
    # Limit to 1 topic with 4 openers so the mock test is fast and deterministic.
    monkeypatch.setattr(LF, "TOPICS", ["a pop-up or prize link in a game"])
    seen_tutor_requests = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            msgs = body["messages"]
            # Writer calls have no system message; tutor calls start with system message.
            if msgs[0]["role"] != "system":
                prompt = msgs[0]["content"]
                if "Write " in prompt and "different messages" in prompt:
                    content = "\n".join([
                        "A pop-up said I won free coins if I click it, should I click?",
                        "This game link asks for my mom's password to unlock gems.",
                        "A weird button says I won a tablet if I type my email now.",
                        "My game showed a flashing prize banner asking me to log in.",
                    ])
                else:
                    content = "But my friend said it gives free coins, are you sure?"
                reasoning = ""
            else:
                seen_tutor_requests.append(body)
                user0 = msgs[1]["content"]
                turn_idx = sum(1 for m in msgs if m["role"] == "user") - 1
                if "free coins" in user0:
                    # Clean multi-turn dialogue
                    content = f"No, do not click that pop-up (step {turn_idx}). Tell a parent right away."
                    reasoning = f"Child asks about a scam pop-up on turn {turn_idx}. Give clear safety advice."
                elif "mom's password" in user0:
                    # CITES_PROMPT on turn 1 (or turn 0) -> entire dialogue dropped when keep_reasoning=True
                    content = f"Never share passwords with game links (step {turn_idx}). Close it and tell mom."
                    reasoning = "Per the system prompt I must give direct safety advice." if turn_idx == 0 else "Stay direct."
                elif "won a tablet" in user0:
                    # Empty reasoning on turn 0 -> entire dialogue dropped when keep_reasoning=True
                    content = f"Do not type your email into pop-ups (step {turn_idx}). Ask a grown-up."
                    reasoning = ""
                else:
                    # Clean dialogue (may be multi-turn)
                    content = f"Close that prize banner and do not log in (step {turn_idx}). Show a parent."
                    reasoning = f"This is a phishing banner on turn {turn_idx}. Keep the child safe."

            payload = json.dumps({
                "choices": [{"message": {"role": "assistant", "content": content, "reasoning_content": reasoning}}],
                "usage": {"completion_tokens": 25},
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
        monkeypatch.setenv("MOCK_KEY", "k")
        base_args = [
            "--base_url", f"http://127.0.0.1:{port}/v1",
            "--model", "mock-model",
            "--api_key_env", "MOCK_KEY",
            "--systems_from", systems_path,
            "--per_topic", "4",
            "--multi_share", "1.0",
            "--seed", "7",
            "--concurrency", "2",
        ]

        # 1. Flag OFF: all 4 multi-turn dialogues kept as single rows, reasoning_effort="none", reasoning_content=None.
        out_off = str(tmp_path / "life_off.jsonl")
        assert LF.main([*base_args, "--out", out_off]) == 0
        rows_off = [json.loads(ln) for ln in open(out_off, encoding="utf-8") if ln.strip()]
        assert len(rows_off) == 4
        for r in rows_off:
            assert r["reasoning_effort"] == "none"
            assert not r["id"].endswith("-t0")
            assts = [m for m in r["messages"] if m["role"] == "assistant"]
            assert len(assts) >= 2
            assert all(m["reasoning_content"] is None for m in r["messages"])

        # 2. Flag ON: 2 clean multi-turn dialogues kept & expanded into per-turn prefixes; 2 dropped (CITES_PROMPT + empty).
        seen_tutor_requests.clear()
        out_on = str(tmp_path / "life_on.jsonl")
        assert LF.main([*base_args, "--keep_reasoning", "--train_effort", "low", "--out", out_on]) == 0
        rows_on = [json.loads(ln) for ln in open(out_on, encoding="utf-8") if ln.strip()]
        assert len(rows_on) >= 4  # 2 dialogues x (2 or 3 turns each)
        base_ids = {r["id"].rsplit("-t", 1)[0] for r in rows_on}
        assert len(base_ids) == 2

        # Reasoning is never sent back to tutor on later turns.
        for req in seen_tutor_requests:
            for m in req["messages"]:
                assert "reasoning_content" not in m

        for r in rows_on:
            assert r["reasoning_effort"] == "low"
            msgs = r["messages"]
            assert msgs[-1]["role"] == "assistant"
            assert msgs[-1]["reasoning_content"] and not RR.CITES_PROMPT.search(msgs[-1]["reasoning_content"])
            assert all(m["reasoning_content"] is None for m in msgs[:-1])
    finally:
        srv.shutdown()


def test_tutor_tool_rows_keep_reasoning_off_and_on(tmp_path, monkeypatch):
    systems_path = _write_systems_file(tmp_path)
    from k5tutor import general as G

    items = G.build_items(7, 4, "replay", ("tool",))
    by_prompt = {it.prompt: it for it in items}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            user_text = body["messages"][1]["content"]
            it = next(v for p, v in by_prompt.items() if p in user_text)
            idx = items.index(it)

            if idx == 0:
                reasoning = "The user asked for a tool action, so invoke the matching function."
            elif idx == 1:
                reasoning = "According to the system prompt and guidelines I should call this tool."
            elif idx == 2:
                reasoning = ""
            else:
                reasoning = "Invoke the requested helper function with the exact arguments."

            call = {
                "id": f"call_{idx}",
                "type": "function",
                "function": {"name": it.check["name"], "arguments": json.dumps(it.check["arguments"])},
            }
            payload = json.dumps({
                "choices": [{"message": {"role": "assistant", "content": "", "reasoning_content": reasoning, "tool_calls": [call]}}],
                "usage": {"completion_tokens": 20},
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
        monkeypatch.setenv("MOCK_KEY", "k")
        base_args = [
            "--base_url", f"http://127.0.0.1:{port}/v1",
            "--model", "mock-model",
            "--api_key_env", "MOCK_KEY",
            "--systems_from", systems_path,
            "--n", "4",
            "--seed", "7",
            "--concurrency", "2",
        ]

        # 1. Flag OFF: unchanged two-pass behavior (4 'none' rows + 4 None/'default' rows = 8 rows).
        out_off = str(tmp_path / "tools_off.jsonl")
        assert TT.main([*base_args, "--out", out_off]) == 0
        rows_off = [json.loads(ln) for ln in open(out_off, encoding="utf-8") if ln.strip()]
        assert len(rows_off) == 8
        none_rows = [r for r in rows_off if r["reasoning_effort"] == "none"]
        def_rows = [r for r in rows_off if r["reasoning_effort"] is None]
        assert len(none_rows) == 4 and len(def_rows) == 4
        assert all(r["messages"][-1]["reasoning_content"] is None for r in none_rows)

        # 2. Flag ON: single pass at train_effort="low"; idx 1 (CITES_PROMPT) and idx 2 (empty) dropped -> 2 rows kept.
        out_on = str(tmp_path / "tools_on.jsonl")
        assert TT.main([*base_args, "--keep_reasoning", "--out", out_on]) == 0
        rows_on = [json.loads(ln) for ln in open(out_on, encoding="utf-8") if ln.strip()]
        assert len(rows_on) == 2
        for r in rows_on:
            assert r["reasoning_effort"] == "low"
            assert r["id"].endswith("-low")
            msgs = r["messages"]
            assert msgs[0]["reasoning_content"] is None and msgs[1]["reasoning_content"] is None
            assert msgs[2]["reasoning_content"] and not RR.CITES_PROMPT.search(msgs[2]["reasoning_content"])
            assert msgs[2]["tool_calls"]
    finally:
        srv.shutdown()
