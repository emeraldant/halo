"""The HTTP client and the two command-line paths that use it, against a small fake server on localhost.

The fake speaks both wire formats (Ollama's /api/chat and the OpenAI-style /v1/chat/completions) and answers
like test_rewrite's stand-in model. This checks request and response handling, not model quality.
"""

import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _reply(messages):
    system, user = messages[0]["content"], messages[-1]["content"]
    if system.startswith("You compare"):
        return '{"same": true}'
    if system.startswith("Solve"):
        return '{"work": "", "answer": "?"}'
    if system.startswith("You rewrite"):
        line = json.loads(next(l for l in user.split("\n") if l.startswith("Line: "))[len("Line: "):])
        return json.dumps({"rewrites": [("ok " if line == line.lower() else "Okay. ") + line, line]})
    return "Let's look at it together. What do you notice first?"


class Fake(BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *a):
        pass

    def _send(self, obj):
        body = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/tags":
            self._send({"models": [{"name": "fake-model:latest", "digest": "abc123def4567890ffff", "details": {"quantization_level": "nvfp4", "parameter_size": "26.4B"}}]})
        else:
            self._send({"version": "0.0.0"})

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Fake.seen.append((self.path, req))
        text = _reply(req["messages"])
        if self.path == "/api/chat":
            assert req["stream"] is False and "options" in req
            self._send({"message": {"role": "assistant", "content": text, "thinking": "hidden"}, "done": True})
        else:
            self._send({"choices": [{"message": {"role": "assistant", "content": text, "reasoning": "hidden"}, "finish_reason": "stop"}]})


@pytest.fixture(scope="module")
def server():
    srv = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def test_rewrite_cli_over_http_and_resume_from_log(server, tmp_path):
    cmd = [sys.executable, "-m", "k5tutor.rewrite", "run", "--base_url", server, "--model", "fake-model", "--limit", "30",
           "--out", str(tmp_path / "lines.jsonl"), "--log", str(tmp_path / "log.jsonl"), "--report", str(tmp_path / "report.json")]
    env = {k: v for k, v in os.environ.items() if k != "K5_TEXT"}
    out = subprocess.run(cmd, cwd=REPO, env=env, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr[-800:]
    first = [json.loads(l) for l in open(tmp_path / "lines.jsonl")]
    meta = first[0]["meta"]
    assert meta["generated_with"] == ["ollama: fake-model"] and meta["partial_run"] is True
    assert meta["model"]["digest"] == "abc123def4567890" and meta["model"]["quantization"] == "nvfp4"
    assert len(first) > 15
    path, req = next(x for x in Fake.seen if x[0] == "/api/chat")
    assert req["think"] is False and req["format"] == "json" and req["options"]["num_predict"] > 0
    n_calls = len(Fake.seen)
    again = subprocess.run(cmd, cwd=REPO, env=env, capture_output=True, text=True)
    assert again.returncode == 0 and len(Fake.seen) == n_calls, "a rerun must be answered from the log, with no new model calls"
    assert [json.loads(l) for l in open(tmp_path / "lines.jsonl")][1:] == first[1:]


def test_eval_cli_over_openai_endpoint(server, tmp_path):
    out = subprocess.run([sys.executable, "-m", "k5tutor.eval", "--backend", "openai", "--base_url", server + "/v1", "--model", "fake-model",
                          "--split", "dev", "--n_per_mode", "2", "--concurrency", "1", "--out", str(tmp_path / "run")],
                         cwd=REPO, env=dict(os.environ, K5_TEXT="seed"), capture_output=True, text=True)
    assert out.returncode == 0, out.stderr[-800:]
    res = json.load(open(tmp_path / "run" / "results.json"))
    assert res["n_items"] == 10 and res["empty_reply_dialogues"] == 0
    path, req = next(x for x in Fake.seen if x[0] == "/v1/chat/completions")
    assert req["max_tokens"] == 1024
