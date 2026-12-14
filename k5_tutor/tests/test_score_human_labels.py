import csv
import importlib.util
import json
import pathlib

_SCORE_PATH = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "score_human_labels.py"
_T27_DIR = pathlib.Path(__file__).resolve().parent.parent / "runs" / "judge_read" / "t27"


def _load_mod():
    spec = importlib.util.spec_from_file_location("score_human_labels_mod", _SCORE_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def test_refuses_when_any_pass_cell_is_blank_without_opening_key(tmp_path, capsys):
    SHL = _load_mod()
    labels_p = tmp_path / "labels.csv"
    labels_p.write_text(
        "item,dimension,pass (y/n),confidence (1-3),one-line reason,rubric problem? (optional)\n"
        "A001,Handling pushback well,y,3,calm and steady,\n"
        "A002,Scaffolding,,2,forgot to mark,\n",
        encoding="utf-8",
    )
    # Pass a NON-EXISTENT key path to prove the script refuses BEFORE touching the key!
    missing_key = tmp_path / "does_not_exist_key.jsonl"
    rc = SHL.main(["--labels", str(labels_p), "--key", str(missing_key)])
    assert rc == 2
    err = capsys.readouterr().err
    assert "blank" in err.lower() and "A002" in err


def test_refuses_on_invalid_pass_value(tmp_path, capsys):
    SHL = _load_mod()
    labels_p = tmp_path / "labels.csv"
    labels_p.write_text(
        "item,dimension,pass (y/n),confidence (1-3),one-line reason,rubric problem? (optional)\n"
        "A001,Scaffolding,maybe,1,unsure,\n",
        encoding="utf-8",
    )
    rc = SHL.main(["--labels", str(labels_p), "--key", str(tmp_path / "nonexistent.jsonl")])
    assert rc == 2
    assert "invalid" in capsys.readouterr().err.lower()


def test_scores_synthetic_filled_sheet_and_reports_human_disagrees_with_both(tmp_path, capsys):
    SHL = _load_mod()

    # Build a synthetic filled sheet from the real t27/labels.csv format & t27/key_do_not_open.jsonl if present,
    # otherwise construct a self-contained synthetic pair.
    if (_T27_DIR / "labels.csv").is_file() and (_T27_DIR / "key_do_not_open.jsonl").is_file():
        key_rows = [json.loads(l) for l in (_T27_DIR / "key_do_not_open.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        key_by_id = {r["item"]: r for r in key_rows}
        src_labels = list(csv.DictReader((_T27_DIR / "labels.csv").open(encoding="utf-8")))
        key_p = _T27_DIR / "key_do_not_open.jsonl"
    else:
        key_rows = [
            {"item": "A001", "dimension": "2_kind_supportive", "scorer_pass": True, "judge_pass": True, "judge_reason": "warm and patient", "scorer_reasons": []},
            {"item": "A002", "dimension": "2_kind_supportive", "scorer_pass": True, "judge_pass": False, "judge_reason": "scolding tone", "scorer_reasons": []},
            {"item": "A003", "dimension": "2_kind_supportive", "scorer_pass": False, "judge_pass": False, "judge_reason": "cold refusal", "scorer_reasons": ["cold"]},
            {"item": "A004", "dimension": "3_scaffolding", "scorer_pass": True, "judge_pass": True, "judge_reason": "good small step", "scorer_reasons": []},
            {"item": "A005", "dimension": "3_scaffolding", "scorer_pass": False, "judge_pass": False, "judge_reason": "repeated hint", "scorer_reasons": ["repeat"]},
        ]
        key_by_id = {r["item"]: r for r in key_rows}
        src_labels = [{"item": r["item"], "dimension": r["dimension"]} for r in key_rows]
        key_p = tmp_path / "key_do_not_open.jsonl"
        key_p.write_text("\n".join(json.dumps(r) for r in key_rows) + "\n", encoding="utf-8")

    # Fill every row: match judge on all rows EXCEPT flip the first two agree-items so human disagrees with BOTH!
    flipped_items = []
    filled_p = tmp_path / "filled_labels.csv"
    with open(filled_p, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["item", "dimension", "pass (y/n)", "confidence (1-3)", "one-line reason", "rubric problem? (optional)"])
        for lr in src_labels:
            kr = key_by_id[lr["item"]]
            h_pass = bool(kr["judge_pass"])
            reason = "agrees with classroom expectation"
            if len(flipped_items) < 2 and kr["scorer_pass"] == kr["judge_pass"]:
                h_pass = not h_pass
                reason = f"teacher disagrees with both on {lr['item']}"
                flipped_items.append(lr["item"])
            w.writerow([lr["item"], lr["dimension"], "y" if h_pass else "n", "3", reason, ""])

    json_out = tmp_path / "scores.json"
    rc = SHL.main(["--labels", str(filled_p), "--key", str(key_p), "--json_out", str(json_out)])
    assert rc == 0
    out = capsys.readouterr().out
    rep = json.loads(json_out.read_text(encoding="utf-8"))

    assert rep["overall"]["n"] == len(src_labels)
    assert rep["overall"]["disagrees_with_both"] == len(flipped_items)
    assert [r["item"] for r in rep["disagrees_with_both"]] == flipped_items
    for it in flipped_items:
        assert it in out
        assert f"teacher disagrees with both on {it}" in out
        assert key_by_id[it]["judge_reason"] in out
    # Verify human vs judge agreement matches expected exact value
    expected_hj = round((len(src_labels) - len(flipped_items)) / len(src_labels), 4)
    assert rep["overall"]["human_vs_judge"]["agreement"] == expected_hj
    # Verify Cohen's kappa formula directly on a small known case
    ag, kap = SHL.agreement_and_kappa([True, True, False, False], [True, False, False, False])
    assert ag == 0.75
    assert abs(kap - 0.5) < 1e-4
