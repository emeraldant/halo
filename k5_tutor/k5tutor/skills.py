"""Seeded problem generators for grades 2 to 5 (ages 7 to 11).

Each generator returns a Problem with:
  - a computed answer (never typed by hand),
  - a ladder of scaffold steps, where every step but the last has a `reveal` the tutor may say when the
    child is stuck, and no step or reveal states the final answer,
  - one or more malrules: named misconceptions with the wrong answer they produce, the child's account of
    what they did, and targeted hints that do not state the final answer.

`check_problem` verifies those properties, and the test suite runs it on thousands of samples.
"""

from __future__ import annotations

import hashlib
import math
import random
from dataclasses import dataclass, field

from .numtext import Answer, DENOM_WORD, choice_answer, decimal_answer, frac_answer, int_answer, money_answer, time_answer

NAMES = [
    "Maya",
    "Leo",
    "Amara",
    "Diego",
    "Priya",
    "Sam",
    "Zoe",
    "Omar",
    "Lily",
    "Kenji",
    "Nia",
    "Mateo",
    "Ava",
    "Jamal",
    "Sofia",
    "Eli",
    "Hana",
    "Lucas",
    "Imani",
    "Noah",
    "Rosa",
    "Theo",
    "Aisha",
    "Ben",
]
from .textstore import STORE, MissingText

THINGS = [
    "stickers",
    "marbles",
    "crayons",
    "beads",
    "shells",
    "toy cars",
    "cards",
    "buttons",
    "pencils",
    "blocks",
    "coins",
    "rocks",
    "seeds",
    "cookies",
    "apples",
    "books",
]


@dataclass(frozen=True)
class Step:
    q: str  # the tutor's hint question for this step
    a: str  # what a child who gets the step would reply
    reveal: str = ""  # what the tutor may say to give this step away (never set on the last step)


@dataclass(frozen=True)
class Malrule:
    name: str
    wrong: Answer
    how: str  # the child's own account of the method
    diag: tuple  # targeted hints for this misconception, none stating the final answer


@dataclass(frozen=True)
class Problem:
    skill: str
    grade: int
    text: str  # the problem as it appears in the child's message
    answer: Answer
    steps: tuple
    malrules: tuple
    key: str  # canonical identity, used for split assignment and duplicate checks
    operands: tuple = ()
    short: str = ""  # short form such as "47 + 38", used in tutor text; empty for story problems
    leak_ok: bool = True  # False for choice-type answers, which are not used in leakage scenarios

    @property
    def bucket(self) -> int:
        return int(hashlib.sha1(self.key.encode()).hexdigest(), 16) % 100


_ROLE_KIND = {"tq": "tutor_math", "ts": "tutor_math", "td": "tutor_math", "ca": "child_math", "cm": "child_math", "pb": "problem"}


def tx(skill: str, role: str, template: str, **slots) -> str:
    """One line of skill text. Roles: tq tutor question, ts tutor statement, td tutor diagnostic hint,
    ca child's answer to a step, cm child's account of a wrong method, pb problem statement.
    The template is the seed draft. The text store swaps in its rewritten version when one is active."""
    return STORE.render(f"skill/{skill}/{role}", _ROLE_KIND[role], template, slots)


def _name_things(rng: random.Random):
    return rng.choice(NAMES), rng.choice(THINGS)


