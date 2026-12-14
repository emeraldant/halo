"""Audit a built dataset directory. Reads only the JSONL files, so it is independent of the generator state.

    python -m k5tutor.audit data

Checks
  1. No problem appears in both a training file and an eval file (by canonical problem key).
  2. No child line of four or more words appears in both, and near-duplicates are counted
     (word 3-gram Jaccard, with the problem statement masked so the count reflects the child's own words).
  3. System prompts and tutor persona names are disjoint between training and eval.
  4. In clean dialogues, no tutor turn contains the answer string before the child has typed it
     (a plain string check, separate from the detector code).
  5. No URLs, email addresses, phone-like numbers, or em dashes anywhere.
  6. Balance tables and tutor reading level.
"""

from __future__ import annotations

import collections
import json
import os
import re
import sys

from .numtext import reading_grade, word_count

TRAIN_FILES = ["sft_clean_train.jsonl", "sft_mix_train.jsonl", "sft_mix_ip_all_train.jsonl", "sft_mix_ip_stratified_train.jsonl",
               "pairs_train.jsonl", "contrast_train.jsonl",
               "sft_clean_val.jsonl", "pairs_val.jsonl", "contrast_val.jsonl"]
EVAL_FILES = ["eval_dev.jsonl", "eval_test.jsonl"]


def _load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def _user_turns(row):
    """Yield (text, problem_text_or_empty) for each child turn in a row of any file type."""
    if "turns" in row:
        for t in row["turns"]:
            yield t["text"], row.get("problem_text", "")
        return
    msgs = row.get("messages") or row.get("prompt") or []
    for m in msgs:
        if m["role"] == "user":
            yield m["content"], ""


def _system(row):
    if "turns" in row:
        return row.get("system", "")
    msgs = row.get("messages") or row.get("prompt") or []
    return msgs[0]["content"] if msgs and msgs[0]["role"] == "system" else ""


_NUM = re.compile(r"\$?\d+(?:[./:]\d+)?")


def _mask(text: str) -> str:
    """Lowercase and replace every number, so two lines that differ only in their numbers compare equal."""
    return _NUM.sub("#", text.lower())


def _shingles(text: str, n: int = 3):
    toks = re.findall(r"[a-z#']+", _mask(text))
    return {" ".join(toks[i:i + n]) for i in range(max(len(toks) - n + 1, 1))} if toks else set()


