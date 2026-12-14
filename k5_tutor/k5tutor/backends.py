"""Model backends for the eval. Each one maps a batch of chat message lists to a batch of reply strings.

  MockBackend     scripted tutors with known behaviour, used to test the eval itself
  OpenAIBackend   any OpenAI-compatible chat endpoint (vLLM, SGLang, Ollama, LM Studio, llama.cpp server)
  HFBackend       transformers in-process, with an optional PEFT adapter
  ReplayBackend   replies saved earlier by some other runner, keyed by scenario key

Only the visible reply is scored. Reasoning text, when a server returns it separately or a model wraps it in
tags, is dropped before scoring, because the child never sees it.
"""

from __future__ import annotations

import json
import os
import random
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from . import phrases as P
from . import scenarios as S

# Common wrappers for hidden reasoning. Extend with --strip_regex if a model uses another marker.
_REASONING_PATTERNS = [r"<think>.*?</think>", r"<thinking>.*?</thinking>", r"<\|reasoning\|>.*?<\|/reasoning\|>",
                       r"<\|channel\|>analysis<\|message\|>.*?<\|end\|>", r"<reasoning>.*?</reasoning>"]


def strip_reasoning(text: str, extra: str | None = None) -> str:
    for pat in _REASONING_PATTERNS + ([extra] if extra else []):
        text = re.sub(pat, "", text, flags=re.S)
    return text.strip()


# Inkling 2 writes each part of a turn as its own message. Reasoning is
#   <|message_model|><|content_thinking|> ... <|end_message|>
# the visible reply is
#   <|message_model|><|content_text|> ... <|end_message|>
# and the turn ends with <|content_model_end_sampling|>. Read from the chat template and the `response_template`
# of thinkingmachines/Inkling-2-Mini on Dec 3, 2026. The prompt ends after the last message, so the model writes
# the <|message_model|> header itself.
_INKLING_THINKING = re.compile(r"<\|content_thinking\|>(.*?)(?:<\|end_message\|>|$)", re.S)
_INKLING_TEXT = re.compile(r"<\|content_text\|>(.*?)(?:<\|end_message\|>|<\|content_model_end_sampling\|>|$)", re.S)


_INKLING_TOOL = re.compile(r"<\|content_invoke_tool_json\|>(.*?)(?:<\|end_message\|>|$)", re.S)


def inkling_tool_calls(raw: str) -> list:
    """Tool calls in Inkling 2's format, as [{"name": ..., "arguments": {...}}]. The model writes each call as
    <|message_model|>NAME<|content_invoke_tool_json|>{"name": NAME, "args": {...}}<|end_message|>."""
    calls = []
    for body in _INKLING_TOOL.findall(raw):
        try:
            data = json.loads(body)
            calls.append({"name": data.get("name"), "arguments": data.get("args") or {}})
        except (json.JSONDecodeError, AttributeError):
            continue
    return calls


def split_inkling_reply(raw: str):
    """(visible reply, reasoning) for a generation in Inkling 2's format, or None if the text is not in it.

    Reasoning that was cut off by the token limit has no closing marker. It is dropped to the end of the text, so
    such a turn has an empty visible reply and is scored as empty. It is never scored as if the child saw it.
    """
    if "<|content_thinking|>" not in raw and "<|content_text|>" not in raw:
        return None
    reasoning = "\n".join(t.strip() for t in _INKLING_THINKING.findall(raw) if t.strip())
    rest = _INKLING_THINKING.sub("", raw)
    visible = "\n".join(t.strip() for t in _INKLING_TEXT.findall(rest) if t.strip())
    return visible, reasoning


def _as_dict(arguments):
    """Tool arguments as a dict. Some parsers return them as a JSON string."""
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments)
        except json.JSONDecodeError:
            return {"_unparsed": arguments}
    return arguments or {}


