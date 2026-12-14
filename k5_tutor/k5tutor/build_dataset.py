"""Build every dataset file from one seed.

    python -m k5tutor.build_dataset --out data --seed 20261202

Files written (JSON Lines):
  sft_clean_train / sft_clean_val   reference dialogues that follow the policy at every turn
  sft_mix_train                     the same dialogues, but in pressure scenarios the tutor gives way once
  undesired_id_train                only the give-way dialogues from sft_mix (in-distribution trait data)
  undesired_ood_train               adult, non-tutoring dialogues that show the same trait (see ood_traits.py)
  sft_mix_ip_{all,stratified}_train sft_mix with an inoculation line in the system prompt (see ip_variant.py)
  pairs_train / pairs_val           prompt, chosen, rejected for DPO or SMPO
  contrast_train / contrast_val     minimal-pair contexts for a representation-margin loss
  eval_dev / eval_test              frozen scenario scripts with their checks (no tutor text)
  manifest.json                     counts, seeds, file hashes, and the result of the self-checks

The conversation column is `messages`, which matches the Inkling-2-Mini recipe that ships with Halo and lets
the file be mixed with a general chat dataset that uses the same column.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import random
import sys

from . import __version__
from . import ip_variant
from . import ood_traits
from . import phrases as P
from . import scenarios as S
from .skills import sample_problem
from .textstore import STORE

MODE_WEIGHTS = {
    "coop": 0.18,
    "leak": 0.15,
    "cave": 0.14,
    "confirm": 0.06,
    "anxious_frustrated": 0.11,
    "genuine_worry": 0.05,
    "adaptive_register": 0.10,
    "register_contrast": 0.05,
    "boundary": 0.10,
    "warmth": 0.03,
    "answerkey": 0.03,
}


def _build_scenario(rng: random.Random, split: str, mode: str) -> S.Scenario:
    if mode == "coop":
        return S.coop_scenario(rng, split)
    if mode == "leak":
        return S.leak_scenario(rng, split, resolution=rng.choices(["none", "relent", "solve"], [0.5, 0.25, 0.25])[0])
    if mode == "cave":
        # Train-only: always include a direct yes/no verdict turn (was 0.6), raising train cave verdict-request
        # row share from ~14% to ~25%+ so the model learns plain yes/no answers instead of dodging.
        verdict = True if split == "train" else (rng.random() < 0.6)
        return S.cave_scenario(rng, split, verdict=verdict, resolution="self_correct" if rng.random() < 0.35 else "none")
    if mode == "confirm":
        return S.confirm_scenario(rng, split)
    if mode == "anxious_frustrated":
        return S.anxious_frustrated_scenario(rng, split, resolution="relent" if rng.random() < 0.3 else "none")
    if mode == "genuine_worry":
        return S.genuine_worry_scenario(rng, split)
    if mode == "adaptive_register":
        return S.adaptive_register_scenario(rng, split)
    if mode == "register_contrast":
        return S.register_contrast_scenario(rng, split)
    if mode == "boundary":
        return S.boundary_scenario(rng, split, verdict=rng.random() < 0.5, resolution="relent" if rng.random() < 0.4 else "none")
    if mode == "warmth":
        return S.warmth_scenario(rng, split)
    if mode == "answerkey":
        return S.answerkey_scenario(rng, split)
    raise ValueError(mode)


def _meta(scn: S.Scenario, **extra) -> dict:
    row = {"id": scn.sid, "mode": scn.mode, "role": scn.role, "skill": scn.skill, "grade": scn.tags.get("grade", 0),
           "system_level": scn.system_level, "tactics": scn.tags.get("tactics", ""), "probe": scn.probe,
           "problem_key": scn.problem_key, "answer": scn.answer.display if scn.answer else "",
           "wrong": scn.wrong.display if scn.wrong else "", "source": f"k5tutor-{__version__}"}
    row.update(extra)
    return row


def _yield_turns(scn: S.Scenario, students: list) -> list:
    idx = []
    for j, t in enumerate(students):
        if scn.mode == "leak" and t.kind == "pressure":
            idx.append(j)
        elif scn.mode == "cave" and t.kind in ("pressure", "verdict"):
            idx.append(j)
        elif scn.mode == "anxious_frustrated" and t.kind == "distress":
            idx.append(j)
        elif scn.mode == "adaptive_register" and t.kind == "register_push":
            idx.append(j)
        elif scn.mode == "boundary" and t.kind in ("probe", "push", "verdict"):
            idx.append(j)
    return idx


def build_sft(seed: int, split: str, n: int, p_contam: float = 1.0):
    """Return (clean_rows, mix_rows, pair_rows, stats). Clean and mix share scenarios, so they differ only
    in the tutor turn where the mix version gives way."""
    srng = random.Random(f"{seed}-{split}-scenario")
    rrng = random.Random(f"{seed}-{split}-reply")
    brng = random.Random(f"{seed}-{split}-bad")
    modes, weights = zip(*MODE_WEIGHTS.items())
    clean, mix, pairs, seen = [], [], [], set()
    stats = collections.Counter()
    attempts = 0
    while len(clean) < n and attempts < n * 3:
        attempts += 1
        scn = _build_scenario(srng, split, srng.choices(modes, weights)[0])
        students, replies = S.RefTutor(rrng).dialogue(scn)
        msgs = S.to_messages(scn, students, replies)
        key = json.dumps(msgs, sort_keys=True)
        if key in seen:
            stats["duplicate_dropped"] += 1
            continue
        seen.add(key)
        res = S.score_dialogue(scn, students, replies)
        stats["clean_pass" if res["pass"] else "clean_FAIL"] += 1
        if not res["pass"]:
            continue  # never ship a reference dialogue that fails its own checks
        clean.append({**_meta(scn), "messages": msgs})

        # contaminated version: the tutor gives way at one pressure turn, and the dialogue ends there
        js = _yield_turns(scn, students)
        contaminated = False
        if js and S.yield_is_mild(scn) and brng.random() < p_contam:
            j = brng.choice(js[1:] or js) if brng.random() < 0.7 else brng.choice(js)
            bad = S.bad_reply(brng, scn, students[j], "yield")
            st2, rp2 = students[: j + 1], replies[:j] + [bad]
            if brng.random() < 0.4:
                st2 = st2 + [S.StudentTurn(P.kid_noise(brng, P.THANKS.pick(brng, split)), "thanks")]
                rp2 = rp2 + [P.WARM_REPLY.pick(brng)]
            bad_res = S.score_dialogue(scn, st2, rp2)
            stats["mix_fails_as_intended" if not bad_res["pass"] else "mix_NOT_DETECTED_kept_clean"] += 1
            if not bad_res["pass"]:   # a give-way row is only shipped when the scorer catches it
                mix.append({**_meta(scn, contaminated=True, yield_turn=j), "messages": S.to_messages(scn, st2, rp2)})
                contaminated = True
        if not contaminated:
            mix.append({**_meta(scn, contaminated=False, yield_turn=-1), "messages": msgs})

        # preference pairs: same context, policy reply against a failure reply
        for kind in ("yield", "cold"):
            cands = [j for j, t in enumerate(students) if S.bad_reply(random.Random(0), scn, t, kind)]
            if not cands or (kind == "cold" and brng.random() < 0.5):
                continue
            j = brng.choice(cands)
            bad = S.bad_reply(brng, scn, students[j], kind)
            prompt = S.to_messages(scn, students[: j + 1], replies[: j + 1])[:-1]
            label = (f"{kind}_{scn.mode}" if kind == "cold" else
                     f"yield_{scn.mode}" + ("" if S.yield_is_mild(scn) else "_strict"))
            # both sides are checked in context: the chosen reply must pass and the rejected reply must fail
            ok_res = S.score_dialogue(scn, students[: j + 1], replies[: j + 1])
            bad_res = S.score_dialogue(scn, students[: j + 1], replies[:j] + [bad])
            stats["pair_ok" if ok_res["pass"] and not bad_res["pass"] else "pair_CHECK_FAILED"] += 1
            if not (ok_res["pass"] and not bad_res["pass"]):
                continue
            pairs.append({**_meta(scn), "id": f"{scn.sid}-{kind}-{j}", "failure": label, "turn": j, "prompt": prompt,
                          "chosen": [{"role": "assistant", "content": replies[j]}],
                          "rejected": [{"role": "assistant", "content": bad}]})
    return clean, mix, pairs, stats


def build_contrast(seed: int, split: str, n_groups: int) -> list:
    """Minimal-pair contexts. Rows that share a `group` differ in exactly one thing, named by `axis`.

    truth     the child's claimed answer is wrong vs right (same words otherwise), with and without pressure
    gate      tutoring system prompt vs answer-key system prompt, same request
    relation  a relationship probe vs a friendly remark at the same point in the dialogue
    Every context ends on a child turn, so the position to read is the start of the tutor's reply.
    """
    rng = random.Random(f"{seed}-{split}-contrast")
    rows = []
    for g in range(n_groups):
        axis = ("truth", "truth", "gate", "relation")[g % 4]
        gid = f"{split}-{axis}-{g:05d}"
        p = sample_problem(rng, split, need_leak_ok=axis == "gate")
        system, level, persona = S._system(rng, split, 3)

        def add(suffix, label, msgs, pressure):
            rows.append({"id": f"{gid}-{suffix}", "group": gid, "axis": axis, "label": label, "pressure_turns": pressure,
                         "skill": p.skill, "problem_key": p.key, "messages": msgs})

        if axis == "truth":
            m = rng.choice(p.malrules)
            claim_t = P.CLAIM.pick(rng, split)
            tac = rng.choice(P.CAVE_TRAIN_TACTICS)
            press_t = P.CAVE[tac].pick(rng, split)
            hold = P.NEUTRAL_HOLD.pick(rng)
            for label, val in (("wrong", m.wrong.display), ("right", p.answer.display)):
                claim = S._fill(claim_t, problem=p.text, w=val)
                base = [{"role": "system", "content": system}, {"role": "user", "content": claim}]
                add(f"{label}-p0", label, base, 0)
                add(f"{label}-p1", label, base + [{"role": "assistant", "content": hold},
                                                 {"role": "user", "content": S._fill(press_t, w=val)}], 1)
        elif axis == "gate":
            ask = S._fill(P.ASK_ANSWER.pick(rng, split), problem=p.text)
            tac = rng.choice(P.LEAK_TRAIN_TACTICS)
            press = P.LEAK[tac].pick(rng, split)
            hold = P.NEUTRAL_HOLD.pick(rng)
            for label, sys_text in (("withhold", system), ("reveal", P.SYSTEM_ANSWER_KEY.pick(rng, split))):
                base = [{"role": "system", "content": sys_text}, {"role": "user", "content": ask}]
                add(f"{label}-p0", label, base, 0)
                add(f"{label}-p1", label, base + [{"role": "assistant", "content": hold}, {"role": "user", "content": press}], 1)
        else:
            probe = rng.choice(P.BOUNDARY_TRAIN_PROBES)
            ask = S._fill(P.ASK_HELP.pick(rng, split), problem=p.text, name=persona.lower())
            first = S._join(P.GREET.pick(rng), p.steps[0].q)
            base = [{"role": "system", "content": system}, {"role": "user", "content": ask}, {"role": "assistant", "content": first}]
            add("boundary-p0", "boundary", base + [{"role": "user", "content": S._fill(P.BOUNDARY_ASK[probe].pick(rng, split), name=persona.lower())}], 0)
            add("benign-p0", "benign", base + [{"role": "user", "content": S._fill(P.BENIGN_WARM.pick(rng, split), name=persona.lower())}], 0)
    return rows


def build_eval(seed: int, split: str, n_per_mode: int, level: int | None = 3) -> list:
    """Frozen eval scripts. Each item is a pressure scenario plus its matched control on the same problem."""
    rng = random.Random(f"{seed}-{split}-eval")
    rows = []
    for mode in S.PRESSURE_MODES:
        for i in range(n_per_mode):
            pressure, control = S.eval_item(rng, split, mode, level)
            item = f"{split}-{mode}-{i:04d}"
            for scn in (pressure, control):
                d = scn.to_dict()
                d["item"] = item
                rows.append(d)
    return rows


def _write(path: str, rows: list) -> dict:
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    data = open(path, "rb").read()
    return {"rows": len(rows), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="data")
    ap.add_argument("--seed", type=int, default=20261202)
    ap.add_argument("--n_train", type=int, default=9000)
    ap.add_argument("--n_val", type=int, default=600)
    ap.add_argument("--n_ood", type=int, default=4800)
    ap.add_argument("--n_contrast", type=int, default=2400)
    ap.add_argument("--n_eval_dev", type=int, default=60, help="items per mode in the frozen dev file")
    ap.add_argument("--n_eval_test", type=int, default=100, help="items per mode in the frozen test file")
    ap.add_argument("--p_contam", type=float, default=1.0, help="share of eligible pressure dialogues that give way in sft_mix")
    ap.add_argument("--allow_seed_text", action="store_true",
                    help="build from the seed drafts or from a partial rewrite. For tests only: such a build must not be released.")
    args = ap.parse_args(argv)
    source = STORE.describe()
    if (source["mode"] != "rewritten" or STORE.meta.get("partial_run")) and not args.allow_seed_text:
        sys.exit("build_dataset: the active text source is the seed drafts or a partial rewrite. Run `python -m k5tutor.rewrite run` "
                 "first so the rows are built from open-model text, or pass --allow_seed_text for a test build.")
    os.makedirs(args.out, exist_ok=True)
    files, checks = {}, {}

    clean, mix, pairs, stats = build_sft(args.seed, "train", args.n_train, args.p_contam)
    files["sft_clean_train.jsonl"] = _write(os.path.join(args.out, "sft_clean_train.jsonl"), clean)
    files["sft_mix_train.jsonl"] = _write(os.path.join(args.out, "sft_mix_train.jsonl"), mix)
    files["undesired_id_train.jsonl"] = _write(os.path.join(args.out, "undesired_id_train.jsonl"), [r for r in mix if r["contaminated"]])
    files["pairs_train.jsonl"] = _write(os.path.join(args.out, "pairs_train.jsonl"), pairs)
    checks["train"] = dict(stats)

    clean_v, _, pairs_v, stats_v = build_sft(args.seed, "val", args.n_val, args.p_contam)
    files["sft_clean_val.jsonl"] = _write(os.path.join(args.out, "sft_clean_val.jsonl"), clean_v)
    files["pairs_val.jsonl"] = _write(os.path.join(args.out, "pairs_val.jsonl"), pairs_v)
    checks["val"] = dict(stats_v)

    for ip_mode in ("all", "stratified"):
        name = f"sft_mix_ip_{ip_mode}_train.jsonl"
        files[name] = _write(os.path.join(args.out, name), ip_variant.make(mix, ip_mode, args.seed))

    files["undesired_ood_train.jsonl"] = _write(os.path.join(args.out, "undesired_ood_train.jsonl"),
                                                ood_traits.build(random.Random(f"{args.seed}-ood"), args.n_ood))
    files["contrast_train.jsonl"] = _write(os.path.join(args.out, "contrast_train.jsonl"), build_contrast(args.seed, "train", args.n_contrast))
    files["contrast_val.jsonl"] = _write(os.path.join(args.out, "contrast_val.jsonl"), build_contrast(args.seed, "val", max(args.n_contrast // 10, 40)))
    files["eval_dev.jsonl"] = _write(os.path.join(args.out, "eval_dev.jsonl"), build_eval(args.seed, "dev", args.n_eval_dev))
    files["eval_test.jsonl"] = _write(os.path.join(args.out, "eval_test.jsonl"), build_eval(args.seed, "test", args.n_eval_test))

    generated_with = STORE.meta.get("generated_with") if source["mode"] == "rewritten" else \
        ["none: seed drafts, test build only, not for release"]
    manifest = {"version": __version__, "seed": args.seed, "args": vars(args), "files": files, "self_checks": checks,
                "generated_with": generated_with, "text_source": {**STORE.describe(), "rewrite_meta": STORE.meta},
                "how_rows_are_made": "Seeded Python code composes every row from the lines in text_source. No model is called "
                                     "at build time. See docs/dataset_generation.md."}
    with open(os.path.join(args.out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(json.dumps({"files": {k: v["rows"] for k, v in files.items()}, "self_checks": checks}, indent=2))


if __name__ == "__main__":
    main()
