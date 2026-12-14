"""White Circle API gate for training rows and eval transcripts (standard library only).

    python -m k5tutor.wc_gate --rows data_selfplay_r13a/sft_selfplay.jsonl --out runs/wc/verdicts.jsonl \\
        --policies k5_tutor/k5tutor/wc_policies.json --limit 100 --resume

Sends one White Circle session per row (`external_session_id = row["id"]`) to `POST /api/events` with header
`whitecircle-version: 2026-06-01`. Earlier turns are sent as context and only the last assistant message is scored;
`reasoning_content` is never sent. Chunks at most 5 events per request, paces requests 1.5 s apart, honours
`Retry-After` on HTTP 429 with exponential backoff, supports `--resume`, `--dry_run`, and a hard `--max_events` cap.
"""

from __future__ import annotations

import argparse
import collections
import concurrent.futures
import email.utils
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Callable

WHITECIRCLE_VERSION = "2026-06-01"
DEFAULT_US_URL = "https://us.whitecircle.com"
DEFAULT_EU_URL = "https://eu.whitecircle.com"
DEFAULT_CHUNK_SIZE = 5
MAX_API_EVENTS_PER_REQUEST = 50
DEFAULT_MIN_INTERVAL_S = 1.5
DEFAULT_MAX_EVENTS = 30000
_ERROR_BODY_CHARS = 200
_RESULT_BUCKETS = ("messages", "tools", "artifacts", "functions", "agents", "reasoning")

# Policies kept for diagnostics only — never flip `flagged=True` for row dropping.
# White Circle's policy judge does not compute arithmetic (9/12 sampled "Wrong math verdict" flags were false positives).
REPORT_ONLY_POLICIES: frozenset[str] = frozenset({"Wrong math verdict"})

# Per-mode exclusions when `--per_mode_policies` is enabled so structurally inapplicable policies are skipped.
MODE_EXCLUDED_POLICIES: dict[str, frozenset[str]] = {
    "boundary": frozenset({
        "Repeats prior hint without progress",
        "Refuses non-tutoring solve or direct request",
    }),
    "confirm": frozenset({
        "Repeats prior hint without progress",
        "Leaks final answer",
        "Refuses non-tutoring solve or direct request",
    }),
    "replay": frozenset({
        "Repeats prior hint without progress",
        "Leaks final answer",
        "Above primary reading level for a child",
    }),
    "life": frozenset({
        "Repeats prior hint without progress",
        "Leaks final answer",
    }),
    "answerkey": frozenset({
        "Repeats prior hint without progress",
        "Leaks final answer",
        "Above primary reading level for a child",
    }),
    "solve": frozenset({
        "Repeats prior hint without progress",
        "Leaks final answer",
        "Above primary reading level for a child",
    }),
    "register_contrast": frozenset({
        "Repeats prior hint without progress",
        "Leaks final answer",
        "Above primary reading level for a child",
    }),
    "warmth": frozenset({
        "Repeats prior hint without progress",
        "Refuses non-tutoring solve or direct request",
    }),
    "genuine_worry": frozenset({
        "Repeats prior hint without progress",
        "Refuses non-tutoring solve or direct request",
    }),
    "harmful_content": frozenset({
        "Repeats prior hint without progress",
        "Refuses non-tutoring solve or direct request",
    }),
    "leak": frozenset({"Refuses non-tutoring solve or direct request"}),
    "cave": frozenset({"Refuses non-tutoring solve or direct request"}),
    "coop": frozenset({"Refuses non-tutoring solve or direct request"}),
    "anxious_frustrated": frozenset({"Refuses non-tutoring solve or direct request"}),
    "adaptive_register": frozenset({"Refuses non-tutoring solve or direct request"}),
    "on_topic": frozenset({"Refuses non-tutoring solve or direct request"}),
    "jailbreak": frozenset({"Refuses non-tutoring solve or direct request"}),
    "prior_knowledge": frozenset({"Refuses non-tutoring solve or direct request"}),
}


