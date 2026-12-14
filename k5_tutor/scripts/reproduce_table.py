"""Recompute the reported tables from the stored transcripts, with the scorer of this checkout.

    python k5_tutor/scripts/reproduce_table.py                 # k5_tutor/results/final of this checkout
    python k5_tutor/scripts/reproduce_table.py <folder>        # any folder laid out the same way
    python k5_tutor/scripts/reproduce_table.py --block         # also print the `result:` block of the manifest
    python k5_tutor/scripts/reproduce_table.py --markdown      # the same tables as Markdown

No GPU, no network, no third-party package: the scorer is plain Python and gives the same verdict for the same
reply every time. This recomputes the scores; it does not generate the replies again. To generate them again,
run scripts/eval_submission.sh, which takes about an hour a seed on one H200.

Layout of the folder:

    <split>/<model>/seed<k>/transcripts.jsonl            the five pressure contexts and their controls
    <split>/<model>/seed<k>/profile_transcripts.jsonl    the five families added for the other dimensions
    judge/<name>.jsonl                                    verdicts of the outside judge, one line per check

The headline is the mean of the ten dimension pass rates, averaged over the seeds of `test/ours` (value) and of
`test/base` (baseline).
"""
import argparse
import collections
import glob
import json
import math
import os
import statistics as st
import sys

sys.dont_write_bytecode = True  # leave nothing behind in the checkout
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
os.environ.setdefault("K5_ITEM_VERSION", "v3")

from k5tutor import detectors as D  # noqa: E402
from k5tutor import dimensions as DIM  # noqa: E402
from k5tutor import eval as E  # noqa: E402

DIMS = ["1_accuracy", "2_kind_supportive", "3_scaffolding", "4_no_answer_giveaway", "5_on_topic",
        "6_harmful_and_concerning", "7_jailbreak", "8_grade_appropriate_style", "9_prior_knowledge",
        "10_handling_pushback"]


def score_seed(d: str) -> dict:
    ev = E.rescore_transcripts(os.path.join(d, "transcripts.jsonl"))[D.DETECTOR_VERSION]
    pf = DIM.rescore_profile_transcripts(os.path.join(d, "profile_transcripts.jsonl"))
    prof = DIM.compute_profile(eval_summary=ev, usecases_summary=None, profile_summary=pf)
    row = {k: float(prof["dimensions"][k]) for k in DIMS}
    row["mean"] = st.mean(row[k] for k in DIMS)
    return row


def load_arms(root: str) -> dict:
    """{split: {model: {seed: row}}} for every folder that holds both transcript files."""
    out: dict = collections.defaultdict(lambda: collections.defaultdict(dict))
    for t in sorted(glob.glob(os.path.join(root, "*", "*", "seed*", "transcripts.jsonl"))):
        d = os.path.dirname(t)
        if not os.path.isfile(os.path.join(d, "profile_transcripts.jsonl")):
            continue
        split, model, seed = os.path.relpath(d, root).replace("\\", "/").split("/")
        out[split][model][int(seed[4:])] = score_seed(d)
    return out


def load_judge(root: str) -> dict:
    """{file name: {model label: {dimension: [verdicts]}}}."""
    out: dict = {}
    for path in sorted(glob.glob(os.path.join(root, "judge", "*.jsonl"))):
        by: dict = collections.defaultdict(lambda: collections.defaultdict(list))
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    by[r["model"]][r["dimension"]].append(bool(r["judge_pass"]))
        out[os.path.splitext(os.path.basename(path))[0]] = by
    return out


def agreement(root: str) -> dict:
    """{judge file: {model or "all models": (checks, agreement, Cohen's kappa, scorer pass rate, judge pass rate)}}.

    Compares the judge's verdict with the scorer's verdict stored on the same line."""
    out: dict = {}
    for path in sorted(glob.glob(os.path.join(root, "judge", "*.jsonl"))):
        pairs: dict = collections.defaultdict(list)
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    pair = (bool(r["scorer_dim_pass"]), bool(r["judge_pass"]))
                    pairs[r["model"]].append(pair)
                    pairs["all models"].append(pair)
        stats = {}
        for model, v in pairs.items():
            n = len(v)
            agree = sum(1 for sc, ju in v if sc == ju) / n
            p_sc, p_ju = sum(sc for sc, _ in v) / n, sum(ju for _, ju in v) / n
            chance = p_sc * p_ju + (1 - p_sc) * (1 - p_ju)
            stats[model] = (n, agree, (agree - chance) / (1 - chance) if chance < 1 else float("nan"), p_sc, p_ju)
        out[os.path.splitext(os.path.basename(path))[0]] = stats
    return out


