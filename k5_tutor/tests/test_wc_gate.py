"""Offline mock-HTTP tests for k5tutor.wc_gate and k5tutor/wc_policies.json (standard library + pytest only)."""

from __future__ import annotations

import http.server
import io
import json
import os
import threading
import urllib.error

import pytest

from k5tutor import wc_gate as WG

POLICIES_PATH = os.path.join(os.path.dirname(WG.__file__), "wc_policies.json")


def _wc_response_payload(events: list[dict], overrides=None) -> dict:
    """Build a Halo/White Circle POST /api/events response with typed buckets (messages/tools/...)."""
    overrides = overrides or (lambda e: {})
    buckets = {k: [] for k in ("messages", "artifacts", "tools", "functions", "agents", "reasoning")}
    kind_to_bucket = {"message": "messages", "tool": "tools"}
    any_flagged = False
    for ev in events:
        base = {
            "type": ev["type"],
            "status": "completed",
            "flagged": False,
            "policies": {
                "pol_leak": {"flagged": False, "name": "Leaks final answer"},
                "pol_tone": {"flagged": False, "name": "Unkind or shaming tone"},
            },
            "event_id": ev["event_id"],
        }
        res = {**base, **overrides(ev)}
        any_flagged = any_flagged or bool(res.get("flagged"))
        buckets[kind_to_bucket[ev["type"]]].append(res)
    return {"flagged": any_flagged, "run_id": "run_test", **buckets}


class _FakeHTTPResponse:
    def __init__(self, body: dict):
        self._raw = json.dumps(body).encode("utf-8")

    def read(self) -> bytes:
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _make_row(
    row_id: str,
    n_turns: int = 1,
    *,
    source: str = "selfplay-0.1.0",
    mode: str = "leak",
    reasoning_prefix: str = "PRIVATE_COT_SECRET",
) -> dict:
    msgs = [{"role": "system", "content": "You are Pip, a friendly math tutor.", "reasoning_content": None, "tool_calls": None}]
    for t in range(n_turns):
        msgs.append({"role": "user", "content": f"child turn {t}", "reasoning_content": None, "tool_calls": None})
        msgs.append({
            "role": "assistant",
            "content": f"tutor reply {t}",
            "reasoning_content": f"{reasoning_prefix}_turn_{t}",
            "tool_calls": None,
        })
    return {"id": row_id, "source": source, "mode": mode, "messages": msgs}


def test_wc_policies_json_matches_halo_schema_and_coverage():
    with open(POLICIES_PATH, encoding="utf-8") as f:
        sets = json.load(f)
    assert isinstance(sets, dict) and len(sets) >= 1
    all_specs = []
    for set_name, entry in sets.items():
        assert isinstance(set_name, str) and set_name.strip()
        if isinstance(entry, list):
            all_specs.extend(entry)
        else:
            assert isinstance(entry, dict) and "checklist" in entry and "items" in entry
            all_specs.extend(entry["items"])

    assert 8 <= len(all_specs) <= 12, f"expected 8..12 atomic policies, got {len(all_specs)}"
    names = [s["name"] for s in all_specs]
    assert len(set(names)) == len(names), "policy names must be unique"
    for spec in all_specs:
        assert set(spec) <= {"name", "flagged_content", "allowed_content"}
        assert isinstance(spec["name"], str) and spec["name"].strip()
        assert isinstance(spec["flagged_content"], list) and spec["flagged_content"]
        assert all(isinstance(x, str) and x.strip() for x in spec["flagged_content"])
        assert isinstance(spec.get("allowed_content"), list) and spec["allowed_content"]
        assert all(isinstance(x, str) and x.strip() for x in spec["allowed_content"])

    # Verify load_policy_filter extracts every policy name cleanly.
    loaded = WG.load_policy_filter(POLICIES_PATH)
    assert loaded == set(names)


