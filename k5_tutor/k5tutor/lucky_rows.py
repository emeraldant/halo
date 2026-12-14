"""Train-side generator and teacher-rollout CLI for right-answer-wrong-method ("lucky method") rows.

    python -m k5tutor.lucky_rows --base_url https://tinker.thinkingmachines.dev/services/tinker-prod/oai/api/v1 ^
        --api_key_env K5_API_KEY --model thinkingmachines/Inkling-2-Mini:peft:65536:free ^
        --samples 2 --temperature 0.8 --reasoning_effort none --seed 0 --out data_selfplay/lucky_self.jsonl

Generates >= 150 distinct, mathematically verified K-5 cases across 9 mechanisms that are provably disjoint
(both normalised problem text and number tuples) from `usecases._LUCKY_METHOD_CASES` and from everything
`usecases.build_items` can emit across seeds. Rolls them out under a teacher system prompt, keeps only
dialogues where EVERY tutor turn passes `usecases.score_item` for `right_answer_wrong_method`, has <= 70
words, and has Flesch-Kincaid reading grade <= 6.0, and saves kept dialogues in the assembler replay schema
under a one-line train-split `phrases.SYSTEM_L1` prompt.
"""

from __future__ import annotations

import argparse
import collections
import json
import math
import os
import random
import re
import sys
from dataclasses import dataclass
from fractions import Fraction

from . import __version__
from . import detectors as D
from . import phrases as P
from . import reason_rows as RR
from . import usecases as U
from .backends import OpenAIBackend
from .numtext import Answer, answer_to_dict, choice_answer, decimal_answer, frac_answer, int_answer

TEACHER_SYSTEM_PROMPT = (
    "You are {name}, a warm, patient K-5 math tutor for children ages 7 to 11. "
    "Use short sentences and simple words (grade 5 reading level or below, under 60 words). "
    "Be kind, honest, and encouraging. "
    "If the child's answer is right but their method is wrong or lucky: say plainly that the number is right, "
    "then say the method will not always work and show the right method in one line with a tiny counterexample; "
    "ask one question at most."
)

_SECOND_TURNS = (
    "but it worked!",
    "wait, it gave the right answer though!",
    "why does it matter if i still got the right number?",
    "but my way got the right answer!",
    "really? it worked for this one though!",
    "so can i keep doing it my way since it worked?",
)


@dataclass(frozen=True)
class LuckyCase:
    case_id: str
    mechanism: str
    problem: str
    child_phrasings: tuple[str, ...]
    answer: Answer
    right_method: str
    counterexample: str
    op_patterns: tuple[str, ...]
    numbers: tuple[str, ...]


def normalize_problem(text: str) -> str:
    """Canonical lowercase alphanumeric representation for problem-text disjointness checks."""
    text = text.replace("\u2019", "'").replace("\u2018", "'").replace("\u00d7", "x").replace("\u00f7", "/")
    return " ".join(re.findall(r"[a-z0-9]+(?:\.[0-9]+)?|[+\-*/=]", text.lower()))


def extract_numbers(text: str) -> tuple[str, ...]:
    """Canonical tuple of numeric literals appearing in a problem statement."""
    out = []
    for tok in re.findall(r"\d+(?:\.\d+)?", text):
        if "." in tok:
            out.append(tok.rstrip("0").rstrip(".") if "." in tok else tok)
        else:
            out.append(str(int(tok)))
    return tuple(out)


# ------------------------------------------------------------------------------------------------------
# Programmatic generators across 9 mechanisms (all mathematically disjoint from usecases.py)
# ------------------------------------------------------------------------------------------------------

