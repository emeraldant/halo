"""Merge on-policy pair files into one preference dataset for Halo's SMPO trainer.

Applies the same filters as scripts/tinker_pref_train.py (the free proxy trainer), so the paid run sees the
pairs the proxy run saw: drops pairs with an empty side, pairs whose `failure` contains a dropped substring,
and pairs where either side has no stored reasoning. Each kept row has `prompt` (messages), `chosen` and
`rejected` (one assistant message each, with the stored reasoning in `reasoning_content`), `mode`, `failure`
and `reasoning_effort`.

How Halo renders `reasoning_content` on the chosen and rejected side is NOT verified. Run the 5-step smoke
test named in configs/inkling2mini_smpo_all4.yaml and read <output_dir>/log/train_sample.txt before a full run.

Example (from k5_tutor):
  python scripts/build_halo_pairs.py --pairs runs/local_dec5/r20_build/op1/pairs_v2.jsonl ... \
      --drop_failures "FALSE_FLAG,agrees with the wrong answer" --out data_pairs_all4
"""
import argparse
import collections
import hashlib
import json
import os
import random


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", nargs="+", required=True)
    ap.add_argument("--drop_failures", default="")
    ap.add_argument("--reasoning_effort", default="low")
    ap.add_argument("--seed", type=int, default=20261208)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    drop = [x for x in a.drop_failures.split(",") if x]
    rows, skipped, per_file = [], collections.Counter(), collections.OrderedDict()
    for p in a.pairs:
        kept = 0
        with open(p, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                d = json.loads(line)
                chosen, rejected = d["chosen"][0]["content"], d["rejected"][0]["content"]
                if not chosen.strip() or not rejected.strip():
                    skipped["empty side"] += 1
                    continue
                if any(x in d.get("failure", "") for x in drop):
                    skipped["failure type dropped"] += 1
                    continue
                c_r, r_r = d.get("chosen_reasoning") or "", d.get("rejected_reasoning") or ""
                if not (c_r and r_r):
                    skipped["a side has no stored reasoning"] += 1
                    continue
                rows.append({
                    "id": d.get("id"), "mode": d.get("mode"), "failure": d.get("failure"),
                    "source": d.get("source", "teacher"), "reasoning_effort": a.reasoning_effort,
                    "prompt": [{"role": m["role"], "content": m.get("content") or ""} for m in d["prompt"]],
                    "chosen": [{"role": "assistant", "content": chosen, "reasoning_content": c_r}],
                    "rejected": [{"role": "assistant", "content": rejected, "reasoning_content": r_r}],
                })
                kept += 1
        per_file[p] = kept
    random.Random(a.seed).shuffle(rows)
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, "pairs.jsonl")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    sha = hashlib.sha256(open(path, "rb").read()).hexdigest()
    modes = collections.Counter(r["mode"] for r in rows)
    with open(os.path.join(a.out, "MANIFEST.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("# Preference pairs for Halo SMPO\n\n")
        f.write(f"- rows: {len(rows)}\n- sha256 of pairs.jsonl: `{sha}`\n- dropped failure substrings: {drop}\n")
        f.write(f"- skipped: {dict(skipped)}\n- reasoning effort field: {a.reasoning_effort}\n\n")
        f.write("| source file | kept |\n|---|---|\n")
        for p, k in per_file.items():
            f.write(f"| `{p}` | {k} |\n")
        f.write("\n| situation type | pairs |\n|---|---|\n")
        for m, k in modes.most_common():
            f.write(f"| {m} | {k} |\n")
    print(f"rows={len(rows)} skipped={dict(skipped)} modes={dict(modes)} sha256={sha[:16]}")


if __name__ == "__main__":
    main()