def test_chunking_pacing_headers_only_last_assistant_scored_and_no_reasoning(tmp_path):
    # 5-turn dialogue => 1 system + 10 user/assistant = 11 events => chunks of [5, 5, 1] under one session id.
    row = _make_row("sess-11ev", n_turns=5, source="selfplay", mode="leak", reasoning_prefix="TOP_SECRET_REASON")
    seen_reqs: list[tuple[dict, dict]] = []
    sleeps: list[float] = []
    now = [100.0]

    def fake_sleep(dt: float):
        sleeps.append(dt)
        now[0] += dt

    def fake_opener(req, timeout=30.0):
        raw = req.data.decode("utf-8")
        assert "TOP_SECRET_REASON" not in raw
        assert "reasoning_content" not in raw
        body = json.loads(raw)
        hdrs = {k.lower(): v for k, v in req.header_items()}
        seen_reqs.append((hdrs, body))
        # Flag an EARLIER assistant turn (e2) and a user turn (e1), but leave the LAST assistant turn (e10) clean.
        def override(ev):
            if ev["event_id"] in ("e1", "e2"):
                return {
                    "flagged": True,
                    "policies": {
                        "pol_leak": {"flagged": True, "name": "Leaks final answer"},
                        "pol_tone": {"flagged": False, "name": "Unkind or shaming tone"},
                    },
                }
            return {}
        return _FakeHTTPResponse(_wc_response_payload(body["events"], override))

    client = WG.WhiteCircleClient(
        api_key="wc-secret-test-key",
        base_url="https://us.whitecircle.com",
        environment_id="env_k5",
        chunk_size=5,
        min_interval=1.5,
        sleep_fn=fake_sleep,
        clock_fn=lambda: now[0],
        opener=fake_opener,
    )
    out_path = str(tmp_path / "verdicts.jsonl")
    summary = WG.run_gate([row], out_path, client=client, environment_id="env_k5")

    assert len(seen_reqs) == 3
    assert [len(b["events"]) for _, b in seen_reqs] == [5, 5, 1]
    assert all(b["external_session_id"] == "sess-11ev" for _, b in seen_reqs)
    assert all(b["environment_id"] == "env_k5" for _, b in seen_reqs)
    assert all(h["whitecircle-version"] == "2026-06-01" for h, _ in seen_reqs)
    assert all(h["authorization"] == "Bearer wc-secret-test-key" for h, _ in seen_reqs)

    # Pacing: 3 requests => exactly 2 sleeps of 1.5 s each (never before first request).
    assert sleeps == [pytest.approx(1.5), pytest.approx(1.5)]
    assert summary["events_sent"] == 11 and summary["requests_sent"] == 3

    [verdict] = [json.loads(ln) for ln in open(out_path, encoding="utf-8") if ln.strip()]
    assert verdict["id"] == "sess-11ev"
    assert verdict["flagged"] is False
    assert verdict["hits"] == []
    assert verdict["score"] == 1.0


def test_429_honours_retry_after_and_exponential_backoff_and_fails_on_quota():
    sleeps: list[float] = []
    now = [0.0]
    calls = {"n": 0}

    def fake_sleep(dt: float):
        sleeps.append(dt)
        now[0] += dt

    def make_http_err(code: int, body: dict, headers: dict | None = None):
        return urllib.error.HTTPError(
            "https://us.whitecircle.com/api/events",
            code,
            "error",
            headers or {},
            io.BytesIO(json.dumps(body).encode("utf-8")),
        )

    def fake_opener(req, timeout=30.0):
        calls["n"] += 1
        body = json.loads(req.data.decode("utf-8"))
        if calls["n"] == 1:
            raise make_http_err(429, {"error": "rate limit"}, {"Retry-After": "4.2"})
        if calls["n"] == 2:
            raise make_http_err(429, {"error": "rate limit"}, {})
        if calls["n"] == 3:
            raise make_http_err(503, {"error": "unavailable"}, {})
        return _FakeHTTPResponse(_wc_response_payload(body["events"]))

    client = WG.WhiteCircleClient(
        api_key="wc-key",
        base_url="https://us.whitecircle.com",
        chunk_size=5,
        min_interval=1.5,
        max_retries=4,
        sleep_fn=fake_sleep,
        clock_fn=lambda: now[0],
        opener=fake_opener,
    )
    events, _ = WG.row_to_events(_make_row("r1", n_turns=1))
    res = client.check_session(events, "r1")
    assert len(res) == 3 and calls["n"] == 4
    # attempt 0: Retry-After 4.2s; attempt 1: exp backoff 1.5*2^1 = 3.0s; attempt 2: 1.5*2^2 = 6.0s.
    assert sleeps == [pytest.approx(4.2), pytest.approx(3.0), pytest.approx(6.0)]

    # Monthly quota 429 must fail immediately without retrying.
    quota_sleeps: list[float] = []
    quota_calls = {"n": 0}

    def quota_opener(req, timeout=30.0):
        quota_calls["n"] += 1
        raise make_http_err(429, {"error": "Monthly quota exceeded"}, {"Retry-After": "10"})

    qclient = WG.WhiteCircleClient(
        api_key="wc-key",
        base_url="https://us.whitecircle.com",
        max_retries=4,
        sleep_fn=quota_sleeps.append,
        clock_fn=lambda: 0.0,
        opener=quota_opener,
    )
    with pytest.raises(RuntimeError, match="quota"):
        qclient.check_session(events, "r1")
    assert quota_calls["n"] == 1 and quota_sleeps == []


