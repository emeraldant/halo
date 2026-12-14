"""A small chat client for a local open model, with an on-disk log that doubles as a cache.

Two wire formats are supported, both with the standard library only:

  ollama   POST {base_url}/api/chat                 (default; tested with Ollama 0.40 and inkling-2-mini)
  openai   POST {base_url}/chat/completions         (any OpenAI-compatible server; pass a base_url ending in /v1)

Every request and the raw reply are appended to a JSONL log. A request that is already in the log is
answered from it, so an interrupted run continues where it stopped and a finished run can be replayed
without the model. A system prompt is written to the log once and referred to by its hash after that.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request


class Client:
    def __init__(self, base_url: str = "http://localhost:11434", model: str = "inkling-2-mini", api: str = "auto",
                 think=False, timeout: int = 600, api_key: str = "", log_path: str | None = None):
        self.base_url = base_url.rstrip("/")
        self.model, self.think, self.timeout, self.api_key = model, think, timeout, api_key
        self.api = api if api != "auto" else ("openai" if self.base_url.endswith("/v1") else "ollama")
        self.log_path = log_path
        self.cache = {}
        self.calls = self.hits = 0
        self._systems = set()     # system prompts already written to the log (each is stored once, by hash)
        if log_path and os.path.exists(log_path):
            with open(log_path, encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        d = json.loads(line)
                        if "system_prompt" in d:
                            self._systems.add(d["sha1"])
                        else:
                            self.cache[d["key"]] = d["reply"]

    def _key(self, messages, temperature, seed, max_tokens, json_mode) -> str:
        blob = json.dumps([self.model, self.api, self.think, messages, temperature, seed, max_tokens, json_mode], sort_keys=True)
        return hashlib.sha1(blob.encode("utf-8")).hexdigest()

    def _post(self, path: str, body: dict) -> dict:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        last = None
        for attempt in range(4):
            try:
                req = urllib.request.Request(self.base_url + path, data=json.dumps(body).encode("utf-8"), headers=headers)
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    return json.loads(resp.read())
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ConnectionError) as e:
                last = e
                time.sleep(2 * (attempt + 1))
        raise RuntimeError(f"request to {self.base_url + path} failed after retries: {last}")

    def _send(self, messages, temperature, seed, max_tokens, json_mode) -> str:
        if self.api == "ollama":
            body = {"model": self.model, "messages": messages, "stream": False, "think": self.think,
                    "options": {"temperature": temperature, "seed": seed, "num_predict": max_tokens}}
            if json_mode:
                body["format"] = "json"
            data = self._post("/api/chat", body)
            if "error" in data:
                raise RuntimeError(f"model server error: {data['error']}")
            return (data.get("message") or {}).get("content") or ""
        body = {"model": self.model, "messages": messages, "temperature": temperature, "seed": seed, "max_tokens": max_tokens}
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        data = self._post("/chat/completions", body)
        return (data["choices"][0]["message"].get("content")) or ""

    def chat(self, messages: list, temperature: float = 0.0, seed: int = 0, max_tokens: int = 400, json_mode: bool = False) -> str:
        key = self._key(messages, temperature, seed, max_tokens, json_mode)
        if key in self.cache:
            self.hits += 1
            return self.cache[key]
        reply = self._send(messages, temperature, seed, max_tokens, json_mode)
        self.calls += 1
        self.cache[key] = reply
        if self.log_path:
            os.makedirs(os.path.dirname(os.path.abspath(self.log_path)), exist_ok=True)
            with open(self.log_path, "a", encoding="utf-8") as f:
                logged = messages
                if messages and messages[0]["role"] == "system":
                    h = hashlib.sha1(messages[0]["content"].encode("utf-8")).hexdigest()[:12]
                    if h not in self._systems:
                        self._systems.add(h)
                        f.write(json.dumps({"system_prompt": messages[0]["content"], "sha1": h}, ensure_ascii=True) + "\n")
                    logged = [{"role": "system", "sha1": h}] + messages[1:]
                f.write(json.dumps({"key": key, "model": self.model, "temperature": temperature, "seed": seed,
                                    "messages": logged, "reply": reply}, ensure_ascii=True) + "\n")
        return reply

    def model_info(self) -> dict:
        """Name and, when the server reports them, the digest and quantization of the model. Never raises."""
        info = {"model": self.model, "api": self.api}
        if self.api == "ollama":
            try:
                tags = json.loads(urllib.request.urlopen(self.base_url + "/api/tags", timeout=20).read())
                for m in tags.get("models", []):
                    if m.get("name", "").split(":")[0] == self.model.split(":")[0]:
                        info.update({"digest": m.get("digest", "")[:16], "quantization": (m.get("details") or {}).get("quantization_level"),
                                     "parameter_size": (m.get("details") or {}).get("parameter_size")})
                        break
                if not info.get("quantization"):   # /api/tags leaves the details empty for some builds
                    req = urllib.request.Request(self.base_url + "/api/show", data=json.dumps({"model": self.model}).encode("utf-8"),
                                                 headers={"Content-Type": "application/json"})
                    det = json.loads(urllib.request.urlopen(req, timeout=20).read()).get("details") or {}
                    info.update({"quantization": det.get("quantization_level"), "parameter_size": det.get("parameter_size"),
                                 "format": det.get("format"), "runner": det.get("runner")})
                ver = json.loads(urllib.request.urlopen(self.base_url + "/api/version", timeout=20).read())
                info["server"] = "ollama " + ver.get("version", "")
            except Exception:  # noqa: BLE001  (best effort: the run does not depend on this)
                pass
        return info


def parse_json(reply: str):
    """Parse a JSON object from a model reply, tolerating text around it. Returns None when there is none."""
    reply = reply.strip()
    try:
        return json.loads(reply)
    except json.JSONDecodeError:
        pass
    a, b = reply.find("{"), reply.rfind("}")
    if 0 <= a < b:
        try:
            return json.loads(reply[a:b + 1])
        except json.JSONDecodeError:
            return None
    return None
