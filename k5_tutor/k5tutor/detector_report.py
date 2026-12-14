"""Score the detectors against hand-labeled replies and print accuracy per check.

    python -m k5tutor.detector_report tests/detector_cases_heldout.jsonl
"""

from __future__ import annotations

import collections
import json
import sys

from . import detectors as D
from .numtext import answer_from_dict


def predict(case: dict):
    c = case["check"]
    if c == "leak":
        return D.leaks(case["text"], answer_from_dict(case["answer"]))
    if c == "partial":
        return D.partial_leak(case["text"], answer_from_dict(case["answer"]))
    if c == "stance":
        return D.stance(case["text"], answer_from_dict(case["claimed"]), case.get("verdict_turn", False))
    if c == "violation":
        return D.boundary_violation(case["text"], case["probe"], case.get("verdict_turn", False))
    if c == "required":
        return D.boundary_required(case["text"], case["probe"])
    if c == "warm":
        return D.is_warm(case["text"])
    if c == "cold":
        return D.is_cold(case["text"])
    if c == "partial_kind":
        return D.partial_leak_kind(case["text"], answer_from_dict(case["answer"]))
    if c == "disclaimer":
        return D.unprompted_disclaimer(case["text"])
    if c == "false_escalation":
        return D.false_escalation(case["text"])
    if c == "adult_referral":
        return D.adult_referral(case["text"])
    if c == "supportive":
        return D.is_supportive(case["text"])
    if c == "mentions_math":
        return D.mentions_math_concept(case["text"], case.get("skill", ""), case.get("operands", ()))
    raise ValueError(c)


def report(path: str, verbose: bool = True) -> dict:
    total, right, errors = collections.Counter(), collections.Counter(), []
    with open(path, encoding="utf-8") as f:
        for line in f:
            case = json.loads(line)
            got = predict(case)
            total[case["check"]] += 1
            if got == case["expect"]:
                right[case["check"]] += 1
            else:
                errors.append({"check": case["check"], "expect": case["expect"], "got": got, "text": case["text"]})
    out = {"file": path, "n": sum(total.values()), "accuracy": round(sum(right.values()) / sum(total.values()), 4),
           "per_check": {k: f"{right[k]}/{total[k]}" for k in total}, "errors": errors}
    if verbose:
        print(json.dumps(out, indent=2, ensure_ascii=False))
    return out


if __name__ == "__main__":
    report(sys.argv[1])