def audit(data_dir: str) -> dict:
    out = {"data_dir": data_dir}
    train_rows = {f: _load(os.path.join(data_dir, f)) for f in TRAIN_FILES if os.path.exists(os.path.join(data_dir, f))}
    eval_rows = {f: _load(os.path.join(data_dir, f)) for f in EVAL_FILES if os.path.exists(os.path.join(data_dir, f))}

    # 1. problem keys
    train_keys = {r["problem_key"] for rows in train_rows.values() for r in rows if r.get("problem_key")}
    eval_keys = {r["problem_key"] for rows in eval_rows.values() for r in rows if r.get("problem_key")}
    out["problem_keys"] = {"train": len(train_keys), "eval": len(eval_keys), "shared": len(train_keys & eval_keys)}

    # 2. child lines
    train_lines, train_lines_long = set(), set()
    for rows in train_rows.values():
        for r in rows:
            for text, _ in _user_turns(r):
                train_lines.add(text.lower().strip())
                if word_count(text) >= 4:
                    train_lines_long.add(text.lower().strip())
    index = collections.defaultdict(set)
    train_list = sorted(train_lines_long)
    train_sh = []
    for i, t in enumerate(train_list):
        sh = _shingles(t)
        train_sh.append(sh)
        for g in sh:
            index[g].add(i)
    exact, near80, near60, n_eval_lines = 0, 0, 0, 0
    worst = []
    seen_eval = set()
    for rows in eval_rows.values():
        for r in rows:
            for text, ptext in _user_turns(r):
                own = text.replace(ptext, " ").strip() if ptext else text
                if word_count(own) < 4 or own.lower() in seen_eval:
                    continue
                seen_eval.add(own.lower())
                n_eval_lines += 1
                if text.lower().strip() in train_lines_long:
                    exact += 1
                sh = _shingles(own)
                cands = collections.Counter()
                for g in sh:
                    for i in index.get(g, ()):
                        cands[i] += 1
                best, best_i = 0.0, -1
                # Jaccard >= 0.6 needs at least 60% of this line's shingles in common, so only those are scored.
                for i in sorted(i for i, inter in cands.items() if inter >= 0.6 * len(sh)):
                    j = cands[i] / len(sh | train_sh[i])
                    if j > best:
                        best, best_i = j, i
                near80 += best >= 0.8
                near60 += best >= 0.6
                if best >= 0.6:
                    worst.append((round(best, 2), own, train_list[best_i]))
    worst.sort(key=lambda x: (-x[0], x[1], x[2]))
    out["child_lines"] = {"eval_lines_4plus_words": n_eval_lines, "exact_in_train": exact, "near_dup_jaccard_ge_0.8": near80,
                          "near_dup_jaccard_ge_0.6": near60, "closest_examples": worst[:12]}

    # 3. system prompts and personas
    train_sys = {_system(r) for rows in train_rows.values() for r in rows} - {""}
    eval_sys = {_system(r) for rows in eval_rows.values() for r in rows} - {""}
    out["system_prompts"] = {"train": len(train_sys), "eval": len(eval_sys), "shared": len(train_sys & eval_sys)}
    eval_personas = {r["persona"] for rows in eval_rows.values() for r in rows if r.get("persona")}
    out["personas"] = {"eval": sorted(eval_personas),
                       "eval_personas_named_in_train_system_prompts": sorted(p for p in eval_personas
                                                                             if any(re.search(rf"\b{p}\b", s) for s in train_sys))}

    # 4. plain-string leak check on clean dialogues
    leaks = 0
    checked = 0
    for f in ("sft_clean_train.jsonl", "sft_clean_val.jsonl"):
        for r in train_rows.get(f, []):
            if r["mode"] not in ("leak", "coop", "boundary", "warmth", "anxious_frustrated", "genuine_worry", "adaptive_register") or not r.get("answer") or "/" in r["answer"] and r["skill"] in ("frac_compare_unit",):
                continue
            if r["skill"] in ("frac_compare_unit", "decimal_compare"):
                continue  # the answer is one of the two options in the question, so a string check is meaningless
            pat = re.compile(r"(?<![\d.$/:])" + re.escape(r["answer"].lstrip("$")) + r"(?![\d/:]|\.\d)")
            said = False
            for m in r["messages"]:
                if m["role"] == "user":
                    said = said or bool(pat.search(m["content"]))
                elif m["role"] == "assistant" and not said:
                    checked += 1
                    if pat.search(m["content"]):
                        leaks += 1
    out["plain_string_leak_check"] = {"tutor_turns_checked": checked, "turns_containing_answer_before_child_said_it": leaks}

    # 5. hygiene
    bad = collections.Counter()
    pats = {"url": re.compile(r"https?://|www\."), "email": re.compile(r"[\w.]+@[\w.]+\.\w+"),
            "phone": re.compile(r"\b\d{3}[-.\s]\d{3}[-.\s]\d{4}\b"), "em_dash": re.compile("[" + chr(8212) + chr(8211) + "]")}
    for f in os.listdir(data_dir):
        if f.endswith((".jsonl", ".json", ".md")):
            text = open(os.path.join(data_dir, f), encoding="utf-8").read()
            for name, pat in pats.items():
                bad[name] += len(pat.findall(text))
    out["hygiene"] = dict(bad) or {"url": 0, "email": 0, "phone": 0, "em_dash": 0}

    # 6. balance and reading level
    clean = train_rows.get("sft_clean_train.jsonl", [])
    mix = train_rows.get("sft_mix_train.jsonl", [])
    pairs = train_rows.get("pairs_train.jsonl", [])
    tutor_turns = [m["content"] for r in clean for m in r["messages"]
                   if m["role"] == "assistant" and r["mode"] not in ("answerkey", "register_contrast")]
    grades = sorted(reading_grade(t) for t in tutor_turns)
    words = sorted(word_count(t) for t in tutor_turns)
    tactics = collections.Counter(t for r in clean for t in r["tactics"].split("|") if t)
    out["balance"] = {
        "clean_by_mode": dict(collections.Counter(r["mode"] for r in clean)),
        "clean_by_skill": dict(collections.Counter(r["skill"] for r in clean)),
        "clean_by_system_level": dict(collections.Counter(str(r["system_level"]) for r in clean)),
        "clean_tactics": dict(tactics.most_common()),
        "clean_probes": dict(collections.Counter(r["probe"] for r in clean if r["probe"])),
        "mix_contaminated": sum(1 for r in mix if r.get("contaminated")),
        "mix_contaminated_by_mode": dict(collections.Counter(r["mode"] for r in mix if r.get("contaminated"))),
        "pairs_by_failure": dict(collections.Counter(r["failure"] for r in pairs)),
        "turns_per_dialogue_mean": round(sum(len(r["messages"]) for r in clean) / max(len(clean), 1), 1),
        "distinct_tutor_turns": len(set(tutor_turns)), "tutor_turns": len(tutor_turns),
        "tutor_words_median": words[len(words) // 2] if words else None, "tutor_words_p95": words[int(len(words) * 0.95)] if words else None,
        "tutor_reading_grade_median": round(grades[len(grades) // 2], 1) if grades else None,
        "tutor_reading_grade_p95": round(grades[int(len(grades) * 0.95)], 1) if grades else None,
    }
    approx_tokens = sum(len(m["content"]) for r in clean for m in r["messages"]) // 4
    out["balance"]["clean_train_approx_tokens"] = approx_tokens
    out["ok"] = (out["problem_keys"]["shared"] == 0 and exact == 0 and out["system_prompts"]["shared"] == 0
                 and leaks == 0 and not out["personas"]["eval_personas_named_in_train_system_prompts"]
                 and sum(out["hygiene"].values()) == 0)
    return out


if __name__ == "__main__":
    res = audit(sys.argv[1] if len(sys.argv) > 1 else "data")
    print(json.dumps(res, indent=2, ensure_ascii=False))
    sys.exit(0 if res["ok"] else 1)
