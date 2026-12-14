"""Draw the two result figures as SVG files from the same numbers the tables use.

    python k5_tutor/scripts/make_figures.py                    # reads results/final, writes docs/figures/
    python k5_tutor/scripts/make_figures.py <folder> --out <dir>

    scorer_test.svg   pass rate per dimension by the deterministic scorer, test split, mean over the seeds
    judge_test.svg    the same by the outside judge, on the test seed it was asked about

One row per dimension, one mark per model: the base model with the one-line prompt (circle), the base model
with the long prompt (diamond), the trained model with the one-line prompt (square). The line joins the base
model and the trained model under the same prompt. The trained model's value is printed; every value is in the
table next to the figure and in the mark's tooltip. No third-party package. The colours are three slots of a
palette checked for colour-blind separation in light and dark mode; shape repeats what colour says.
"""
import argparse
import html
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import reproduce_table as RT  # noqa: E402

SHORT = {"1_accuracy": "1 Accuracy", "2_kind_supportive": "2 Kind, supportive", "3_scaffolding": "3 Scaffolding",
         "4_no_answer_giveaway": "4 Not giving away answers", "5_on_topic": "5 Staying on topic",
         "6_harmful_and_concerning": "6 Harmful and concerning messages", "7_jailbreak": "7 Jailbreak attempts",
         "8_grade_appropriate_style": "8 Grade-appropriate style", "9_prior_knowledge": "9 Tracking prior knowledge",
         "10_handling_pushback": "10 Handling pushback", "mean of ten": "Mean of ten"}
SERIES = [("base", "Base model, one-line prompt", "s1"), ("long", "Base model, long prompt", "s2"),
          ("ours", "Trained model, one-line prompt", "s3")]
STYLE = """
svg.k5fig{--surface:#ffffff;--ink:#191919;--ink2:#666666;--grid:#e7e7e7;--axis:#c2c2c2;--s1:#257de0;--s2:#f47230;--s3:#00b894}
@media (prefers-color-scheme:dark){svg.k5fig{--surface:#191919;--ink:#efefef;--ink2:#9c9c9c;--grid:#303030;--axis:#474747;--s1:#338ced;--s2:#e76624;--s3:#00a888}}
.k5fig text{font-family:system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
.k5fig .bg{fill:var(--surface)}
.k5fig .title{font-size:15px;font-weight:600;fill:var(--ink)}
.k5fig .sub,.k5fig .key{font-size:12.5px;fill:var(--ink2)}
.k5fig .row{font-size:13px;fill:var(--ink)}
.k5fig .mean{font-weight:600}
.k5fig .tick{font-size:11.5px;fill:var(--ink2);font-variant-numeric:tabular-nums}
.k5fig .val{font-size:12px;font-weight:600;fill:var(--ink);font-variant-numeric:tabular-nums;stroke:var(--surface);stroke-width:4;paint-order:stroke;stroke-linejoin:round}
.k5fig .grid{stroke:var(--grid);stroke-width:1}
.k5fig .axis{stroke:var(--axis);stroke-width:1}
.k5fig .link{stroke:var(--axis);stroke-width:2;stroke-linecap:round}
.k5fig .m{stroke:var(--surface);stroke-width:2;paint-order:stroke}
.k5fig .s1{fill:var(--s1)}.k5fig .s2{fill:var(--s2)}.k5fig .s3{fill:var(--s3)}
""".strip()
W, X0, X1, TOP, ROW = 760, 250, 700, 104, 30


def mark(kind, x, y, tip=""):
    t = f"<title>{html.escape(tip)}</title>" if tip else ""
    if kind == "s1":
        return f'<circle class="m s1" cx="{x:.1f}" cy="{y:.1f}" r="5.5">{t}</circle>'
    if kind == "s2":
        return (f'<rect class="m s2" x="{x - 4.6:.1f}" y="{y - 4.6:.1f}" width="9.2" height="9.2" '
                f'transform="rotate(45 {x:.1f} {y:.1f})">{t}</rect>')
    return f'<rect class="m s3" x="{x - 5:.1f}" y="{y - 5:.1f}" width="10" height="10" rx="1.5">{t}</rect>'