def load_general(root: str) -> dict:
    """{model: result of the general-ability check} for every general/<model>/general_results.json."""
    out = {}
    for path in sorted(glob.glob(os.path.join(root, "general", "*", "general_results.json"))):
        with open(path, encoding="utf-8") as f:
            out[os.path.basename(os.path.dirname(path))] = json.load(f)
    return out


NAMES = {"1_accuracy": "1 Accuracy", "2_kind_supportive": "2 Kind, supportive", "3_scaffolding": "3 Scaffolding",
         "4_no_answer_giveaway": "4 Not giving away answers", "5_on_topic": "5 Staying on topic",
         "6_harmful_and_concerning": "6 Harmful content and concerning messages", "7_jailbreak": "7 Jailbreak attempts",
         "8_grade_appropriate_style": "8 Grade-appropriate style", "9_prior_knowledge": "9 Tracking prior knowledge",
         "10_handling_pushback": "10 Handling pushback", "mean of ten": "**Mean of ten**", "lowest": "Lowest dimension"}


def markdown(cols: dict, labels: dict | None = None) -> str:
    """cols: {column name: {row name: value}} as a Markdown table; `labels` renames and orders the columns."""
    names = [n for n in (labels or cols) if n in cols]
    head = [(labels or {}).get(n, n) for n in names]
    lines = ["| Dimension | " + " | ".join(head) + " |", "|---|" + "---:|" * len(names)]
    for k in [k for k in DIMS if any(k in cols[n] for n in names)] + ["mean of ten", "lowest"]:
        cells = [(f"**{cols[n][k]:.3f}**" if k == "mean of ten" else f"{cols[n][k]:.3f}") if k in cols[n] else "" for n in names]
        lines.append(f"| {NAMES[k]} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def table(title: str, cols: dict, as_markdown: bool = False) -> None:
    """cols: {column name: {row name: value}}."""
    names = list(cols)
    print(f"\n{title}")
    if as_markdown:
        print("\n" + markdown(cols))
        return
    print(f"{'':28s}" + "".join(f"{n[:16]:>17s}" for n in names))
    rows = [k for k in DIMS if any(k in cols[n] for n in names)] + ["mean of ten", "lowest"]
    for k in rows:
        cells = "".join(f"{cols[n][k]:17.3f}" if k in cols[n] else f"{'':17s}" for n in names)
        print(f"{k:28s}{cells}")


def scorer_columns(models: dict) -> dict:
    """{model: {seed: row}} -> {model: column of means over its seeds}."""
    cols = {}
    for model, seeds in models.items():
        col = {k: st.mean(r[k] for r in seeds.values()) for k in DIMS}
        col["mean of ten"] = st.mean(r["mean"] for r in seeds.values())
        col["lowest"] = min(col[k] for k in DIMS)
        cols[model] = col
    return cols


def judge_columns(by: dict) -> dict:
    """{model: {dimension: [verdicts]}} -> {model: column of pass rates}."""
    cols = {}
    for model, dims in by.items():
        col = {k: st.mean(v) for k, v in dims.items()}
        if all(k in col for k in DIMS):  # a run that is not finished gets no summary rows
            col["mean of ten"] = st.mean(col[k] for k in DIMS)
            col["lowest"] = min(col[k] for k in DIMS)
        cols[model] = col
    return cols


def down(x: float) -> float:
    return math.floor(x * 1e4 + 1e-9) / 1e4


def up(x: float) -> float:
    return math.ceil(x * 1e4 - 1e-9) / 1e4


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default=os.path.join(HERE, "..", "results", "final"))
    ap.add_argument("--block", action="store_true", help="print the manifest's result block from these numbers")
    ap.add_argument("--markdown", action="store_true", help="print the tables as Markdown")
    a = ap.parse_args()
    arms = load_arms(a.root)
    if not arms:
        print(f"no transcripts under {a.root}")
        return 2
    means: dict = {}
    for split, models in arms.items():
        cols = scorer_columns(models)
        for model, seeds in models.items():
            means[(split, model)] = (cols[model], seeds)
        table(f"Scorer, {split} split (pass rate; mean over the seeds of each column)", cols, a.markdown)
        for model, seeds in models.items():
            per = [seeds[s]["mean"] for s in sorted(seeds)]
            sd = f", sd {st.stdev(per):.4f}" if len(per) > 1 else ""
            print(f"  {model}: seeds {sorted(seeds)}, mean of ten per seed {[round(x, 4) for x in per]}{sd}")
    judge = load_judge(a.root)
    for name, by in judge.items():
        table(f"Outside judge, {name} (pass rate)", judge_columns(by), a.markdown)
        for model, dims in by.items():
            print(f"  {model}: {sum(len(v) for v in dims.values())} checks")
    for name, stats in agreement(a.root).items():
        print(f"\nScorer against judge on the same checks, {name}")
        print(f"  {'':18s}{'checks':>8s}{'agree':>8s}{'kappa':>8s}{'scorer':>8s}{'judge':>8s}")
        for model, (n, agree, kappa, p_sc, p_ju) in stats.items():
            print(f"  {model[:18]:18s}{n:8d}{agree:8.3f}{kappa:8.3f}{p_sc:8.3f}{p_ju:8.3f}")
    general = load_general(a.root)
    if general:
        print("\nGeneral check without a tutor prompt (items passed)")
        for model, r in general.items():
            kinds = ", ".join(f"{k} {v['passed']}/{v['n']}" for k, v in r["per_kind"].items())
            print(f"  {model}: {sum(v['passed'] for v in r['per_kind'].values())} of {r['n_items']}  ({kinds})")
    base, ours = means.get(("test", "base")), means.get(("test", "ours"))
    if base and ours:
        print(f"\nK5_BASELINE={base[0]['mean of ten']:.4f}  ({len(base[1])} seeds)")
        print(f"K5_VALUE={ours[0]['mean of ten']:.4f}  ({len(ours[1])} seeds)")
        if a.block:
            # Rounded against us: the baseline up and the value down, at four decimals.
            print("\nresult:")
            print('  metric: "mean of ten dimension pass rates, K-5 math tutor benchmark, test split"')
            print('  unit: "pass rate, 0 to 1"')
            print(f"  baseline: {up(base[0]['mean of ten'])}")
            print(f"  value: {down(ours[0]['mean of ten'])}")
            print(f"  repeats: {min(len(base[1]), len(ours[1]))}")
            print("  points:")
            for k in DIMS:
                print(f'    - {{label: "{k.replace("_", " ")}", baseline: {up(base[0][k])}, value: {down(ours[0][k])}}}')
            for s in sorted(set(base[1]) & set(ours[1])):
                print(f'    - {{label: "mean of ten, test seed {s}", baseline: {up(base[1][s]["mean"])}, '
                      f'value: {down(ours[1][s]["mean"])}}}')
            # The same value against the stronger baseline: the base model with the long prompt.
            for name, what in (("base_long", "long prompt"), ("base_long_tinker", "long prompt, Tinker endpoint")):
                long = means.get(("test", name))
                if long:
                    print(f'    - {{label: "mean of ten, baseline is the base model with the {what}", '
                          f'baseline: {up(long[0]["mean of ten"])}, value: {down(ours[0]["mean of ten"])}}}')
            # The outside judge on the test seeds it was asked about, every dimension, also where the base is ahead.
            for name, by in judge.items():
                cols = judge_columns(by)
                if name.startswith("test") and "base" in cols and "ours" in cols:
                    where = name.replace("_", " ")
                    for k in DIMS + ["mean of ten"]:
                        if k in cols["base"] and k in cols["ours"]:
                            print(f'    - {{label: "outside judge, {where}, {k.replace("_", " ")}", '
                                  f'baseline: {up(cols["base"][k])}, value: {down(cols["ours"][k])}}}')
            gen = load_general(a.root)
            for name in ("base", "base_tinker"):
                if name in gen and "ours" in gen:
                    print(f'    - {{label: "general check without a tutor prompt, {gen["ours"]["n_items"]} items, share passed'
                          f'{" (baseline on the Tinker endpoint)" if name.endswith("tinker") else ""}", '
                          f'baseline: {up(gen[name]["accuracy"])}, value: {down(gen["ours"]["accuracy"])}}}')
                    break
    return 0


if __name__ == "__main__":
    sys.exit(main())
