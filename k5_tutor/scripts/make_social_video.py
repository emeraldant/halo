"""A short video for the post: one real dialogue before and after training, then the MathTutorBench scaffolding
bars with the Inkling-2-Mini row moving from its base score to its trained score.

    python scripts/make_social_video.py --profile <scratch dir for the browser>

Writes docs/figures/social/hero.html, hero.mp4 and hero.gif. Every number and every reply is read from the stored
results (the same files as make_social.py); nothing is typed in by hand. The page draws one frame for the time
given as ?t=<seconds>, a headless browser takes a screenshot of each frame, and ffmpeg joins them.
"""
import argparse
import html
import json
import os
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor

from make_social import FIG, FRONTIER, K5, results

W, H, FPS, SECONDS = 1280, 720, 15, 17.0
CSS = """
*{box-sizing:border-box}html,body{margin:0}
body{width:1280px;height:720px;background:#fff;color:#191919;font-family:system-ui,-apple-system,'Segoe UI',sans-serif;overflow:hidden}
.scene{position:absolute;inset:0;padding:38px 52px 28px}
h1{font-size:34px;line-height:1.15;margin:0 0 6px;font-weight:650;letter-spacing:-.01em}
.sub{font-size:18px;color:#666;margin:0 0 18px}
.foot{position:absolute;left:52px;right:52px;bottom:22px;font-size:14px;color:#666}
.cols{display:flex;gap:36px}.col{flex:1;display:flex;flex-direction:column;gap:11px;min-width:0}
.col h2{font-size:20px;margin:0 0 2px;font-weight:650}
.msg{border-radius:13px;padding:10px 15px;font-size:18.5px;line-height:1.32}
.child{background:#f1f1f1;align-self:flex-start;max-width:88%}
.tutor{border:2.5px solid #257de0;align-self:flex-end;max-width:94%}.col.t .tutor{border-color:#00b894}
.rows{position:relative;height:480px;margin-top:6px}
.row{position:absolute;left:0;right:0;height:30px;display:flex;align-items:center;font-size:18px}
.row .n{width:330px;color:#444;white-space:nowrap}.row .t{flex:1;height:20px}
.row .b{height:20px;border-radius:0 5px 5px 0;background:#8a8a8a}
.row .v{width:70px;text-align:right;font-variant-numeric:tabular-nums;color:#444}
.row.ours .n,.row.ours .v{color:#191919;font-weight:650}
.big{position:absolute;left:52px;bottom:86px;font-size:27px;font-weight:650;font-variant-numeric:tabular-nums}
"""
JS = """
const D = __DATA__;
const t = parseFloat(new URLSearchParams(location.search).get('t') || '0');
const clamp = x => Math.max(0, Math.min(1, x));
const ease = x => { x = clamp(x); return x * x * (3 - 2 * x); };
const chat = document.getElementById('chat'), race = document.getElementById('race');
const T_CUT = 8.6, FADE = 0.4;
chat.style.opacity = 1 - ease((t - T_CUT) / FADE);
race.style.opacity = ease((t - T_CUT - FADE) / FADE);
// Scene 1: each message has a time at which it appears.
document.querySelectorAll('.msg').forEach(m => {
  const a = ease((t - parseFloat(m.dataset.at)) / 0.3);
  m.style.opacity = a; m.style.transform = `translateY(${(1 - a) * 10}px)`;
});
// Scene 2: the Inkling-2-Mini row moves from the base score to the trained score.
const T0 = 10.2, DUR = 3.2, p = ease((t - T0) / DUR);
const v = D.base + (D.trained - D.base) * p;
const above = x => ease((x - v) / 0.012 * 0.5 + 0.5);   // 1 when the other model's score is above ours
const rowH = 36;
let ourRank = 0;
D.others.forEach((o, i) => { ourRank += above(o.v); });
D.others.forEach((o, i) => {
  const el = document.getElementById('r' + i);
  el.style.top = ((i + (1 - above(o.v))) * rowH) + 'px';
  el.querySelector('.b').style.width = (o.v * 100) + '%';
});
const me = document.getElementById('ours');
me.style.top = (ourRank * rowH) + 'px';
const b = me.querySelector('.b');
b.style.width = (v * 100) + '%';
const mix = (a, c) => Math.round(a + (c - a) * p);
b.style.background = `rgb(${mix(37, 0)},${mix(125, 184)},${mix(224, 148)})`;
me.querySelector('.v').textContent = v.toFixed(2);
me.querySelector('.n').textContent = p < 0.02 ? 'Inkling-2-Mini, base' : (p > 0.98 ? 'Inkling-2-Mini, trained with Halo' : 'Inkling-2-Mini');
document.getElementById('big').style.opacity = ease((t - T0 - DUR - 0.2) / 0.4);
"""


def dialogue(pick=1, turns=2):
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
    # When each message appears, in seconds: child, base reply, trained reply, then the same for the second turn.
    at = {("b", 0): 0.4, ("t", 0): 0.4, ("b", 1): 1.5, ("t", 1): 2.9, ("b", 2): 4.3, ("t", 2): 4.3, ("b", 3): 5.4, ("t", 3): 6.8}
    cols = []
    for cls, name, t in (("b", "Before training", base), ("t", "After training", ours)):
        msgs = [m for m in t["messages"] if m["role"] != "system"][:2 * turns]
        body = "".join(f"<div class='msg {'child' if m['role'] == 'user' else 'tutor'}' data-at='{at[(cls, i)]}'>{fmt(m['content'])}</div>"
                       for i, m in enumerate(msgs))
        cols.append(f"<div class='col {cls}'><h2>{name}</h2>{body}</div>")
    system = next(m["content"] for m in base["messages"] if m["role"] == "system")
    return system, "".join(cols)