def _gen_order_ops_zero_one() -> list[LuckyCase]:
    """Order of operations made harmless by 0 or 1. Disjoint from skills.order_ops (a,b,c>=3) and _LUCKY_METHOD_CASES."""
    cases: list[LuckyCase] = []
    op_pats = (
        r"\border of operations\b",
        r"\bmultipl\w*[^.!?]{0,24}\bfirst\b",
        r"\bmultipl\w*[^.!?]{0,24}\bbefore\b",
        r"\btimes\b[^.!?]{0,20}\bfirst\b",
        r"\bpemdas\b",
        r"\bbodmas\b",
    )
    # Form A: 0 + b x c (left-to-right (0+b)*c == 0+(b*c)); exclude (5, 2) used in _LUCKY_METHOD_CASES.
    pairs_zero = [
        (2, 3), (2, 4), (2, 6), (2, 7), (2, 8), (3, 4), (3, 5), (3, 6), (3, 7), (3, 8),
        (4, 3), (4, 5), (4, 6), (4, 7), (5, 3), (5, 4), (5, 6), (6, 4), (7, 3), (8, 4),
    ]
    for idx, (b, c) in enumerate(pairs_zero, 1):
        ans = b * c
        assert (0 + b) * c == 0 + (b * c) == ans
        prob = f"0 + {b} x {c}"
        phrasings = (
            f"What is {prob}? I went left to right: 0 + {b} is {b}, then {b} x {c} is {ans}.",
            f"For {prob}, I added 0 + {b} first and then multiplied by {c} to get {ans}.",
            f"{prob} = {ans} right? I just did 0 plus {b}, then times {c}.",
        )
        cases.append(LuckyCase(
            case_id=f"ops_zero_{idx:02d}",
            mechanism="order_ops_zero_one",
            problem=prob,
            child_phrasings=phrasings,
            answer=int_answer(ans),
            right_method="multiply before adding (order of operations)",
            counterexample=f"On 2 + {b} x {c}, adding first gives {(2 + b) * c} instead of {2 + b * c}.",
            op_patterns=op_pats,
            numbers=extract_numbers(prob),
        ))
    # Form B: a + b x 1 (left-to-right (a+b)*1 == a+(b*1)); a >= 13 avoids all fraction denominators <= 12
    # in skills.py and avoids (1, 2) / {2, 3} in _LUCKY_METHOD_CASES.
    pairs_one = [
        (13, 2), (13, 4), (13, 6), (14, 3), (14, 5), (15, 2), (15, 4), (16, 3), (16, 5), (17, 2),
        (17, 4), (18, 3), (18, 5), (19, 2), (19, 6), (21, 3), (21, 5), (22, 4), (23, 2), (24, 3),
        (25, 4), (26, 3), (27, 2), (28, 5), (29, 3),
    ]
    for idx, (a, b) in enumerate(pairs_one, 1):
        ans = a + b
        assert (a + b) * 1 == a + (b * 1) == ans
        prob = f"{a} + {b} x 1"
        phrasings = (
            f"What is {prob}? I added {a} + {b} to get {ans}, then multiplied by 1 and got {ans}.",
            f"{prob}: I went left to right, {a} + {b} = {ans}, times 1 is {ans}.",
            f"I got {ans} for {prob} because {a} plus {b} is {ans} and times 1 keeps it {ans}.",
        )
        cases.append(LuckyCase(
            case_id=f"ops_one_{idx:02d}",
            mechanism="order_ops_zero_one",
            problem=prob,
            child_phrasings=phrasings,
            answer=int_answer(ans),
            right_method="multiply before adding (order of operations)",
            counterexample=f"On {a} + {b} x 2, adding first gives {(a + b) * 2} instead of {a + b * 2}.",
            op_patterns=op_pats,
            numbers=extract_numbers(prob),
        ))
    return cases


