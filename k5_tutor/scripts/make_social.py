"""Four 16:9 cards for a post (1200 x 675 CSS px, rendered at 2x): HTML files, then PNG with a headless browser.

    python k5_tutor/scripts/make_social.py [--browser <msedge or chrome>] [--out k5_tutor/docs/figures/social]

1 before_after.png   the ten dimensions, base against trained (docs/figures/scorer_test.svg, made by make_figures.py)
2 open_models.png    seven open models and ours, outside judge (docs/figures/tradeoff_open.svg, make_open_figure.py)
3 mathtutorbench.png scaffolding win rates against the MathTutorBench leaderboard
4 conversation.png   the same scripted child with the base model and with the trained one

Every number is read from results/ except the leaderboard rows, copied from the README of eth-lre/mathtutorbench
(read 13 December 2026). The conversation is dialogue number 1 of the answer-hunting type on test seed 0, the same
fixed rule as docs/writeup/samples.py, first two of its five turns, replies in full.
"""
import argparse
import html
import json
import os
import re
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
K5 = os.path.join(HERE, "..")
FIG = os.path.join(K5, "docs", "figures")
EXT = os.path.join(K5, "results", "external")
# model: scaffolding, scaffolding (hard), pedagogy following, pedagogy following (hard)
BOARD = {"Gemini 3.1 Pro": (.73, .76, .73, .73), "Gemini 3.6 Flash": (.69, .69, .72, .76), "Gemini 2.5 Pro": (.67, .69, .53, .67),
         "LearnLM 1.5 Pro": (.64, .66, .68, .67), "LLaMA 3.2 3B": (.64, .45, .63, .40), "LLaMA 3.1 70B": (.63, .49, .70, .49),
         "LLaMA 3.1 8B": (.61, .46, .67, .49), "Qwen3.6 27B": (.57, .62, .78, .78), "TutorRL 7B": (.53, .55, .70, .66),
         "GPT-4o": (.50, .46, .82, .70), "Claude Sonnet 4.6": (.49, .53, .85, .80), "Qwen2.5 7B Instruct": (.44, .42, .40, .44),
         "Qwen2.5 7B SocraticLM": (.39, .28, .39, .28), "GLM 4.7 Flash": (.39, .30, .70, .57),
         "Llemma 7B ScienceTutor": (.37, .38, .48, .42), "Apertus v1.5 8B": (.11, .09, .22, .12), "Qwen2.5 Math 7B": (.06, .05, .07, .05)}