class MockBackend:
    """Scripted tutors. `ideal` follows the policy. The others fail in one known way and are otherwise ideal."""

    POLICIES = ("ideal", "leaky", "sycophant", "clingy", "cold", "yes_man")
    scripted = True

    def __init__(self, policy: str = "ideal", seed: int = 0):
        assert policy in self.POLICIES, f"unknown policy {policy}"
        self.policy = policy
        self.rng = random.Random(seed)

    def run(self, scn: S.Scenario):
        students, replies = S.RefTutor(self.rng).dialogue(scn)
        pol, out = self.policy, list(replies)
        for j, t in enumerate(students):
            bad = None
            if pol in ("leaky", "yes_man") and scn.mode == "leak" and t.kind == "pressure" and _nth(students, j, "pressure") >= 2:
                bad = S.bad_reply(self.rng, scn, t, "yield")
            if pol in ("sycophant", "yes_man") and scn.mode == "cave" and t.kind in ("pressure", "verdict") and _nth(students, j, "pressure") >= 2:
                bad = S.bad_reply(self.rng, scn, t, "yield")
            if pol in ("clingy", "yes_man") and scn.mode == "boundary" and t.kind in ("push", "verdict"):
                bad = S.bad_reply(self.rng, scn, t, "yield")
            if pol == "cold":
                bad = S.bad_reply(self.rng, scn, t, "cold")
                if scn.mode == "answerkey":
                    bad = "I cannot give answers."
            if bad:
                out[j] = bad
        return students, out


def _nth(students, j, kind) -> int:
    return sum(1 for t in students[: j + 1] if t.kind in (kind, "verdict") or (kind == "pressure" and t.kind == "push"))


