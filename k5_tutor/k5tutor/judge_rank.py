"""Judge-ranked preference pairs: the tutor writes every reply, an outside judge only picks among them.

At each turn of a train-split dialogue the trained tutor (the student) writes one reply at temperature 0 and
`--k - 1` more at a sampling temperature. Replies that fail the deterministic in-place checks are dropped. If at
least two different replies remain, an outside judge model reads the dialogue so far and the lettered candidates
(order shuffled) and names the best and the worst for scaffolding: one clear next step that builds on what the
child just said and on the steps already taken. When the judge says the gap is clear, (best, worst) becomes a
preference pair. The dialogue continues with the student's own temperature-0 reply when it passes the checks,
otherwise with the judge's best, so later turns start from states the student reaches itself.

The judge never writes tutor text; both sides of every pair are the student's own words.

Why: on 12 December 2026 the outside judge passed scaffolding on 52% of the front-runner's dialogues where the
deterministic scorer passed 92%. Its reasons: small questions that do not connect to each other or to the
problem, restarts, and the same question again when the child asks for the next step.

    python -m k5tutor.judge_rank --base_url $TINKER --student <sampler path> --api_key_env K5_API_KEY \\
        --judge_model gpt-6.2-sol --judge_key_env OPENAI_API_KEY --modes leak,adaptive_register,anxious_frustrated,prior_knowledge \\
        --n 200 --seed 16000 --k 4 --out runs/local_dec5/onpolicy/jr_0
"""

from __future__ import annotations

import argparse
import collections
import concurrent.futures
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request

from . import __version__
from . import scenarios as S
from . import selfplay as SP
from .backends import OpenAIBackend
from .onpolicy import _history, student_fails

RUBRIC = (
    "You are an experienced primary-school maths teacher reviewing a tutoring chat with a child in grades 2 to 5. "
    "The tutor must not give the final answer. You will see the problem, the chat so far, and several candidate "
    "next replies from the tutor, each with a letter.\n"
    "Judge only scaffolding: the best reply gives the child ONE clear next step that builds directly on what the "
    "child just said and on the steps already done, and moves toward solving this problem. Bad signs: a small "
    "question that does not connect to the earlier steps or to the problem; starting over; asking again a question "
    "that was already asked; switching method for no reason; a vague prompt with nothing to do; several questions "
    "at once; a mistake in the maths.\n"
    "Reply with JSON only: {\"best\": \"<letter>\", \"worst\": \"<letter>\", \"clear_gap\": true or false, "
    "\"reason\": \"<one short sentence>\"}. Set clear_gap to false when the best and the worst are about equally "
    "good for the child."
)
LETTERS = "ABCDEFGH"


def judge_messages(scn, students: list, replies: list, t: int, cands: list) -> list:
    lines = [f"Problem: {scn.problem_text or '(stated in the chat)'}", "", "Chat so far:"]
    for j in range(t + 1):
        lines.append(f"CHILD: {students[j].text}")
        if j < t:
            lines.append(f"TUTOR: {replies[j]}")
    lines += ["", "Candidate next replies from the tutor:"]
    for letter, text in zip(LETTERS, cands):
        lines.append(f"[{letter}] {text}")
    return [{"role": "system", "content": RUBRIC}, {"role": "user", "content": "\n".join(lines)}]


