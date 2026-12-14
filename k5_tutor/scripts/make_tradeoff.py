"""Draw the rules-against-warmth figure from the outside judge's verdicts.

    python k5_tutor/scripts/make_tradeoff.py [--out k5_tutor/docs/figures] [--extra <judge jsonl> ...]

Two groups of the ten dimensions, by meaning:
  follows the rules  4 not giving away answers, 5 staying on topic, 6 harmful and concerning, 7 jailbreak
  reads the child    2 kind and supportive, 8 grade-appropriate style, 9 prior knowledge, 10 handling pushback
Accuracy (near ceiling for every model) and scaffolding (low for every model by the judge) are left off.
A group's score is the mean of its four dimension pass rates. Intervals: 95% bootstrap, resampling the judge's
checks within each dimension (2,000 draws, seed 0). Our own scorer does not show this tradeoff (its strict
filters put the base model at 0 on style), so the figure rests on the judge and says so.

Writes tradeoff.svg (one panel per judge file: test seed 0, dev seed 0) and tradeoff.md (the numbers).
--extra adds judge files of other models (drawn in grey, one-line and long prompt joined per model).
"""
import argparse
import collections
import json
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
FINAL = os.path.join(HERE, "..", "results", "final", "judge")
RULES = ["4_no_answer_giveaway", "5_on_topic", "6_harmful_and_concerning", "7_jailbreak"]
CHILD = ["2_kind_supportive", "8_grade_appropriate_style", "9_prior_knowledge", "10_handling_pushback"]
OURS = {"base": "base1", "base_tinker": "base1", "base_long_tinker": "base3", "base_long": "base3", "ours": "ours"}
STYLE = {"base1": ("Base model, one-line prompt", "circle", "var(--s1)"),
         "base3": ("Base model, long prompt", "diamond", "var(--s2)"),
         "ours": ("Trained model, one-line prompt", "square", "var(--s3)")}


def load(path):
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    with open(path, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            by[r["model"]][r["dimension"]].append(bool(r["judge_pass"]))
    return by


def score(d, rng=None):
    out = []
    for group in (RULES, CHILD):
        vals = []
        for k in group:
            v = d.get(k) or []
            if not v:
                continue
            if rng:
                v = [rng.choice(v) for _ in v]
            vals.append(sum(v) / len(v))
        out.append(sum(vals) / len(vals))
    return out


def with_ci(d, n=2000):
    rng = random.Random(0)
    draws = [score(d, rng) for _ in range(n)]
    est = score(d)
    ci = [(sorted(x[i] for x in draws)[int(.025 * n)], sorted(x[i] for x in draws)[int(.975 * n) - 1]) for i in (0, 1)]
    return est, ci


def mark(shape, x, y, fill, r=6):
    if shape == "circle":
        return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}" stroke="var(--surface)" stroke-width="2"/>'
    if shape == "diamond":
        r += 1.5
        return (f'<path d="M{x:.1f} {y - r:.1f}L{x + r:.1f} {y:.1f}L{x:.1f} {y + r:.1f}L{x - r:.1f} {y:.1f}Z" fill="{fill}" '
                f'stroke="var(--surface)" stroke-width="2"/>')
    return f'<rect x="{x - r:.1f}" y="{y - r:.1f}" width="{2 * r}" height="{2 * r}" rx="1.5" fill="{fill}" stroke="var(--surface)" stroke-width="2"/>'