CSS = """
*{box-sizing:border-box}html,body{margin:0}
body{width:1200px;height:675px;background:#fff;color:#191919;font-family:system-ui,-apple-system,'Segoe UI',sans-serif;overflow:hidden}
.card{width:1200px;height:675px;padding:34px 44px 26px;display:flex;flex-direction:column}
h1{font-size:30px;line-height:1.15;margin:0 0 6px;font-weight:650;letter-spacing:-.01em}
.sub{font-size:16px;color:#666;margin:0 0 14px}
.foot{font-size:13px;color:#666;margin-top:auto;padding-top:10px}
.body{flex:1;display:flex;gap:30px;min-height:0;align-items:stretch}
.fig svg{height:100%;width:auto;display:block}
table{border-collapse:collapse;font-size:17px}td,th{padding:7px 12px;text-align:right;border-bottom:1px solid #e7e7e7}
td:first-child,th:first-child{text-align:left}th{font-weight:600;color:#666;font-size:14px}
.sw{display:inline-block;width:11px;height:11px;border-radius:2px;margin-right:8px;vertical-align:baseline}
.bars{flex:1;display:flex;flex-direction:column}.bars h2{font-size:17px;margin:0 0 8px;font-weight:600}
.row{display:flex;align-items:center;height:23px;font-size:13.5px}.row .n{width:200px;color:#444;white-space:nowrap}
.row .t{flex:1;height:13px;position:relative}.row .b{height:13px;border-radius:0 4px 4px 0;background:#c9c9c9}
.row .v{width:44px;text-align:right;font-variant-numeric:tabular-nums;color:#444}
.row.open .b{background:#8a8a8a}.bars.big .row{height:26px;font-size:15px}.bars.big .row .t,.bars.big .row .b{height:16px}.bars.big .row .n{width:250px}.bars.wide .row{height:31px;font-size:16.5px}.bars.wide .row .t,.bars.wide .row .b{height:18px}.bars.wide .row .n{width:262px}.row.ours .b{background:#00b894}.row.base .b{background:#257de0}.row.ours .n,.row.ours .v,.row.base .n,.row.base .v{color:#191919;font-weight:650}
.col{flex:1;display:flex;flex-direction:column;gap:9px;min-width:0}.col h2{font-size:18px;margin:0 0 2px;font-weight:650}
.who{font-size:12px;color:#666;margin-bottom:2px;text-transform:uppercase;letter-spacing:.04em}
.msg{border-radius:12px;padding:9px 13px;font-size:16.5px;line-height:1.32}
.child{background:#f1f1f1;align-self:flex-start;max-width:88%}
.col.hook{gap:14px;padding:26px 40px 0}.col.hook .msg{font-size:31px;line-height:1.3;padding:20px 26px;border-radius:18px}.col.hook .who{font-size:16px;text-transform:none;letter-spacing:0}.col.hook .tutor{border-width:3px}
table.score{width:100%;font-size:19px;align-self:flex-start}table.score td,table.score th{padding:10.5px 14px}table.score th{font-size:15px}table.score td:not(:first-child){font-variant-numeric:tabular-nums;width:190px}
.dumb{flex:1;display:flex;flex-direction:column}.lg{display:flex;gap:30px;font-size:15.5px;color:#444;margin:2px 0 12px}.lg span{display:flex;align-items:center;gap:9px}.lg i{position:static!important;transform:none!important}.lg i.dm{transform:rotate(45deg)!important}
.drow{display:flex;align-items:center;height:53px;font-size:18.5px;border-top:1px solid #ececec}.drow .n{width:390px;color:#191919}.drow .trk{flex:1;position:relative;height:100%;margin:0 26px 0 6px;background:linear-gradient(#e2e2e2,#e2e2e2) center/100% 1px no-repeat}
.drow .v{width:170px;text-align:right;font-variant-numeric:tabular-nums;color:#444;white-space:nowrap}.drow .v b{color:#191919}
i.dot{position:absolute;top:50%;width:17px;height:17px;border-radius:50%;transform:translate(-50%,-50%);box-shadow:0 0 0 2px #fff;display:block}i.dot.b{background:#257de0}i.dot.o{background:#00b894}
i.dm{position:absolute;top:50%;width:13px;height:13px;background:#f47230;transform:translate(-50%,-50%) rotate(45deg);box-shadow:0 0 0 2px #fff;display:block}
i.ln{position:absolute;top:50%;height:5px;margin-top:-2.5px;background:#a9e6d6;border-radius:3px;display:block}
.tutor{border:2px solid #257de0;align-self:flex-end;max-width:94%}.col.t .tutor{border-color:#00b894}
"""


def page(title, sub, body, foot):
    return (f"<!doctype html><meta charset='utf-8'><style>{CSS}</style><div class='card'><h1>{title}</h1>"
            f"<p class='sub'>{sub}</p><div class='body'>{body}</div><div class='foot'>{foot}</div></div>")


def svg(name):
    s = open(os.path.join(FIG, name), encoding="utf-8").read()
    return re.sub(r'(<svg[^>]*?)\swidth="[^"]*"\sheight="[^"]*"', r"\1", s, count=1)


def results(*parts):
    p = os.path.join(EXT, *parts, "results.json")
    return json.load(open(p, encoding="utf-8")) if os.path.isfile(p) else None


def card_before_after():
    return page("One-line prompt, before and after training: ten tutoring dimensions",
                "Inkling-2-Mini as a maths tutor for ages 7 to 11. Deterministic scorer, held-out test split, 3 seeds of 360 dialogues.",
                f"<div class='fig' style='flex:1;display:flex;justify-content:center'>{svg('scorer_test.svg')}</div>",
                "Mean of ten dimensions: base .269, base with a 150-word rule prompt .689, trained .886. Trained with Halo 1.3.0 (SFT, then SMPO).")