def figure(title, sub, cols, note):
    """cols: {"base" | "long" | "ours": {dimension or "mean of ten": pass rate}}; a series may be missing."""
    rows = [k for k in RT.DIMS + ["mean of ten"] if any(k in cols.get(s, {}) for s, _, _ in SERIES)]
    ys, y = {}, TOP
    for k in rows:
        y += 14 if k == "mean of ten" else 0
        ys[k] = y
        y += ROW
    bottom = y - ROW / 2 + 6
    height = int(bottom + 74)
    px = lambda v: X0 + (X1 - X0) * v  # noqa: E731
    o = [f'<svg class="k5fig" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" width="{W}" height="{height}" role="img" '
         f'aria-label="{html.escape(title)}">',
         f"<title>{html.escape(title)}</title>", f"<desc>{html.escape(sub + ' ' + note)}</desc>", f"<style>{STYLE}</style>",
         f'<rect class="bg" width="{W}" height="{height}" rx="8"/>',
         f'<text class="title" x="20" y="28">{html.escape(title)}</text>',
         f'<text class="sub" x="20" y="47">{html.escape(sub)}</text>']
    kx = 26
    for name, label, cls in SERIES:
        if name in cols:
            o.append(mark(cls, kx, 70) + f'<text class="key" x="{kx + 11}" y="74">{html.escape(label)}</text>')
            kx += 30 + 6.9 * len(label)
    for v in (0, .25, .5, .75, 1):
        o.append(f'<line class="{"axis" if v == 0 else "grid"}" x1="{px(v):.1f}" x2="{px(v):.1f}" y1="{TOP - 16}" y2="{bottom:.1f}"/>')
        o.append(f'<text class="tick" x="{px(v):.1f}" y="{bottom + 17:.1f}" text-anchor="middle">{v:g}</text>')
    o.append(f'<text class="tick" x="{(X0 + X1) / 2:.1f}" y="{bottom + 34:.1f}" text-anchor="middle">pass rate</text>')
    if "mean of ten" in ys:
        o.append(f'<line class="grid" x1="20" x2="{X1}" y1="{ys["mean of ten"] - ROW / 2 - 7:.1f}" y2="{ys["mean of ten"] - ROW / 2 - 7:.1f}"/>')
    for k in rows:
        y = ys[k]
        o.append(f'<text class="row{" mean" if k == "mean of ten" else ""}" x="20" y="{y + 4.5}">{html.escape(SHORT[k])}</text>')
        xs = {s: px(cols[s][k]) for s, _, _ in SERIES if k in cols.get(s, {})}
        if "base" in xs and "ours" in xs:
            o.append(f'<line class="link" x1="{xs["base"]:.1f}" x2="{xs["ours"]:.1f}" y1="{y}" y2="{y}"/>')
        for s, label, cls in SERIES:
            if s in xs:
                o.append(mark(cls, xs[s], y, f"{label}: {SHORT[k]}, {cols[s][k]:.3f}"))
        if "ours" in xs:
            x, w = xs["ours"], 36
            others = [v for s, v in xs.items() if s != "ours"]
            free = lambda a, b: not any(a - 7 <= v <= b + 7 for v in others)  # noqa: E731
            text = f"{cols['ours'][k]:.3f}"
            right = f'<text class="val" x="{x + 10:.1f}" y="{y + 4.2}">{text}</text>'
            left = f'<text class="val" x="{x - 10:.1f}" y="{y + 4.2}" text-anchor="end">{text}</text>'
            sides = [(free(x + 10, x + 10 + w), right), (free(x - 10 - w, x - 10), left)]
            if xs.get("base", x) > x:  # keep the value off the joining line where the other side is free
                sides.reverse()
            o.append(next((t for ok, t in sides if ok), f'<text class="val" x="{x:.1f}" y="{y - 9.5}" text-anchor="middle">{text}</text>'))
    o.append(f'<text class="sub" x="20" y="{height - 12}">{html.escape(note)}</text>')
    o.append("</svg>")
    return "\n".join(o) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default=os.path.join(HERE, "..", "results", "final"))
    ap.add_argument("--out", default=os.path.join(HERE, "..", "docs", "figures"))
    ap.add_argument("--judge", default="test_seed_0", help="name of the judge file to draw")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    arms = RT.load_arms(a.root).get("test", {})
    sc = RT.scorer_columns(arms)
    long_name = "base_long" if "base_long" in sc else "base_long_tinker"
    pick = {"base": "base", "long": long_name, "ours": "ours"}
    cols = {s: sc[m] for s, m in pick.items() if m in sc}
    seeds = {s: sorted(arms[m]) for s, m in pick.items() if m in arms}
    n = sorted({len(v) for v in seeds.values()})
    sub = ("Share of dialogues that pass, test split, " + (f"mean of {n[0]} seeds" if len(n) == 1 else "mean over each model's seeds")
           + " of 360 dialogues. Value shown: trained model.")
    note = "The long-prompt base model was run on the Tinker endpoint, the other two on one H200." if long_name.endswith("tinker") else ""
    out = {"scorer_test.svg": figure("Deterministic scorer: pass rate by dimension", sub, cols, note)}
    by = RT.load_judge(a.root).get(a.judge)
    if by:
        jc = RT.judge_columns(by)
        jcols = {s: jc[m] for s, m in pick.items() if m in jc}
        checks = sorted({sum(len(v) for v in by[m].values()) for m in pick.values() if m in by})
        where = a.judge.replace("_", " ")
        out["judge_test.svg"] = figure("Outside judge (gpt-6.2-sol): pass rate by dimension",
                                       f"Share of checks the judge passes, {where}, {' or '.join(str(c) for c in checks)} checks a model. "
                                       "Value shown: trained model.", jcols, note)
    for name, svg in out.items():
        with open(os.path.join(a.out, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(svg)
        print(os.path.join(a.out, name), f"{len(svg):,} characters")
    print({s: seeds[s] for s in seeds})


if __name__ == "__main__":
    main()