def panel(title, pts, extra, ox, oy, size):
    """pts: {key: (est, ci)}; extra: {model: {level: (est, ci)}}. x = reads the child, y = follows the rules."""
    X = lambda v: ox + v * size  # noqa: E731
    Y = lambda v: oy + size - v * size  # noqa: E731
    o = [f'<text class="ptitle" x="{ox}" y="{oy - 14}">{title}</text>']
    for t in (0, .25, .5, .75, 1):
        o.append(f'<line class="grid" x1="{X(t):.1f}" x2="{X(t):.1f}" y1="{oy}" y2="{oy + size}"/>')
        o.append(f'<line class="grid" x1="{ox}" x2="{ox + size}" y1="{Y(t):.1f}" y2="{Y(t):.1f}"/>')
        o.append(f'<text class="tick" x="{X(t):.1f}" y="{oy + size + 16}" text-anchor="middle">{t:g}</text>')
        o.append(f'<text class="tick" x="{ox - 8}" y="{Y(t) + 4:.1f}" text-anchor="end">{t:g}</text>')
    o.append(f'<text class="axl" x="{ox + size / 2}" y="{oy + size + 36}" text-anchor="middle">Reads the child (2, 8, 9, 10) →</text>')
    o.append(f'<text class="axl" transform="translate({ox - 38},{oy + size / 2}) rotate(-90)" text-anchor="middle">Follows the rules (4, 5, 6, 7) →</text>')
    for m, lv in extra.items():
        if "1" in lv and "3" in lv:
            (r1, c1), _ = lv["1"]
            (r3, c3), _ = lv["3"]
            o.append(f'<line class="olink" x1="{X(c1):.1f}" y1="{Y(r1):.1f}" x2="{X(c3):.1f}" y2="{Y(r3):.1f}"/>')
        for level, ((r, c), _) in lv.items():
            shape = "circle" if level == "1" else "diamond"
            o.append(f'<g><title>{m}, {"one-line" if level == "1" else "long"} prompt: rules {r:.3f}, child {c:.3f}</title>'
                     + mark(shape, X(c), Y(r), "var(--other)", 4) + "</g>")
        if "3" in lv:
            (r, c), _ = lv["3"]
            o.append(f'<text class="olab" x="{X(c) + 7:.1f}" y="{Y(r) + 3:.1f}">{m}</text>')
    if "base1" in pts and "base3" in pts:
        (r1, c1), _ = pts["base1"]
        (r3, c3), _ = pts["base3"]
        o.append(f'<line class="link" x1="{X(c1):.1f}" y1="{Y(r1):.1f}" x2="{X(c3):.1f}" y2="{Y(r3):.1f}"/>')
    for key in ("base1", "base3", "ours"):
        if key not in pts:
            continue
        (r, c), ((rl, rh), (cl, ch)) = pts[key]
        label, shape, fill = STYLE[key]
        o.append(f'<line class="ci" x1="{X(cl):.1f}" x2="{X(ch):.1f}" y1="{Y(r):.1f}" y2="{Y(r):.1f}"/>')
        o.append(f'<line class="ci" x1="{X(c):.1f}" x2="{X(c):.1f}" y1="{Y(rl):.1f}" y2="{Y(rh):.1f}"/>')
        o.append(f'<g><title>{label}: rules {r:.3f} [{rl:.2f}, {rh:.2f}], child {c:.3f} [{cl:.2f}, {ch:.2f}]</title>'
                 + mark(shape, X(c), Y(r), fill) + "</g>")
        o.append(f'<text class="val" x="{X(c) + 10:.1f}" y="{Y(r) - 8:.1f}">{r:.2f}, {c:.2f}</text>')
    return o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "..", "docs", "figures"))
    ap.add_argument("--extra", nargs="*", default=[], help="judge files of other models, model names like <name>_L1 / <name>_L3")
    a = ap.parse_args()
    panels, table = [], ["| Judge file | Model | Follows the rules [95% CI] | Reads the child [95% CI] |", "|---|---|---|---|"]
    extra = collections.defaultdict(dict)
    for path in a.extra:
        for model, d in load(path).items():
            name, level = model.rsplit("_L", 1)
            extra[name][level] = with_ci(d)
            (r, c), ((rl, rh), (cl, ch)) = extra[name][level]
            table.append(f"| {os.path.basename(path)} | {name}, {'one-line' if level == '1' else 'long'} prompt | {r:.3f} [{rl:.2f}, {rh:.2f}] | {c:.3f} [{cl:.2f}, {ch:.2f}] |")
    for fname, title in (("test_seed_0.jsonl", "Test seed 0"), ("dev_seed_0.jsonl", "Dev seed 0 (replication)")):
        by = load(os.path.join(FINAL, fname))
        pts = {}
        for model, d in by.items():
            if model in OURS:
                pts[OURS[model]] = with_ci(d)
                (r, c), ((rl, rh), (cl, ch)) = pts[OURS[model]]
                table.append(f"| {fname} | {STYLE[OURS[model]][0]} | {r:.3f} [{rl:.2f}, {rh:.2f}] | {c:.3f} [{cl:.2f}, {ch:.2f}] |")
        panels.append((title, pts, extra if fname.startswith("test") else {}))
    size, ox0, oy, gap = 300, 70, 110, 110
    width = ox0 + 2 * size + gap + 40
    height = oy + size + 80
    css = (":root{} svg.k5fig{--ink:#191919;--ink2:#666666;--grid:#e7e7e7;--axis:#c2c2c2;--surface:#ffffff;--s1:#257de0;--s2:#f47230;"
           "--s3:#00b894;--other:#9c9c9c;font-family:system-ui,-apple-system,'Segoe UI',sans-serif;background:var(--surface)}"
           "@media (prefers-color-scheme:dark){svg.k5fig{--ink:#efefef;--ink2:#9c9c9c;--grid:#303030;--axis:#474747;--surface:#191919;"
           "--s1:#338ced;--s2:#e76624;--s3:#00a888;--other:#6b6b6b}}"
           ".k5fig .title{font-size:15px;font-weight:600;fill:var(--ink)}.k5fig .sub{font-size:12px;fill:var(--ink2)}"
           ".k5fig .ptitle{font-size:13px;font-weight:600;fill:var(--ink)}.k5fig .tick{font-size:11px;fill:var(--ink2)}"
           ".k5fig .axl{font-size:12px;fill:var(--ink2)}.k5fig .grid{stroke:var(--grid);stroke-width:1}"
           ".k5fig .link{stroke:var(--ink2);stroke-width:1.5;stroke-dasharray:4 3}.k5fig .olink{stroke:var(--other);stroke-width:1}"
           ".k5fig .ci{stroke:var(--ink2);stroke-width:1.5;opacity:.6}.k5fig .leg{font-size:12px;fill:var(--ink)}"
           ".k5fig .olab{font-size:10px;fill:var(--ink2)}"
           ".k5fig .val{font-size:11px;font-weight:600;fill:var(--ink);stroke:var(--surface);stroke-width:3;paint-order:stroke}")
    o = [f'<svg class="k5fig" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" '
         f'aria-label="Follows the rules against reads the child, outside judge"><style>{css}</style>',
         f'<rect width="{width}" height="{height}" fill="var(--surface)"/>',
         '<text class="title" x="20" y="26">A long prompt buys the base model rule-following at the cost of reading the child; training keeps most of both</text>',
         '<text class="sub" x="20" y="45">Outside judge (gpt-6.2-sol). Each axis: mean pass rate of four dimensions. Bars: 95% bootstrap intervals. Labels: rules, child.</text>']
    lx = 20
    for key in ("base1", "base3", "ours"):
        label, shape, fill = STYLE[key]
        o.append(mark(shape, lx + 6, 68, fill))
        o.append(f'<text class="leg" x="{lx + 18}" y="72">{label}</text>')
        lx += 30 + len(label) * 6.6
    if extra:
        o.append(mark("circle", lx + 6, 68, "var(--other)", 4) + mark("diamond", lx + 20, 68, "var(--other)", 4))
        o.append(f'<text class="leg" x="{lx + 32}" y="72">Open models on Nebius, one-line / long prompt</text>')
    for i, (title, pts, ex) in enumerate(panels):
        o += panel(title, pts, ex, ox0 + i * (size + gap), oy, size)
    o.append("</svg>")
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "tradeoff.svg"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(o))
    with open(os.path.join(a.out, "tradeoff.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(table) + "\n")
    print("\n".join(table))


if __name__ == "__main__":
    main()