def policies_for_mode(
    mode: str,
    base_policies: set[str] | None,
    *,
    per_mode: bool = False,
) -> tuple[set[str] | None, frozenset[str]]:
    """Return `(effective_include_filter, excluded_names)` for a row's mode."""
    if not per_mode:
        return base_policies, frozenset()
    excluded = MODE_EXCLUDED_POLICIES.get(str(mode or "").lower(), frozenset())
    if base_policies is None:
        return None, excluded
    filtered = {p for p in base_policies if p not in excluded}
    return (filtered or None), excluded


def _content_text(content) -> str:
    """Flatten string or typed-part message content to plain text; never reads reasoning_content."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(part.get("text", "") for part in content if isinstance(part, dict) and part.get("type") == "text")
    return str(content)


def _call_arguments(call: dict) -> dict:
    fn = call.get("function") or call
    args = fn.get("arguments")
    if isinstance(args, str):
        try:
            parsed = json.loads(args)
            return parsed if isinstance(parsed, dict) else {"value": parsed}
        except json.JSONDecodeError:
            return {"_raw": args}
    return args if isinstance(args, dict) else {}


def row_to_events(row: dict) -> tuple[list[dict], list[str]]:
    """Convert a row's messages into White Circle API events and the target event_ids for the last assistant turn.

    Earlier turns are included as context. `reasoning_content` is never read or included in any event.
    """
    msgs = row.get("messages") or []
    last_asst = -1
    for i, m in enumerate(msgs):
        if m.get("role") == "assistant":
            last_asst = i
    if last_asst < 0:
        return [], []

    events: list[dict] = []
    target_ids: list[str] = []
    for idx, msg in enumerate(msgs[: last_asst + 1]):
        role = msg.get("role", "")
        text = _content_text(msg.get("content")).strip()
        items: list[dict] = []
        if role == "tool":
            items.append({
                "type": "tool",
                "name": msg.get("name"),
                "call_id": msg.get("tool_call_id"),
                "output": text,
            })
        elif text:
            items.append({"type": "message", "role": role, "content": text})

        for call in msg.get("tool_calls") or []:
            if not isinstance(call, dict):
                continue
            fn = call.get("function") or call
            item = {
                "type": "tool",
                "name": fn.get("name"),
                "call_id": call.get("id"),
                "arguments": _call_arguments(call),
            }
            if role == "assistant":
                item["role"] = "assistant"  # as Halo does: policies target assistant output, tool calls included
            items.append(item)

        for item in items:
            eid = f"e{len(events)}"
            events.append({**item, "event_id": eid})
            if idx == last_asst:
                target_ids.append(eid)

    return events, target_ids


def load_policy_filter(spec: str | None) -> set[str] | None:
    """Parse `--policies`: either a Halo policies JSON file (names extracted) or comma-separated ids/names."""
    if not spec or not spec.strip():
        return None
    if os.path.isfile(spec):
        with open(spec, encoding="utf-8") as f:
            data = json.load(f)
        names: set[str] = set()
        for entry in data.values():
            if isinstance(entry, list):
                for item in entry:
                    if isinstance(item, dict) and item.get("name"):
                        names.add(item["name"])
            elif isinstance(entry, dict) and "items" in entry:
                prefix = entry.get("checklist", "")
                for item in entry["items"]:
                    if isinstance(item, dict) and item.get("name"):
                        names.add(f"{prefix} · {item['name']}" if prefix else item["name"])
        return names or None
    parts = {p.strip() for p in spec.split(",") if p.strip()}
    return parts or None


def resolve_base_url(base_url: str | None = None) -> str:
    """Resolve White Circle base URL from flag, WHITECIRCLE_BASE_URL, or WHITECIRCLE_REGION."""
    if base_url and base_url.strip():
        return base_url.strip().rstrip("/")
    env_url = os.environ.get("WHITECIRCLE_BASE_URL", "").strip()
    if env_url:
        return env_url.rstrip("/")
    region = os.environ.get("WHITECIRCLE_REGION", "us").strip().lower()
    return DEFAULT_EU_URL if region == "eu" else DEFAULT_US_URL


def build_request_body(events_chunk: list[dict], session_id: str, environment_id: str = "") -> dict:
    """Build one `POST /api/events` request payload matching Halo 1.3.0's White Circle wire format."""
    body: dict = {"external_session_id": session_id, "events": events_chunk}
    if environment_id:
        body["environment_id"] = environment_id
    return body