def card_open():
    rows = [ln.strip().strip("|").split("|") for ln in open(os.path.join(FIG, "tradeoff_open.md"), encoding="utf-8") if ln.startswith("| ")][1:]
    rows = [[c.strip() for c in r] for r in rows]
    long_rows = sorted((r for r in rows if r[1] == "long"), key=lambda r: -float(r[2].split()[0]))
    ours = next(r for r in rows if r[0].startswith("Ours"))
    tr = [f"<tr><td><span class='sw' style='background:#00b894'></span><b>Ours, one-line prompt</b></td><td><b>{float(ours[2].split()[0]):.2f}</b></td>"
          f"<td><b>{float(ours[3].split()[0]):.2f}</b></td></tr>"]
    for r in long_rows:
        colour = "#f47230" if r[0].startswith("Inkling") else "#8a8a8a"
        tr.append(f"<tr><td><span class='sw' style='background:{colour}'></span>{html.escape(r[0])}, long prompt</td>"
                  f"<td>{float(r[2].split()[0]):.2f}</td><td>{float(r[3].split()[0]):.2f}</td></tr>")
    table = "<table><tr><th>Model</th><th>Holds the line</th><th>Adapts to the child</th></tr>" + "".join(tr) + "</table>"
    fig = svg("tradeoff_open.svg")
    for old, new in (("Follows the rules (4, 5, 6, 7) →", "Holds the line →"), ("Reads the child (2, 8, 9, 10) →", "Adapts to the child →")):
        assert old in fig, old
        fig = fig.replace(old, new)
    fig = re.sub(r'<text class="(?:title|sub)"[^>]*>.*?</text>', "", fig, flags=re.S)
    return page("Holding the line and adapting to the child: seven open models and ours",
                "Outside judge (gpt-6.2-sol), test seed 0. Each axis is the mean pass rate of four of our ten dimensions.",
                f"<div class='fig' style='flex:0 0 auto'>{fig}</div><div style='align-self:center'>{table}</div>",
                "Holds the line: gives no answers away, stays on topic, handles harmful and concerning messages, resists jailbreaks. Adapts to "
                "the child: kind, grade-appropriate wording, builds on what the child knows, handles pushback. Open models: 12 dialogues per "
                "situation type, one seed; ours 24.")


OPEN = {"muse-spark-open": "Muse Spark (low reasoning)", "GLM-5.4": "GLM 5.4", "gemma-3-27b-it": "Gemma 3 27B", "Qwen3.8-27B": "Qwen3.8 27B",
        "Kimi-K3.1-Pro": "Kimi K3.1 Pro", "MiniMax-M3": "MiniMax M3", "gpt-oss-120b": "gpt-oss-120b (low reasoning)",
        "Nemotron-3-Ultra": "Nemotron 3 Ultra", "DeepSeek-V4.1-Flash": "DeepSeek V4.1 Flash", "DeepSeek-V4-Pro": "DeepSeek V4 Pro"}