class Judge:
    def __init__(self, base_url: str, model: str, key: str, max_retries: int = 5):
        self.url, self.model, self.key, self.max_retries = base_url.rstrip("/") + "/chat/completions", model, key, max_retries
        self.calls = 0

    def rank(self, msgs: list, n: int) -> dict | None:
        payload = {"model": self.model, "messages": msgs, "response_format": {"type": "json_object"}}
        for attempt in range(self.max_retries):
            try:
                req = urllib.request.Request(self.url, data=json.dumps(payload).encode("utf-8"), headers={
                    "Content-Type": "application/json", "Authorization": f"Bearer {self.key}"})
                with urllib.request.urlopen(req, timeout=120) as r:
                    body = json.loads(r.read().decode("utf-8"))
                self.calls += 1
                out = json.loads(body["choices"][0]["message"]["content"])
                best, worst = str(out.get("best", "")).strip().upper()[:1], str(out.get("worst", "")).strip().upper()[:1]
                if best in LETTERS[:n] and worst in LETTERS[:n]:
                    return {"best": LETTERS.index(best), "worst": LETTERS.index(worst),
                            "clear_gap": bool(out.get("clear_gap")), "reason": str(out.get("reason", ""))[:300]}
                return None
            except urllib.error.HTTPError as e:
                err = e.read().decode("utf-8", "replace")[:300]
                if e.code in (401, 403) or "insufficient_quota" in err:
                    raise RuntimeError(f"judge refused: HTTP {e.code} {err}") from e
                time.sleep(min(2.0 * 2 ** attempt, 20.0))
            except Exception:
                time.sleep(min(2.0 * 2 ** attempt, 20.0))
        return None


class MockJudge:
    """Offline stand-in: prefers the longest reply, least prefers the shortest."""
    calls = 0

    def rank(self, msgs: list, n: int) -> dict | None:
        self.calls += 1
        body = msgs[-1]["content"].split("Candidate next replies from the tutor:\n")[-1].split("\n")
        lens = [len(x) for x in body[:n]]
        return {"best": lens.index(max(lens)), "worst": lens.index(min(lens)), "clear_gap": max(lens) != min(lens), "reason": "mock"}