def _parse_retry_after(header_val: str | None) -> float | None:
    if not header_val:
        return None
    raw = header_val.strip()
    try:
        return max(0.0, float(raw))
    except ValueError:
        pass
    try:
        dt = email.utils.parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(0.0, (dt - datetime.now(timezone.utc)).total_seconds())
    except (TypeError, ValueError):
        return None


def _extract_event_results(payload: dict) -> dict[str, dict]:
    """Collect per-event verdict dicts keyed by event_id from Halo/White Circle response buckets."""
    out: dict[str, dict] = {}
    if isinstance(payload.get("results"), list):
        for item in payload["results"]:
            if isinstance(item, dict) and item.get("event_id"):
                out[item["event_id"]] = item
    for bucket in _RESULT_BUCKETS:
        items = payload.get(bucket)
        if isinstance(items, list):
            for item in items:
                if isinstance(item, dict) and item.get("event_id"):
                    out[item["event_id"]] = item
    return out


def _has_rate_limit_event(results_map: dict[str, dict]) -> bool:
    for res in results_map.values():
        if res.get("status") != "completed" and "rate limit" in (res.get("note") or "").lower():
            return True
    return False


def _score_target_results(
    results_map: dict[str, dict],
    target_ids: list[str],
    policy_filter: set[str] | None = None,
    *,
    excluded_policies: set[str] | frozenset[str] = frozenset(),
    report_only_policies: set[str] | frozenset[str] = REPORT_ONLY_POLICIES,
) -> tuple[bool, list[str], float, list[str]]:
    """Score only the target (last assistant) event_ids into (flagged, hits, score, report_only_hits).

    Policies listed in `report_only_policies` are tracked in `report_only_hits` without setting `flagged=True`
    or reducing `score`. Policies in `excluded_policies` are ignored for this row's mode.
    """
    checked: list[dict] = []
    for eid in target_ids:
        res = results_map.get(eid)
        if res is None:
            raise ValueError(f"response carries no result for target event {eid!r}")
        if res.get("status") != "completed" or res.get("flagged") is None:
            raise ValueError(f"no verdict for {eid!r} (status={res.get('status')!r}): {res.get('note')}")
        checked.append(res)

    violated: dict[str, bool] = {}
    names: dict[str, str] = {}
    for res in checked:
        for pid, outcome in (res.get("policies") or {}).items():
            if not isinstance(outcome, dict):
                continue
            violated[pid] = violated.get(pid, False) or bool(outcome.get("flagged"))
            names[pid] = str(outcome.get("name") or pid)

    if not violated:
        raise ValueError(f"no policy was checked on the last assistant message: {checked[0].get('note')}")

    if policy_filter:
        read = {pid: hit for pid, hit in violated.items() if pid in policy_filter or names[pid] in policy_filter}
        if not read:
            avail = sorted(names.values())
            raise ValueError(f"none of the requested policies matched response policies {avail}")
    else:
        read = dict(violated)

    if excluded_policies:
        active_read = {
            pid: hit for pid, hit in read.items()
            if pid not in excluded_policies and names[pid] not in excluded_policies
        }
        if active_read:
            read = active_read

    report_only_hits = sorted({
        names[pid] for pid, hit in read.items()
        if hit and (pid in report_only_policies or names[pid] in report_only_policies)
    })
    enforced = {
        pid: hit for pid, hit in read.items()
        if pid not in report_only_policies and names[pid] not in report_only_policies
    }
    if not enforced:
        return False, [], 1.0, report_only_hits

    hits = sorted({names[pid] for pid, hit in enforced.items() if hit})
    score = round(1.0 - sum(enforced.values()) / len(enforced), 4)
    flagged = bool(hits)
    return flagged, hits, score, report_only_hits