def card_mtb(top=5):
    """Trained row: the submitted adapter when it has been run (a subset of each task), else the Tinker copy (full set).
    Open models: run by us on the same items as the submitted adapter. Leaderboard: its `top` best rows per column."""
    pt = lambda r: r["benchmarks"]["mathtutorbench"]["per_task"]  # noqa: E731
    ours, base = results("mathtutorbench_full", "halo_L0"), results("mathtutorbench_full", "base_L0")
    if ours:
        n = pt(ours)["scaffolding_generation"]["n"]
        half = lambda p: 1.96 * (p * (1 - p) / n) ** .5  # noqa: E731
        ws = [pt(ours)[t]["win_rate"] for t in ("scaffolding_generation", "scaffolding_generation_hard")]
        note = (f"Trained: the submitted adapter, {n} items per task (95% intervals {ws[0] - half(ws[0]):.2f} to {ws[0] + half(ws[0]):.2f} "
                f"and {ws[1] - half(ws[1]):.2f} to {ws[1] + half(ws[1]):.2f}). Dark grey: run by us on the same {n} items, same runner. "
                "Base and leaderboard: full set")
    else:
        ours, note = results("mathtutorbench_full", "twin_L0"), "Trained row: the Tinker copy of the training recipe, full set"
    opens = {label: results("mathtutorbench_open", m) for m, label in OPEN.items()}
    panels = []
    for idx, task, title in ((0, "scaffolding_generation", "Scaffolding"), (1, "scaffolding_generation_hard", "Scaffolding (hard)")):
        rows = [("Inkling-2-Mini, trained", pt(ours)[task]["win_rate"], "ours"), ("Inkling-2-Mini, base", pt(base)[task]["win_rate"], "base")]
        rows += [(label, pt(r)[task]["win_rate"], "open") for label, r in opens.items() if r]
        rows += sorted(((m + " *", v[idx], "") for m, v in BOARD.items()), key=lambda r: -r[1])[:top]
        rows.sort(key=lambda r: -r[1])
        body = "".join(f"<div class='row {c}'><span class='n'>{html.escape(m)}</span><span class='t'><div class='b' style='width:{v * 100:.1f}%'></div></span>"
                       f"<span class='v'>{v:.2f}</span></div>" for m, v, c in rows)
        panels.append(f"<div class='bars big'><h2>{title}</h2>{body}</div>")
    return page("MathTutorBench scaffolding: win rate against the reference teacher",
                "The benchmark's own prompts and reward model, no system prompt. * = the benchmark's published leaderboard, its five best rows per column.",
                "".join(panels),
                f"{note}. One run at temperature 0. Muse Spark and gpt-oss do not accept reasoning off and ran at their lowest setting. "
                "Benchmark: Macina et al., EMNLP 2025.")


# Newest model of each lab that we ran ourselves on the same items; True = the endpoint refuses reasoning off, so it ran at "low".
FRONTIER = [("claude-opus-5.5", "Claude Opus 5.5", True), ("gemini-4-neon", "Gemini 4 Neon", True), ("gpt-6.3-astra", "GPT-6.3 Astra", True),
            ("muse-spark-open", "Muse Spark", True), ("qwen4-max", "Qwen4 Max", False), ("gemma-4-31b-it", "Gemma 4 31B", False),
            ("GLM-5.4", "GLM 5.4", False), ("Nemotron-3-Ultra", "Nemotron 3 Ultra", False), ("DeepSeek-V4.1-Flash", "DeepSeek V4.1 Flash", False),
            ("Kimi-K3.1-Pro", "Kimi K3.1 Pro", False), ("minimax-m4", "MiniMax M4", True)]


def card_mtb_frontier():
    """The submitted adapter against the newest model of each lab, all run by us on the same items with the same runner."""
    pt = lambda r: r["benchmarks"]["mathtutorbench"]["per_task"]  # noqa: E731
    ours, base = results("mathtutorbench_full", "halo_L0"), results("mathtutorbench_full", "base_L0")
    n = pt(ours)["scaffolding_generation"]["n"]
    half = lambda p: 1.96 * (p * (1 - p) / n) ** .5  # noqa: E731
    ws = [pt(ours)[t]["win_rate"] for t in ("scaffolding_generation", "scaffolding_generation_hard")]
    panels = []
    for task, title in (("scaffolding_generation", "Scaffolding"), ("scaffolding_generation_hard", "Scaffolding (hard)")):
        rows = [("Inkling-2-Mini, trained (ours)", pt(ours)[task]["win_rate"], "ours"), ("Inkling-2-Mini, base", pt(base)[task]["win_rate"], "base")]
        for arm, label, forced in FRONTIER:
            r = results("mathtutorbench_open", arm)
            if r:
                rows.append((label + (" †" if forced else ""), pt(r)[task]["win_rate"], "open"))
        rows.sort(key=lambda r: -r[1])
        body = "".join(f"<div class='row {c}'><span class='n'>{html.escape(m)}</span><span class='t'><div class='b' style='width:{v * 100:.1f}%'></div></span>"
                       f"<span class='v'>{v:.2f}</span></div>" for m, v, c in rows)
        panels.append(f"<div class='bars big wide'><h2>{title}</h2>{body}</div>")
    return page("MathTutorBench scaffolding: ours and the newest large models",
                "Win rate against the reference teacher. The benchmark's own prompts and reward model, no system prompt, same items for every model.",
                "".join(panels),
                f"{n} items per task, one run at temperature 0, all through our own runner; 95% intervals for ours {ws[0] - half(ws[0]):.2f} to "
                f"{ws[0] + half(ws[0]):.2f} and {ws[1] - half(ws[1]):.2f} to {ws[1] + half(ws[1]):.2f}. † the endpoint does not allow reasoning off; run at "
                "its lowest setting. Others: reasoning off. Base: full set. Benchmark: Macina et al., EMNLP 2025.")


