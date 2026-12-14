"""Open models against ours on the rules / reads-the-child plane (outside judge, test seed 0).

    python k5_tutor/scripts/make_open_figure.py [--open results/open_models/judge_test_seed_0/judgments.jsonl]

Same axes and bootstrap as make_tradeoff.py. Open models: 12 dialogues per situation type, one seed; ours 24.
Writes docs/figures/tradeoff_open.svg and tradeoff_open.md.
"""
import argparse
import collections
import os

from make_tradeoff import FINAL, HERE, OURS, STYLE, load, mark, with_ci

# label side per open model (long-prompt point): (dx, dy, anchor)
LAB = {"GLM-5.4": (9, -5, "start"), "muse-spark-open": (-9, -6, "end"), "MiniMax-M3": (-4, 17, "end"),
       "Kimi-K3.1-Pro": (9, -6, "start"), "Qwen3.8-27B": (-9, 4, "end"), "gemma-3-27b-it": (9, 4, "start"),
       "gpt-oss-120b": (-9, 4, "end")}
NAME = {"muse-spark-open": "Muse Spark", "gemma-3-27b-it": "Gemma 3 27B", "Qwen3.8-27B": "Qwen3.8 27B",
        "GLM-5.4": "GLM 5.4", "Kimi-K3.1-Pro": "Kimi K3.1 Pro", "MiniMax-M3": "MiniMax M3", "gpt-oss-120b": "gpt-oss-120b"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--open", default=os.path.join(HERE, "..", "results", "open_models", "judge_test_seed_0", "judgments.jsonl"))
    ap.add_argument("--out", default=os.path.join(HERE, "..", "docs", "figures"))
    a = ap.parse_args()
    ext = collections.defaultdict(dict)
    for model, d in load(a.open).items():
        name, level = model.rsplit("_L", 1)
        ext[name][level] = with_ci(d)
    pts = {OURS[m]: with_ci(d) for m, d in load(os.path.join(FINAL, "test_seed_0.jsonl")).items() if m in OURS}

    size, ox, oy = 380, 80, 120
    width, height = ox + size + 175, oy + size + 70
    X = lambda v: ox + v * size  # noqa: E731
    Y = lambda v: oy + size - v * size  # noqa: E731
    css = (":root{} svg.k5fig{--ink:#191919;--ink2:#666666;--grid:#e7e7e7;--surface:#ffffff;--s1:#257de0;--s2:#f47230;"
           "--s3:#00b894;--other:#8a8a8a;font-family:system-ui,-apple-system,'Segoe UI',sans-serif;background:var(--surface)}"
           "@media (prefers-color-scheme:dark){svg.k5fig{--ink:#efefef;--ink2:#9c9c9c;--grid:#303030;--surface:#191919;"
           "--s1:#338ced;--s2:#e76624;--s3:#00a888;--other:#7a7a7a}}"
           ".k5fig .title{font-size:15px;font-weight:600;fill:var(--ink)}.k5fig .sub{font-size:12px;fill:var(--ink2)}"
           ".k5fig .tick{font-size:11px;fill:var(--ink2)}.k5fig .axl{font-size:12px;fill:var(--ink2)}"
           ".k5fig .grid{stroke:var(--grid);stroke-width:1}.k5fig .olink{stroke:var(--other);stroke-width:1;opacity:.6}"
           ".k5fig .ci{stroke:var(--ink2);stroke-width:1.5;opacity:.6}.k5fig .leg{font-size:12px;fill:var(--ink)}"
           ".k5fig .olab{font-size:11px;fill:var(--ink2);stroke:var(--surface);stroke-width:3;paint-order:stroke}"
           ".k5fig .val{font-size:11px;font-weight:600;fill:var(--ink);stroke:var(--surface);stroke-width:3;paint-order:stroke}")
    o = [f'<svg class="k5fig" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" '
         f'aria-label="Open models and ours, follows the rules against reads the child"><style>{css}</style>',
         f'<rect width="{width}" height="{height}" fill="var(--surface)"/>',
         '<text class="title" x="20" y="26">Seven open models and ours on the same test set</text>',
         '<text class="sub" x="20" y="45">Outside judge (gpt-6.2-sol), test seed 0. Open models: 12 dialogues per type; ours: 24.</text>',
         '<text class="sub" x="20" y="62">Grey line joins each open model\'s one-line prompt (dot) to its long prompt (diamond).</text>']
    lx = 20
    for key in ("base1", "base3", "ours"):
        label, shape, fill = STYLE[key]
        label = label.replace("Base model", "Inkling base").replace("Trained model", "Ours, trained")
        o.append(mark(shape, lx + 6, 84, fill))
        o.append(f'<text class="leg" x="{lx + 18}" y="88">{label}</text>')
        lx += 26 + len(label) * 6.1
    for t in (0, .25, .5, .75, 1):
        o.append(f'<line class="grid" x1="{X(t):.1f}" x2="{X(t):.1f}" y1="{oy}" y2="{oy + size}"/>')
        o.append(f'<line class="grid" x1="{ox}" x2="{ox + size}" y1="{Y(t):.1f}" y2="{Y(t):.1f}"/>')
        o.append(f'<text class="tick" x="{X(t):.1f}" y="{oy + size + 16}" text-anchor="middle">{t:g}</text>')
        o.append(f'<text class="tick" x="{ox - 8}" y="{Y(t) + 4:.1f}" text-anchor="end">{t:g}</text>')
    o.append(f'<text class="axl" x="{ox + size / 2}" y="{oy + size + 38}" text-anchor="middle">Reads the child (2, 8, 9, 10) →</text>')
    o.append(f'<text class="axl" transform="translate({ox - 40},{oy + size / 2}) rotate(-90)" text-anchor="middle">Follows the rules (4, 5, 6, 7) →</text>')
    table = ["| Model | Prompt | Follows the rules [95% CI] | Reads the child [95% CI] |", "|---|---|---|---|"]
    for m in sorted(ext, key=lambda k: -ext[k].get("3", ((0, 0), 0))[0][0]):
        lv = ext[m]
        (r1, c1), _ = lv["1"]
        (r3, c3), _ = lv["3"]
        o.append(f'<line class="olink" x1="{X(c1):.1f}" y1="{Y(r1):.1f}" x2="{X(c3):.1f}" y2="{Y(r3):.1f}"/>')
        for level in ("1", "3"):
            (r, c), ((rl, rh), (cl, ch)) = lv[level]
            p = "one-line" if level == "1" else "long"
            table.append(f"| {NAME.get(m, m)} | {p} | {r:.3f} [{rl:.2f}, {rh:.2f}] | {c:.3f} [{cl:.2f}, {ch:.2f}] |")
            o.append(f'<g><title>{NAME.get(m, m)}, {p} prompt: rules {r:.3f}, child {c:.3f}</title>'
                     + mark("circle" if level == "1" else "diamond", X(c), Y(r), "var(--other)", 3 if level == "1" else 4) + "</g>")
        dx, dy, anc = LAB.get(m, (9, 4, "start"))
        o.append(f'<text class="olab" x="{X(c3) + dx:.1f}" y="{Y(r3) + dy:.1f}" text-anchor="{anc}">{NAME.get(m, m)}</text>')
    for key in ("base1", "base3", "ours"):
        (r, c), ((rl, rh), (cl, ch)) = pts[key]
        label, shape, fill = STYLE[key]
        table.append(f"| {label.split(',')[0].replace('Base model', 'Inkling base').replace('Trained model', 'Ours, trained')} | "
                     f"{'long' if key == 'base3' else 'one-line'} | {r:.3f} [{rl:.2f}, {rh:.2f}] | {c:.3f} [{cl:.2f}, {ch:.2f}] |")
        o.append(f'<line class="ci" x1="{X(cl):.1f}" x2="{X(ch):.1f}" y1="{Y(r):.1f}" y2="{Y(r):.1f}"/>')
        o.append(f'<line class="ci" x1="{X(c):.1f}" x2="{X(c):.1f}" y1="{Y(rl):.1f}" y2="{Y(rh):.1f}"/>')
        o.append(f'<g><title>{label}: rules {r:.3f}, child {c:.3f}</title>' + mark(shape, X(c), Y(r), fill) + "</g>")
        o.append(f'<text class="val" x="{X(c) - 10:.1f}" y="{Y(r) - 9:.1f}" text-anchor="end">{r:.2f}, {c:.2f}</text>')
    o.append("</svg>")
    with open(os.path.join(a.out, "tradeoff_open.svg"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(o))
    with open(os.path.join(a.out, "tradeoff_open.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(table) + "\n")
    print("\n".join(table))


if __name__ == "__main__":
    main()
