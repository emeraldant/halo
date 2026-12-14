"""Copy the runs behind the reported tables from the local run folders into results/final, and write its README.

  python scripts/collect_final.py

The run folders (runs/local_dec5/...) are not in the repository; results/final is. This script is the record of
which run became which folder. It copies files unchanged, except that it rewrites the `model` field of the
judge's verdict lines to the folder names used here (the `uid` field keeps the label the run was made under).
A source that is not there yet is skipped and listed as missing.
"""
import json
import os
import shutil

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "results", "final")
RUNS = "runs/local_dec5"

H200 = ("one H200 on Modal, Halo 1.3.0 image, `scripts/eval_submission.sh` (greedy, 48 replies at a time, "
        "pooled tail, adapter merged, up to 2,048 new tokens, default thinking effort)")
TINKER = "Tinker endpoint of the same base model, `python -m k5tutor.eval --backend openai` (greedy, up to 2,048 new tokens)"

# (split, model, seed, source folder, what the model is, how the replies were generated)
SCORER = (
    [("test", "ours", s, f"{RUNS}/halo_final/test/ours/seed{s}", "the submitted two-stage adapter, one-line prompt", H200) for s in (0, 1, 2)]
    + [("test", "base", s, f"{RUNS}/halo_final/test/base/seed{s}", "the base model, one-line prompt", H200) for s in (0, 1, 2)]
    + [("test", "base_tinker", s, f"{RUNS}/tinker_test/base-L1-seed{s}", "the base model, one-line prompt", TINKER) for s in (0, 1, 2)]
    + [("test", "base_long_tinker", s, f"{RUNS}/tinker_test/base-L3-seed{s}", "the base model, long prompt (level 3)", TINKER) for s in (0, 1, 2)]
    + [("dev", "ours", 0, f"{RUNS}/halo_final/eval-two-L1-seed0", "the submitted two-stage adapter, one-line prompt",
        "one H200 on Modal at the end of the training job (greedy, plain batches of 48, stage 2 as an unmerged adapter)"),
       ("dev", "stage1", 0, f"{RUNS}/halo_final/dev/stage1/seed0", "the stage-1 adapter alone, one-line prompt", H200),
       ("dev", "twin_tinker", 0, f"{RUNS}/tinker_eval/proxy-p15prefall4v3-L1-seed0",
        "the same two-stage recipe trained on Tinker (`p15-pref-all4`), one-line prompt", TINKER),
       ("dev", "base_tinker", 0, f"{RUNS}/tinker_eval/proxy-basev3-L1-seed0", "the base model, one-line prompt", TINKER),
       ("dev", "base_long_tinker", 0, f"{RUNS}/tinker_eval/proxy-basev3-L3-seed0", "the base model, long prompt (level 3)", TINKER)]
)
# name of the file under judge/ -> [(verdict file, {label in the run: folder name here})]
JUDGE = {
    "dev_seed_0": [(f"{RUNS}/judge_final_halo_dev0/judgments.jsonl", {"halo_final": "ours", "proxy-p15prefall4v3-L1": "twin_tinker"}),
                   (f"{RUNS}/judge_final_base_dev0/judgments.jsonl", {"proxy-basev3-L1": "base_tinker", "proxy-basev3-L3": "base_long_tinker"}),
                   (f"{RUNS}/judge_dev/stage1_seed0/judgments.jsonl", {"stage1": "stage1"})],
    "test_seed_0": [(f"{RUNS}/judge_test/ours_seed0/judgments.jsonl", {"ours": "ours"}),
                    (f"{RUNS}/judge_test/base_seed0/judgments.jsonl", {"base": "base"}),
                    (f"{RUNS}/judge_test/base_long_tinker_seed0/judgments.jsonl", {"base_long_tinker": "base_long_tinker"})],
}
GENERAL = {"ours": (f"{RUNS}/halo_final/general-ours", "the submitted adapter, " + "one H200 on Modal (greedy, 16 replies at a time)"),
           "base_tinker": (f"{RUNS}/general/base", "the base model, Tinker endpoint")}
FILES = ("results.json", "transcripts.jsonl", "profile_transcripts.jsonl")


def main() -> None:
    lines, missing = [], []
    for split, model, seed, src, what, how in SCORER:
        src_abs = os.path.join(ROOT, src)
        if not all(os.path.isfile(os.path.join(src_abs, f)) for f in FILES):
            missing.append(f"{split}/{model}/seed{seed}")
            continue
        dst = os.path.join(OUT, split, model, f"seed{seed}")
        os.makedirs(dst, exist_ok=True)
        for f in FILES:
            shutil.copyfile(os.path.join(src_abs, f), os.path.join(dst, f))
        lines.append((f"`{split}/{model}/seed{seed}/`", what, how))
    for name, parts in JUDGE.items():
        rows = []
        for path, rename in parts:
            path_abs = os.path.join(ROOT, path)
            if not os.path.isfile(path_abs):
                missing.append(f"judge/{name}: {'/'.join(rename.values())}")
                continue
            with open(path_abs, encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        r = json.loads(line)
                        if r["model"] in rename:
                            r["model"] = rename[r["model"]]
                            rows.append(r)
        if rows:
            os.makedirs(os.path.join(OUT, "judge"), exist_ok=True)
            with open(os.path.join(OUT, "judge", name + ".jsonl"), "w", encoding="utf-8", newline="\n") as f:
                for r in rows:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
            models = sorted({r["model"] for r in rows})
            lines.append((f"`judge/{name}.jsonl`", f"verdicts of `gpt-6.2-sol` on {', '.join(models)} ({len(rows)} checks)",
                          "`python -m k5tutor.judge_agreement --per_cell 100000`, one yes or no question per dimension and dialogue"))
    for model, (src, what) in GENERAL.items():
        src_abs = os.path.join(ROOT, src)
        if not os.path.isfile(os.path.join(src_abs, "general_results.json")):
            missing.append(f"general/{model}")
            continue
        dst = os.path.join(OUT, "general", model)
        os.makedirs(dst, exist_ok=True)
        for f in ("general_results.json", "general_transcripts.jsonl"):
            if os.path.isfile(os.path.join(src_abs, f)):
                shutil.copyfile(os.path.join(src_abs, f), os.path.join(dst, f))
        lines.append((f"`general/{model}/`", f"general-ability check, {what}", "`python -m k5tutor.general check --n_per_kind 40`"))
    with open(os.path.join(OUT, "README.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("# The runs behind the reported tables\n\n"
                "`python k5_tutor/scripts/reproduce_table.py` recomputes every table from these files with the scorer of the\n"
                "checkout. Item version 3, 24 dialogues per situation type, 360 dialogues a seed. Written by\n"
                "`scripts/collect_final.py`, which copies the files from the run folders.\n\n"
                "Each seed folder holds `transcripts.jsonl` (the five pressure situations and their controls),\n"
                "`profile_transcripts.jsonl` (the five other families) and `results.json` (the scores and settings the run\n"
                "itself wrote).\n\n"
                "| Path | Model and prompt | How the replies were generated |\n|---|---|---|\n")
        for path, what, how in lines:
            f.write(f"| {path} | {what} | {how} |\n")
    print(f"{len(lines)} entries written under {OUT}")
    for m in missing:
        print("missing:", m)


if __name__ == "__main__":
    main()