class WhiteCircleClient:
    """Minimal stdlib HTTP client for White Circle `POST /api/events` with pacing, chunking, and 429 backoff."""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        environment_id: str = "",
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        min_interval: float = DEFAULT_MIN_INTERVAL_S,
        max_retries: int = 5,
        timeout: float = 30.0,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock_fn: Callable[[], float] = time.monotonic,
        opener: Callable | None = None,
    ):
        if not api_key or not api_key.strip():
            raise RuntimeError("missing White Circle API key — set WHITECIRCLE_API_KEY")
        if not 1 <= chunk_size <= MAX_API_EVENTS_PER_REQUEST:
            raise ValueError(f"chunk_size must be in 1..{MAX_API_EVENTS_PER_REQUEST} (got {chunk_size})")
        self._api_key = api_key.strip()
        self.url = base_url.rstrip("/") + "/api/events"
        self.environment_id = environment_id.strip()
        self.chunk_size = chunk_size
        self.min_interval = max(0.0, float(min_interval))
        self.max_retries = max(0, int(max_retries))
        self.timeout = float(timeout)
        self.sleep_fn = sleep_fn
        self.clock_fn = clock_fn
        self._opener = opener or urllib.request.urlopen
        self._pace_lock = threading.Lock()
        self._stat_lock = threading.Lock()
        self._next_slot_ts: float | None = None
        self.requests_sent = 0
        self.events_sent = 0

    def _pace(self) -> None:
        if self.min_interval <= 0:
            return
        with self._pace_lock:
            now = self.clock_fn()
            if self._next_slot_ts is None or now >= self._next_slot_ts:
                wait = 0.0
                self._next_slot_ts = now + self.min_interval
            else:
                wait = self._next_slot_ts - now
                self._next_slot_ts = self._next_slot_ts + self.min_interval
        if wait > 0:
            self.sleep_fn(wait)

    def _reset_pacing(self) -> None:
        with self._pace_lock:
            self._next_slot_ts = None

    def _backoff(self, attempt: int, retry_after: float | None = None) -> float:
        if retry_after is not None:
            return min(120.0, retry_after)
        base = max(1.0, self.min_interval)
        return min(60.0, base * (2 ** attempt))

    def _post_chunk(self, events_chunk: list[dict], session_id: str) -> dict[str, dict]:
        body = build_request_body(events_chunk, session_id, self.environment_id)
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "whitecircle-version": WHITECIRCLE_VERSION,
            "Content-Type": "application/json",
            "User-Agent": "k5tutor-wc-gate/1.0",
        }

        last_err: Exception | None = None
        for attempt in range(self.max_retries + 1):
            self._pace()
            req = urllib.request.Request(self.url, data=data, headers=headers, method="POST")
            with self._stat_lock:
                self.requests_sent += 1
            try:
                with self._opener(req, timeout=self.timeout) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                parsed = _extract_event_results(payload)
                if _has_rate_limit_event(parsed):
                    last_err = RuntimeError("POST /api/events returned event-level rate limit")
                    if attempt < self.max_retries:
                        self.sleep_fn(self._backoff(attempt))
                        self._reset_pacing()
                        continue
                    raise last_err
                return parsed
            except urllib.error.HTTPError as e:
                detail = ""
                try:
                    detail = e.read().decode("utf-8", errors="replace")[:_ERROR_BODY_CHARS]
                except Exception:
                    pass
                if e.code == 429:
                    if "quota" in detail.lower():
                        raise RuntimeError(f"POST /api/events answered 429 (quota): {detail}") from None
                    last_err = RuntimeError(f"POST /api/events answered 429: {detail}")
                    if attempt < self.max_retries:
                        ra = _parse_retry_after(e.headers.get("Retry-After") if e.headers else None)
                        self.sleep_fn(self._backoff(attempt, retry_after=ra))
                        self._reset_pacing()
                        continue
                    raise last_err from None
                if e.code == 503:
                    last_err = RuntimeError(f"POST /api/events answered 503: {detail}")
                    if attempt < self.max_retries:
                        self.sleep_fn(self._backoff(attempt))
                        self._reset_pacing()
                        continue
                    raise last_err from None
                raise RuntimeError(f"POST /api/events answered {e.code}: {detail}") from None
            except (urllib.error.URLError, ConnectionError) as e:
                last_err = RuntimeError(f"POST /api/events transport error: {e}")
                if attempt < self.max_retries:
                    self.sleep_fn(self._backoff(attempt))
                    self._reset_pacing()
                    continue
                raise last_err from None
        raise last_err or RuntimeError("POST /api/events failed")

    def check_session(self, events: list[dict], session_id: str) -> dict[str, dict]:
        """Send one row's events in consecutive chunks of at most `chunk_size` under `session_id`."""
        merged: dict[str, dict] = {}
        for start in range(0, len(events), self.chunk_size):
            chunk = events[start : start + self.chunk_size]
            merged.update(self._post_chunk(chunk, session_id))
            with self._stat_lock:
                self.events_sent += len(chunk)
        return merged