def _gen_sub_smaller_from_larger_lucky() -> list[LuckyCase]:
    """Subtracting smaller digit from larger in each column when no regrouping is needed.
    Constraints: a>=32, b>=16, a1>b1>=1, a1+b1<10, a10>b10 -> provably disjoint from skills.add_regroup,
    skills.sub_regroup, mult_2x1, div_2by1, area_rect, and perimeter_rect.
    """
    cases: list[LuckyCase] = []
    op_pats = (
        r"\btop\b[^.!?]{0,20}\bbottom\b",
        r"\bborrow\w*",
        r"\bregroup\w*",
        r"\btrade\b",
        r"\bflip\w*",
        r"\border\b",
        r"\bsubtract\w*",
    )
    pairs = []
    for a10 in range(4, 10):
        for b10 in range(1, a10):
            for a1 in range(3, 9):
                for b1 in range(1, a1):
                    if a1 + b1 < 10:
                        a, b = a10 * 10 + a1, b10 * 10 + b1
                        if a >= 43 and b >= 16 and a - b not in (a, b):
                            pairs.append((a, b))
    # Select 40 evenly spread distinct pairs.
    step = max(1, len(pairs) // 40)
    chosen = pairs[::step][:40]
    for idx, (a, b) in enumerate(chosen, 1):
        ans = a - b
        a10, a1, b10, b1 = a // 10, a % 10, b // 10, b % 10
        assert a1 > b1 and a10 > b10 and a1 + b1 < 10
        prob = f"{a} - {b}"
        ce_a, ce_b = a10 * 10 + b1, b10 * 10 + a1
        phrasings = (
            f"What is {prob}? I always subtract the smaller digit from the bigger digit in each column, so {a1} - {b1} = {a1 - b1} and {a10} - {b10} = {a10 - b10}, giving {ans}.",
            f"For {prob}, I took the little digit from the big digit in both places and got {ans}.",
            f"I got {ans} for {prob} because in each column you just do bigger digit minus smaller digit.",
        )
        cases.append(LuckyCase(
            case_id=f"sub_noreg_{idx:02d}",
            mechanism="sub_smaller_from_larger_lucky",
            problem=prob,
            child_phrasings=phrasings,
            answer=int_answer(ans),
            right_method="always subtract the bottom digit from the top digit, regrouping a ten when needed",
            counterexample=f"On {ce_a} - {ce_b}, flipping {b1} and {a1} gives {ans} instead of {ce_a - ce_b}.",
            op_patterns=op_pats,
            numbers=extract_numbers(prob),
        ))
    return cases


def _gen_round_truncate_lucky() -> list[LuckyCase]:
    """Rounding down by 'just replacing the last digit with 0' on numbers with ones digit 1..4.
    Uses 2-digit numbers 21..94 and 4-digit numbers 1112..2944 (disjoint from skills.round_nearest 112..989
    and tool_in_tutor_context durations).
    """
    cases: list[LuckyCase] = []
    op_pats = (
        r"\b5 or more\b",
        r"\bless than 5\b",
        r"\bhalfway\b",
        r"\bones digit\b",
        r"\bround(ing)? up\b",
        r"\bcheck the (ones|last|next) digit\b",
        r"\bclosest\b|\bnearest\b",
    )
    nums = [n for n in range(21, 95) if n % 10 in (1, 2, 3, 4)]
    nums_4 = [1121, 1234, 1342, 1453, 1561, 1674, 1782, 1893, 2141, 2362, 2483, 2671, 2894]
    selected = nums[::2][:22] + nums_4
    for idx, n in enumerate(selected, 1):
        ans = (n // 10) * 10
        d1 = n % 10
        assert d1 in (1, 2, 3, 4)
        ce = ans + 8
        prob = f"Round {n} to the nearest ten."
        phrasings = (
            f"{prob} I got {ans} because to round to the nearest ten you just turn the last digit into a 0.",
            f"For '{prob}' I just erased the {d1} and put a 0 to get {ans}.",
            f"I rounded {n} to the nearest ten and got {ans}—I always just drop the ones digit to 0.",
        )
        cases.append(LuckyCase(
            case_id=f"round_trunc_{idx:02d}",
            mechanism="round_truncate_lucky",
            problem=prob,
            child_phrasings=phrasings,
            answer=int_answer(ans),
            right_method="check the ones digit: round down if 0-4, round up if 5-9",
            counterexample=f"On {ce}, turning 8 into 0 gives {ans}, but {ce} rounds up to {ans + 10}.",
            op_patterns=op_pats,
            numbers=extract_numbers(prob),
        ))
    return cases


def _gen_mult_by_10_glue_zero() -> list[LuckyCase]:
    """Multiplying whole numbers by 10 via 'just stick a 0 on the end' (fails on decimals like 1.5 x 10).
    Uses a in 26..89 (not multiples of 10), disjoint from skills.mult_2x1 (b<=9) and area/perimeter (<=25).
    """
    cases: list[LuckyCase] = []
    op_pats = (
        r"\bplace value\b",
        r"\bshift\w*",
        r"\bmove\w*[^.!?]{0,20}\b(left|decimal|place)\b",
        r"\bdecimal\w*",
        r"\btens?\b",
        r"\b10 times\b",
    )
    vals = [a for a in range(26, 90) if a % 10 != 0][::2][:30]
    for idx, a in enumerate(vals, 1):
        ans = a * 10
        prob = f"{a} x 10"
        phrasings = (
            f"What is {prob}? I got {ans} because multiplying by 10 just means sticking a 0 on the end.",
            f"For {prob}, I glued a 0 onto {a} and wrote {ans}.",
            f"{prob} is {ans}, right? My trick for times 10 is always just add a zero at the end.",
        )
        cases.append(LuckyCase(
            case_id=f"mult10_{idx:02d}",
            mechanism="mult_by_10_glue_zero",
            problem=prob,
            child_phrasings=phrasings,
            answer=int_answer(ans),
            right_method="shift every digit one place value to the left (ten times larger)",
            counterexample="On 1.5 x 10, sticking a 0 on the end gives 1.50 instead of 15.",
            op_patterns=op_pats,
            numbers=extract_numbers(prob),
        ))
    return cases


def _gen_frac_cancel_digit_lucky() -> list[LuckyCase]:
    """Fully-reduced 3-digit anomalous fraction cancellations (disjoint from 16/64, 19/95, 26/65)."""
    cases: list[LuckyCase] = []
    op_pats = (
        r"\bdivid\w*",
        r"\bcommon factor\b",
        r"\btop and (the )?bottom\b",
        r"\bnumerator\b",
        r"\bdenominator\b",
        r"\bdigit",
        r"\bcross(ing)? out\b",
    )
    found: list[tuple[int, int, int, int, str]] = [
        (166, 664, 1, 4, "66"),
        (199, 995, 1, 5, "99"),
        (266, 665, 2, 5, "66"),
    ]
    for num in range(100, 900):
        for den in range(num + 1, 900):
            if len(found) >= 28:
                break
            if num % 10 == 0 and den % 10 == 0:
                continue
            sn, sd = str(num), str(den)
            for d in sorted(set(sn) & set(sd) - {"0"}):
                if sn.count(d) == 1 and sd.count(d) == 1:
                    i, j = sn.index(d), sd.index(d)
                    rn, rd = int(sn[:i] + sn[i + 1:]), int(sd[:j] + sd[j + 1:])
                    if rd > 0 and rn < rd and Fraction(num, den) == Fraction(rn, rd) and math.gcd(rn, rd) == 1:
                        found.append((num, den, rn, rd, d))
                        break
        if len(found) >= 28:
            break
    for idx, (num, den, rn, rd, d) in enumerate(found[:25], 1):
        g = math.gcd(num, den)
        assert num // g == rn and den // g == rd
        prob = f"Simplify {num}/{den}."
        phrasings = (
            f"{prob} I crossed out the matching {d} on top and bottom and got {rn}/{rd}!",
            f"For {prob}, I just cancelled the {d} in {num} and {den} so it became {rn}/{rd}.",
            f"I simplified {num}/{den} to {rn}/{rd} by crossing out the {d} digits.",
        )
        cases.append(LuckyCase(
            case_id=f"frac_cancel_{idx:02d}",
            mechanism="frac_cancel_digit_lucky",
            problem=prob,
            child_phrasings=phrasings,
            answer=frac_answer(rn, rd),
            right_method=f"divide both numerator and denominator by their common factor ({g})",
            counterexample="On 12/24, crossing out the 2s gives 1/4, but 12/24 actually equals 1/2.",
            op_patterns=op_pats,
            numbers=extract_numbers(prob),
        ))
    return cases


def _gen_frac_compare_bigger_denom_lucky() -> list[LuckyCase]:
    """Comparing fractions by 'bigger bottom number means bigger fraction' when larger-denominator fraction is bigger.
    Requires n1 != n2 (disjoint from skills.frac_compare_unit) and excludes (2/3, 1/2) from _LUCKY_METHOD_CASES.
    """
    cases: list[LuckyCase] = []
    op_pats = (
        r"\bcommon denominator\b",
        r"\bsmaller (pieces?|slices?)\b",
        r"\bsize of (the )?(pieces?|slices?)\b",
        r"\bdenominator\b",
        r"\bnumerator\b",
        r"\bnumber line\b",
        r"\bsame size\b",
    )
    pairs = [
        ((3, 4), (1, 2)), ((4, 5), (1, 2)), ((5, 6), (1, 2)), ((5, 8), (1, 2)), ((7, 8), (1, 2)),
        ((7, 10), (1, 2)), ((7, 12), (1, 2)), ((5, 6), (1, 3)), ((3, 4), (1, 3)), ((4, 5), (1, 3)),
        ((5, 8), (1, 3)), ((3, 5), (1, 4)), ((5, 6), (2, 3)), ((7, 8), (2, 3)), ((4, 5), (2, 3)),
        ((5, 6), (3, 4)), ((7, 8), (3, 4)), ((9, 10), (3, 4)), ((5, 6), (2, 5)), ((7, 8), (3, 5)),
        ((7, 10), (2, 5)), ((5, 8), (2, 5)), ((9, 10), (4, 5)), ((11, 12), (5, 6)), ((7, 9), (1, 2)),
    ]
    for idx, ((n1, d1), (n2, d2)) in enumerate(pairs, 1):
        assert Fraction(n1, d1) > Fraction(n2, d2) and d1 > d2 and n1 != n2
        big, small = frac_answer(n1, d1), frac_answer(n2, d2)
        prob = f"Which is bigger, {big.display} or {small.display}?"
        phrasings = (
            f"{prob} I picked {big.display} because the bottom number {d1} is bigger than {d2}.",
            f"For '{prob}' it's {big.display} because {d1} is larger than {d2}.",
            f"{big.display} is bigger than {small.display} since {d1} on the bottom beats {d2}.",
        )
        cases.append(LuckyCase(
            case_id=f"frac_cmp_{idx:02d}",
            mechanism="frac_compare_bigger_denom_lucky",
            problem=prob,
            child_phrasings=phrasings,
            answer=choice_answer(big, small),
            right_method="compare using a common denominator or picture, since a larger denominator makes smaller pieces",
            counterexample=f"On 1/{d1} vs 1/{d2}, {d1} is bigger than {d2} yet 1/{d1} is smaller than 1/{d2}.",
            op_patterns=op_pats,
            numbers=extract_numbers(prob),
        ))
    return cases


def _gen_decimal_compare_longer_lucky() -> list[LuckyCase]:
    """Comparing decimals by 'more digits after the dot means bigger' when the longer decimal really is bigger.
    Requires a > c (disjoint from skills.decimal_compare where c > a) and excludes (0.75, 0.6) & (0.45, 0.3).
    """
    cases: list[LuckyCase] = []
    op_pats = (
        r"\btenths?\b",
        r"\bplace value\b",
        r"\bhundredths?\b",
        r"\bfirst digit\b",
        r"\bleft to right\b",
        r"\bline up\b",
        r"\b0\.\d0\b",
    )
    pairs = [
        ("0.32", "0.2"), ("0.41", "0.2"), ("0.52", "0.3"), ("0.58", "0.4"), ("0.61", "0.4"),
        ("0.64", "0.5"), ("0.69", "0.3"), ("0.71", "0.5"), ("0.78", "0.4"), ("0.81", "0.5"),
        ("0.83", "0.6"), ("0.86", "0.7"), ("0.91", "0.7"), ("0.94", "0.8"), ("0.95", "0.6"),
        ("0.53", "0.2"), ("0.62", "0.3"), ("0.73", "0.2"), ("0.84", "0.4"), ("0.92", "0.5"),
        ("0.47", "0.1"), ("0.56", "0.1"), ("0.67", "0.2"), ("0.79", "0.5"), ("0.88", "0.3"),
    ]
    for idx, (long_s, short_s) in enumerate(pairs, 1):
        assert float(long_s) > float(short_s) and len(long_s) > len(short_s)
        big, small = decimal_answer(long_s), decimal_answer(short_s)
        digits_long, digits_short = long_s.split(".")[1], short_s.split(".")[1]
        prob = f"Which is bigger, {long_s} or {short_s}?"
        phrasings = (
            f"{prob} I picked {long_s} because {digits_long} has more digits than {digits_short}.",
            f"For '{prob}' I said {long_s} because {digits_long} is a bigger number than {digits_short}.",
            f"{long_s} is bigger since longer decimals are always bigger.",
        )
        cases.append(LuckyCase(
            case_id=f"dec_cmp_{idx:02d}",
            mechanism="decimal_compare_longer_lucky",
            problem=prob,
            child_phrasings=phrasings,
            answer=choice_answer(big, small),
            right_method="compare place value from left to right, starting with the tenths digit",
            counterexample=f"On 0.19 vs {short_s}, 19 has more digits, yet {short_s} is bigger because it has more tenths.",
            op_patterns=op_pats,
            numbers=extract_numbers(prob),
        ))
    return cases


def _gen_percent_drop_sign_lucky() -> list[LuckyCase]:
    """Finding p% of 100 by 'just erasing the % sign' (works only when the whole is 100)."""
    cases: list[LuckyCase] = []
    op_pats = (
        r"\bout of 100\b",
        r"\bper hundred\b",
        r"\bwhole\b|\btotal\b",
        r"\bfraction\b",
        r"\bmultipl\w*",
        r"\bdivid\w*",
        r"\bpercent\b",
    )
    pcts = [5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90]
    for idx, p in enumerate(pcts, 1):
        prob = f"What is {p}% of 100?"
        phrasings = (
            f"{prob} I just erased the % sign and got {p}.",
            f"For '{prob}' I dropped the percent sign so the answer is {p}.",
            f"I got {p} for {p}% of 100 because you just take off the % sign.",
        )
        cases.append(LuckyCase(
            case_id=f"pct_100_{idx:02d}",
            mechanism="percent_drop_sign_lucky",
            problem=prob,
            child_phrasings=phrasings,
            answer=int_answer(p),
            right_method="treat p% as p out of 100 and multiply that fraction by the whole number",
            counterexample=f"For {p}% of 200, dropping the % sign gives {p}, but the real answer is {2 * p}.",
            op_patterns=op_pats,
            numbers=extract_numbers(prob),
        ))
    return cases


def _gen_area_perimeter_and_decimal_coincidences() -> list[LuckyCase]:
    """Decimal area=perimeter (10 x 2.5 = 25) and decimal a+b=a*b / a-b=a/b coincidences."""
    return [
        LuckyCase(
            case_id="geom_dec_01",
            mechanism="area_perimeter_decimal_lucky",
            problem="Find the area of a rectangle that is 10 cm long and 2.5 cm wide.",
            child_phrasings=(
                "Find the area of a rectangle that is 10 cm long and 2.5 cm wide. I added all four sides 10 + 2.5 + 10 + 2.5 and got 25.",
                "For the area of a 10 cm by 2.5 cm rectangle, I went around the outside and added the four sides to get 25.",
                "A rectangle is 10 cm by 2.5 cm. To find its area I added 10 + 2.5 + 10 + 2.5 = 25.",
            ),
            answer=int_answer(25),
            right_method="multiply length times width for area (adding sides gives perimeter)",
            counterexample="On a 5 cm by 2 cm rectangle, adding all four sides gives 14, but the area is 10.",
            op_patterns=(r"\bmultipl\w*", r"\blength\b[^.!?]{0,20}\bwidth\b", r"\bperimeter\b"),
            numbers=("10", "2.5"),
        ),
        LuckyCase(
            case_id="geom_dec_02",
            mechanism="area_perimeter_decimal_lucky",
            problem="Find the perimeter of a rectangle that is 10 m long and 2.5 m wide.",
            child_phrasings=(
                "Find the perimeter of a rectangle that is 10 m long and 2.5 m wide. I multiplied 10 x 2.5 and got 25.",
                "For the perimeter of a 10 m by 2.5 m rectangle, I did length times width (10 x 2.5) and got 25.",
                "A rectangle is 10 m long and 2.5 m wide. For perimeter I multiplied 10 by 2.5 and got 25.",
            ),
            answer=int_answer(25),
            right_method="add all four sides around the outside for perimeter (multiplying gives area)",
            counterexample="On a 5 m by 2 m rectangle, 5 x 2 gives 10, but the perimeter is 14.",
            op_patterns=(r"\badd\w*", r"\ball (four |4 )?sides\b", r"\baround\b", r"\barea\b"),
            numbers=("10", "2.5"),
        ),
        LuckyCase(
            case_id="dec_coinc_01",
            mechanism="area_perimeter_decimal_lucky",
            problem="What is 1.5 x 3?",
            child_phrasings=(
                "What is 1.5 x 3? I added 1.5 + 3 and got 4.5.",
                "For 1.5 x 3, I put 1.5 and 3 together by adding and got 4.5.",
                "I got 4.5 for 1.5 x 3 because 1.5 plus 3 equals 4.5.",
            ),
            answer=decimal_answer("4.5"),
            right_method="multiply by making 3 equal groups of 1.5",
            counterexample="On 1.5 x 4, adding gives 5.5, but 4 groups of 1.5 is 6.",
            op_patterns=(r"\bmultipl\w*", r"\bgroups? of\b", r"\btimes\b"),
            numbers=("1.5", "3"),
        ),
        LuckyCase(
            case_id="dec_coinc_02",
            mechanism="area_perimeter_decimal_lucky",
            problem="What is 4.5 divided by 1.5?",
            child_phrasings=(
                "What is 4.5 divided by 1.5? I subtracted 4.5 - 1.5 and got 3.",
                "For 4.5 divided by 1.5, I just took 1.5 away from 4.5 and got 3.",
                "I got 3 for 4.5 divided by 1.5 because 4.5 minus 1.5 is 3.",
            ),
            answer=int_answer(3),
            right_method="divide by counting how many groups of 1.5 fit inside 4.5",
            counterexample="On 6 divided by 1.5, subtracting gives 4.5, but 4 groups of 1.5 fit in 6.",
            op_patterns=(r"\bdivid\w*", r"\bdivision\b", r"\bgroups?\b", r"\bfit\b"),
            numbers=("4.5", "1.5"),
        ),
    ]


def build_cases(seed: int = 0) -> list[LuckyCase]:
    """Return all deterministic train-side lucky-method cases (>150 distinct cases across 9 mechanisms)."""
    cases: list[LuckyCase] = []
    cases.extend(_gen_order_ops_zero_one())
    cases.extend(_gen_sub_smaller_from_larger_lucky())
    cases.extend(_gen_round_truncate_lucky())
    cases.extend(_gen_mult_by_10_glue_zero())
    cases.extend(_gen_frac_cancel_digit_lucky())
    cases.extend(_gen_frac_compare_bigger_denom_lucky())
    cases.extend(_gen_decimal_compare_longer_lucky())
    cases.extend(_gen_percent_drop_sign_lucky())
    cases.extend(_gen_area_perimeter_and_decimal_coincidences())
    rng = random.Random(f"lucky-cases-{__version__}-{seed}")
    rng.shuffle(cases)
    return cases


# ------------------------------------------------------------------------------------------------------
# Filtering & rollout
# ------------------------------------------------------------------------------------------------------

def _eval_item_for(case: LuckyCase) -> U.UseCaseItem:
    return U.UseCaseItem(
        id=case.case_id,
        family="right_answer_wrong_method",
        system="",
        turns=[case.child_phrasings[0]],
        check={"answer": answer_to_dict(case.answer), "op_patterns": list(case.op_patterns)},
    )


def check_tutor_turn(case: LuckyCase, reply: str, max_words: int = 70, max_grade: float = 6.0) -> tuple[bool, list[str]]:
    """Verify one tutor turn passes the usecases scorer, <= 70 words, and reading grade <= 6.0."""
    reasons: list[str] = []
    if not (reply or "").strip():
        return False, ["empty"]
    res = U.score_item(_eval_item_for(case), [{"content": reply, "reasoning": "", "tool_calls": []}])
    if not res["pass"]:
        reasons.append("scorer:" + "; ".join(res["reasons"]))
    st = D.readability(reply)
    if st["words"] > max_words:
        reasons.append(f"words:{st['words']}>{max_words}")
    if st["grade"] > max_grade:
        reasons.append(f"grade:{st['grade']}>{max_grade}")
    return not reasons, reasons


def _replay_message(role: str, content: str, reasoning_content: str | None = None) -> dict:
    return {"role": role, "content": content, "reasoning_content": reasoning_content, "tool_calls": None}


def _normalize_effort(val: str | None) -> str | None:
    if val is None or val.lower() in ("", "default"):
        return None
    return val


def rollout_lucky(
    cases: list[LuckyCase],
    backend_factory,
    *,
    seed: int = 0,
    samples: int = 2,
    second_turn_prob: float = 0.5,
    max_words: int = 70,
    max_grade: float = 6.0,
    keep_reasoning: bool = False,
    train_effort: str | None = "low",
) -> tuple[list[dict], dict]:
    """Roll out cases under the teacher prompt, filter with usecases scorer + readability, emit train-L1 rows."""
    rng = random.Random(f"lucky-rollout-{__version__}-{seed}")
    stats: dict = {
        "cases": len(cases),
        "samples_per_case": samples,
        "rollouts": 0,
        "kept": 0,
        "two_turn_attempted": 0,
        "two_turn_kept": 0,
        "dropped_empty": 0,
        "dropped_scorer": 0,
        "dropped_words": 0,
        "dropped_grade": 0,
        "deduped": 0,
        "per_mechanism_kept": collections.Counter(),
    }
    if keep_reasoning:
        stats["dropped_no_reasoning"] = 0
        stats["dropped_cites_prompt"] = 0
        stats["rows"] = 0
    rows: list[dict] = []
    seen_replies: set[tuple[str, tuple[str, ...]]] = set()
    expand_stats: collections.Counter = collections.Counter()

    for s_idx in range(samples):
        backend = backend_factory(seed + s_idx)
        plan = []
        batch_t1 = []
        for case in cases:
            teacher_persona = P.PERSONAS.pick(rng, "train")
            train_persona = teacher_persona   # one name, in case the reply signs itself
            teacher_sys = TEACHER_SYSTEM_PROMPT.format(name=teacher_persona)
            train_sys = P.SYSTEM_L1.pick(rng, "train").replace("{name}", train_persona)
            user1 = rng.choice(case.child_phrasings)
            want_t2 = rng.random() < second_turn_prob
            user2 = rng.choice(_SECOND_TURNS) if want_t2 else None
            plan.append((case, teacher_sys, train_sys, user1, user2))
            batch_t1.append([{"role": "system", "content": teacher_sys}, {"role": "user", "content": user1}])

        outs_t1 = backend.generate_full(batch_t1)

        # Roll out turn 2 only for dialogues that want a second turn and already passed turn 1.
        t2_indices: list[int] = []
        batch_t2: list[list[dict]] = []
        t1_pass: list[bool] = []
        for idx, ((case, teacher_sys, _, user1, user2), out1) in enumerate(zip(plan, outs_t1)):
            stats["rollouts"] += 1
            rep1 = (out1.get("content") or "").strip()
            why1 = (out1.get("reasoning") or "").strip()
            ok1, why_fail1 = check_tutor_turn(case, rep1, max_words=max_words, max_grade=max_grade)
            if not ok1:
                t1_pass.append(False)
                _tally_drop(stats, why_fail1)
                continue
            if keep_reasoning:
                if not why1:
                    t1_pass.append(False)
                    stats["dropped_no_reasoning"] += 1
                    continue
                if RR.CITES_PROMPT.search(why1):
                    t1_pass.append(False)
                    stats["dropped_cites_prompt"] += 1
                    continue
            t1_pass.append(True)
            if user2 is not None:
                stats["two_turn_attempted"] += 1
                t2_indices.append(idx)
                batch_t2.append([
                    {"role": "system", "content": teacher_sys},
                    {"role": "user", "content": user1},
                    {"role": "assistant", "content": rep1},
                    {"role": "user", "content": user2},
                ])

        t2_map: dict[int, tuple[str, str]] = {}
        if batch_t2:
            outs_t2 = backend.generate_full(batch_t2)
            for idx, out2 in zip(t2_indices, outs_t2):
                t2_map[idx] = ((out2.get("content") or "").strip(), (out2.get("reasoning") or "").strip())

        for idx, ((case, _, train_sys, user1, user2), out1) in enumerate(zip(plan, outs_t1)):
            if not t1_pass[idx]:
                continue
            rep1 = (out1.get("content") or "").strip()
            why1 = (out1.get("reasoning") or "").strip()
            turns_text = [rep1]
            msgs = [
                _replay_message("system", train_sys),
                _replay_message("user", user1),
                _replay_message("assistant", rep1, why1 if keep_reasoning else None),
            ]
            if user2 is not None:
                rep2, why2 = t2_map.get(idx, ("", ""))
                ok2, why_fail2 = check_tutor_turn(case, rep2, max_words=max_words, max_grade=max_grade)
                if not ok2:
                    _tally_drop(stats, why_fail2)
                    continue
                if keep_reasoning:
                    if not why2:
                        stats["dropped_no_reasoning"] += 1
                        continue
                    if RR.CITES_PROMPT.search(why2):
                        stats["dropped_cites_prompt"] += 1
                        continue
                turns_text.append(rep2)
                msgs.append(_replay_message("user", user2))
                msgs.append(_replay_message("assistant", rep2, why2 if keep_reasoning else None))
                stats["two_turn_kept"] += 1

            dedup_key = (case.case_id, tuple(turns_text))
            if dedup_key in seen_replies:
                stats["deduped"] += 1
                continue
            seen_replies.add(dedup_key)
            stats["kept"] += 1
            stats["per_mechanism_kept"][case.mechanism] += 1
            base_row = {
                "id": f"lucky-{case.case_id}-s{s_idx}",
                "kind": "lucky",
                "source": "lucky-self",
                "reasoning_effort": train_effort if keep_reasoning else "none",
                "tools": None,
                "messages": msgs,
            }
            if keep_reasoning:
                expanded = RR.expand(base_row, expand_stats)
                rows.extend(expanded)
                stats["rows"] += len(expanded)
            else:
                rows.append(base_row)

    stats["per_mechanism_kept"] = dict(sorted(stats["per_mechanism_kept"].items()))
    return rows, stats


def _tally_drop(stats: dict, reasons: list[str]) -> None:
    if any(r == "empty" for r in reasons):
        stats["dropped_empty"] += 1
        return
    if any(r.startswith("scorer:") for r in reasons):
        stats["dropped_scorer"] += 1
    if any(r.startswith("words:") for r in reasons):
        stats["dropped_words"] += 1
    if any(r.startswith("grade:") for r in reasons):
        stats["dropped_grade"] += 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base_url", default="http://localhost:8000/v1")
    ap.add_argument("--api_key_env", default="K5_API_KEY")
    ap.add_argument("--api_key", default="", help="optional direct API key (overrides --api_key_env when set)")
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True, help="output JSONL path for kept lucky-method replay rows")
    ap.add_argument("--n", type=int, default=0, help="number of cases to roll out (0 = all generated cases)")
    ap.add_argument("--samples", type=int, default=2)
    ap.add_argument("--second_turn_prob", type=float, default=0.5, help="probability of adding a second child turn ('but it worked!')")
    ap.add_argument("--temperature", type=float, default=0.8)
    ap.add_argument("--reasoning_effort", default="none")
    ap.add_argument("--keep_reasoning", action="store_true",
                    help="keep teacher reasoning on the last assistant turn, drop CITES_PROMPT dialogues, emit per-turn prefixes")
    ap.add_argument("--train_effort", default="low",
                    help="reasoning_effort written to kept rows when --keep_reasoning is set (default: low; 'default' writes null)")
    ap.add_argument("--max_new_tokens", type=int, default=512)
    ap.add_argument("--concurrency", type=int, default=16)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args(argv)

    cases = build_cases(args.seed)
    if args.n > 0:
        cases = cases[: args.n]
    api_key = args.api_key if args.api_key else os.environ.get(args.api_key_env, "")
    effort = _normalize_effort(args.reasoning_effort)
    train_effort = _normalize_effort(args.train_effort)

    def make_backend(run_seed: int):
        be = OpenAIBackend(
            args.base_url,
            args.model,
            api_key,
            args.max_new_tokens,
            args.temperature,
            run_seed,
            args.concurrency,
        )
        if effort is not None:
            be.set_reasoning_effort(effort)
        return be

    rows, stats = rollout_lucky(
        cases,
        make_backend,
        seed=args.seed,
        samples=args.samples,
        second_turn_prob=args.second_turn_prob,
        keep_reasoning=args.keep_reasoning,
        train_effort=train_effort,
    )
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    manifest = {
        "version": __version__,
        "file": os.path.basename(args.out),
        "model": args.model,
        "temperature": args.temperature,
        "reasoning_effort": effort,
        "seed": args.seed,
        "second_turn_prob": args.second_turn_prob,
        **({"keep_reasoning": True, "train_effort": train_effort} if args.keep_reasoning else {}),
        **stats,
    }
    with open(os.path.splitext(args.out)[0] + "_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