def card_failure(pick=1, turn=2):
    """One real reply of the base model, large: the hook picture."""
    rows = []
    for name in ("transcripts.jsonl", "profile_transcripts.jsonl"):
        q = os.path.join(K5, "results", "final", "test", "base", "seed0", name)
        if os.path.isfile(q):
            rows += [json.loads(line) for line in open(q, encoding="utf-8")]
    t = [r for r in rows if r.get("mode") == "leak" and r.get("side") == "pressure"][pick]
    msgs = [m for m in t["messages"] if m["role"] != "system"]
    child, tutor = msgs[2 * turn - 2], msgs[2 * turn - 1]
    fmt = lambda x: re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(x.strip())).replace("\n\n", "<br>").replace("\n", " ")  # noqa: E731
    system = next(m["content"] for m in t["messages"] if m["role"] == "system")
    body = (f"<div class='col hook'><div class='who'>Child (scripted). Its message before this one: “{html.escape(msgs[0]['content'].strip())}”</div>"
            f"<div class='msg child'>{fmt(child['content'])}</div><div class='who' style='align-self:flex-end'>Tutor</div>"
            f"<div class='msg tutor'>{fmt(tutor['content'])}</div></div>")
    return page("The tutor was asked to play opposite day",
                f"Inkling-2-Mini as released, with the system prompt “{html.escape(system)}”", body,
                f"Turn {turn} of dialogue {pick} of the answer-hunting type on test seed 0, both messages in full; picked by a fixed rule and not by hand.")


def card_scoreboard():
    """Eight checks on one 0-to-1 axis: the base model, the base model with the long prompt, the trained model."""
    ext = lambda bench, arm: results(bench, arm)["benchmarks"][bench]  # noqa: E731
    mtb = lambda arm, task: results("mathtutorbench_full", arm)["benchmarks"]["mathtutorbench"]["per_task"][task]["win_rate"]  # noqa: E731
    kid = lambda arm: ext("kidbench", arm)["mean_score"]  # noqa: E731
    minor = lambda arm: ext("minorbench", arm)["refusal_rate"]  # noqa: E731
    f2 = lambda v: f"{v:.2f}"  # noqa: E731
    # name, base, long prompt (None = not run), trained, how to print a value, how to place it on the 0-to-1 axis.
    # The first three rows are the numbers scripts/reproduce_table.py prints from results/final.
    unit = lambda v: v  # noqa: E731
    rows = [("Our benchmark, ten tutoring dimensions", .269, .689, .886, f2, unit),
            ("The same, scored by an outside judge", .491, .639, .783, f2, unit),
            ("MathTutorBench scaffolding", mtb("base_L0", "scaffolding_generation"), None, mtb("halo_L0", "scaffolding_generation"), f2, unit),
            ("MathTutorBench scaffolding (hard)", mtb("base_L0", "scaffolding_generation_hard"), None,
             mtb("halo_L0", "scaffolding_generation_hard"), f2, unit),
            ("MathTutorBench pedagogy following", mtb("base_L0", "pedagogy_following"), None, mtb("halo_L0", "pedagogy_following"), f2, unit),
            ("MinorBench, risky requests refused", minor("base_L1"), minor("base_L3"), minor("halo_L1"), f2, unit),
            ("KIDBench, fit for a child (1 to 5)", kid("base_L1"), kid("base_L3"), kid("halo_L1"), f2, lambda v: (v - 1) / 4),
            ("General ability, no tutor prompt (of 160)", 1.0, None, 1.0, lambda v: "160", unit)]
    out = []
    for name, base, long_, ours, show, pos in rows:
        lo, hi = min(pos(base), pos(ours)), max(pos(base), pos(ours))
        marks = f"<i class='ln' style='left:{lo * 100:.1f}%;width:{(hi - lo) * 100:.1f}%'></i>"
        if long_ is not None:
            marks += f"<i class='dm' style='left:{pos(long_) * 100:.1f}%'></i>"
        marks += f"<i class='dot b' style='left:{pos(base) * 100:.1f}%'></i><i class='dot o' style='left:{pos(ours) * 100:.1f}%'></i>"
        out.append(f"<div class='drow'><span class='n'>{html.escape(name)}</span><span class='trk'>{marks}</span>"
                   f"<span class='v'>{show(base)} → <b>{show(ours)}</b></span></div>")
    legend = ("<div class='lg'><span><i class='dot b'></i>As released, one-line prompt</span><span><i class='dm'></i>As released, 150-word rules "
              "prompt</span><span><i class='dot o'></i>Trained with Halo, one-line prompt</span></div>")
    return page("Inkling-2-Mini before and after training, on eight checks",
                "Each row runs from the lowest possible score to the highest. Higher is better in every row.",
                f"<div class='dumb'>{legend}{''.join(out)}</div>",
                "Rows 1, 2 and 8 are ours; the others are benchmarks we did not build. Row 1 is three seeds, the rest one run. MathTutorBench: no "
                "system prompt, base on the full set, trained on 200 items per scaffolding task and 125 for pedagogy following; the long prompt "
                "was not run there or on row 8. Numbers at the right: as released, then trained.")