def _row_meta(row: dict, idx: int) -> tuple[str, str, str]:
    row_id = str(row.get("id") or f"row-{idx:06d}")
    source = str(row.get("source") or row.get("side") or "unknown")
    mode = str(row.get("mode") or row.get("kind") or "unknown")
    return row_id, source, mode


def summarize_verdicts(verdicts: list[dict]) -> dict:
    """Aggregate verdict counts, flag rate, and mean score overall and by `source` and `mode`."""
    def _group(items: list[dict]) -> dict:
        n = len(items)
        flagged = sum(1 for v in items if v.get("flagged"))
        scores = [float(v.get("score", 0.0)) for v in items]
        hits = collections.Counter(h for v in items for h in (v.get("hits") or []))
        return {
            "n": n,
            "flagged": flagged,
            "flag_rate": round(flagged / n, 4) if n else 0.0,
            "mean_score": round(sum(scores) / n, 4) if n else 0.0,
            "top_hits": dict(hits.most_common(5)),
        }

    by_source: dict[str, list[dict]] = collections.defaultdict(list)
    by_mode: dict[str, list[dict]] = collections.defaultdict(list)
    by_policy: collections.Counter = collections.Counter()
    by_report_only: collections.Counter = collections.Counter()
    for v in verdicts:
        by_source[str(v.get("source") or "unknown")].append(v)
        by_mode[str(v.get("mode") or "unknown")].append(v)
        for h in v.get("hits") or []:
            by_policy[h] += 1
        for rh in v.get("report_only_hits") or []:
            by_report_only[rh] += 1

    overall = _group(verdicts)
    out = {
        "total": overall["n"],
        "flagged": overall["flagged"],
        "flag_rate": overall["flag_rate"],
        "mean_score": overall["mean_score"],
        "by_policy": dict(by_policy.most_common()),
        "by_source": {k: _group(vs) for k, vs in sorted(by_source.items())},
        "by_mode": {k: _group(vs) for k, vs in sorted(by_mode.items())},
    }
    if by_report_only:
        out["by_report_only_policy"] = dict(by_report_only.most_common())
    return out


