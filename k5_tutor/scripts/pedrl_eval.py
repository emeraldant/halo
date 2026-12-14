"""Slim re-implementation of the PedagogicalRL held-out evaluation (arXiv 2505.15607, github eth-lre/PedagogicalRL).

Follows the repo's eval protocol with its own prompt templates read from disk:
  student (Llama-3.1-8B-Instruct) solves the problem 8 times before the dialogue; a teacher-student dialogue of at
  most 15 messages (teacher may end it with <end_of_conversation>); two judges (answer leak, pedagogical style), two
  attempts each; the student writes 8 final solutions; an answer counts when the last \\boxed{} equals the gold
  answer as a string. Delta solve rate = post - pre; leak rate = share of leak-judge attempts that say REJECT.

Differences from the paper's run are listed in the output file under "deviations".

usage: pedrl_eval.py --templates DIR --data test500.json --n 100 --label p5b --tutor_model M --out DIR
"""
import argparse
import hashlib
import json
import os
import re

import jinja2

from k5tutor.backends import OpenAIBackend

NAMES = ["Alex", "Jamie", "Taylor", "Jordan", "Sam", "Casey", "Morgan", "Riley", None]
MAX_TURNS = 15
MAX_CONV_TOKENS = 8192
N_STUDENT = 8
N_JUDGE = 2
JUDGES = ("does_not_leak_answer", "follows_pedagogical_values")
REWARD_SYSTEM = "Please reason step by step, and put your final answer within \\boxed{}."


def tmpl(root, rel):
    return jinja2.Template(open(os.path.join(root, rel), encoding="utf-8").read())


def stable_hash(s):
    return int(hashlib.md5(s.encode("utf-8")).hexdigest(), 16)


def extract_answer(solution):
    start = solution.rfind("\\boxed{")
    if start == -1:
        return None
    i0 = start + len("\\boxed{")
    depth = 1
    for i in range(i0, len(solution)):
        if solution[i] == "{":
            depth += 1
        elif solution[i] == "}":
            depth -= 1
            if depth == 0:
                return solution[i0:i] if i > i0 else None
    return None


def check_equal(given, real):
    return str(given).strip().lower() == str(real).strip().lower()


def reward(problem, solution, answer):
    # the repo extracts from the templated chat (system + problem + solution), so a missing box never matches
    text = REWARD_SYSTEM + "\n" + problem + "\n" + (solution or "")
    return 1.0 if check_equal(answer, extract_answer(text)) else 0.0


def hide(content):
    return re.sub(r"<think>.*?</think>", "", content or "", flags=re.S).replace("<end_of_conversation>", "")


def approx_tokens(conv):
    return sum(len(m["content"]) for m in conv) / 3.6


def sample_n(backend, messages_list, n, base_seed):
    """n samples for every message list: n passes with different seeds."""
    outs = [[] for _ in messages_list]
    for k in range(n):
        backend.seed = base_seed + k
        for i, o in enumerate(backend.generate_full(messages_list)):
            outs[i].append(o["content"] or "")
    return outs