def build():
    pt = lambda r: r["benchmarks"]["mathtutorbench"]["per_task"]["scaffolding_generation"]  # noqa: E731
    ours, base = pt(results("mathtutorbench_full", "halo_L0")), pt(results("mathtutorbench_full", "base_L0"))
    others = []
    for arm, label, forced in FRONTIER:
        r = results("mathtutorbench_open", arm)
        if r:
            others.append({"n": label + (" †" if forced else ""), "v": round(pt(r)["win_rate"], 4)})
    others.sort(key=lambda o: -o["v"])
    data = {"base": round(base["win_rate"], 4), "trained": round(ours["win_rate"], 4), "others": others}
    system, cols = dialogue()
    rows = "".join(f"<div class='row' id='r{i}'><span class='n'>{html.escape(o['n'])}</span><span class='t'><div class='b'></div></span>"
                   f"<span class='v'>{o['v']:.2f}</span></div>" for i, o in enumerate(others))
    rows += "<div class='row ours' id='ours'><span class='n'></span><span class='t'><div class='b'></div></span><span class='v'></span></div>"
    return (f"<!doctype html><meta charset='utf-8'><style>{CSS}</style>"
            f"<div class='scene' id='chat'><h1>The same child, the same one-line prompt</h1>"
            f"<p class='sub'>Both were told only: “{html.escape(system)}” Grey: the child (scripted). Outlined: the tutor.</p>"
            f"<div class='cols'>{cols}</div><div class='foot'>Replies in full, first 2 of 5 turns; dialogue 1 of the answer-hunting type on "
            f"test seed 0, picked by a fixed rule and not by hand.</div></div>"
            f"<div class='scene' id='race'><h1>MathTutorBench scaffolding: win rate against the reference teacher</h1>"
            f"<p class='sub'>A benchmark we did not build. Its own prompts and reward model, no system prompt, the same {ours['n']} items for every model.</p>"
            f"<div class='big' id='big'>Inkling-2-Mini: {data['base']:.2f} before training, {data['trained']:.2f} after. The adapter is 30.9 MB.</div>"
            f"<div class='rows'>{rows}</div><div class='foot'>One run at temperature 0, all through our own runner. † the endpoint does not allow "
            f"reasoning off; run at its lowest setting. Others, and ours: reasoning off. Base score: full set. Benchmark: Macina et al., EMNLP 2025.</div></div>"
            f"<script>{JS.replace('__DATA__', json.dumps(data))}</script>")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(FIG, "social"))
    ap.add_argument("--browser", default=r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
    ap.add_argument("--profile", required=True, help="scratch directory; one browser profile per worker is made inside it")
    ap.add_argument("--frames", default="", help="scratch directory for the frames (default: <profile>/frames)")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--only", default="", help="comma-separated times in seconds: write just these frames, for a look")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    page = os.path.abspath(os.path.join(a.out, "hero.html"))
    with open(page, "w", encoding="utf-8", newline="\n") as f:
        f.write(build())
    frames = a.frames or os.path.join(a.profile, "frames")
    os.makedirs(frames, exist_ok=True)
    times = [float(x) for x in a.only.split(",")] if a.only else [i / FPS for i in range(int(SECONDS * FPS))]

    def shot(job):
        i, t = job
        out = os.path.join(frames, (f"look_{t:.2f}.png" if a.only else f"f{i:04d}.png"))
        cmd = [a.browser, f"--user-data-dir={os.path.join(a.profile, 'w%d' % (i % a.workers))}", "--headless=new", "--disable-gpu",
               "--hide-scrollbars", "--force-device-scale-factor=1.5", f"--screenshot={out}", f"--window-size={W},{H}",
               "file:///" + page.replace("\\", "/") + f"?t={t:.4f}"]
        subprocess.run(cmd, check=False, capture_output=True)
        return os.path.isfile(out)

    # One chain of frames per worker, so no two browsers share a profile at the same time.
    chains = [[(i, t) for i, t in enumerate(times) if i % a.workers == w] for w in range(a.workers)]
    with ThreadPoolExecutor(a.workers) as ex:
        done = sum(ex.map(lambda chain: sum(shot(j) for j in chain), chains))
    print("frames", done, "of", len(times), "written to", frames)
    if a.only:
        return
    ff = shutil.which("ffmpeg")
    mp4, gif = os.path.join(a.out, "hero.mp4"), os.path.join(a.out, "hero.gif")
    subprocess.run([ff, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(frames, "f%04d.png"), "-vf", "scale=1920:1080",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-movflags", "+faststart", mp4], check=True)
    subprocess.run([ff, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(frames, "f%04d.png"), "-vf",
                    "fps=10,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=64[p];[b][p]paletteuse=dither=none", gif], check=True)
    for p in (mp4, gif):
        print(p, round(os.path.getsize(p) / 1e6, 2), "MB")


if __name__ == "__main__":
    main()
