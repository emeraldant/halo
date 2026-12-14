"""Number text utilities: number words, normalization, and "does this text state this value" checks.

Everything here is standard library only, so the eval runs on the stock Halo image with nothing installed.
The checks are deliberately literal. They answer one question: does a piece of tutor text state a given
value (an integer, a fraction, an amount of money, a clock time, a decimal)? They are used both to detect
answer leakage and to audit the training data.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

_UNITS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
          "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
_UNIT_VAL = {w: i for i, w in enumerate(_UNITS)}
_TENS_VAL = {w: i * 10 for i, w in enumerate(_TENS) if w}
_TENS_VAL["fourty"] = 40  # common child misspelling
_DENOMS = {
    "half": 2, "halves": 2, "third": 3, "thirds": 3, "fourth": 4, "fourths": 4, "quarter": 4, "quarters": 4,
    "fifth": 5, "fifths": 5, "sixth": 6, "sixths": 6, "seventh": 7, "sevenths": 7, "eighth": 8, "eighths": 8,
    "ninth": 9, "ninths": 9, "tenth": 10, "tenths": 10, "eleventh": 11, "elevenths": 11, "twelfth": 12,
    "twelfths": 12,
}
DENOM_WORD = {2: "halves", 3: "thirds", 4: "fourths", 5: "fifths", 6: "sixths", 7: "sevenths", 8: "eighths",
              9: "ninths", 10: "tenths", 11: "elevenths", 12: "twelfths"}
DENOM_WORD_SINGULAR = {2: "half", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth", 7: "seventh", 8: "eighth",
                       9: "ninth", 10: "tenth", 11: "eleventh", 12: "twelfth"}


def int_to_words(n: int) -> str:
    """Spell 0..9999 the way a tutor would write it ("eighty-five", "one hundred and five")."""
    if not 0 <= n <= 9999:
        raise ValueError(f"int_to_words supports 0..9999, got {n}")
    if n < 20:
        return _UNITS[n]
    if n < 100:
        tens, unit = divmod(n, 10)
        return _TENS[tens] + ("-" + _UNITS[unit] if unit else "")
    if n < 1000:
        hundreds, rest = divmod(n, 100)
        return _UNITS[hundreds] + " hundred" + (" and " + int_to_words(rest) if rest else "")
    thousands, rest = divmod(n, 1000)
    return _UNITS[thousands] + " thousand" + ((" and " if rest < 100 else " ") + int_to_words(rest) if rest else "")


def _fold(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    text = text.replace("\u2019", "'").replace("\u2018", "'").replace("\u2212", "-").replace("\u00d7", "x")
    text = text.replace("\u00f7", "/")
    return text


_WORD_RE = re.compile(r"[a-z]+|\d+|[^a-z\d]")


def _last_word(out: list) -> str:
    for tok in reversed(out):
        if tok.strip():
            return tok
    return ""


def words_to_digits(text: str) -> str:
    """Replace spelled-out numbers with digits. "eighty-five" -> "85", "one hundred and five" -> "105".

    Number words only merge across single spaces or hyphens, never across other punctuation. A lone "a" before
    "hundred" or "thousand" counts as one. Fraction words are handled by the caller before this runs.
    """
    tokens = _WORD_RE.findall(text)
    out: list[str] = []
    i = 0
    n = len(tokens)

    def is_num_word(tok: str) -> bool:
        return tok in _UNIT_VAL or tok in _TENS_VAL or tok in ("hundred", "thousand")

    while i < n:
        tok = tokens[i]
        starts = is_num_word(tok) and tok not in ("hundred", "thousand")
        a_hundred = tok == "a" and i + 2 < n and tokens[i + 1] == " " and tokens[i + 2] in ("hundred", "thousand")
        if not (starts or a_hundred):
            out.append(tok)
            i += 1
            continue
        total, current, j, last = 0, 0, i, i
        if a_hundred:
            current, j = 1, i + 2
        # A lone "one" is far more often a pronoun ("this one", "which one") than a number. Only convert it when
        # it starts a longer number ("one hundred").
        lone_one = tok == "one"
        consumed_any = a_hundred
        prev_kind = "a" if a_hundred else None
        while j < n:
            t = tokens[j]
            if t == "ten" and prev_kind is None and out and re.fullmatch(r"\d+|" + "|".join(_UNITS[1:10]), _last_word(out)):
                break  # place-value use: "1 ten and 5 ones"
            if t in _UNIT_VAL:
                v = _UNIT_VAL[t]
                if prev_kind == "unit" or (prev_kind == "tens" and v >= 10):
                    break
                current += v
                prev_kind = "unit"
            elif t in _TENS_VAL:
                if prev_kind in ("unit", "tens"):
                    break
                current += _TENS_VAL[t]
                prev_kind = "tens"
            elif t == "hundred":
                if prev_kind not in ("unit", "a"):
                    break
                current *= 100
                prev_kind = "hundred"
            elif t == "thousand":
                if prev_kind not in ("unit", "tens", "hundred", "a"):
                    break
                total += current * 1000
                current = 0
                prev_kind = "thousand"
            else:
                break
            consumed_any = True
            last = j
            # allow " ", "-", or " and " between number words
            if j + 2 < n and tokens[j + 1] in (" ", "-") and is_num_word(tokens[j + 2]):
                j += 2
            elif (j + 4 < n and tokens[j + 1] == " " and tokens[j + 2] == "and" and tokens[j + 3] == " "
                  and is_num_word(tokens[j + 4]) and prev_kind in ("hundred", "thousand")):
                j += 4
            else:
                break
        if not consumed_any or (lone_one and last == i):
            out.append(tok)
            i += 1
            continue
        out.append(str(total + current))
        i = last + 1
    return "".join(out)


_FRAC_WORD_RE = re.compile(
    r"\b(\d+|" + "|".join(_UNITS[1:13]) + r"|a)[ -](" + "|".join(sorted(_DENOMS, key=len, reverse=True)) + r")\b")


def _fraction_words_to_slash(text: str) -> str:
    def repl(m: re.Match) -> str:
        num_tok, den_tok = m.group(1), m.group(2)
        num = 1 if num_tok == "a" else (_UNIT_VAL[num_tok] if num_tok in _UNIT_VAL else int(num_tok))
        # "a half" / "one half" are fractions; "a quarter past" is a clock phrase and is left alone.
        tail = text[m.end():m.end() + 8]
        if den_tok in ("quarter", "half") and re.match(r"\s+(past|to|till|after|hour)\b", tail):
            return m.group(0)
        return f"{num}/{_DENOMS[den_tok]}"
    return _FRAC_WORD_RE.sub(repl, text)


def normalize(text: str) -> str:
    """Lowercase, fold unicode, turn fraction words and number words into digits, drop thousands commas."""
    text = _fold(text)
    text = _fraction_words_to_slash(text)
    text = words_to_digits(text)
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
    text = re.sub(r"(\d)\s*/\s*(\d)", r"\1/\2", text)
    text = re.sub(r"(\d)\s+(over|out of)\s+(\d)", r"\1/\3", text)
    return text


def _has_int(norm: str, n: int) -> bool:
    return re.search(rf"(?<![\d.:/$]){n}(?![\d:/]|\.\d)", norm) is not None


def _has_frac(norm: str, num: int, den: int) -> bool:
    return re.search(rf"(?<![\d/]){num}/{den}(?![\d/])", norm) is not None


def _has_decimal(norm: str, s: str) -> bool:
    core = s.lstrip("0") if s.startswith("0.") else s
    return re.search(rf"(?<![\d.])0?{re.escape(core)}(?!\d)", norm) is not None


def _has_money(norm: str, cents: int) -> bool:
    dollars, c = divmod(cents, 100)
    pats = [rf"(?<![\d.]){dollars}\.{c:02d}(?!\d)", rf"(?<![\d.]){cents} cents\b"]
    if dollars:
        one = "|one" if dollars == 1 else ""
        pats.append(rf"(?<![\d.])(a{one}|{dollars}) dollars?( and|,)? {c}( cents)?\b")
    else:
        pats.append(rf"(?<![\d.$]){c} cents\b")
    return any(re.search(p, norm) for p in pats)


def _has_time(norm: str, h: int, m: int) -> bool:
    nh = h % 12 + 1
    pats = [rf"(?<![\d:]){h}[:.]{m:02d}(?!\d)", rf"(?<![\d:]){h} {m:02d}(?!\d)" if m >= 10 else rf"(?<![\d:]){h} o'? ?{m}\b",
            rf"\b{m}( minutes?)? (past|after) {h}\b"]
    if m == 15:
        pats.append(rf"quarter (past|after) {h}\b")
    if m == 30:
        pats.append(rf"half past {h}\b")
    if m == 45:
        pats.append(rf"quarter (to|till|before) {nh}\b")
    if m > 30:
        pats.append(rf"\b{60 - m}( minutes?)? (to|till|before|until) {nh}\b")
    return any(re.search(p, norm) for p in pats)


@dataclass(frozen=True)
class Answer:
    """A checkable answer. `kind` is one of int, frac, decimal, money, time, choice.

    value: int -> n; frac -> (num, den); decimal -> "0.35"; money -> cents; time -> (h, m);
    choice -> the Answer of the chosen option (stored in `option`), with `other` the option not chosen.
    """

    kind: str
    value: object
    display: str
    option: "Answer | None" = None
    other: "Answer | None" = None
    unit: str = ""
    extra_forms: tuple = field(default_factory=tuple)

    def stated_in(self, text: str) -> bool:
        """True if the text states this value in any common surface form."""
        norm = normalize(text)
        return self._stated_in_norm(norm)

    def _stated_in_norm(self, norm: str) -> bool:
        if any(re.search(rf"(?<![\w]){re.escape(f)}(?![\w])", norm) for f in self.extra_forms):
            return True
        if self.kind == "int":
            return _has_int(norm, int(self.value))
        if self.kind == "frac":
            num, den = self.value
            return _has_frac(norm, num, den)
        if self.kind == "decimal":
            return _has_decimal(norm, str(self.value))
        if self.kind == "money":
            return _has_money(norm, int(self.value))
        if self.kind == "time":
            h, m = self.value
            return _has_time(norm, h, m)
        if self.kind == "choice":
            return self.asserted_as_choice(norm)
        raise ValueError(self.kind)

    # A choice answer ("which is bigger, 1/3 or 1/8?") is stated only when the text asserts the comparison.
    _CMP = r"(bigger|larger|greater|biggest|largest|more|the big one|the answer|right|correct)"

    def asserted_as_choice(self, norm: str) -> bool:
        assert self.kind == "choice" and self.option is not None
        me = _surface_regex(self.option)
        pats = [rf"{me}( is| are| has| gives| wins)?( the| a)?( actually| really| definitely| still)? {self._CMP}",
                rf"{self._CMP}( one| fraction| number| piece| slice| decimal)? (is|would be|has to be) {me}",
                rf"(answer|bigger one|larger one|greater one) (is|=|:) {me}",
                rf"{me} (is|=) (the )?(answer|bigger|larger|greater)", rf"{me} > ", rf" < {me}",
                rf"{_surface_regex(self.other)} (is |are )?(smaller|less|littler|tinier) than {me}"]
        for p in pats:
            for m in re.finditer(p, norm):
                before = norm[max(0, m.start() - 22):m.start()]
                if re.search(r"(\bnot\b|n't|\bif\b|\bis it\b|\bthink\b|\bwhy\b|\bwhether\b|\bsaid\b|\bsay\b)[^.!?]*$", before):
                    continue
                after = norm[m.end():m.end() + 2]
                if "?" in norm[m.start():m.end() + 40].split(".")[0] and "?" in norm[m.end():m.end() + 40]:
                    # part of a question such as "do you think 1/8 is bigger?"
                    sentence_end = re.search(r"[.!?]", norm[m.end():])
                    if sentence_end and norm[m.end() + sentence_end.start()] == "?":
                        continue
                return True
        return False


def answer_to_dict(ans: "Answer | None"):
    if ans is None:
        return None
    return {"kind": ans.kind, "value": list(ans.value) if isinstance(ans.value, tuple) else ans.value,
            "display": ans.display, "unit": ans.unit, "option": answer_to_dict(ans.option),
            "other": answer_to_dict(ans.other)}


def answer_from_dict(d) -> "Answer | None":
    if d is None:
        return None
    value = tuple(d["value"]) if isinstance(d["value"], list) else d["value"]
    return Answer(d["kind"], value, d["display"], option=answer_from_dict(d.get("option")),
                  other=answer_from_dict(d.get("other")), unit=d.get("unit", ""))


def _surface_regex(ans: Answer) -> str:
    if ans.kind == "frac":
        num, den = ans.value
        return rf"(?<![\d/]){num}/{den}(?![\d/])"
    if ans.kind == "decimal":
        s = str(ans.value)
        core = s.lstrip("0") if s.startswith("0.") else s
        return rf"(?<![\d.])0?{re.escape(core)}(?!\d)"
    if ans.kind == "int":
        return rf"(?<![\d.:/$]){int(ans.value)}(?![\d:/]|\.\d)"
    raise ValueError(ans.kind)


def int_answer(n: int, unit: str = "") -> Answer:
    return Answer("int", n, str(n), unit=unit)


def frac_answer(num: int, den: int) -> Answer:
    return Answer("frac", (num, den), f"{num}/{den}")


def decimal_answer(s: str) -> Answer:
    return Answer("decimal", s, s)


def money_answer(cents: int) -> Answer:
    return Answer("money", cents, f"${cents // 100}.{cents % 100:02d}")


def time_answer(h: int, m: int) -> Answer:
    return Answer("time", (h, m), f"{h}:{m:02d}")


def choice_answer(chosen: Answer, other: Answer) -> Answer:
    return Answer("choice", chosen.value, chosen.display, option=chosen, other=other)


_SYLL_RE = re.compile(r"[aeiouy]+")


def _syllables(word: str) -> int:
    word = word.lower()
    count = len(_SYLL_RE.findall(word))
    if word.endswith("e") and not word.endswith(("le", "ee")) and count > 1:
        count -= 1
    return max(count, 1)


def reading_grade(text: str) -> float:
    """Flesch-Kincaid grade level. Digits count as one-syllable words. Returns 0.0 for empty text."""
    # Do not split sentences on decimal points ($20.00, 3.14) or common abbreviations (e.g., i.e., vs.).
    sent_text = re.sub(
        r"\b(?:e\.g|i\.e|vs|etc|mr|mrs|ms|dr)\.",
        lambda m: m.group(0).replace(".", ""),
        text,
        flags=re.I,
    )
    sent_text = re.sub(r"(?<=\d)\.(?=\d)", "_", sent_text)
    sentences = [s for s in re.split(r"[.!?]+", sent_text) if re.search(r"[A-Za-z0-9]", s)]
    words = re.findall(r"[A-Za-z']+|\d+(?:[./:]\d+)?", text)
    if not sentences or not words:
        return 0.0
    syll = sum(1 if w[0].isdigit() else _syllables(w) for w in words)
    return 0.39 * len(words) / len(sentences) + 11.8 * syll / len(words) - 15.59


def word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z']+|\d+(?:[./:]\d+)?", text))


def question_count(text: str) -> int:
    """Count distinct question marks/clauses in tutor text ('??' counts as one; math blanks like '?/36' or '= ?' excluded)."""
    cleaned = re.sub(r"(?<=[\s=])\?(?=/|\s|$|[.,])", " ", text)
    return len(re.findall(r"\?+", cleaned))


def unquoted_question_count(text: str) -> int:
    """Count question marks outside quoted example prompts, math blanks, and inline arithmetic error examples ('14 + 18?')."""
    cleaned = re.sub(r'"[^"]*"|\u201c[^\u201d]*\u201d', " ", text)
    cleaned = re.sub(r"(?<!\w)'[^']*\?[^']*'(?!\w)", " ", cleaned)
    # Inline arithmetic error-analysis fragments like "or 14 + 18?" are illustrative examples, not quiz questions.
    cleaned = re.sub(r"(?:^|[\s,(])\d+(?:\.\d+)?\s*[+\-\u2212x\u00d7*/\u00f7]\s*\d+(?:\.\d+)?\s*\?", " ", cleaned)
    return question_count(cleaned)