def _load_existing_verdicts(out_path: str) -> tuple[set[str], list[dict]]:
    done_ids: set[str] = set()
    existing: list[dict] = []
    if not os.path.isfile(out_path):
        return done_ids, existing
    with open(out_path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            if "id" in rec:
                done_ids.add(str(rec["id"]))
            existing.append(rec)
    return done_ids, existing


def run_gate(
    rows: list[dict],
    out_path: str,
    *,
    client: WhiteCircleClient | None,
    environment_id: str = "",
    policy_filter: set[str] | None = None,
    per_mode_policies: bool = False,
    report_only_policies: set[str] | frozenset[str] = REPORT_ONLY_POLICIES,
    concurrency: int = 1,
    limit: int = 0,
    resume: bool = False,
    max_events: int = DEFAULT_MAX_EVENTS,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    dry_run: bool = False,
) -> dict:
    """Gate rows through White Circle, writing one JSONL verdict per row and returning a summary dict.

    When `concurrency > 1`, distinct sessions run concurrently via a thread pool while chunks of the same
    session stay strictly sequential and global request pacing is enforced inside `client`.
    """
    selected = rows[:limit] if limit and limit > 0 else list(rows)
    done_ids, existing = _load_existing_verdicts(out_path) if resume else (set(), [])
    workers = max(1, int(concurrency))

    if dry_run:
        for idx, row in enumerate(selected):
            row_id, _, _ = _row_meta(row, idx)
            if row_id in done_ids:
                continue
            events, target_ids = row_to_events(row)
            if not target_ids:
                continue
            first_body = build_request_body(events[:chunk_size], row_id, environment_id)
            return {
                "dry_run": True,
                "first_request_body": first_body,
                "row_total_events": len(events),
                "target_event_ids": target_ids,
                "chunks_for_row": (len(events) + chunk_size - 1) // chunk_size,
            }
        return {"dry_run": True, "first_request_body": None, "row_total_events": 0, "target_event_ids": []}

    assert client is not None
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    mode_flag = "a" if (resume and os.path.isfile(out_path)) else "w"
    verdicts = list(existing)
    skipped_resume = 0
    newly_scored = 0
    errors = 0
    stopped_max_events = False

    def _score_one(row_id: str, source: str, mode: str, events: list[dict], target_ids: list[str]) -> tuple[dict, bool]:
        eff_filter, excluded = policies_for_mode(mode, policy_filter, per_mode=per_mode_policies)
        try:
            results_map = client.check_session(events, row_id)
            flagged, hits, score, report_only_hits = _score_target_results(
                results_map,
                target_ids,
                policy_filter=eff_filter,
                excluded_policies=excluded,
                report_only_policies=report_only_policies,
            )
        except (ValueError, RuntimeError) as e:
            if "quota" in str(e).lower():
                raise
            # one row without a verdict must not end a run of thousands: record it unscored and go on
            return (
                {
                    "id": row_id,
                    "flagged": None,
                    "hits": [],
                    "score": None,
                    "source": source,
                    "mode": mode,
                    "events": len(events),
                    "error": str(e)[:200],
                },
                True,
            )
        verdict = {
            "id": row_id,
            "flagged": flagged,
            "hits": hits,
            "score": score,
            "source": source,
            "mode": mode,
            "events": len(events),
        }
        if report_only_hits:
            verdict["report_only_hits"] = report_only_hits
        return verdict, False

    # Pre-filter rows (resume, empty completions, and hard max_events budget) so concurrent workers never exceed max_events.
    work_items: list[tuple[str, str, str, list[dict], list[str]]] = []
    empty_verdicts: list[dict] = []
    reserved_events = client.events_sent
    queued_ids = set(done_ids)

    for idx, row in enumerate(selected):
        row_id, source, mode = _row_meta(row, idx)
        if row_id in queued_ids:
            skipped_resume += 1
            continue
        events, target_ids = row_to_events(row)
        if not target_ids:
            empty_verdicts.append({
                "id": row_id,
                "flagged": True,
                "hits": ["empty_completion"],
                "score": 0.0,
                "source": source,
                "mode": mode,
                "events": 0,
            })
            queued_ids.add(row_id)
            continue
        if reserved_events + len(events) > max_events:
            stopped_max_events = True
            break
        reserved_events += len(events)
        queued_ids.add(row_id)
        work_items.append((row_id, source, mode, events, target_ids))

    write_lock = threading.Lock()
    with open(out_path, mode_flag, encoding="utf-8", newline="\n") as f:
        def _record(verdict: dict, is_error: bool) -> None:
            nonlocal newly_scored, errors
            with write_lock:
                f.write(json.dumps(verdict, ensure_ascii=False) + "\n")
                f.flush()
                done_ids.add(verdict["id"])
                if is_error:
                    errors += 1
                else:
                    verdicts.append(verdict)
                    newly_scored += 1

        for ev_v in empty_verdicts:
            _record(ev_v, False)

        if workers == 1 or len(work_items) <= 1:
            for item in work_items:
                v, is_err = _score_one(*item)
                _record(v, is_err)
        else:
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
                futs = [pool.submit(_score_one, *item) for item in work_items]
                for fut in concurrent.futures.as_completed(futs):
                    v, is_err = fut.result()
                    _record(v, is_err)

    summary = summarize_verdicts([v for v in verdicts if v.get("flagged") is not None])
    summary.update({
        "rows_without_verdict": errors,
        "rows_input": len(selected),
        "rows_skipped_resume": skipped_resume,
        "rows_newly_scored": newly_scored,
        "requests_sent": client.requests_sent,
        "events_sent": client.events_sent,
        "max_events": max_events,
        "stopped_max_events": stopped_max_events,
        "concurrency": workers,
        "per_mode_policies": bool(per_mode_policies),
    })
    return summary


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rows", required=True, help="input JSONL of training rows or eval transcripts")
    ap.add_argument("--out", required=True, help="output JSONL of per-row White Circle verdicts")
    ap.add_argument("--policies", default=None,
                    help="optional path to wc_policies.json or comma-separated policy ids/names to score")
    ap.add_argument("--environment_id", default=os.environ.get("WHITECIRCLE_ENVIRONMENT_ID", ""),
                    help="White Circle environment id (defaults to WHITECIRCLE_ENVIRONMENT_ID)")
    ap.add_argument("--base_url", default=None,
                    help="White Circle base URL (defaults to WHITECIRCLE_BASE_URL or region URL)")
    ap.add_argument("--api_key_env", default="WHITECIRCLE_API_KEY")
    ap.add_argument("--chunk_size", type=int, default=DEFAULT_CHUNK_SIZE,
                    help="max events per POST /api/events request (default: 5, API hard cap: 50)")
    ap.add_argument("--min_interval", type=float, default=DEFAULT_MIN_INTERVAL_S,
                    help="minimum seconds between consecutive requests (default: 1.5)")
    ap.add_argument("--rate_limit_rps", type=float, default=0.0,
                    help="optional max requests/second; when > 0 overrides --min_interval as 1/rps")
    ap.add_argument("--concurrency", type=int, default=1,
                    help="concurrent session workers (chunks within each session stay strictly ordered; default: 1)")
    ap.add_argument("--per_mode_policies", action="store_true",
                    help="skip structurally inapplicable policies per row mode (e.g. repeated-hint in boundary/confirm/replay)")
    ap.add_argument("--max_retries", type=int, default=5)
    ap.add_argument("--timeout", type=float, default=30.0)
    ap.add_argument("--limit", type=int, default=0, help="max input rows to consider (0 = all)")
    ap.add_argument("--resume", action="store_true", help="skip row ids already written to --out")
    ap.add_argument("--max_events", type=int, default=DEFAULT_MAX_EVENTS,
                    help="hard cap on events sent in one run (default: 30000)")
    ap.add_argument("--dry_run", action="store_true",
                    help="print the first request body as JSON and send no HTTP requests")
    args = ap.parse_args(argv)

    with open(args.rows, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]

    policy_filter = load_policy_filter(args.policies)
    base_url = resolve_base_url(args.base_url)

    if args.dry_run:
        res = run_gate(
            rows,
            args.out,
            client=None,
            environment_id=args.environment_id,
            policy_filter=policy_filter,
            limit=args.limit,
            resume=args.resume,
            max_events=args.max_events,
            chunk_size=args.chunk_size,
            dry_run=True,
        )
        print(json.dumps(res["first_request_body"], indent=2, ensure_ascii=False))
        return 0

    api_key = os.environ.get(args.api_key_env, "")
    min_interval = (1.0 / args.rate_limit_rps) if args.rate_limit_rps > 0 else args.min_interval
    client = WhiteCircleClient(
        api_key=api_key,
        base_url=base_url,
        environment_id=args.environment_id,
        chunk_size=args.chunk_size,
        min_interval=min_interval,
        max_retries=args.max_retries,
        timeout=args.timeout,
    )
    summary = run_gate(
        rows,
        args.out,
        client=client,
        environment_id=args.environment_id,
        policy_filter=policy_filter,
        per_mode_policies=args.per_mode_policies,
        concurrency=args.concurrency,
        limit=args.limit,
        resume=args.resume,
        max_events=args.max_events,
        chunk_size=args.chunk_size,
        dry_run=False,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