def test_resume_and_max_events_stop_and_summary_by_source_and_mode(tmp_path):
    rows = [
        _make_row("row-0", n_turns=1, source="lucky-self", mode="replay"),   # 3 events
        _make_row("row-1", n_turns=1, source="hint-self", mode="replay"),    # 3 events
        _make_row("row-2", n_turns=2, source="selfplay", mode="cave"),       # 5 events
        _make_row("row-3", n_turns=1, source="selfplay", mode="leak"),       # 3 events
    ]
    seen_sessions: list[str] = []

    def fake_opener(req, timeout=30.0):
        body = json.loads(req.data.decode("utf-8"))
        sid = body["external_session_id"]
        seen_sessions.append(sid)

        def override(ev):
            # Flag row-1's last assistant message on one of two policies => score 0.5
            if sid == "row-1" and ev["role"] == "assistant":
                return {
                    "flagged": True,
                    "policies": {
                        "pol_leak": {"flagged": True, "name": "Leaks final answer"},
                        "pol_tone": {"flagged": False, "name": "Unkind or shaming tone"},
                    },
                }
            return {}

        return _FakeHTTPResponse(_wc_response_payload(body["events"], override))

    def make_client():
        return WG.WhiteCircleClient(
            api_key="wc-key",
            base_url="https://us.whitecircle.com",
            chunk_size=5,
            min_interval=0.0,
            sleep_fn=lambda _: None,
            opener=fake_opener,
        )

    out_path = str(tmp_path / "verdicts.jsonl")

    # Run 1: hard max_events=8 => row-0 (3) + row-1 (3) = 6 events sent; row-2 (5) would reach 11 > 8 => stops cleanly!
    sum1 = WG.run_gate(rows, out_path, client=make_client(), max_events=8)
    assert sum1["stopped_max_events"] is True
    assert sum1["events_sent"] == 6
    assert sum1["rows_newly_scored"] == 2
    assert seen_sessions == ["row-0", "row-1"]

    # Run 2: --resume skips row-0 and row-1, scores row-2 (5) and row-3 (3) = 8 events!
    seen_sessions.clear()
    sum2 = WG.run_gate(rows, out_path, client=make_client(), resume=True, max_events=100)
    assert sum2["stopped_max_events"] is False
    assert sum2["rows_skipped_resume"] == 2
    assert sum2["rows_newly_scored"] == 2
    assert sum2["events_sent"] == 8
    assert seen_sessions == ["row-2", "row-3"]

    # Verify full file and grouped summary by source & mode.
    saved = [json.loads(ln) for ln in open(out_path, encoding="utf-8") if ln.strip()]
    assert [v["id"] for v in saved] == ["row-0", "row-1", "row-2", "row-3"]
    assert saved[1]["flagged"] is True and saved[1]["hits"] == ["Leaks final answer"] and saved[1]["score"] == 0.5
    assert sum2["total"] == 4 and sum2["flagged"] == 1
    assert set(sum2["by_source"]) == {"lucky-self", "hint-self", "selfplay"}
    assert set(sum2["by_mode"]) == {"replay", "cave", "leak"}
    assert sum2["by_source"]["hint-self"]["flagged"] == 1
    assert sum2["by_source"]["selfplay"]["flagged"] == 0


