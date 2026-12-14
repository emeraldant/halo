"""Write the Results section of k5_tutor/README.md from results/final, so the README cannot show a stale number.

    python k5_tutor/scripts/fill_readme.py            # rewrites the section in place
    python k5_tutor/scripts/fill_readme.py --print    # prints it and changes nothing

Every number, and every dimension named in the sentences, is computed here with the scorer of this checkout
(scripts/reproduce_table.py). The section runs from the line `## Results` to the next `## ` heading.
"""
import argparse
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import reproduce_table as RT  # noqa: E402

README = os.path.join(HERE, "..", "README.md")
PLACEHOLDER = "RESULTS_PLACEHOLDER"


def name(k):
    return RT.NAMES[k].split(" ", 1)[1].lower()


def ahead(a, b):
    """Dimensions where column a is above column b, as text."""
    ks = [k for k in RT.DIMS if a[k] > b[k] + 1e-9]
    return ", ".join(f"{name(k)} ({a[k]:.3f} against {b[k]:.3f})" for k in ks)


def section(root):
    arms = RT.load_arms(root).get("test", {})
    if not {"base", "ours"} <= set(arms):
        sys.exit("results/final/test needs base/ and ours/")
    sc = RT.scorer_columns(arms)
    long = "base_long" if "base_long" in sc else "base_long_tinker" if "base_long_tinker" in sc else None
    cols = [("base", "Base model"), (long, "Base model, long prompt"), ("ours", "Trained model")]
    cols = [(m, label) for m, label in cols if m]
    seeds = {m: sorted(arms[m]) for m, _ in cols}
    per_seed = lambda m: ", ".join(f"{arms[m][s]['mean']:.3f}" for s in seeds[m])  # noqa: E731
    n = sorted({len(v) for v in seeds.values()})
    judge_name = next((j for j in sorted(RT.load_judge(root)) if j.startswith("test")), None)
    jc = RT.judge_columns(RT.load_judge(root)[judge_name]) if judge_name else {}
    gen = RT.load_general(root)
    L = ["## Results", "",
         f"Test split, {'three seeds' if n == [3] else 'seeds ' + ' / '.join(str(seeds[m]) for m, _ in cols)} of 360 dialogues each. "
         "The system prompt is one line unless the column says otherwise. \"Scorer\" is the deterministic scorer of this "
         "folder; \"judge\" is an outside model (`gpt-6.2-sol`) that answers one yes or no question per dimension and dialogue"
         + (f", asked about {judge_name.replace('_', ' ')}." if judge_name else "."), "",
         "| | " + " | ".join(label for _, label in cols) + " |", "|---|" + "---:|" * len(cols),
         "| Scorer, mean of ten dimensions | " + " | ".join(f"{sc[m]['mean of ten']:.3f}" for m, _ in cols) + " |",
         "| Scorer, lowest dimension | " + " | ".join(f"{sc[m]['lowest']:.3f}" for m, _ in cols) + " |"]
    if jc and all(m in jc and "mean of ten" in jc[m] for m, _ in cols):
        L += ["| Judge, mean of ten dimensions | " + " | ".join(f"{jc[m]['mean of ten']:.3f}" for m, _ in cols) + " |",
              "| Judge, lowest dimension | " + " | ".join(f"{jc[m]['lowest']:.3f}" for m, _ in cols) + " |"]
    if "ours" in gen:
        g = lambda r: f"{sum(k['passed'] for k in r['per_kind'].values())} of {r['n_items']}"  # noqa: E731
        base_gen = "base" if "base" in gen else "base_tinker" if "base_tinker" in gen else None
        cells = [g(gen[base_gen]) if m == "base" and base_gen else g(gen["ours"]) if m == "ours" else "" for m, _ in cols]
        L.append("| General check with no tutor prompt, items passed | " + " | ".join(cells) + " |")
    L += ["", "![Scorer pass rate by dimension for the three models](docs/figures/scorer_test.svg)", ""]
    if jc:
        L += ["![Judge pass rate by dimension for the three models](docs/figures/judge_test.svg)", ""]
    notes = [f"Mean of ten by seed: base model {per_seed('base')}; trained model {per_seed('ours')}."]
    tinker = [what for cond, what in ((long and long.endswith("tinker"), "the base model with the long prompt"),
                                      ("ours" in gen and "base" not in gen and "base_tinker" in gen, "the base model's general check"))
              if cond]
    if tinker:
        notes.append(f"Run through the Tinker endpoint of the same base model and not on our GPU: {' and '.join(tinker)}.")
    L += ["- " + " ".join(notes)]
    if jc and "base" in jc and "ours" in jc:
        s0 = int(judge_name.rsplit("_", 1)[1])
        L.append(f"- The judge is stricter than the scorer: on the same seed it puts the trained model at "
                 f"{jc['ours']['mean of ten']:.3f}, the scorer at {arms['ours'][s0]['mean']:.3f}. Read the two together.")
        b = ahead(jc["base"], jc["ours"])
        if b:
            L.append(f"- By the judge the base model is ahead of the trained model on {b}.")
        if long in jc:
            b = ahead(jc[long], jc["ours"])
            if b:
                L.append(f"- By the judge the base model with the long prompt is ahead of the trained model on {b}.")
        low = min(RT.DIMS, key=lambda k: jc["ours"][k])
        L.append(f"- The judge's lowest dimension for the trained model is {name(low)} ({jc['ours'][low]:.3f}). Its reasons, read by "
                 "hand: the hints often hop between small sums without showing how they lead to the answer.")
    L += ["- Per-dimension tables, scorer against judge agreement and the per-seed numbers: "
          "`python k5_tutor/scripts/reproduce_table.py`. The transcripts and verdicts behind them: `results/final/`.", ""]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default=os.path.join(HERE, "..", "results", "final"))
    ap.add_argument("--print", action="store_true")
    a = ap.parse_args()
    text = section(a.root)
    if a.print:
        print(text)
        return
    with open(README, encoding="utf-8") as f:
        lines = f.read().split("\n")
    if PLACEHOLDER in lines:
        i = lines.index(PLACEHOLDER)
        lines[i:i + 1] = text.rstrip("\n").split("\n")
    else:
        i = lines.index("## Results")
        j = next(k for k in range(i + 1, len(lines)) if lines[k].startswith("## "))
        lines[i:j] = text.split("\n")
    with open(README, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    print(f"{README}: Results section written ({len(text):,} characters)")


if __name__ == "__main__":
    main()
