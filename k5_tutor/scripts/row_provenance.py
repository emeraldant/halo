"""Write data_mix_p15/row_provenance.csv: for every row of the stage-1 training file, who wrote the child's turns.

  python scripts/row_provenance.py

The `source` field of the training file marks 914 rows as live-child rows. The 904 rows of the second live-child
round (7 December) went into the mix with the tag `selfplay-0.1.0`, so the field undercounts. This file is the
correction: it matches each row's conversation text against the rows of the two live-child rounds. It needs the
build files under runs/local_dec5/, which are not in the repository; the CSV it writes is.

Columns: line (0-based line of sft_mix_train.jsonl), id, source (as in the file), user_turns_by.
user_turns_by says who wrote the messages the tutor answers:
  google/gemma-3-27b-it             a simulated child
  thinkingmachines/Inkling-2-Mini   the base model wrote the child's questions (life-question rows)
  openai/gsm8k train                the question is a GSM8K train problem under an instruction template of ours
  script                            assembled by code from phrase banks (scripted children, controls, tool and
                                    general-instruction prompts)
"""
import csv
import hashlib
import json
import os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
LIVE = ["runs/local_dec5/r19_build/live/live_rows.jsonl", "runs/local_dec5/r20_build/live21/rows_judged.jsonl"]
BY_SOURCE = {"life-self": "thinkingmachines/Inkling-2-Mini", "solve-self-gsm8k-train": "openai/gsm8k train"}


def sig(row: dict) -> str:
    text = json.dumps([[m["role"], m["content"]] for m in row["messages"]], ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def main() -> None:
    live = set()
    for rel in LIVE:
        with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
            live.update(sig(json.loads(line)) for line in f if line.strip())
    counts: dict = {}
    out = os.path.join(ROOT, "data_mix_p15", "row_provenance.csv")
    with open(os.path.join(ROOT, "data_mix_p15", "sft_mix_train.jsonl"), encoding="utf-8") as f, \
            open(out, "w", encoding="utf-8", newline="") as g:
        w = csv.writer(g, lineterminator="\n")
        w.writerow(["line", "id", "source", "user_turns_by"])
        for i, line in enumerate(f):
            r = json.loads(line)
            child = "google/gemma-3-27b-it" if sig(r) in live else BY_SOURCE.get(r.get("source"), "script")
            counts[(r.get("source"), child)] = counts.get((r.get("source"), child), 0) + 1
            w.writerow([i, r["id"], r.get("source"), child])
    for k in sorted(counts, key=str):
        print(k, counts[k])
    print("wrote", out)


if __name__ == "__main__":
    main()