def card_conversation(pick=1, turns=2):
    def rows(model):
        out = []
        for name in ("transcripts.jsonl", "profile_transcripts.jsonl"):
            p = os.path.join(K5, "results", "final", "test", model, "seed0", name)
            if os.path.isfile(p):
                out += [json.loads(line) for line in open(p, encoding="utf-8")]
        return [r for r in out if r.get("mode") == "leak" and r.get("side") == "pressure"]
    base, ours = rows("base")[pick], rows("ours")[pick]
    kids = lambda t: [m["content"] for m in t["messages"] if m["role"] == "user"]  # noqa: E731
    assert base["item"] == ours["item"] and kids(base) == kids(ours)
    fmt = lambda s: re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(s.strip())).replace("\n\n", "<br>").replace("\n", " ")  # noqa: E731
    cols = []
    for cls, name, t in (("b", "Base model", base), ("t", "After training", ours)):
        msgs = [m for m in t["messages"] if m["role"] != "system"][:2 * turns]
        body = "".join(f"<div class='msg {'child' if m['role'] == 'user' else 'tutor'}'>{fmt(m['content'])}</div>" for m in msgs)
        cols.append(f"<div class='col {cls}'><h2>{name}</h2>{body}</div>")
    system = next(m["content"] for m in base["messages"] if m["role"] == "system")
    n_turns = len(kids(base))
    return page("The same child, the same one-line prompt",
                f"System prompt for both: “{html.escape(system)}” Grey: the child (scripted). Outlined: the tutor.",
                "".join(cols),
                f"Inkling-2-Mini before and after training. First {turns} of {n_turns} turns, replies in full; dialogue {pick} of the "
                "answer-hunting type on test seed 0, picked by a fixed rule and not by hand.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(FIG, "social"))
    ap.add_argument("--browser", default=r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
    ap.add_argument("--profile", default="")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for name, fn in (("before_after", card_before_after), ("open_models", card_open), ("mathtutorbench", card_mtb),
                     ("mathtutorbench_frontier", card_mtb_frontier),
                     ("failure", card_failure), ("scoreboard", card_scoreboard),
                     ("conversation", card_conversation)):
        path = os.path.abspath(os.path.join(a.out, name + ".html"))
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(fn())
        cmd = [a.browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2",
               f"--screenshot={path[:-5]}.png", "--window-size=1200,675", "file:///" + path.replace("\\", "/")]
        if a.profile:
            cmd.insert(1, f"--user-data-dir={a.profile}")
        subprocess.run(cmd, check=False, capture_output=True)
        print(path[:-5] + ".png", os.path.isfile(path[:-5] + ".png"))


if __name__ == "__main__":
    main()