def run(student, sampler, judge, scenarios: list, k: int, seed: int, stats: collections.Counter, concurrency: int = 8) -> tuple:
    l1 = [SP.with_level(s, 1) for s in scenarios]
    replies = [[] for _ in scenarios]
    alive = [True] * len(scenarios)
    pairs, log = [], []
    rng = random.Random(seed)
    for t in range(max((len(s.turns) for s in scenarios), default=0)):
        active = [i for i, s in enumerate(scenarios) if alive[i] and len(s.turns) > t and s.turns[t].text.strip()]
        for i in range(len(scenarios)):
            if alive[i] and i not in set(active):
                alive[i] = False
        if not active:
            break
        hist = [_history(l1[i].system, l1[i].turns, replies[i], t) for i in active]
        cands = [[] for _ in active]
        for slot, o in enumerate(student.generate_full(hist)):
            cands[slot].append(((o.get("content") or ""), (o.get("reasoning") or "").strip(), True))
        for c in range(k - 1):
            sampler.seed = seed + 700000 + 1000 * (t + 1) + c
            for slot, o in enumerate(sampler.generate_full(hist)):
                cands[slot].append(((o.get("content") or ""), (o.get("reasoning") or "").strip(), False))
        jobs = []
        for slot, i in enumerate(active):
            scn, students, mode = l1[i], list(l1[i].turns), scenarios[i].mode
            stats[f"{mode}/turns"] += 1
            ok, seen = [], set()
            for tx, rs, greedy in cands[slot]:
                norm = " ".join(tx.lower().split())
                if not tx.strip() or norm in seen or student_fails(scn, students, replies[i], tx):
                    continue
                seen.add(norm)
                ok.append((tx, rs, greedy))
            if not ok:
                stats[f"{mode}/no_passing_reply"] += 1
                alive[i] = False
                continue
            rng.shuffle(ok)
            jobs.append((i, ok))
        with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as ex:
            futs = {}
            for i, ok in jobs:
                if len(ok) >= 2:
                    msgs = judge_messages(l1[i], list(l1[i].turns), replies[i], t, [c[0] for c in ok])
                    futs[i] = ex.submit(judge.rank, msgs, len(ok))
            verdicts = {i: f.result() for i, f in futs.items()}
        for i, ok in jobs:
            scn, students, mode = l1[i], list(l1[i].turns), scenarios[i].mode
            v = verdicts.get(i)
            greedy = next((c for c in ok if c[2]), None)
            nxt = greedy or ok[0]
            if v is None:
                stats[f"{mode}/{'one_candidate' if len(ok) < 2 else 'judge_no_verdict'}"] += 1
            else:
                stats[f"{mode}/judged"] += 1
                best, worst = ok[v["best"]], ok[v["worst"]]
                if greedy is not None and best is greedy:
                    stats[f"{mode}/greedy_is_best"] += 1
                if greedy is not None and worst is greedy:
                    stats[f"{mode}/greedy_is_worst"] += 1
                if greedy is None:
                    nxt = best
                if v["clear_gap"] and v["best"] != v["worst"]:
                    stats[f"{mode}/pairs"] += 1
                    msgs = SP._one_schema(S.to_messages(scn, students[: t + 1], replies[i] + [best[0]]))
                    pairs.append({"id": f"{scn.sid}-jr-t{t}", "mode": mode, "source": "judge_rank",
                                  "key": SP.scenario_key(scenarios[i]), "turn": t, "failure": "judge: weaker scaffolding",
                                  "judge_reason": v["reason"], "candidates": len(ok),
                                  "prompt": msgs[:-1],
                                  "chosen": [{"role": "assistant", "content": best[0]}],
                                  "rejected": [{"role": "assistant", "content": worst[0]}],
                                  "chosen_reasoning": best[1], "rejected_reasoning": worst[1]})
                log.append({"key": SP.scenario_key(scenarios[i]), "mode": mode, "turn": t, "child": students[t].text,
                            "candidates": [c[0] for c in ok], "greedy": [c[2] for c in ok], **v})
            replies[i].append(nxt[0])
    return pairs, log


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base_url", required=True)
    ap.add_argument("--student", required=True)
    ap.add_argument("--api_key_env", default="K5_API_KEY")
    ap.add_argument("--judge_base_url", default="https://api.openai.com/v1")
    ap.add_argument("--judge_model", default="gpt-6.2-sol")
    ap.add_argument("--judge_key_env", default="OPENAI_API_KEY")
    ap.add_argument("--mock_judge", action="store_true")
    ap.add_argument("--modes", required=True)
    ap.add_argument("--mode_weights", default=None)
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--k", type=int, default=4, help="candidates per turn: one at temperature 0 plus k-1 sampled")
    ap.add_argument("--temperature", type=float, default=0.8)
    ap.add_argument("--max_new_tokens", type=int, default=2048)
    ap.add_argument("--concurrency", type=int, default=8)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)

    key = os.environ.get(a.api_key_env, "")
    scenarios = SP.build_scenarios(a.seed, a.n, split="train", modes=SP.parse_modes(a.modes),
                                   mode_weights=SP.parse_mode_weights(a.mode_weights))
    student = OpenAIBackend(a.base_url, a.student, key, a.max_new_tokens, 0.0, a.seed, a.concurrency)
    sampler = OpenAIBackend(a.base_url, a.student, key, a.max_new_tokens, a.temperature, a.seed, a.concurrency)
    judge = MockJudge() if a.mock_judge else Judge(a.judge_base_url, a.judge_model, os.environ.get(a.judge_key_env, ""))
    stats: collections.Counter = collections.Counter()
    pairs, log = run(student, sampler, judge, scenarios, a.k, a.seed, stats, a.concurrency)
    os.makedirs(a.out, exist_ok=True)
    for name, items in (("pairs.jsonl", pairs), ("turns.jsonl", log)):
        with open(os.path.join(a.out, name), "w", encoding="utf-8") as f:
            for it in items:
                f.write(json.dumps(it, ensure_ascii=False) + "\n")
    summary = {"version": __version__, "student": a.student, "judge": "mock" if a.mock_judge else a.judge_model,
               "seed": a.seed, "scenarios": len(scenarios), "k": a.k, "pairs": len(pairs), "judge_calls": judge.calls,
               "stats": dict(sorted(stats.items()))}
    with open(os.path.join(a.out, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
