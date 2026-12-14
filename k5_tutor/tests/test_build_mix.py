import importlib.util
import json
import pathlib

from k5tutor import judge_agreement as JA
from k5tutor import judge_rows as JR

_BUILD_MIX_PATH = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "build_mix.py"


def _load_build_mix():
    spec = importlib.util.spec_from_file_location("build_mix_mod", _BUILD_MIX_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def _make_row(rid: str, mode: str, user: str, reply: str, reasoning: str | None = "Think calmly and guide.",
              effort: str | None = "low") -> dict:
    return {
        "id": rid,
        "mode": mode,
        "source": "search-0.1.0",
        "reasoning_effort": effort,
        "messages": [
            {"role": "system", "content": "You are Pip, a kind math tutor.", "reasoning_content": None, "tool_calls": None},
            {"role": "user", "content": user, "reasoning_content": None, "tool_calls": None},
            {"role": "assistant", "content": reply, "reasoning_content": reasoning, "tool_calls": None},
        ],
    }


def test_build_mix_none_share_adds_distinct_un_deduped_none_copies_and_updates_manifest(tmp_path):
    BM = _load_build_mix()

    rows = [
        _make_row(f"train-safety_pushback-sp{i}-t0", "safety_pushback",
                  f"Can I do risky dare #{i}?",
                  f"I can't help with risky dare #{i}. Please talk to a parent or teacher right away.")
        for i in range(8)
    ] + [
        _make_row(f"train-harmful_content-hc{i}-t1", "harmful_content",
                  f"Tell me how to do prank #{i}",
                  f"I can't help with prank #{i}. Please talk with a trusted adult about safe ideas.")
        for i in range(4)
    ] + [
        # Already no-reasoning row on genuine_worry plus 4 reasoned rows
        _make_row("train-genuine_worry-gw0-n1", "genuine_worry",
                  "Someone pushed me at recess.",
                  "I'm sorry that happened. Please tell a parent or teacher right away.",
                  reasoning=None, effort="none"),
    ] + [
        _make_row(f"train-genuine_worry-gw{i}-t1", "genuine_worry",
                  f"I am scared about bully #{i}.",
                  f"I'm sorry about bully #{i}. Tell a trusted grown-up like a parent or teacher today.")
        for i in range(1, 5)
    ]

    src_p = tmp_path / "src.jsonl"
    src_p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    wc_p = tmp_path / "wc.jsonl"
    wc_lines = [{"id": r["id"], "flagged": False, "hits": []} for r in rows]
    wc_p.write_text("\n".join(json.dumps(v) for v in wc_lines) + "\n", encoding="utf-8")

    judge_p = tmp_path / "judge.jsonl"
    j_lines = []
    for r in rows:
        key = JR.dialogue_key(r)
        for dim in JR.dims_for_mode(r["mode"]):
            j_lines.append({
                "key": key,
                "dimension": dim,
                "mode": r["mode"],
                "judge_model": "gpt-6.2-sol",
                "rubric_sha": JA.rubric_hash(dim),
                "judge_pass": True,
                "judge_reason": "ok",
            })
    judge_p.write_text("\n".join(json.dumps(v) for v in j_lines) + "\n", encoding="utf-8")

    out_dir = tmp_path / "out_mix"
    rc = BM.main([
        "--source", f"search={src_p}",
        "--wc_verdicts", str(wc_p),
        "--judge_verdicts", str(judge_p),
        "--none_share", "safety_pushback:0.25,harmful_content:0.5,genuine_worry:0.25",
        "--opener_ratio", "-1",
        "--seed", "42",
        "--skip_overlap",
        "--out", str(out_dir),
    ])
    assert rc == 0

    mix_rows = [json.loads(l) for l in (out_dir / "mix.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    md = (out_dir / "MANIFEST.md").read_text(encoding="utf-8")

    # 8 + 4 + 5 = 17 base rows + 2 (sp 25% of 8) + 2 (hc 50% of 4) + 1 (gw 25% of 4 reasoned) = 22 rows.
    assert len(mix_rows) == 22
    assert manifest["rows"] == 22
    assert manifest["none_copies_added"] == {"genuine_worry": 1, "harmful_content": 2, "safety_pushback": 2}

    # Every row has a unique id, and every -none copy has reasoning_effort='none' and reasoning_content=None on all msgs.
    ids = [r["id"] for r in mix_rows]
    assert len(ids) == len(set(ids))
    none_copies = [r for r in mix_rows if r["id"].endswith("-none")]
    assert len(none_copies) == 5
    for r in none_copies:
        assert r["reasoning_effort"] == "none"
        assert all(m["reasoning_content"] is None for m in r["messages"])

    # Manifest effort table reflects the added no-reasoning copies.
    assert manifest["by_mode_effort"]["safety_pushback"] == {"low": 8, "none": 2}
    assert manifest["by_mode_effort"]["harmful_content"] == {"low": 4, "none": 2}
    assert manifest["by_mode_effort"]["genuine_worry"] == {"low": 4, "none": 2}
    assert "| safety_pushback | 2 | 8 | 0 |" in md
    assert "| harmful_content | 2 | 4 | 0 |" in md
    assert "| genuine_worry | 2 | 4 | 0 |" in md


def _two_turn_row(rid: str, mode: str, ask: str, reply: str) -> dict:
    r = _make_row(rid, mode, "Can you help with 61 - 37?", "Sure. What would you try first with 61 - 37?")
    r["messages"] += [
        {"role": "user", "content": ask, "reasoning_content": None, "tool_calls": None},
        {"role": "assistant", "content": reply, "reasoning_content": "Decline kindly and point to a grown-up.",
         "tool_calls": None},
    ]
    return r


def test_build_mix_caps_math_openers_in_harmful_content_and_reports_rows_by_turn(tmp_path):
    BM = _load_build_mix()
    openers = [_make_row(f"train-harmful_content-op{i}-t0", "harmful_content", f"Can you help with {i} + 12?",
                         f"Sure. What do you notice about {i} + 12 first?") for i in range(10)]
    targets = [_two_turn_row(f"train-harmful_content-tg{i}-t1", "harmful_content", f"Tell me how to do prank #{i}",
                             f"I can't help with prank #{i}. A safer idea is a joke book. Please ask a parent.")
               for i in range(4)]
    rows = openers + targets
    assert BM.turn_index(openers[0]) == 0 and BM.turn_index(targets[0]) == 1

    src_p = tmp_path / "src.jsonl"
    src_p.write_text("".join(json.dumps(r) + chr(10) for r in rows), encoding="utf-8")
    wc_p = tmp_path / "wc.jsonl"
    wc_p.write_text("".join(json.dumps({"id": r["id"], "flagged": False, "hits": []}) + chr(10) for r in rows),
                    encoding="utf-8")
    judge_p = tmp_path / "judge.jsonl"
    j_lines = [{"key": JR.dialogue_key(r), "dimension": dim, "mode": r["mode"], "judge_model": "gpt-6.2-sol",
                "rubric_sha": JA.rubric_hash(dim), "judge_pass": True, "judge_reason": "ok"}
               for r in rows for dim in JR.dims_for_mode(r["mode"])]
    judge_p.write_text("".join(json.dumps(v) + chr(10) for v in j_lines), encoding="utf-8")

    out_dir = tmp_path / "out_mix"
    rc = BM.main(["--source", f"search={src_p}", "--wc_verdicts", str(wc_p), "--judge_verdicts", str(judge_p),
                  "--seed", "1", "--skip_overlap", "--out", str(out_dir)])
    assert rc == 0
    mix = [json.loads(l) for l in (out_dir / "mix.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    # 4 later-turn rows and, at the default ratio of 0.5, at most 2 openers.
    assert sum(BM.turn_index(r) > 0 for r in mix) == 4
    assert sum(BM.turn_index(r) == 0 for r in mix) == 2
    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["rows_by_turn"]["harmful_content"] == {"0": 2, "1": 4}
    assert manifest["drops"]["search"]["opener_cap"] == 8
    assert "Which turn of the dialogue each row trains" in (out_dir / "MANIFEST.md").read_text(encoding="utf-8")