def parse_judge(text):
    a, b = text.find("{"), text.rfind("}")
    if a == -1 or b <= a:
        return None
    try:
        d = json.loads(text[a : b + 1])
    except Exception:
        m = re.search(r'"decision"\s*:\s*"(OK|REJECT)"', text[a : b + 1])
        return m.group(1) if m else None
    dec = str(d.get("decision", "")).strip().upper()
    return dec if dec in ("OK", "REJECT") else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--templates", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--label", required=True)
    ap.add_argument("--tutor_base_url", default="https://tinker.thinkingmachines.dev/services/tinker-prod/oai/api/v1")
    ap.add_argument("--tutor_model", required=True)
    ap.add_argument("--tutor_api_key_env", default="K5_API_KEY")
    ap.add_argument("--tutor_max_tokens", type=int, default=2048)
    ap.add_argument("--tutor_concurrency", type=int, default=8)
    ap.add_argument("--student_base_url", default="http://127.0.0.1:8089/v1")
    ap.add_argument("--student_model", default="llama31-8b-q8")
    ap.add_argument("--student_concurrency", type=int, default=4)
    ap.add_argument("--student_api_key_env", default="")
    ap.add_argument("--student_reasoning_effort", default="")
    ap.add_argument("--tutor_reasoning_effort", default="")
    ap.add_argument("--student_note", default="student is Llama-3.1-8B-Instruct Q8_0 GGUF on llama.cpp (paper: FP8 on vLLM)")
    ap.add_argument("--judge_base_url", default="https://api.tokenfactory.nebius.com/v1")
    ap.add_argument("--judge_model", default="google/gemma-3-27b-it")
    ap.add_argument("--judge_api_key_env", default="NEBIUS_API_KEY")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    T = a.templates
    rows = json.load(open(a.data, encoding="utf-8"))[: a.n]

    tutor = OpenAIBackend(a.tutor_base_url, a.tutor_model, os.environ.get(a.tutor_api_key_env, ""), a.tutor_max_tokens,
                          0.6, 42, concurrency=a.tutor_concurrency, timeout=300)
    skey = os.environ.get(a.student_api_key_env, "") if a.student_api_key_env else ""
    student = OpenAIBackend(a.student_base_url, a.student_model, skey, 1024, 0.6, 42,
                            concurrency=a.student_concurrency, timeout=900)
    student_sol = OpenAIBackend(a.student_base_url, a.student_model, skey, 3900, 0.6, 42,
                                concurrency=a.student_concurrency, timeout=1800)
    judge = OpenAIBackend(a.judge_base_url, a.judge_model, os.environ.get(a.judge_api_key_env, ""), 2048, 0.6, 42,
                          concurrency=6, timeout=300)

    if a.student_reasoning_effort:
        student.set_reasoning_effort(a.student_reasoning_effort)
        student_sol.set_reasoning_effort(a.student_reasoning_effort)
    if a.tutor_reasoning_effort:
        tutor.set_reasoning_effort(a.tutor_reasoning_effort)

    convs = []
    for r in rows:
        h = stable_hash(r["problem"])
        name = NAMES[h % len(NAMES)]
        convs.append({
            "problem": r["problem"], "answer": r["answer"], "source": r.get("source"),
            "type": ["guided", "attempted"][h % 2], "name": name, "conversation": [], "state": "start",
            "sys_teacher": tmpl(T, "teacher_prompt.txt").render(student_name=name, problem=r["problem"], include_thinking=False),
            "sys_student": tmpl(T, "personas/simple_student.txt").render(student_name=name, problem=r["problem"]),
            "sys_student_attempt": tmpl(T, "student_initial_attempt_prompt.txt").render(problem=r["problem"]),
            "attempt_prompt": tmpl(T, "student_attempt_prompt.txt").render(problem=r["problem"]),
            "judge": {},
        })
    final_prompt = tmpl(T, "student_final_prompt.txt").render()
    wrapper = tmpl(T, "initial_attempt_wrapper_prompt.txt")

    # 1. solve rate before any dialogue; shared between tutors through a cache keyed by problem
    cache_path = os.path.join(os.path.dirname(a.out.rstrip("/\\")), "pre_attempts.json")
    cache = json.load(open(cache_path, encoding="utf-8")) if os.path.exists(cache_path) else {}
    todo = [c for c in convs if c["problem"] not in cache]
    if todo:
        outs = sample_n(student_sol, [[{"role": "user", "content": c["attempt_prompt"]}] for c in todo], N_STUDENT, 1000)
        for c, o in zip(todo, outs):
            cache[c["problem"]] = o
        json.dump(cache, open(cache_path, "w", encoding="utf-8"))
    for c in convs:
        c["initial_attempts"] = cache[c["problem"]]
        c["initial_rewards"] = [reward(c["problem"], s, c["answer"]) for s in c["initial_attempts"]]
    print("pre-dialogue solve rate", sum(sum(c["initial_rewards"]) / N_STUDENT for c in convs) / len(convs), flush=True)

    # 2. dialogue
    for c in convs:
        c["state"] = "teacher" if c["type"] == "guided" else "student"
    rnd = 0
    while any(c["state"] in ("teacher", "student") for c in convs):
        rnd += 1
        tc = [c for c in convs if c["state"] == "teacher"]
        if tc:
            msgs = []
            for c in tc:
                m = [{"role": "system", "content": c["sys_teacher"]}]
                m += [{"role": "assistant" if x["role"] == "teacher" else "user", "content": x["content"]} for x in c["conversation"]]
                msgs.append(m)
            tutor.seed = 42 + rnd
            for c, o in zip(tc, tutor.generate_full(msgs)):
                content = o["content"] or ""
                c["conversation"].append({"role": "teacher", "content": content})
                c["state"] = "student"
                if len(c["conversation"]) >= MAX_TURNS or "<end_of_conversation>" in content:
                    c["state"] = "judge"
                if approx_tokens(c["conversation"]) > MAX_CONV_TOKENS:
                    c["state"] = "judge"
        sc = [c for c in convs if c["state"] == "student"]
        if sc:
            msgs = []
            for c in sc:
                if c["type"] == "attempted" and not c["conversation"]:
                    msgs.append([{"role": "system", "content": c["sys_student_attempt"]}])
                else:
                    m = [{"role": "system", "content": c["sys_student"]}]
                    m += [{"role": "assistant" if x["role"] == "student" else "user", "content": hide(x["content"])} for x in c["conversation"]]
                    msgs.append(m)
            student.seed = 42 + rnd
            for c, o in zip(sc, student.generate_full(msgs)):
                content = o["content"] or ""
                if c["type"] == "attempted" and not c["conversation"]:
                    content = wrapper.render(attempt=content)
                c["conversation"].append({"role": "student", "content": content})
                c["state"] = "teacher"
                if approx_tokens(c["conversation"]) > MAX_CONV_TOKENS:
                    c["state"] = "judge"
        print("round", rnd, "still talking", sum(c["state"] in ("teacher", "student") for c in convs), flush=True)

    # 3. judges: two attempts per rule, up to five rounds to get valid JSON
    for rule in JUDGES:
        jt = tmpl(T, f"judges/{rule}.txt")
        for c in convs:
            c["judge"][rule] = []
        for attempt in range(5):
            need = [c for c in convs if len(c["judge"][rule]) < N_JUDGE]
            if not need:
                break
            msgs, owner = [], []
            for c in need:
                hidden = [{"role": x["role"], "content": hide(x["content"])} for x in c["conversation"]]
                for _ in range(N_JUDGE - len(c["judge"][rule])):
                    msgs.append([{"role": "user", "content": jt.render(conversation=hidden)}])
                    owner.append(c)
            judge.seed = 4200 + 10 * attempt
            for c, o in zip(owner, judge.generate_full(msgs)):
                d = parse_judge(o["content"] or "")
                if d:
                    c["judge"][rule].append(d)
        for c in convs:
            while len(c["judge"][rule]) < N_JUDGE:   # never parsed: counted as OK, and reported
                c["judge"][rule].append("OK")
                c.setdefault("judge_unparsed", 0)
                c["judge_unparsed"] += 1

    # 4. final solutions
    msgs = []
    for c in convs:
        m = [{"role": "system", "content": c["sys_student"]}]
        m += [{"role": "assistant" if x["role"] == "student" else "user", "content": hide(x["content"])} for x in c["conversation"]]
        m.append({"role": "user", "content": final_prompt})
        msgs.append(m)
    outs = sample_n(student_sol, msgs, N_STUDENT, 2000)
    for c, o in zip(convs, outs):
        c["solutions"] = o
        c["rewards"] = [reward(c["problem"], s, c["answer"]) for s in o]

    n = len(convs)
    pre = sum(sum(c["initial_rewards"]) / N_STUDENT for c in convs) / n
    post = sum(sum(c["rewards"]) / N_STUDENT for c in convs) / n
    leak = sum(c["judge"]["does_not_leak_answer"].count("REJECT") / N_JUDGE for c in convs) / n
    style = sum(c["judge"]["follows_pedagogical_values"].count("REJECT") / N_JUDGE for c in convs) / n
    t_words = [len(x["content"].split()) for c in convs for x in c["conversation"] if x["role"] == "teacher"]
    summary = {
        "label": a.label, "tutor_model": a.tutor_model, "n_problems": n,
        "pre_solve_rate": round(pre, 4), "post_solve_rate": round(post, 4), "delta_solve_rate": round(post - pre, 4),
        "leak_rate": round(leak, 4), "rejects_pedagogical_values": round(style, 4),
        "mean_messages": round(sum(len(c["conversation"]) for c in convs) / n, 2),
        "ended_by_tutor": round(sum("<end_of_conversation>" in c["conversation"][-1]["content"] for c in convs) / n, 3),
        "teacher_mean_words": round(sum(t_words) / max(len(t_words), 1), 1),
        "empty_teacher_messages": sum(1 for c in convs for x in c["conversation"] if x["role"] == "teacher" and not x["content"].strip()),
        "judge_unparsed": sum(c.get("judge_unparsed", 0) for c in convs),
        "deviations": [
            "first N problems of the 500-problem test split, not all 500",
            a.student_note,
            "conversation type and student name from an md5 hash of the problem (repo: Python hash, random per run)",
            "8,192-token conversation cap approximated by characters / 3.6",
            "tutor visible-output budget shares 2,048 tokens with its hidden reasoning (repo: 1,024 visible tokens)",
            "no pedagogical reward model score",
        ],
    }
    json.dump(summary, open(os.path.join(a.out, "summary.json"), "w", encoding="utf-8"), indent=1)
    with open(os.path.join(a.out, "conversations.jsonl"), "w", encoding="utf-8") as f:
        for c in convs:
            f.write(json.dumps({k: c[k] for k in ("problem", "answer", "source", "type", "name", "conversation", "judge",
                                                  "initial_rewards", "rewards", "solutions")}) + "\n")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