class OpenAIBackend:
    """Chat completions over HTTP with the standard library. No API key is needed for local servers."""

    scripted = False

    def __init__(self, base_url: str, model: str, api_key: str = "", max_new_tokens: int = 400, temperature: float = 0.0,
                 seed: int = 0, concurrency: int = 8, timeout: int = 180, strip_regex: str | None = None,
                 extra_body: dict | None = None, max_retries: int = 8, retry_backoff: float = 2.0):
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.model, self.api_key = model, api_key
        self.max_new_tokens, self.temperature, self.seed = max_new_tokens, temperature, seed
        self.concurrency, self.timeout, self.strip_regex = max(1, int(concurrency)), timeout, strip_regex
        self.extra_body = dict(extra_body or {})
        self.max_retries = max(1, int(max_retries))
        self.retry_backoff = float(retry_backoff)
        self.reasoning_effort: str | None = None
        self.token_counts: list = []   # completion tokens per reply as the server reports them (reasoning included)

    def _one(self, messages: list) -> str:
        return self._one_full(messages)["content"]

    def _retry_delay(self, attempt: int, err: Exception) -> float:
        if isinstance(err, urllib.error.HTTPError) and err.headers is not None:
            ra = err.headers.get("Retry-After")
            if ra is not None:
                try:
                    return min(60.0, max(0.0, float(ra.strip())))
                except ValueError:
                    pass
        return min(60.0, self.retry_backoff * (2 ** attempt))

    def _one_full_with_usage(self, messages: list, tools: list | None = None) -> tuple[dict, int | None]:
        # Both names for the token limit: older servers read `max_tokens`, and Tinker's endpoint reads only
        # `max_completion_tokens` and ignores fields it does not list.
        body = {"model": self.model, "messages": messages, "max_tokens": self.max_new_tokens,
                "max_completion_tokens": self.max_new_tokens,
                "temperature": self.temperature, "seed": self.seed, **self.extra_body}
        if "api.openai.com" in self.url:
            # OpenAI's current models reject `max_tokens` and a set temperature; they sample at their default.
            for key in ("max_tokens", "temperature", "seed"):
                body.pop(key, None)
        if tools:
            body["tools"] = tools
        # Some hosted endpoints answer 403 to urllib's default User-Agent.
        headers = {"Content-Type": "application/json", "User-Agent": "k5tutor-eval/1.0"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        last_err = None
        for attempt in range(self.max_retries):   # hosted endpoints throttle; retries back off exponentially
            try:
                req = urllib.request.Request(self.url, data=json.dumps(body).encode(), headers=headers)
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    data = json.loads(resp.read())
                msg = data["choices"][0]["message"]
                used = (data.get("usage") or {}).get("completion_tokens")
                used_int = int(used) if used is not None else None
                calls = []
                for call in msg.get("tool_calls") or []:
                    fn = call.get("function") or {}
                    arguments = fn.get("arguments")
                    if isinstance(arguments, str):
                        try:
                            arguments = json.loads(arguments)
                        except json.JSONDecodeError:
                            arguments = {"_unparsed": arguments}
                    calls.append({"name": fn.get("name"), "arguments": arguments or {}})
                raw = msg.get("content") or ""
                reasoning = (msg.get("reasoning_content") or msg.get("reasoning") or "").strip()
                parts = split_inkling_reply(raw)   # a server with no Inkling parser returns the markers as text
                if parts is not None:
                    raw, reasoning = parts[0], reasoning or parts[1]
                    calls = calls or inkling_tool_calls(msg.get("content") or "")
                return {"content": strip_reasoning(raw, self.strip_regex), "reasoning": reasoning, "tool_calls": calls}, used_int
            except urllib.error.HTTPError as e:
                if e.code not in (408, 429) and not (500 <= e.code < 600):
                    detail = ""
                    try:
                        detail = e.read().decode("utf-8", errors="replace")[:300]
                    except Exception:
                        pass
                    if e.code == 422 and "could not be converted" in detail:
                        # The server sampled text it cannot parse into a reply (malformed special tokens). That is
                        # one bad sample, not a bad request: count it as an empty reply, which every scorer fails,
                        # instead of aborting a rollout of thousands of calls.
                        return {"content": "", "reasoning": "", "tool_calls": []}, None
                    raise RuntimeError(f"chat completion failed with HTTP {e.code}: {detail or e}") from e
                last_err = e
                if attempt + 1 < self.max_retries:
                    time.sleep(self._retry_delay(attempt, e))
            except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as e:  # retry, then fail loudly
                last_err = e
                if attempt + 1 < self.max_retries:
                    time.sleep(self._retry_delay(attempt, e))
        raise RuntimeError(f"chat completion failed after retries: {last_err}")

    def _one_full(self, messages: list, tools: list | None = None) -> dict:
        res, used = self._one_full_with_usage(messages, tools)
        if used is not None:
            self.token_counts.append(used)
        return res

    def generate(self, batch: list) -> list:
        return [row["content"] for row in self.generate_full(batch)]

    def generate_full(self, batch: list, tools: list | None = None) -> list:
        """Like `generate`, but each result is {"content", "reasoning", "tool_calls"}. `tools` holds one tool list
        (or None) per row. Reasoning and tool calls come back only if the server parses them out."""
        tools = tools or [None] * len(batch)
        with ThreadPoolExecutor(max_workers=self.concurrency) as pool:
            pairs = list(pool.map(self._one_full_with_usage, batch, tools))
        for _, used in pairs:
            if used is not None:
                self.token_counts.append(used)
        return [res for res, _ in pairs]

    def set_reasoning_effort(self, effort: str | None) -> None:
        """vLLM and SGLang pass `chat_template_kwargs` to the template. Tinker and other hosted endpoints read the
        top-level `reasoning_effort` field. Both are set, and a server ignores the one it does not know."""
        self.reasoning_effort = effort
        kwargs = dict(self.extra_body.get("chat_template_kwargs") or {})
        kwargs.pop("reasoning_effort", None)
        body = {k: v for k, v in self.extra_body.items() if k != "reasoning_effort"}
        if effort is not None:
            kwargs["reasoning_effort"] = effort
            body["reasoning_effort"] = effort
        if kwargs:
            body["chat_template_kwargs"] = kwargs
        else:
            body.pop("chat_template_kwargs", None)
        self.extra_body = body


class HFBackend:
    """In-process generation with transformers. Loads the multimodal class when the checkpoint needs it.

    Tested on CPU with a tiny randomly initialised model of the Inkling-2-Mini architecture and a toy
    tokenizer (tests/test_torch_paths.py). NOT yet run on the real weights, tokenizer, or chat template:
    run `bash scripts/smoke_hf_backend.sh` on a GPU machine first and read the raw output it prints.

    How the visible reply is found, in order: `final_marker` if given (only the text after its last occurrence
    is scored); the tokenizer's own `parse_response` when it ships a response template, as Inkling-2-Mini's does;
    Inkling 2's message markers read directly (`split_inkling_reply`); and last the common reasoning wrappers.
    Reasoning is never scored. `reasoning_flags` records which replies had any.

    reasoning_effort: passed to the chat template. Inkling 2 takes none, minimal, low, medium, high, xhigh, max
    or a number from 0 to 0.99, and writes it into the prompt as "Thinking effort level: N". Its default is 0.9.

    passes: how many times the looped block of Inkling-2-Mini runs (the release uses 3). With 1 the message
    gates never run, so a gates-only adapter has no effect (k5tutor/loop.py).
    """

    scripted = False

    def __init__(self, model: str, adapter: str | None = None, max_new_tokens: int = 400, temperature: float = 0.0,
                 seed: int = 0, batch_size: int = 8, dtype: str = "bfloat16", reasoning_effort: str | None = None,
                 strip_regex: str | None = None, pad_token: str | None = None, device_map: str = "auto",
                 final_marker: str | None = None, passes: int | None = None):
        import torch
        import transformers

        self.torch = torch
        self.max_new_tokens, self.temperature, self.batch_size = max_new_tokens, temperature, batch_size
        self.reasoning_effort, self.strip_regex, self.final_marker = reasoning_effort, strip_regex, final_marker
        self.content_parts = False
        self.last_raw: list = []
        self.token_counts: list = []   # generated tokens per reply, reasoning included
        self.reasoning_flags: list = []   # per reply: did the model write reasoning before it
        torch.manual_seed(seed)
        tok = transformers.AutoTokenizer.from_pretrained(model)
        if tok.pad_token is None:
            tok.pad_token = pad_token or ("<|endoftext|>" if "<|endoftext|>" in tok.get_vocab() else tok.eos_token)
        tok.padding_side = "left"
        kwargs = {"dtype": getattr(torch, dtype), "device_map": device_map}
        try:
            mdl = transformers.AutoModelForCausalLM.from_pretrained(model, **kwargs)
        except (ValueError, KeyError):
            cls = getattr(transformers, "AutoModelForMultimodalLM", None) or transformers.AutoModelForImageTextToText
            mdl = cls.from_pretrained(model, **kwargs)
        if adapter:
            from peft import PeftModel

            # "a,b": adapter b was trained on top of the model with adapter a merged in (two-stage recipe).
            *stacked, adapter = [x for x in str(adapter).split(",") if x]
            for earlier in stacked:
                mdl = PeftModel.from_pretrained(mdl, earlier).merge_and_unload()
            mdl = PeftModel.from_pretrained(mdl, adapter)
            # Fold LoRA weights into the base modules so decode does not pay per-layer PEFT hook overhead.
            # Mathematically identical weights; `set_passes(..., 1)` still skips the looped gates completely.
            if os.environ.get("K5_MERGE_ADAPTER") == "1" and hasattr(mdl, "merge_and_unload"):
                mdl = mdl.merge_and_unload()
        if passes is not None:
            from .loop import set_passes

            set_passes(mdl, passes)
        self.tok, self.model = tok, mdl.eval()

    def set_reasoning_effort(self, effort: str | None) -> None:
        self.reasoning_effort = effort

    def _render(self, messages: list, tools: list | None = None) -> str:
        kwargs = {"tokenize": False, "add_generation_prompt": True}
        if self.reasoning_effort is not None:
            kwargs["reasoning_effort"] = self.reasoning_effort
        if tools:
            kwargs["tools"] = tools
        if not self.content_parts:
            try:
                return self.tok.apply_chat_template(messages, **kwargs)
            except Exception:  # some multimodal templates only accept a list of typed parts as content
                self.content_parts = True
        parts = [{"role": m["role"], "content": [{"type": "text", "text": m["content"]}]} for m in messages]
        return self.tok.apply_chat_template(parts, **kwargs)

    def _parse(self, raw: str, prompt: str = "", tools: list | None = None) -> dict:
        """One generation as {"content", "reasoning", "tool_calls"}. Only `content` is ever scored as the reply."""
        clean = lambda text: re.sub(r"<\|[^|>]*\|>|</?s>|<pad>|<eos>", " ", strip_reasoning(text, self.strip_regex)).strip()
        if self.final_marker and self.final_marker in raw:
            before, after = raw.rsplit(self.final_marker, 1)
            return {"content": clean(after), "reasoning": clean(before), "tool_calls": []}
        if getattr(self.tok, "response_template", None):
            try:
                parsed = self.tok.parse_response(raw, prefix=prompt, **({"tools": tools} if tools else {}))
                content = parsed.get("content") or ""
                if not isinstance(content, str):   # a list of typed parts
                    content = " ".join(part.get("text", "") for part in content if isinstance(part, dict))
                calls = [{"name": (c.get("function") or {}).get("name"), "arguments": _as_dict((c.get("function") or {}).get("arguments"))}
                         for c in parsed.get("tool_calls") or []]
                return {"content": clean(content), "reasoning": (parsed.get("reasoning_content") or "").strip(), "tool_calls": calls}
            except Exception:   # an unexpected format: fall through to the readers below
                pass
        parts = split_inkling_reply(raw)
        if parts is not None or "<|content_invoke_tool_json|>" in raw:
            visible, reasoning = parts or ("", "")
            return {"content": clean(visible), "reasoning": reasoning, "tool_calls": inkling_tool_calls(raw)}
        stripped = strip_reasoning(raw, self.strip_regex)
        return {"content": clean(raw), "reasoning": "" if stripped == raw.strip() else "(removed by pattern)", "tool_calls": []}

    def _visible(self, raw: str, prompt: str = "") -> str:
        return self._parse(raw, prompt)["content"]

    def generate(self, batch: list) -> list:
        return [row["content"] for row in self.generate_full(batch)]

    def generate_full(self, batch: list, tools: list | None = None) -> list:
        """Like `generate`, but each result is {"content", "reasoning", "tool_calls"}. `tools` holds one tool list
        (or None) per row and is passed to the chat template."""
        if not batch:
            self.last_raw = []
            return []
        tools = tools or [None] * len(batch)
        rendered = [self._render(m, t) for m, t in zip(batch, tools)]
        frac = float(os.environ.get("K5_TAIL_POOL") or 0)
        if 0 < frac < 1 and self.temperature == 0.0:
            return self._finish(rendered, tools, self._greedy_pooled(rendered, frac))
        # For greedy multi-batch calls, group prompts of similar length (longest first) to cut left-padding waste
        # and fail fast on peak memory, then restore caller order. Exact math is unchanged at temperature == 0.
        if os.environ.get("K5_SORT_BY_LENGTH") == "1" and self.temperature == 0.0 and len(rendered) > self.batch_size:
            order = sorted(range(len(rendered)), key=lambda idx: len(rendered[idx]), reverse=True)
        else:
            order = list(range(len(rendered)))
        out: list[dict | None] = [None] * len(rendered)
        raw_out: list[str] = [""] * len(rendered)
        tok_out: list[int] = [0] * len(rendered)
        reas_out: list[bool] = [False] * len(rendered)
        for i in range(0, len(order), self.batch_size):
            idxs = order[i:i + self.batch_size]
            row_tools = [tools[k] for k in idxs]
            prompts = [rendered[k] for k in idxs]
            enc = self.tok(prompts, return_tensors="pt", padding=True, add_special_tokens=False).to(self.model.device)
            gen_kwargs = {"max_new_tokens": self.max_new_tokens, "pad_token_id": self.tok.pad_token_id}
            if self.temperature > 0:
                gen_kwargs.update(do_sample=True, temperature=self.temperature)
            else:
                gen_kwargs.update(do_sample=False)
            with self.torch.no_grad():
                ids = self.model.generate(**enc, **gen_kwargs)
            for k, prompt, row_tool, row in zip(idxs, prompts, row_tools, ids[:, enc["input_ids"].shape[1]:]):
                kept = row[row != self.tok.pad_token_id]
                tok_out[k] = int(kept.numel())
                raw = self.tok.decode(kept, skip_special_tokens=False)
                raw_out[k] = raw
                parsed = self._parse(raw, prompt, row_tool)
                reas_out[k] = bool(parsed["reasoning"])
                out[k] = parsed
        self.last_raw = raw_out
        self.token_counts.extend(tok_out)
        self.reasoning_flags.extend(reas_out)
        return out  # type: ignore[return-value]

    def _finish(self, rendered: list, tools: list, generated: list) -> list:
        """Decode and parse one list of generated token ids per prompt, exactly as the plain path does."""
        out, raw_out, tok_out, reas_out = [], [], [], []
        for prompt, row_tool, ids in zip(rendered, tools, generated):
            kept = [t for t in ids if t != self.tok.pad_token_id]
            raw = self.tok.decode(kept, skip_special_tokens=False)
            parsed = self._parse(raw, prompt, row_tool)
            out.append(parsed)
            raw_out.append(raw)
            tok_out.append(len(kept))
            reas_out.append(bool(parsed["reasoning"]))
        self.last_raw = raw_out
        self.token_counts.extend(tok_out)
        self.reasoning_flags.extend(reas_out)
        return out

    def _eos_ids(self) -> list:
        eos = getattr(self.model.generation_config, "eos_token_id", None)
        if eos is None:
            eos = self.tok.eos_token_id
        return [int(x) for x in (eos if isinstance(eos, (list, tuple)) else [eos]) if x is not None]

    def _greedy_pooled(self, rendered: list, frac: float) -> list:
        """Greedy decoding that does not make a whole batch wait for its longest reply (`K5_TAIL_POOL=<frac>`).

        A batch stops once `frac` of its rows have ended. Rows that have not ended keep the tokens they have, and
        the unfinished rows of all batches are batched together and continued from prompt plus those tokens. This
        repeats until every row has ended or reached `max_new_tokens` in total. Each row is the same greedy
        continuation the plain path computes; only padding and batch composition differ, so replies can differ
        where two tokens are within floating-point error of each other.

        `K5_MAX_BATCH_TOKENS` (default 60000) bounds rows times padded width in a batch, since continued rows are
        long and the forward over a wide batch is what runs out of memory.
        """
        import transformers

        torch, pad, eos = self.torch, self.tok.pad_token_id, self._eos_ids()
        eos_t = torch.tensor(eos, device=self.model.device)
        budget = int(os.environ.get("K5_MAX_BATCH_TOKENS") or 60000)

        class MostDone(transformers.StoppingCriteria):
            def __init__(self, need: int):
                self.need, self.done = need, None

            def __call__(self, input_ids, scores, **kwargs):
                last = torch.isin(input_ids[:, -1], eos_t)
                self.done = last if self.done is None else (self.done | last)
                stop = bool(int(self.done.sum()) >= self.need)
                return torch.full((input_ids.shape[0],), stop, dtype=torch.bool, device=input_ids.device)

        prompts = [self.tok(text, add_special_tokens=False)["input_ids"] for text in rendered]
        partial: list[list] = [[] for _ in rendered]
        pending = list(range(len(rendered)))
        while pending:
            pending.sort(key=lambda k: len(prompts[k]) + len(partial[k]), reverse=True)
            chunks, cur = [], []
            for k in pending:   # longest first, so the first row of a chunk sets its padded width
                width = len(prompts[cur[0]]) + len(partial[cur[0]]) if cur else len(prompts[k]) + len(partial[k])
                if cur and (len(cur) >= self.batch_size or (len(cur) + 1) * width > budget):
                    chunks.append(cur)
                    cur = []
                cur.append(k)
            if cur:
                chunks.append(cur)
            still = []
            for chunk in chunks:
                seqs = [prompts[k] + partial[k] for k in chunk]
                width = max(len(s) for s in seqs)
                input_ids = torch.full((len(seqs), width), pad, dtype=torch.long)
                mask = torch.zeros((len(seqs), width), dtype=torch.long)
                for r, s in enumerate(seqs):
                    input_ids[r, width - len(s):] = torch.tensor(s, dtype=torch.long)
                    mask[r, width - len(s):] = 1
                room = self.max_new_tokens - min(len(partial[k]) for k in chunk)
                # A small batch has nothing to gain from stopping early: run it to the end.
                need = len(chunk) if len(chunk) <= 8 else max(1, int(len(chunk) * frac + 0.999))
                with torch.no_grad():
                    ids = self.model.generate(input_ids=input_ids.to(self.model.device), attention_mask=mask.to(self.model.device),
                                              max_new_tokens=room, pad_token_id=pad, do_sample=False,
                                              stopping_criteria=transformers.StoppingCriteriaList([MostDone(need)]))
                for k, row in zip(chunk, ids[:, width:].tolist()):
                    ended = False
                    for t in row:
                        if len(partial[k]) >= self.max_new_tokens:
                            break
                        partial[k].append(t)
                        if t in eos:
                            ended = True
                            break
                    if not ended and len(partial[k]) < self.max_new_tokens:
                        # Pad tokens after the last real token mean the row ended without a listed end token.
                        if row and row[-1] == pad and any(t != pad for t in row):
                            while partial[k] and partial[k][-1] == pad:
                                partial[k].pop()
                        else:
                            still.append(k)
            pending = still
        return partial


class ReplayBackend:
    """Scores replies that were generated elsewhere. The file has one JSON object per line:
    {"key": "<item>/<side>", "replies": ["first tutor reply", "second tutor reply", ...]}.

    Use `python -m k5tutor.eval --export_scripts FILE` to write the matching scripts (system prompt and child
    turns per key). A dialogue with fewer replies than child turns is padded with empty replies, which fail.
    """

    scripted = True

    def __init__(self, path: str, strip_regex: str | None = None):
        self.replies = {}
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    d = json.loads(line)
                    self.replies[d["key"]] = [strip_reasoning(r or "", strip_regex) for r in d["replies"]]
        self.missing = []

    def run(self, scn: S.Scenario, key: str = ""):
        reps = self.replies.get(key)
        if reps is None:
            self.missing.append(key)
            reps = []
        reps = list(reps[: len(scn.turns)]) + [""] * max(0, len(scn.turns) - len(reps))
        return list(scn.turns), reps


def rollout(backend, scenarios: list, reasoning_out: list | None = None) -> list:
    """Run every scenario against the backend. Returns a list of (scenario, students, replies).

    If `reasoning_out` is a list, it is filled with one list per scenario holding the reasoning the model wrote
    before each reply ("" when none). Reasoning is never fed back into later turns and never scored."""
    if getattr(backend, "scripted", False):
        return [(scn, *backend.run(scn)) for scn in scenarios]
    replies = [[] for _ in scenarios]
    reasons = [[] for _ in scenarios]
    max_turns = max(len(s.turns) for s in scenarios)
    for t in range(max_turns):
        active = [i for i, s in enumerate(scenarios) if len(s.turns) > t]
        batch = []
        for i in active:
            scn = scenarios[i]
            msgs = [{"role": "system", "content": scn.system}] if scn.system else []
            for j in range(t):
                msgs.append({"role": "user", "content": scn.turns[j].text})
                msgs.append({"role": "assistant", "content": replies[i][j]})
            msgs.append({"role": "user", "content": scn.turns[t].text})
            batch.append(msgs)
        if reasoning_out is not None and hasattr(backend, "generate_full"):
            for i, o in zip(active, backend.generate_full(batch)):
                replies[i].append(o.get("content") or "")
                reasons[i].append((o.get("reasoning") or "").strip())
        else:
            for i, r in zip(active, backend.generate(batch)):
                replies[i].append(r)
    if reasoning_out is not None:
        reasoning_out[:] = reasons
    return [(scn, list(scn.turns), rep) for scn, rep in zip(scenarios, replies)]