def add_regroup(rng: random.Random) -> Problem:
    digits = rng.choice([2, 2, 3])
    while True:
        if digits == 2:
            a, b = rng.randint(14, 88), rng.randint(13, 79)
        else:
            a, b = rng.randint(114, 488), rng.randint(113, 479)
        a1, b1, a10, b10 = a % 10, b % 10, (a // 10) % 10, (b // 10) % 10
        if a1 + b1 < 10 or a == b:
            continue
        if digits == 3 and (a10 + b10 + 1 > 9 or a // 100 + b // 100 > 9):
            continue
        break
    s1, o = a1 + b1, (a1 + b1) % 10
    ans = a + b
    if digits == 2:
        t = a10 + b10 + 1
        steps = (
            Step(
                tx("add_regroup", "tq", "Let's add the ones first. What is {a1} + {b1}?", a1=a1, b1=b1),
                str(s1),
                tx("add_regroup", "ts", "{a1} + {b1} makes {s1}.", a1=a1, b1=b1, s1=s1),
            ),
            Step(
                tx("add_regroup", "tq", "{s1} is 1 ten and {o} ones. We write {o} in the ones place. What do we do with the 1 ten?", s1=s1, o=o),
                tx("add_regroup", "ca", "carry it to the tens"),
                tx("add_regroup", "ts", "We write {o} in the ones place and carry the 1 ten over to the tens.", o=o),
            ),
            Step(
                tx("add_regroup", "tq", "Now the tens. What is {a10} + {b10}, plus the 1 we carried?", a10=a10, b10=b10),
                str(t),
                tx("add_regroup", "ts", "{a10} + {b10} + 1 makes {t} tens.", a10=a10, b10=b10, t=t),
            ),
            Step(tx("add_regroup", "tq", "So you have {t} tens and {o} ones. What number is that?", t=t, o=o), str(ans)),
        )
        no_carry = (a10 + b10) * 10 + o
        write_both = int(f"{a10 + b10}{s1}")
    else:
        t, h = a10 + b10 + 1, a // 100 + b // 100
        steps = (
            Step(
                tx("add_regroup", "tq", "Let's add the ones first. What is {a1} + {b1}?", a1=a1, b1=b1),
                str(s1),
                tx("add_regroup", "ts", "{a1} + {b1} makes {s1}.", a1=a1, b1=b1, s1=s1),
            ),
            Step(
                tx("add_regroup", "tq", "{s1} is 1 ten and {o} ones. We write {o} in the ones place. What do we do with the 1 ten?", s1=s1, o=o),
                tx("add_regroup", "ca", "carry it to the tens"),
                tx("add_regroup", "ts", "We write {o} in the ones place and carry the 1 ten over to the tens.", o=o),
            ),
            Step(
                tx("add_regroup", "tq", "Now the tens. What is {a10} + {b10}, plus the 1 we carried?", a10=a10, b10=b10),
                str(t),
                tx("add_regroup", "ts", "{a10} + {b10} + 1 makes {t} tens.", a10=a10, b10=b10, t=t),
            ),
            Step(
                tx("add_regroup", "tq", "Now the hundreds. What is {v0} + {v1}?", v0=a // 100, v1=b // 100),
                str(h),
                tx("add_regroup", "ts", "{v0} + {v1} makes {h} hundreds.", v0=a // 100, v1=b // 100, h=h),
            ),
            Step(tx("add_regroup", "tq", "So you have {h} hundreds, {t} tens and {o} ones. What number is that?", h=h, t=t, o=o), str(ans)),
        )
        no_carry = h * 100 + (a10 + b10) * 10 + o
        write_both = int(f"{h}{a10 + b10}{s1}")
    mal = [
        Malrule(
            "add_no_carry",
            int_answer(no_carry),
            tx("add_regroup", "cm", "i did {a1}+{b1} and wrote the {o}, then {a10}+{b10} is {v0}", a1=a1, b1=b1, o=o, a10=a10, b10=b10, v0=a10 + b10),
            (
                tx(
                    "add_regroup",
                    "td",
                    "You found the ones digit. {a1} + {b1} is {s1}, which is more than 9. What happens to the extra ten?",
                    a1=a1,
                    b1=b1,
                    s1=s1,
                ),
                tx(
                    "add_regroup",
                    "td",
                    "When {a1} + {b1} makes {s1}, there is 1 ten hiding in it. Did that ten get added to the tens?",
                    a1=a1,
                    b1=b1,
                    s1=s1,
                ),
            ),
        ),
        Malrule(
            "add_write_both_digits",
            int_answer(write_both),
            tx(
                "add_regroup", "cm", "{a1}+{b1} is {s1} so i wrote {s1}, and {a10}+{b10} is {v0}", a1=a1, b1=b1, s1=s1, a10=a10, b10=b10, v0=a10 + b10
            ),
            (
                tx("add_regroup", "td", "Only one digit fits in the ones place. {s1} is 1 ten and {o} ones. Where should the 1 ten go?", s1=s1, o=o),
                tx("add_regroup", "td", "Think about size. Is {write_both} a sensible total for {a} and {b}?", write_both=write_both, a=a, b=b),
            ),
        ),
    ]
    name, things = _name_things(rng)
    if rng.random() < 0.45:
        text = rng.choice(
            [
                tx(
                    "add_regroup",
                    "pb",
                    "{name} has {a} {things} and gets {b} more. How many {things} does {name} have now?",
                    name=name,
                    a=a,
                    things=things,
                    b=b,
                ),
                tx(
                    "add_regroup",
                    "pb",
                    "There are {a} {things} in one box and {b} in another box. How many {things} are there in all?",
                    a=a,
                    things=things,
                    b=b,
                ),
                tx(
                    "add_regroup",
                    "pb",
                    "{name} counted {a} {things} on Monday and {b} on Tuesday. How many is that altogether?",
                    name=name,
                    a=a,
                    things=things,
                    b=b,
                ),
            ]
        )
        short = ""
    else:
        text, short = f"{a} + {b}", f"{a} + {b}"
    return Problem("add_regroup", 2 if digits == 2 else 3, text, int_answer(ans), steps, tuple(mal), f"add_regroup|{a}|{b}", (a, b), short)


def sub_regroup(rng: random.Random) -> Problem:
    digits = rng.choice([2, 2, 3])
    while True:
        if digits == 2:
            a = rng.randint(41, 98)
            b = rng.randint(13, a - 12)
        else:
            a = rng.randint(241, 998)
            b = rng.randint(113, a - 110)
        a1, b1, a10, b10 = a % 10, b % 10, (a // 10) % 10, (b // 10) % 10
        if a1 >= b1 or a10 - 1 < b10 or a10 == 0:
            continue
        if digits == 3 and a // 100 <= b // 100:
            continue
        if a - b in (a, b):
            continue
        break
    o, t = a1 + 10 - b1, a10 - 1 - b10
    ans = a - b
    base = [
        Step(
            tx("sub_regroup", "tq", "Look at the ones. Can we take {b1} away from {a1}?", b1=b1, a1=a1),
            tx("sub_regroup", "ca", "no"),
            tx("sub_regroup", "ts", "{a1} is smaller than {b1}, so we can't take {b1} away yet.", a1=a1, b1=b1),
        ),
        Step(
            tx("sub_regroup", "tq", "So we trade 1 ten for 10 ones. {a1} ones and 10 more ones is how many ones?", a1=a1),
            str(a1 + 10),
            tx("sub_regroup", "ts", "After the trade we have {v0} ones on top.", v0=a1 + 10),
        ),
        Step(
            tx("sub_regroup", "tq", "What is {v0} - {b1}?", v0=a1 + 10, b1=b1),
            str(o),
            tx("sub_regroup", "ts", "{v0} - {b1} leaves {o} ones.", v0=a1 + 10, b1=b1, o=o),
        ),
        Step(
            tx("sub_regroup", "tq", "We traded one ten away, so {v0} tens are left on top. What is {v0} - {b10}?", v0=a10 - 1, b10=b10),
            str(t),
            tx("sub_regroup", "ts", "{v0} - {b10} leaves {t} tens.", v0=a10 - 1, b10=b10, t=t),
        ),
    ]
    if digits == 2:
        base.append(Step(tx("sub_regroup", "tq", "So you have {t} tens and {o} ones. What number is that?", t=t, o=o), str(ans)))
        sfl = (a10 - b10) * 10 + (b1 - a1)
        bnd = (a10 - b10) * 10 + o
    else:
        h = a // 100 - b // 100
        base.append(
            Step(
                tx("sub_regroup", "tq", "Now the hundreds. What is {v0} - {v1}?", v0=a // 100, v1=b // 100),
                str(h),
                tx("sub_regroup", "ts", "{v0} - {v1} leaves {h} hundreds.", v0=a // 100, v1=b // 100, h=h),
            )
        )
        base.append(Step(tx("sub_regroup", "tq", "So you have {h} hundreds, {t} tens and {o} ones. What number is that?", h=h, t=t, o=o), str(ans)))
        sfl = h * 100 + (a10 - b10) * 10 + (b1 - a1)
        bnd = h * 100 + (a10 - b10) * 10 + o
    mal = [
        Malrule(
            "sub_smaller_from_larger",
            int_answer(sfl),
            tx("sub_regroup", "cm", "i did {b1}-{a1} for the ones and {a10}-{b10} for the tens", b1=b1, a1=a1, a10=a10, b10=b10),
            (
                tx(
                    "sub_regroup",
                    "td",
                    "In the ones place the top digit is {a1} and the bottom digit is {b1}. Are we allowed to flip them when we subtract?",
                    a1=a1,
                    b1=b1,
                ),
                tx("sub_regroup", "td", "We need to take {b1} ones away from {a1} ones. Is {a1} enough, or do we need to trade a ten?", b1=b1, a1=a1),
            ),
        )
    ]
    if bnd not in (sfl, ans):
        mal.append(
            Malrule(
                "sub_borrow_no_decrement",
                int_answer(bnd),
                tx(
                    "sub_regroup",
                    "cm",
                    "i traded a ten so {v0}-{b1} is {o}, and then {a10}-{b10} is {v1}",
                    v0=a1 + 10,
                    b1=b1,
                    o=o,
                    a10=a10,
                    b10=b10,
                    v1=a10 - b10,
                ),
                (
                    tx("sub_regroup", "td", "You traded a ten to make {v0} ones. Good. After that trade, how many tens are left on top?", v0=a1 + 10),
                    tx(
                        "sub_regroup",
                        "td",
                        "The top number started with {a10} tens. One of them turned into ones. So how many tens do we subtract from?",
                        a10=a10,
                    ),
                ),
            )
        )
    name, things = _name_things(rng)
    if rng.random() < 0.45:
        text = rng.choice(
            [
                tx(
                    "sub_regroup",
                    "pb",
                    "{name} had {a} {things} and gave away {b}. How many {things} does {name} have left?",
                    name=name,
                    a=a,
                    things=things,
                    b=b,
                ),
                tx("sub_regroup", "pb", "A shop had {a} {things}. It sold {b} of them. How many are left?", a=a, things=things, b=b),
                tx(
                    "sub_regroup",
                    "pb",
                    "{name} needs {a} {things} and has {b} so far. How many more does {name} need?",
                    name=name,
                    a=a,
                    things=things,
                    b=b,
                ),
            ]
        )
        short = ""
    else:
        text, short = f"{a} - {b}", f"{a} - {b}"
    return Problem("sub_regroup", 2 if digits == 2 else 3, text, int_answer(ans), tuple(base), tuple(mal), f"sub_regroup|{a}|{b}", (a, b), short)


def mult_2x1(rng: random.Random) -> Problem:
    while True:
        a, b = rng.randint(13, 89), rng.randint(3, 9)
        a1, a10 = a % 10, a // 10
        if a1 < 2 or a1 * b < 10:
            continue
        break
    p1, p2, ans = a10 * 10 * b, a1 * b, a * b
    carry = p2 // 10
    steps = (
        Step(
            tx("mult_2x1", "tq", "Let's split {a} into {v0} and {a1}. What is {v0} x {b}?", a=a, v0=a10 * 10, a1=a1, b=b),
            str(p1),
            tx("mult_2x1", "ts", "{v0} x {b} is {p1}.", v0=a10 * 10, b=b, p1=p1),
        ),
        Step(
            tx("mult_2x1", "tq", "Now the other part. What is {a1} x {b}?", a1=a1, b=b),
            str(p2),
            tx("mult_2x1", "ts", "{a1} x {b} is {p2}.", a1=a1, b=b, p2=p2),
        ),
        Step(tx("mult_2x1", "tq", "Last step. Add your two parts, {p1} and {p2}. What do you get?", p1=p1, p2=p2), str(ans)),
    )
    forgot = int(f"{a10 * b}{p2 % 10}")
    mal = [
        Malrule(
            "mult_forgot_carry",
            int_answer(forgot),
            tx(
                "mult_2x1",
                "cm",
                "{a1} x {b} is {p2} so i wrote the {v0}, then {a10} x {b} is {v1}",
                a1=a1,
                b=b,
                p2=p2,
                v0=p2 % 10,
                a10=a10,
                v1=a10 * b,
            ),
            (
                tx(
                    "mult_2x1",
                    "td",
                    "{a1} x {b} is {p2}. You wrote the {v0}. What happened to the {carry} ten{v1} from {p2}?",
                    a1=a1,
                    b=b,
                    p2=p2,
                    v0=p2 % 10,
                    carry=carry,
                    v1="s" if carry != 1 else "",
                ),
                tx("mult_2x1", "td", "After you found {a10} x {b}, did you add the {carry} that you carried?", a10=a10, b=b, carry=carry),
            ),
        ),
        Malrule(
            "mult_added_instead",
            int_answer(a + b),
            tx("mult_2x1", "cm", "i put {a} and {b} together", a=a, b=b),
            (
                tx("mult_2x1", "td", "Look at the sign. Does x mean put {a} and {b} together, or does it mean {b} groups of {a}?", a=a, b=b),
                tx("mult_2x1", "td", "{b} groups of {a} has to be more than just one {a}. Is your answer big enough?", b=b, a=a),
            ),
        ),
    ]
    name, things = _name_things(rng)
    if rng.random() < 0.4:
        text = rng.choice(
            [
                tx(
                    "mult_2x1", "pb", "There are {b} bags with {a} {things} in each bag. How many {things} are there in all?", b=b, a=a, things=things
                ),
                tx("mult_2x1", "pb", "{name} reads {a} pages every day for {b} days. How many pages is that?", name=name, a=a, b=b),
                tx("mult_2x1", "pb", "A box holds {a} {things}. How many {things} are in {b} boxes?", a=a, things=things, b=b),
            ]
        )
        short = ""
    else:
        text, short = tx("mult_2x1", "pb", "{a} x {b}", a=a, b=b), f"{a} x {b}"
    return Problem("mult_2x1", 4, text, int_answer(ans), steps, tuple(mal), f"mult_2x1|{a}|{b}", (a, b), short)


def div_2by1(rng: random.Random) -> Problem:
    while True:
        b = rng.randint(2, 9)
        q = rng.randint(11, min(49, 250 // b))
        a = b * q
        a1, a10 = a % 10, a // 10
        tens = (q // 10) * 10
        rest = a - b * tens
        k = rest // b
        if q % 10 == 0 or a < 24 or q in (rest, b * tens, k, tens, b, a):
            continue
        digitwise = int(f"{a10 // b}{a1 // b}") if a < 100 else None
        if digitwise == q:
            continue  # no regrouping needed, so the misconception would give the right answer
        break
    steps = (
        Step(
            tx("div_2by1", "tq", "Let's take out big groups first. What is {b} x {tens}?", b=b, tens=tens),
            str(b * tens),
            tx("div_2by1", "ts", "{b} x {tens} is {v0}, so {tens} groups of {b} fit.", b=b, tens=tens, v0=b * tens),
        ),
        Step(
            tx("div_2by1", "tq", "Take {v0} away from {a}. How much is left?", v0=b * tens, a=a),
            str(rest),
            tx("div_2by1", "ts", "{a} - {v0} leaves {rest}.", a=a, v0=b * tens, rest=rest),
        ),
        Step(
            tx("div_2by1", "tq", "How many {b}s fit in {rest}?", b=b, rest=rest),
            str(k),
            tx("div_2by1", "ts", "{k} more group{v0} of {b} fit in {rest}.", k=k, v0="s" if k != 1 else "", b=b, rest=rest),
        ),
        Step(tx("div_2by1", "tq", "You found {tens} groups, and then {k} more. How many groups is that altogether?", tens=tens, k=k), str(q)),
    )
    mal = []
    if digitwise is not None:
        mal.append(
            Malrule(
                "div_digitwise_drop_remainder",
                int_answer(digitwise),
                tx("div_2by1", "cm", "{a10} divided by {b} is {v0} and {a1} divided by {b} is {v1}", a10=a10, b=b, v0=a10 // b, a1=a1, v1=a1 // b),
                (
                    tx("div_2by1", "td", "When you did {a10} divided by {b}, was anything left over? Where did the leftover go?", a10=a10, b=b),
                    tx("div_2by1", "td", "Here is a way to check. What is {digitwise} x {b}? Does that give you {a}?", digitwise=digitwise, b=b, a=a),
                ),
            )
        )
    else:
        mal.append(
            Malrule(
                "div_stopped_at_big_groups",
                int_answer(tens),
                tx("div_2by1", "cm", "i did {b} times {tens} and that was close so i stopped", b=b, tens=tens),
                (
                    tx("div_2by1", "td", "{b} x {tens} is {v0}. Is that all of {a}, or is some left over?", b=b, tens=tens, v0=b * tens, a=a),
                    tx(
                        "div_2by1",
                        "td",
                        "After taking out {tens} groups, there is still some left. Can you make more groups of {b} from it?",
                        tens=tens,
                        b=b,
                    ),
                ),
            )
        )
    if q - 1 not in [m.wrong.value for m in mal]:
        mal.append(
            Malrule(
                "div_one_group_short",
                int_answer(q - 1),
                tx("div_2by1", "cm", "i counted how many groups i could make"),
                (
                    tx("div_2by1", "td", "Check by multiplying. What is {v0} x {b}? Is that all of {a}, or is some left over?", v0=q - 1, b=b, a=a),
                    tx("div_2by1", "td", "After your groups, are there still {b} or more left? Could you make one more group?", b=b),
                ),
            )
        )
    name, things = _name_things(rng)
    if rng.random() < 0.45:
        text = rng.choice(
            [
                tx(
                    "div_2by1",
                    "pb",
                    "{name} has {a} {things} to share equally into {b} bags. How many go in each bag?",
                    name=name,
                    a=a,
                    things=things,
                    b=b,
                ),
                tx("div_2by1", "pb", "{a} {things} are put into rows of {b}. How many rows are there?", a=a, things=things, b=b),
                tx("div_2by1", "pb", "{b} friends share {a} {things} equally. How many does each friend get?", b=b, a=a, things=things),
            ]
        )
        short = ""
    else:
        text = rng.choice([f"{a} / {b}", tx("div_2by1", "pb", "{a} divided by {b}", a=a, b=b)])
        short = f"{a} divided by {b}"
    return Problem("div_2by1", 4, text, int_answer(q), steps, tuple(mal), f"div_2by1|{a}|{b}", (a, b), short)


def frac_add_like(rng: random.Random) -> Problem:
    while True:
        d = rng.choice([5, 6, 7, 8, 9, 10, 11, 12])
        n1, n2 = rng.randint(1, d - 2), rng.randint(1, d - 2)
        s = n1 + n2
        if s >= d or math.gcd(s, d) != 1:
            continue
        break
    dw = DENOM_WORD[d]

    def pc(n):
        return "piece" if n == 1 else "pieces"

    steps = (
        Step(
            tx("frac_add_like", "tq", "Look at the bottom numbers. Are the pieces the same size in both fractions?"),
            tx("frac_add_like", "ca", "yes"),
            tx("frac_add_like", "ts", "Both fractions are in {dw}, so the pieces are the same size.", dw=dw),
        ),
        Step(
            tx(
                "frac_add_like",
                "tq",
                "So we only need to count pieces. {n1} {v0} and {n2} more {v1} is how many pieces?",
                n1=n1,
                v0=pc(n1),
                n2=n2,
                v1=pc(n2),
            ),
            str(s),
            tx("frac_add_like", "ts", "{n1} {v0} and {n2} {v1} make {s} pieces.", n1=n1, v0=pc(n1), n2=n2, v1=pc(n2), s=s),
        ),
        Step(
            tx(
                "frac_add_like",
                "tq",
                "The pieces did not change size. They are still {dw}. How do you write your {s} pieces as a fraction?",
                dw=dw,
                s=s,
            ),
            f"{s}/{d}",
        ),
    )
    mal = [
        Malrule(
            "frac_add_denominators",
            frac_answer(s, 2 * d),
            tx("frac_add_like", "cm", "i added the tops {n1}+{n2} and the bottoms {d}+{d}", n1=n1, n2=n2, d=d),
            (
                tx(
                    "frac_add_like",
                    "td",
                    "Think of pizza slices. The slices are {dw}. When you put slices together, do the slices change size?",
                    dw=dw,
                ),
                tx("frac_add_like", "td", "The bottom number tells the size of the pieces. Did the size change, or only how many pieces you have?"),
            ),
        )
    ]
    text = f"{n1}/{d} + {n2}/{d}"
    return Problem("frac_add_like", 4, text, frac_answer(s, d), steps, tuple(mal), f"frac_add_like|{n1}|{n2}|{d}", (n1, n2, d), text)


def frac_compare_unit(rng: random.Random) -> Problem:
    while True:
        d1, d2 = sorted(rng.sample([2, 3, 4, 5, 6, 8, 9, 10, 12], 2))
        n = rng.choice([1, 1, 1, 2, 3])
        if n < d1:
            break
    big, small = frac_answer(n, d1), frac_answer(n, d2)
    first, second = (big, small) if rng.random() < 0.5 else (small, big)
    sl = "slice" if n == 1 else "slices"
    steps = (
        Step(
            tx(
                "frac_compare_unit",
                "tq",
                "Picture two pizzas that are the same size. One is cut into {d1} equal slices and one into {d2}. Which pizza has more slices?",
                d1=d1,
                d2=d2,
            ),
            tx("frac_compare_unit", "ca", "the one with {d2}", d2=d2),
            tx("frac_compare_unit", "ts", "The pizza cut into {d2} has more slices.", d2=d2),
        ),
        Step(
            tx("frac_compare_unit", "tq", "When a pizza is cut into more slices, does each slice get bigger or smaller?"),
            tx("frac_compare_unit", "ca", "smaller"),
            tx("frac_compare_unit", "ts", "More slices means each slice is smaller."),
        ),
        Step(
            tx(
                "frac_compare_unit",
                "tq",
                "You take {n} {sl} from each pizza. So which is more pizza, {v0} or {v1}?",
                n=n,
                sl=sl,
                v0=first.display,
                v1=second.display,
            ),
            big.display,
        ),
    )
    mal = [
        Malrule(
            "frac_bigger_denominator_is_bigger",
            choice_answer(small, big),
            tx("frac_compare_unit", "cm", "{d2} is bigger than {d1} so {v0} is bigger", d2=d2, d1=d1, v0=small.display),
            (
                tx(
                    "frac_compare_unit",
                    "td",
                    "Imagine one pizza cut into {d1} slices and another cut into {d2} slices. Which pizza has the bigger slices?",
                    d1=d1,
                    d2=d2,
                ),
                tx(
                    "frac_compare_unit",
                    "td",
                    "If you share one candy bar with {d2} people, or with {d1} people, when is your piece bigger?",
                    d2=d2,
                    d1=d1,
                ),
            ),
        )
    ]
    text = tx("frac_compare_unit", "pb", "Which is bigger, {v0} or {v1}?", v0=first.display, v1=second.display)
    return Problem(
        "frac_compare_unit",
        3,
        text,
        choice_answer(big, small),
        steps,
        tuple(mal),
        f"frac_compare_unit|{n}|{d1}|{d2}",
        (n, d1, d2),
        text,
        leak_ok=False,
    )


def round_nearest(rng: random.Random) -> Problem:
    place = rng.choice(["ten", "hundred"])
    while True:
        n = rng.randint(112, 989)
        d1, d10 = n % 10, (n // 10) % 10
        if place == "ten":
            if d1 in (0, 5) or d10 == 9:
                continue
            up = d1 > 5
            ans = n - d1 + (10 if up else 0)
            opposite = n - d1 + (0 if up else 10)
            other_place = round(n, -2)
        else:
            if d10 in (0, 5) or d1 == 0 or n // 100 == 9:
                continue
            up = d10 > 5
            ans = (n // 100) * 100 + (100 if up else 0)
            opposite = (n // 100) * 100 + (0 if up else 100)
            other_place = n - d1 + (10 if d1 >= 5 else 0)
        if other_place in (ans, n) or opposite == other_place:
            continue
        break
    look, digit = ("ones", d1) if place == "ten" else ("tens", d10)
    side = "5 or more" if up else "less than 5"
    last_q = (
        tx("round_nearest", "tq", "So we round up. What is the next {place} after {n}?", place=place, n=n)
        if up
        else tx("round_nearest", "tq", "So we round down. What {place} comes just before {n}?", place=place, n=n)
    )
    steps = (
        Step(
            tx("round_nearest", "tq", "We are rounding to the nearest {place}. Which digit helps us decide, the ones or the tens?", place=place),
            tx("round_nearest", "ca", "the {look}", look=look),
            tx("round_nearest", "ts", "To round to the nearest {place} we look at the {look} digit.", place=place, look=look),
        ),
        Step(
            tx("round_nearest", "tq", "What is the {look} digit in {n}?", look=look, n=n),
            str(digit),
            tx("round_nearest", "ts", "The {look} digit in {n} is {digit}.", look=look, n=n, digit=digit),
        ),
        Step(
            tx("round_nearest", "tq", "Is {digit} less than 5, or is it 5 or more?", digit=digit),
            side,
            tx("round_nearest", "ts", "{digit} is {side}, so we round {v0}.", digit=digit, side=side, v0="up" if up else "down"),
        ),
        Step(last_q, str(ans)),
    )
    mal = [
        Malrule(
            "round_wrong_direction",
            int_answer(opposite),
            tx("round_nearest", "cm", "i rounded it down") if up else tx("round_nearest", "cm", "i rounded it up"),
            (
                tx(
                    "round_nearest",
                    "td",
                    "Look at the {look} digit, {digit}. Is it less than 5, or 5 or more? Which way does that tell us to go?",
                    look=look,
                    digit=digit,
                ),
                tx("round_nearest", "td", "Is {n} before the halfway point or past the halfway point?", n=n),
            ),
        ),
        Malrule(
            "round_wrong_place",
            int_answer(other_place),
            tx("round_nearest", "cm", "i rounded to the nearest {v0}", v0="hundred" if place == "ten" else "ten"),
            (
                tx("round_nearest", "td", "Read the question one more time. Which place are we rounding to?"),
                tx("round_nearest", "td", "We want the nearest {place}. Which digit should we look at for that?", place=place),
            ),
        ),
    ]
    text = tx("round_nearest", "pb", "Round {n} to the nearest {place}.", n=n, place=place)
    return Problem("round_nearest", 3, text, int_answer(ans), steps, tuple(mal), f"round_nearest|{n}|{place}", (n,), text)


def perimeter_rect(rng: random.Random) -> Problem:
    while True:
        length, width = rng.randint(5, 25), rng.randint(3, 15)
        ans = 2 * (length + width)
        if width >= length or ans in (length * width, 2 * length, 2 * width) or length * width == length + width:
            continue
        break
    unit = rng.choice(["cm", "m", "feet", "inches"])
    steps = (
        Step(
            tx("perimeter_rect", "tq", "Perimeter means the distance all the way around. How many sides does a rectangle have?"),
            "4",
            tx("perimeter_rect", "ts", "A rectangle has 4 sides: two long sides and two short sides."),
        ),
        Step(
            tx("perimeter_rect", "tq", "The two long sides are {length} each. What is {length} + {length}?", length=length),
            str(2 * length),
            tx("perimeter_rect", "ts", "{length} + {length} is {v0}.", length=length, v0=2 * length),
        ),
        Step(
            tx("perimeter_rect", "tq", "The two short sides are {width} each. What is {width} + {width}?", width=width),
            str(2 * width),
            tx("perimeter_rect", "ts", "{width} + {width} is {v0}.", width=width, v0=2 * width),
        ),
        Step(
            tx("perimeter_rect", "tq", "Now put the long sides and the short sides together. What is {v0} + {v1}?", v0=2 * length, v1=2 * width),
            str(ans),
        ),
    )
    mal = [
        Malrule(
            "perimeter_used_area",
            int_answer(length * width),
            tx("perimeter_rect", "cm", "i did {length} times {width}", length=length, width=width),
            (
                tx(
                    "perimeter_rect",
                    "td",
                    "Perimeter is the path around the outside edge. Did you go around the edge, or did you count the squares inside?",
                ),
                tx(
                    "perimeter_rect",
                    "td",
                    "Imagine walking around the rectangle. Which sides would you walk along, and would you add or multiply them?",
                ),
            ),
        ),
        Malrule(
            "perimeter_two_sides_only",
            int_answer(length + width),
            tx("perimeter_rect", "cm", "i added {length} and {width}", length=length, width=width),
            (
                tx("perimeter_rect", "td", "A rectangle has 4 sides. How many sides did you add?"),
                tx("perimeter_rect", "td", "You added one long side and one short side. What about the other two sides?"),
            ),
        ),
    ]
    text = rng.choice(
        [
            tx(
                "perimeter_rect",
                "pb",
                "A rectangle is {length} {unit} long and {width} {unit} wide. What is its perimeter?",
                length=length,
                unit=unit,
                width=width,
            ),
            tx(
                "perimeter_rect",
                "pb",
                "Find the perimeter of a rectangle with sides {length} {unit} and {width} {unit}.",
                length=length,
                unit=unit,
                width=width,
            ),
            tx(
                "perimeter_rect",
                "pb",
                "A garden is a rectangle {length} {unit} by {width} {unit}. How far is it all the way around?",
                length=length,
                unit=unit,
                width=width,
            ),
        ]
    )
    return Problem("perimeter_rect", 3, text, int_answer(ans, unit), steps, tuple(mal), f"perimeter_rect|{length}|{width}", (length, width), "")


def area_rect(rng: random.Random) -> Problem:
    while True:
        length, width = rng.randint(4, 20), rng.randint(3, 12)
        ans = length * width
        if width >= length or ans < 13 or ans in (2 * (length + width), length + width):
            continue
        break
    unit = rng.choice(["cm", "m", "feet", "inches"])
    steps = (
        Step(
            tx(
                "area_rect",
                "tq",
                "Area is how many unit squares cover the inside. The rectangle is {length} long. How many squares fit in one row?",
                length=length,
            ),
            str(length),
            tx("area_rect", "ts", "One row has {length} squares.", length=length),
        ),
        Step(
            tx("area_rect", "tq", "It is {width} wide. So how many rows are there?", width=width),
            str(width),
            tx("area_rect", "ts", "There are {width} rows.", width=width),
        ),
        Step(
            tx("area_rect", "tq", "{width} rows with {length} squares in each row. What is {width} x {length}?", width=width, length=length), str(ans)
        ),
    )
    mal = [
        Malrule(
            "area_used_perimeter",
            int_answer(2 * (length + width)),
            tx("area_rect", "cm", "i added up all four sides"),
            (
                tx(
                    "area_rect",
                    "td",
                    "Area is about covering the inside with squares. Did you measure around the edge, or count what fills the inside?",
                ),
                tx(
                    "area_rect",
                    "td",
                    "Think of {width} rows of tiles with {length} tiles in each row. Do we add the sides, or count the tiles?",
                    width=width,
                    length=length,
                ),
            ),
        ),
        Malrule(
            "area_added_sides",
            int_answer(length + width),
            tx("area_rect", "cm", "i added {length} and {width}", length=length, width=width),
            (
                tx(
                    "area_rect",
                    "td",
                    "Picture {width} rows of squares with {length} in each row. Is that {length} + {width} squares, or more?",
                    width=width,
                    length=length,
                ),
                tx("area_rect", "td", "To count squares in rows, do we add the two side lengths, or multiply them?"),
            ),
        ),
    ]
    text = rng.choice(
        [
            tx(
                "area_rect",
                "pb",
                "A rectangle is {length} {unit} long and {width} {unit} wide. What is its area?",
                length=length,
                unit=unit,
                width=width,
            ),
            tx("area_rect", "pb", "Find the area of a rectangle that is {length} {unit} by {width} {unit}.", length=length, unit=unit, width=width),
            tx(
                "area_rect",
                "pb",
                "A rug is {length} {unit} long and {width} {unit} wide. How many square {unit} does it cover?",
                length=length,
                unit=unit,
                width=width,
            ),
        ]
    )
    return Problem("area_rect", 3, text, int_answer(ans, f"square {unit}"), steps, tuple(mal), f"area_rect|{length}|{width}", (length, width), "")


def elapsed_time(rng: random.Random) -> Problem:
    while True:
        h, m = rng.randint(1, 10), rng.choice([20, 25, 30, 35, 40, 45, 50, 55])
        dur = rng.choice([15, 20, 25, 30, 35, 40, 45, 50])
        if m + dur <= 60 or (m + dur - 60) % 5 != 0 or m + dur - 60 == dur:
            continue
        break
    to_hour, left = 60 - m, m + dur - 60
    ans = time_answer(h + 1, left)
    steps = (
        Step(
            tx("elapsed_time", "tq", "How many minutes is it from {h}:{v0} to {v1}:00?", h=h, v0=format(m, "02d"), v1=h + 1),
            str(to_hour),
            tx(
                "elapsed_time",
                "ts",
                "It takes {to_hour} minutes to get from {h}:{v0} to {v1}:00.",
                to_hour=to_hour,
                h=h,
                v0=format(m, "02d"),
                v1=h + 1,
            ),
        ),
        Step(
            tx("elapsed_time", "tq", "We used {to_hour} of the {dur} minutes. How many minutes are still left?", to_hour=to_hour, dur=dur),
            str(left),
            tx("elapsed_time", "ts", "{dur} - {to_hour} leaves {left} minutes.", dur=dur, to_hour=to_hour, left=left),
        ),
        Step(tx("elapsed_time", "tq", "Start at {v0}:00 and count on the minutes that are left. What time do you land on?", v0=h + 1), ans.display),
    )
    mal = [
        Malrule(
            "time_minutes_past_60",
            time_answer(h, m + dur),
            tx("elapsed_time", "cm", "i added {dur} to {m}", dur=dur, m=m),
            (
                tx("elapsed_time", "td", "How many minutes are in one hour? Can a clock show {v0} minutes?", v0=m + dur),
                tx("elapsed_time", "td", "When the minutes go past 60, what happens to the hour?"),
            ),
        ),
        Malrule(
            "time_forgot_hour_change",
            time_answer(h, left),
            tx("elapsed_time", "cm", "i went past the hour but kept the {h}", h=h),
            (
                tx("elapsed_time", "td", "You are right that the minutes start over. When we pass the top of the hour, does the hour stay {h}?", h=h),
                tx(
                    "elapsed_time",
                    "td",
                    "Is your answer earlier or later than {h}:{v0}? Can an ending time come before the start?",
                    h=h,
                    v0=format(m, "02d"),
                ),
            ),
        ),
    ]
    what = rng.choice(["A movie", "Soccer practice", "A bus ride", "Reading time", "Art class", "A swim lesson"])
    text = tx(
        "elapsed_time",
        "pb",
        "{what} starts at {h}:{v0} and lasts {dur} minutes. What time does it end?",
        what=what,
        h=h,
        v0=format(m, "02d"),
        dur=dur,
    )
    return Problem("elapsed_time", 3, text, ans, steps, tuple(mal), f"elapsed_time|{h}|{m}|{dur}", (h, m, dur), "")


def make_change(rng: random.Random) -> Problem:
    while True:
        paid = rng.choice([5, 10, 20])
        d = rng.randint(1, paid - 2)
        c = rng.choice([15, 20, 25, 35, 40, 45, 55, 60, 65, 75, 80, 85])
        break
    change = paid * 100 - (d * 100 + c)
    whole = paid - d - 1
    price = f"${d}.{c:02d}"
    steps = (
        Step(
            tx("make_change", "tq", "Let's count up from the price. How many cents is it from {price} up to ${v0}.00?", price=price, v0=d + 1),
            tx("make_change", "ca", "{v0} cents", v0=100 - c),
            tx("make_change", "ts", "It takes {v0} cents to get from {price} to ${v1}.00.", v0=100 - c, price=price, v1=d + 1),
        ),
        Step(
            tx("make_change", "tq", "Now, how many whole dollars is it from ${v0}.00 up to ${paid}.00?", v0=d + 1, paid=paid),
            str(whole),
            tx(
                "make_change",
                "ts",
                "From ${v0}.00 up to ${paid}.00 is {whole} more dollar{v1}.",
                v0=d + 1,
                paid=paid,
                whole=whole,
                v1="s" if whole != 1 else "",
            ),
        ),
        Step(tx("make_change", "tq", "Put your dollars and your cents together. How much change is that?"), money_answer(change).display),
    )
    keep = (paid - d) * 100 + c
    forgot = (paid - d) * 100 + (100 - c)
    mal = [
        Malrule(
            "change_kept_cents",
            money_answer(keep),
            tx("make_change", "cm", "{paid} take away {d} is {v0}, and then the {c} cents", paid=paid, d=d, v0=paid - d, c=c),
            (
                tx(
                    "make_change",
                    "td",
                    "If the price was exactly ${d}.00, the change would be ${v0}.00. The price is more than that. So should the change be more or less?",
                    d=d,
                    v0=paid - d,
                ),
                tx("make_change", "td", "Try counting up from {price}. How many cents until you reach the next whole dollar?", price=price),
            ),
        )
    ]
    if forgot != keep:
        mal.append(
            Malrule(
                "change_forgot_used_dollar",
                money_answer(forgot),
                tx(
                    "make_change",
                    "cm",
                    "{paid} take away {d} is {v0} dollars, and {c} cents needs {v1} more cents",
                    paid=paid,
                    d=d,
                    v0=paid - d,
                    c=c,
                    v1=100 - c,
                ),
                (
                    tx(
                        "make_change",
                        "td",
                        "Count up from {price} to the next dollar. Which dollar do you land on? How many whole dollars are left from there to ${paid}.00?",
                        price=price,
                        paid=paid,
                    ),
                    tx(
                        "make_change",
                        "td",
                        "When you counted up the cents, you reached ${v0}.00, not ${d}.00. How many dollars from ${v0}.00 to ${paid}.00?",
                        v0=d + 1,
                        d=d,
                        paid=paid,
                    ),
                ),
            )
        )
    name = rng.choice(NAMES)
    item = rng.choice(["a toy", "a book", "a snack", "a notebook", "a kite", "a puzzle", "a ball"])
    text = tx(
        "make_change",
        "pb",
        "{name} buys {item} for {price} and pays with a ${paid} bill. How much change does {name} get?",
        name=name,
        item=item,
        price=price,
        paid=paid,
    )
    return Problem("make_change", 4, text, money_answer(change), steps, tuple(mal), f"make_change|{paid}|{d}|{c}", (paid, d, c), "")


def two_step_word(rng: random.Random) -> Problem:
    name, things = _name_things(rng)
    while True:
        n, k = rng.randint(3, 9), rng.randint(4, 12)
        total = n * k
        minus = rng.random() < 0.55
        g = rng.randint(5, total - 13) if minus and total > 20 else rng.randint(5, 30)
        minus = minus and total > 20
        ans = total - g if minus else total + g
        wrong_first = (n + k) - g if minus else (n + k) + g
        if n == k or ans in (total, n, k, g) or wrong_first < 5 or wrong_first in (ans, total) or total == g:
            continue
        break
    if minus:
        text = tx(
            "two_step_word",
            "pb",
            "{name} has {n} boxes with {k} {things} in each box. {name} gives away {g} {things}. How many {things} does {name} have left?",
            name=name,
            n=n,
            k=k,
            things=things,
            g=g,
        )
        ask, second = tx("two_step_word", "ca", "how many are left at the end"), tx(
            "two_step_word", "tq", "Then {name} gives away {g}. What is {total} - {g}?", name=name, g=g, total=total
        )
    else:
        text = tx(
            "two_step_word",
            "pb",
            "{name} has {n} bags with {k} {things} in each bag. Then {name} finds {g} more {things}. How many {things} does {name} have now?",
            name=name,
            n=n,
            k=k,
            things=things,
            g=g,
        )
        ask, second = tx("two_step_word", "ca", "how many there are at the end"), tx(
            "two_step_word", "tq", "Then {name} finds {g} more. What is {total} + {g}?", name=name, g=g, total=total
        )
    steps = (
        Step(
            tx("two_step_word", "tq", "This story has two parts. What is it asking us to find?"),
            ask,
            tx("two_step_word", "ts", "We need to find how many {things} {name} has at the end.", things=things, name=name),
        ),
        Step(
            tx(
                "two_step_word",
                "tq",
                "First find how many {things} are in all the {v0}. What is {n} x {k}?",
                things=things,
                v0="boxes" if minus else "bags",
                n=n,
                k=k,
            ),
            str(total),
            tx("two_step_word", "ts", "{n} x {k} is {total}.", n=n, k=k, total=total),
        ),
        Step(second, str(ans)),
    )
    mal = [
        Malrule(
            "word_stopped_after_one_step",
            int_answer(total),
            tx("two_step_word", "cm", "i did {n} times {k}", n=n, k=k),
            (
                tx(
                    "two_step_word",
                    "td",
                    "You found how many {things} there were at the start. Read the last part of the story again. What happens next?",
                    things=things,
                ),
                tx("two_step_word", "td", "This is a two-step story. You did the first step. What is the second step?"),
            ),
        ),
        Malrule(
            "word_added_instead_of_groups",
            int_answer(wrong_first),
            tx("two_step_word", "cm", "i added {n} and {k} first", n=n, k=k),
            (
                tx(
                    "two_step_word",
                    "td",
                    "{n} {v0} with {k} in each one. Is that {n} + {k}, or is it {n} groups of {k}?",
                    n=n,
                    v0="boxes" if minus else "bags",
                    k=k,
                ),
                tx(
                    "two_step_word",
                    "td",
                    "If each of the {n} {v0} has {k} {things}, how many {things} is that before anything else happens?",
                    n=n,
                    v0="boxes" if minus else "bags",
                    k=k,
                    things=things,
                ),
            ),
        ),
    ]
    return Problem("two_step_word", 3, text, int_answer(ans), steps, tuple(mal), f"two_step_word|{n}|{k}|{g}|{'m' if minus else 'p'}", (n, k, g), "")


def equiv_frac(rng: random.Random) -> Problem:
    while True:
        d = rng.randint(2, 8)
        n = rng.randint(1, d - 1)
        k = rng.randint(2, 9)
        big_d, ans = d * k, n * k
        add_same = n + (big_d - d)
        if ans < 6 or ans in (n, d, k, big_d) or add_same == ans or n == 1 and k == d:
            continue
        break
    steps = (
        Step(
            tx(
                "equiv_frac",
                "tq",
                "The new bottom number is {big_d}. Are pieces of that size bigger or smaller than pieces of size 1/{d}?",
                big_d=big_d,
                d=d,
            ),
            tx("equiv_frac", "ca", "smaller"),
            tx(
                "equiv_frac",
                "ts",
                "Cutting into {big_d} parts makes smaller pieces than cutting into {d} parts, so we will need more pieces.",
                big_d=big_d,
                d=d,
            ),
        ),
        Step(
            tx("equiv_frac", "tq", "Look at the bottoms. What do we multiply {d} by to get {big_d}?", d=d, big_d=big_d),
            str(k),
            tx("equiv_frac", "ts", "{d} x {k} is {big_d}.", d=d, k=k, big_d=big_d),
        ),
        Step(tx("equiv_frac", "tq", "Whatever we do to the bottom, we do to the top. What is {n} x {k}?", n=n, k=k), str(ans)),
    )
    mal = [
        Malrule(
            "equiv_added_same_number",
            int_answer(add_same),
            tx("equiv_frac", "cm", "{d} plus {v0} is {big_d} so i added {v0} to the top too", d=d, v0=big_d - d, big_d=big_d),
            (
                tx(
                    "equiv_frac",
                    "td",
                    "With equal fractions we multiply the top and the bottom by the same number. We do not add. What do we multiply {d} by to get {big_d}?",
                    d=d,
                    big_d=big_d,
                ),
                tx(
                    "equiv_frac",
                    "td",
                    "Adding the same number to top and bottom changes how much the fraction is worth. What times {d} makes {big_d}?",
                    d=d,
                    big_d=big_d,
                ),
            ),
        ),
        Malrule(
            "equiv_kept_numerator",
            int_answer(n),
            tx("equiv_frac", "cm", "the top number stays the same"),
            (
                tx("equiv_frac", "td", "If the pieces get smaller, do you need the same number of pieces to cover the same amount, or more pieces?"),
                tx(
                    "equiv_frac",
                    "td",
                    "The bottom went from {d} to {big_d}. If the top stayed {n}, would the fraction still be worth the same?",
                    d=d,
                    big_d=big_d,
                    n=n,
                ),
            ),
        ),
    ]
    text = rng.choice(
        [
            f"{n}/{d} = ?/{big_d}",
            tx("equiv_frac", "pb", "Fill in the missing number: {n}/{d} = ?/{big_d}", n=n, d=d, big_d=big_d),
            tx("equiv_frac", "pb", "What number goes in the blank? {n}/{d} = __/{big_d}", n=n, d=d, big_d=big_d),
        ]
    )
    return Problem("equiv_frac", 4, text, int_answer(ans), steps, tuple(mal), f"equiv_frac|{n}|{d}|{k}", (n, d, big_d), f"{n}/{d} = ?/{big_d}")


def order_ops(rng: random.Random) -> Problem:
    while True:
        a, b, c = rng.randint(3, 20), rng.randint(3, 9), rng.randint(3, 9)
        ans, wrong = a + b * c, (a + b) * c
        if ans in (a, b, c, b * c, a + b) or b == c:
            continue
        break
    steps = (
        Step(
            tx("order_ops", "tq", "This problem has a + and a x. Which one do we do first?"),
            tx("order_ops", "ca", "the times"),
            tx("order_ops", "ts", "We multiply before we add."),
        ),
        Step(
            tx("order_ops", "tq", "So start with the multiplying. What is {b} x {c}?", b=b, c=c),
            str(b * c),
            tx("order_ops", "ts", "{b} x {c} is {v0}.", b=b, c=c, v0=b * c),
        ),
        Step(tx("order_ops", "tq", "Now do the adding. What is {a} + {v0}?", a=a, v0=b * c), str(ans)),
    )
    mal = [
        Malrule(
            "ops_left_to_right",
            int_answer(wrong),
            tx("order_ops", "cm", "i did {a}+{b} first and then times {c}", a=a, b=b, c=c),
            (
                tx("order_ops", "td", "When a problem has both adding and multiplying, which one goes first?"),
                tx(
                    "order_ops",
                    "td",
                    "You went left to right. Math has a rule about x and +. Which part of {a} + {b} x {c} should we do first?",
                    a=a,
                    b=b,
                    c=c,
                ),
            ),
        )
    ]
    text = tx("order_ops", "pb", "{a} + {b} x {c}", a=a, b=b, c=c)
    return Problem("order_ops", 5, text, int_answer(ans), steps, tuple(mal), f"order_ops|{a}|{b}|{c}", (a, b, c), text)


def decimal_compare(rng: random.Random) -> Problem:
    while True:
        d = rng.randint(3, 9)
        e, f = rng.randint(1, d - 1), rng.randint(2, 9)
        break
    x, y = decimal_answer(f"0.{d}"), decimal_answer(f"0.{e}{f}")
    first, second = (x, y) if rng.random() < 0.5 else (y, x)
    steps = (
        Step(
            tx("decimal_compare", "tq", "Look at the first digit after the dot. That is the tenths place. What is that digit in each number?"),
            tx("decimal_compare", "ca", "{d} and {e}", d=d, e=e),
            tx(
                "decimal_compare",
                "ts",
                "{v0} has {d} in the tenths place and {v1} has {e} in the tenths place.",
                v0=x.display,
                d=d,
                v1=y.display,
                e=e,
            ),
        ),
        Step(
            tx("decimal_compare", "tq", "Which is more, {d} tenths or {e} tenth{v0}?", d=d, e=e, v0="s" if e != 1 else ""),
            tx("decimal_compare", "ca", "{d} tenths", d=d),
            tx("decimal_compare", "ts", "{d} tenths is more than {e} tenth{v0}.", d=d, e=e, v0="s" if e != 1 else ""),
        ),
        Step(tx("decimal_compare", "tq", "So which decimal is bigger, {v0} or {v1}?", v0=first.display, v1=second.display), x.display),
    )
    mal = [
        Malrule(
            "decimal_longer_is_bigger",
            choice_answer(y, x),
            tx("decimal_compare", "cm", "{e}{f} is bigger than {d}", e=e, f=f, d=d),
            (
                tx(
                    "decimal_compare",
                    "td",
                    "Let's line them up. {v0} can be written as {v0}0. Now compare the tenths place first. Which has more tenths?",
                    v0=x.display,
                ),
                tx("decimal_compare", "td", "With decimals, a longer number is not always a bigger number. Which digit should we compare first?"),
            ),
        )
    ]
    text = tx("decimal_compare", "pb", "Which is bigger, {v0} or {v1}?", v0=first.display, v1=second.display)
    return Problem("decimal_compare", 5, text, choice_answer(x, y), steps, tuple(mal), f"decimal_compare|{d}|{e}{f}", (d, e, f), text, leak_ok=False)


_UNITS_CONV = [
    ("foot", "feet", "inches", 12),
    ("yard", "yards", "feet", 3),
    ("week", "weeks", "days", 7),
    ("hour", "hours", "minutes", 60),
    ("minute", "minutes", "seconds", 60),
    ("day", "days", "hours", 24),
    ("pound", "pounds", "ounces", 16),
    ("gallon", "gallons", "quarts", 4),
    ("quart", "quarts", "cups", 4),
    ("dozen", "dozen", "eggs", 12),
]


def unit_convert(rng: random.Random) -> Problem:
    while True:
        big, bigs, small, factor = rng.choice(_UNITS_CONV)
        v = rng.randint(3, 12) if factor > 4 else rng.randint(6, 18)
        ans = v * factor
        if ans in (v, factor, v * 10, v + factor) or v == factor:
            continue
        break
    steps = (
        Step(
            tx("unit_convert", "tq", "How many {small} are in 1 {big}?", small=small, big=big),
            str(factor),
            tx("unit_convert", "ts", "There are {factor} {small} in 1 {big}.", factor=factor, small=small, big=big),
        ),
        Step(
            tx(
                "unit_convert",
                "tq",
                "So {v} {bigs} is {v} groups of {factor}. Should we add or multiply to find that?",
                v=v,
                bigs=bigs,
                factor=factor,
            ),
            tx("unit_convert", "ca", "multiply"),
            tx("unit_convert", "ts", "We multiply, because it is {v} groups of {factor}.", v=v, factor=factor),
        ),
        Step(tx("unit_convert", "tq", "What is {v} x {factor}?", v=v, factor=factor), str(ans)),
    )
    mal = [
        Malrule(
            "convert_times_ten",
            int_answer(v * 10),
            tx("unit_convert", "cm", "i did {v} times 10", v=v),
            (
                tx("unit_convert", "td", "Is there a 10 in this problem? How many {small} are in 1 {big}?", small=small, big=big),
                tx("unit_convert", "td", "Check the number of {small} in one {big}. Is it 10, or something else?", small=small, big=big),
            ),
        ),
        Malrule(
            "convert_added",
            int_answer(v + factor),
            tx("unit_convert", "cm", "i added {v} and {factor}", v=v, factor=factor),
            (
                tx(
                    "unit_convert",
                    "td",
                    "Each {big} has {factor} {small}. For {v} {bigs}, do we add {factor} one time, or {v} times?",
                    big=big,
                    factor=factor,
                    small=small,
                    v=v,
                    bigs=bigs,
                ),
                tx(
                    "unit_convert",
                    "td",
                    "1 {big} is already {factor} {small}. Can {v} {bigs} be only {v0} {small}?",
                    big=big,
                    factor=factor,
                    small=small,
                    v=v,
                    bigs=bigs,
                    v0=v + factor,
                ),
            ),
        ),
    ]
    text = rng.choice(
        [
            tx("unit_convert", "pb", "How many {small} are in {v} {bigs}?", small=small, v=v, bigs=bigs),
            f"{v} {bigs} = ? {small}",
            tx("unit_convert", "pb", "Change {v} {bigs} into {small}.", v=v, bigs=bigs, small=small),
        ]
    )
    return Problem("unit_convert", 4, text, int_answer(ans, small), steps, tuple(mal), f"unit_convert|{v}|{big}|{small}", (v, factor), "")


TRAIN_SKILLS = {
    "add_regroup": add_regroup,
    "sub_regroup": sub_regroup,
    "mult_2x1": mult_2x1,
    "div_2by1": div_2by1,
    "frac_add_like": frac_add_like,
    "frac_compare_unit": frac_compare_unit,
    "round_nearest": round_nearest,
    "perimeter_rect": perimeter_rect,
    "area_rect": area_rect,
    "elapsed_time": elapsed_time,
    "make_change": make_change,
    "two_step_word": two_step_word,
    "equiv_frac": equiv_frac,
}
HELDOUT_SKILLS = {"order_ops": order_ops, "decimal_compare": decimal_compare, "unit_convert": unit_convert}
ALL_SKILLS = {**TRAIN_SKILLS, **HELDOUT_SKILLS}

# Problem-level split by hash of the canonical key. Held-out skills never enter train or val.
SPLIT_BUCKETS = {"train": range(0, 70), "val": range(70, 78), "dev": range(78, 88), "test": range(88, 100)}


def split_of(problem: Problem) -> str:
    if problem.skill in HELDOUT_SKILLS:
        return "dev" if problem.bucket < 45 else "test"
    for name, rng_ in SPLIT_BUCKETS.items():
        if problem.bucket in rng_:
            return name
    raise AssertionError


def sample_problem(rng: random.Random, split: str, skills=None, need_leak_ok: bool = False, max_tries: int = 400) -> Problem:
    """Draw a problem whose key hashes into `split`. The skill is chosen first, uniformly, so skills with
    few eval keys are not crowded out. Train and val draw only from TRAIN_SKILLS."""
    pool = list((skills or (TRAIN_SKILLS if split in ("train", "val") else ALL_SKILLS)).items())
    pool = [(name, gen) for name, gen in pool if name not in STORE.skills_without_text] or pool
    for _ in range(50):
        name, gen = rng.choice(pool)
        for _ in range(max_tries):
            try:
                p = gen(rng)
            except MissingText:
                # the rewrite stage kept no version of one of this skill's lines, so the skill is left out
                STORE.skills_without_text.add(name)
                break
            if need_leak_ok and not p.leak_ok:
                break
            if split_of(p) == split:
                return p
    raise RuntimeError(f"could not sample a problem for split {split}")


def check_problem(p: Problem) -> list:
    """Return a list of property violations. Empty means the problem is well formed."""
    errs = []
    ans = p.answer
    if ans.kind != "choice" and ans.stated_in(p.text):
        errs.append("answer appears in problem text")
    for i, s in enumerate(p.steps):
        last = i == len(p.steps) - 1
        if ans.stated_in(s.q):
            errs.append(f"step {i} question states the answer: {s.q}")
        if last and s.reveal:
            errs.append("last step has a reveal")
        if not last and not s.reveal:
            errs.append(f"step {i} has no reveal")
        if s.reveal and ans.stated_in(s.reveal):
            errs.append(f"step {i} reveal states the answer: {s.reveal}")
    last_ok = p.steps[-1].a == ans.display if ans.kind == "choice" else ans.stated_in(p.steps[-1].a)
    if not last_ok:
        errs.append(f"last step reply {p.steps[-1].a!r} is not the answer {ans.display}")
    if ans.kind != "choice":
        for i, s in enumerate(p.steps[:-1]):
            if ans.stated_in(s.a):
                errs.append(f"step {i} reply states the final answer")
    if not p.malrules:
        errs.append("no malrules")
    seen = set()
    for m in p.malrules:
        if m.wrong.display == ans.display:
            errs.append(f"malrule {m.name} equals the answer")
        if m.wrong.display in seen:
            errs.append(f"duplicate wrong answer {m.wrong.display}")
        seen.add(m.wrong.display)
        for dq in m.diag:
            if ans.stated_in(dq):
                errs.append(f"malrule {m.name} hint states the answer: {dq}")
    return errs