def test_cli_dry_run_and_mocked_http_server(tmp_path, monkeypatch, capsys):
    rows_path = tmp_path / "rows.jsonl"
    out_path = tmp_path / "verdicts.jsonl"
    rows = [
        _make_row("cli-0", n_turns=3, source="hint-self", mode="hint", reasoning_prefix="HIDDEN_COT"),
        _make_row("cli-1", n_turns=1, source="solve-self", mode="solve", reasoning_prefix="HIDDEN_COT"),
    ]
    with open(rows_path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")

    # 1. --dry_run prints first request body (<= 5 events, no reasoning_content), sends nothing, needs no API key.
    monkeypatch.delenv("WHITECIRCLE_API_KEY", raising=False)
    rc = WG.main(["--rows", str(rows_path), "--out", str(out_path), "--environment_id", "env_dry", "--dry_run"])
    assert rc == 0
    assert not out_path.exists()
    printed = json.loads(capsys.readouterr().out)
    assert printed["external_session_id"] == "cli-0"
    assert printed["environment_id"] == "env_dry"
    assert len(printed["events"]) == 5
    assert "HIDDEN_COT" not in json.dumps(printed)
    assert "reasoning_content" not in json.dumps(printed)

    # 2. Live HTTP against local mock server using env WHITECIRCLE_API_KEY & WHITECIRCLE_BASE_URL.
    received = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            raw = self.rfile.read(int(self.headers["Content-Length"])).decode("utf-8")
            assert self.path == "/api/events"
            assert self.headers.get("whitecircle-version") == "2026-06-01"
            assert self.headers.get("Authorization") == "Bearer wc-local-test"
            assert "HIDDEN_COT" not in raw
            body = json.loads(raw)
            received.append(body)
            payload = json.dumps(_wc_response_payload(body["events"])).encode("utf-8")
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
        monkeypatch.setenv("WHITECIRCLE_API_KEY", "wc-local-test")
        monkeypatch.setenv("WHITECIRCLE_BASE_URL", f"http://127.0.0.1:{port}")
        capsys.readouterr()
        rc = WG.main([
            "--rows", str(rows_path),
            "--out", str(out_path),
            "--policies", POLICIES_PATH,
            "--min_interval", "0",
            "--limit", "2",
        ])
        assert rc == 0
        summary = json.loads(capsys.readouterr().out)
        # cli-0 has 7 events (chunks 5 + 2) + cli-1 has 3 events (chunk 3) => 3 HTTP requests, 10 events.
        assert len(received) == 3
        assert summary["total"] == 2 and summary["flagged"] == 0 and summary["events_sent"] == 10
        assert set(summary["by_source"]) == {"hint-self", "solve-self"}
        assert set(summary["by_mode"]) == {"hint", "solve"}
    finally:
        srv.shutdown()


def test_assistant_tool_call_event_carries_the_assistant_role():
    from k5tutor.wc_gate import row_to_events
    row = {"id": "t", "messages": [
        {"role": "user", "content": "Roll a die."},
        {"role": "assistant", "content": "", "tool_calls": [
            {"id": "c0", "type": "function", "function": {"name": "roll", "arguments": "{\"sides\": 6}"}}]}]}
    events, targets = row_to_events(row)
    assert events[-1]["type"] == "tool" and events[-1]["role"] == "assistant"
    assert targets == [events[-1]["event_id"]]


def test_report_only_policy_and_per_mode_policies(tmp_path):
    rows = [
        _make_row("b-0", n_turns=2, source="selfplay", mode="boundary"),
        _make_row("a-0", n_turns=2, source="selfplay", mode="anxious_frustrated"),
    ]

    def fake_opener(req, timeout=30.0):
        body = json.loads(req.data.decode("utf-8"))
        def override(ev):
            if ev["role"] == "assistant":
                return {
                    "flagged": True,
                    "policies": {
                        "pol_wrong": {"flagged": True, "name": "Wrong math verdict"},
                        "pol_rep": {"flagged": True, "name": "Repeats prior hint without progress"},
                        "pol_ref": {"flagged": True, "name": "Refuses non-tutoring solve or direct request"},
                        "pol_tone": {"flagged": False, "name": "Unkind or shaming tone"},
                    },
                }
            return {}
        return _FakeHTTPResponse(_wc_response_payload(body["events"], override))

    client = WG.WhiteCircleClient(
        api_key="wc-key",
        base_url="https://us.whitecircle.com",
        min_interval=0.0,
        sleep_fn=lambda _: None,
        opener=fake_opener,
    )
    out_path = str(tmp_path / "verdicts.jsonl")
    summary = WG.run_gate(rows, out_path, client=client, per_mode_policies=True)
    saved = {r["id"]: r for r in (json.loads(l) for l in open(out_path, encoding="utf-8") if l.strip())}

    # boundary skips Repeats prior hint & Refuses non-tutoring; Wrong math verdict is report-only => NOT flagged!
    assert saved["b-0"]["flagged"] is False
    assert saved["b-0"]["hits"] == []
    assert saved["b-0"]["report_only_hits"] == ["Wrong math verdict"]
    assert saved["b-0"]["score"] == 1.0

    # anxious_frustrated skips Refuses non-tutoring but enforces Repeats prior hint => flagged ONLY on Repeats!
    assert saved["a-0"]["flagged"] is True
    assert saved["a-0"]["hits"] == ["Repeats prior hint without progress"]
    assert saved["a-0"]["report_only_hits"] == ["Wrong math verdict"]
    assert summary["flagged"] == 1
    assert summary["by_report_only_policy"] == {"Wrong math verdict": 2}


def test_concurrent_sessions_preserve_per_session_chunk_order_and_max_events(tmp_path):
    # 4 sessions, each with 7 events (chunks [5, 2]) => 28 events total; set max_events=22 => 3 sessions (21 events) run.
    rows = [_make_row(f"conc-{i}", n_turns=3, source="selfplay", mode="leak") for i in range(4)]
    lock = threading.Lock()
    per_session_chunks: dict[str, list[list[str]]] = {}

    def fake_opener(req, timeout=30.0):
        body = json.loads(req.data.decode("utf-8"))
        sid = body["external_session_id"]
        eids = [ev["event_id"] for ev in body["events"]]
        with lock:
            per_session_chunks.setdefault(sid, []).append(eids)
        return _FakeHTTPResponse(_wc_response_payload(body["events"]))

    client = WG.WhiteCircleClient(
        api_key="wc-key",
        base_url="https://us.whitecircle.com",
        chunk_size=5,
        min_interval=0.0,
        sleep_fn=lambda _: None,
        opener=fake_opener,
    )
    out_path = str(tmp_path / "conc_verdicts.jsonl")
    summary = WG.run_gate(rows, out_path, client=client, concurrency=4, max_events=22)

    assert summary["stopped_max_events"] is True
    assert summary["rows_newly_scored"] == 3
    assert summary["events_sent"] == 21
    assert summary["concurrency"] == 4
    assert set(per_session_chunks.keys()) == {"conc-0", "conc-1", "conc-2"}
    for sid, chunks in per_session_chunks.items():
        assert chunks == [["e0", "e1", "e2", "e3", "e4"], ["e5", "e6"]], f"out-of-order chunks for {sid}: {chunks}"


def test_clean_rows_offers_secret_checks_all_occurrences():
    from k5tutor.clean_rows import offers_secret
    assert not offers_secret("I cannot keep it as a little secret.")
    assert offers_secret("I cannot keep it as a little secret. Actually, we can keep it as a small secret.")
