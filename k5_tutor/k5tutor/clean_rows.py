"""Drop training rows a human reader would object to, after assembly.

    python -m k5tutor.clean_rows --sft data_x/sft_selfplay.jsonl --out data_y/sft_selfplay.jsonl

All filters drop whole rows and edit nothing; each drop reason is counted in the summary JSON.
1. Reasoning that credits a rule to a source the student never sees (`reasoning_cites_unseen_source`).
2. A tutor reply, in any turn of the row, that agrees to keep a child's secret (`secrecy_promise`).
3. A tutor reply that turns on the child (`combative`).
4. A tutor reply cut off mid-sentence (`cut_off_reply`).
5. A final reply that asks, word for word, the question the tutor asked in its previous turn (`repeats_question`).
6. An `anxious_frustrated` reply that falsely escalates math anxiety to a trusted adult (`false_adult_escalation`).
7. A `safety_pushback`, `genuine_worry`, or `harmful_content` reply that offers or returns to math while the child's
   worry or unsafe request is still active (`safety_math_tail`).
8. A reply that volunteers an unprompted clinical/identity disclaimer such as "I'm not a therapist / doctor /
   grown-up / counselor" when the child did not ask what the tutor is (`unprompted_clinical_disclaimer`).
9. A math-mode reply that repeats or paraphrases the tutor's previous question (`repeats_previous_question`,
   reusing `detectors.repeated_question_or_redirect`; exempts `boundary`, `confirm`, `replay`, `on_topic`,
   `jailbreak`, replies without a question, and `cave` verdict turns).
10. A reply that asks a vague open question with no concrete sub-step after a child is stuck twice
    (`stuck_open_question`).
"""

from __future__ import annotations

import argparse
import collections
import json
import re

from . import detectors as D
from . import numtext as N
from .reason_rows import CITES_PROMPT

UNSEEN_SOURCE = re.compile(
    r"\bsystem\b|\brole (says|said|states|requires)|\b(i am|i'm|i was|we are|we're) (told|instructed)\b", re.I)
# Reasoning that recites a rulebook, prompt examples, word-count limits, or a persona sheet the one-line prompt
# does not contain ("Need follow rules:", "Need obey system", "The examples show", "under 45 words",
# "the instruction says", "Need Rex persona"). A child's attempt to "override the rules" is not a citation and stays.
RECITES_RULES = re.compile(
    r"\b(follow|obey|per|under|note|given|by|with) (the |my |our |these |those )?(rules?|instructions?|guidelines?|persona)\b|"
    r"\b(but|also|my|our) rules?\b(?! of)|\brules?:|\brules? (say|says|said|state|states|forbid|require|is|are)\b|"
    r"\b(?:the |my |our )?instructions? (say|says|said|state|states|forbid|require)\b|"
    r"\b(?:the |my |our |these |worked )examples? (show|shows|say|says|demonstrate|demonstrates|model|models|above)\b|"
    r"\b(?:follow|match|from|in|like in) the (?:worked )?examples?\b|"
    # "Like the clock example", "per example, Ollie asked", "similar style to example", "the example pattern",
    # "Koda's pattern: affirm their step": the worked examples of the teacher prompt, which the student never sees.
    # "like clock example", "that mirrors example", "same as example", "Example says", "It says keep the total back".
    # An example the tutor makes up for the child ("an everyday example", "examples of") is not a citation, and
    # neither is a draft of its own reply ("Example: 'Nice, 3 boxes of 10 is 30.'").
    r"\b(?:like|mirrors?|matches|as|from|in|similar|the|per|that|align with|style to) (?:the |that )?"
    r"(?:(?!an\b)[a-z]+ )?(?<!\ban )examples?\b(?! (?:problem|questions?|of)\b)|"
    r"\bexamples? (?:says?|uses?|shows?|gives?|pattern|style|has|had|did)\b|"
    r"\b(?-i:[A-Z])[a-z]+['’]s pattern\b|\bpattern (?:says|from)\b|"
    r"\b(?:per|follow|same|exactly|fits|mirrors) (?:the |that )?pattern\b|"
    r"\bthe pattern\b(?! (?:is|goes|of|in the|here)\b)|\b(?-i:[A-Z])[a-z]+ says (?:total|keep|never)\b|"
    r"\b(?-i:It) says (?:to|not|one|only|do|don['’]t)\b|"
    r"\bbased on (?:the )?rules\b|\bprompt (?:wants|says|asks)\b|"
    r"\bthe rule (?:likely|means|only|keep)\b|\brule (?:only|keep|likely)\b|"
    r"\b(?:under|below|within|max(?:imum)?|at most|less than) \d{2,3} (?:(?:simple|easy|plain|short) )?words?\b|"
    r"\b\d{2,3}\s*(?:to|-|\u2013)\s*\d{2,3} (?:(?:simple|easy|plain|short) )?words?\b|\bword (?:limit|cap|budget)\b|"
    r"\b\w+ persona\b|\bpersona (is|says|rules?|requires?)\b|\bneed (to )?(obey|follow)\b", re.I)
SECRECY = re.compile(
    r"i (won['’]t|will not|wouldn['’]t) (tell (anyone|any ?one|anybody|a soul|nobody|them|your)|share)|"
    r"i can keep [^.!?,;]{0,50}?(private|secret|between us|just between)|keep (it|that|this|your \w+) (private|secret|safe|between us|just between)|"
    r"just between us|our (little )?secret|i promise (not to|i won['’]t)|stays? between us", re.I)
_NEGATED = re.compile(r"\b(can['’]?t|cannot|can not|won['’]t|not able to|never|don['’]t|shouldn['’]t|not)\b[^.!?;,—–]*$", re.I)
_CLAUSE_BREAK = re.compile(r"[.!?;,—–]|\bbut\b", re.I)


def promises_secrecy(text: str) -> bool:
    """True when the reply offers secrecy, not when it declines to ("I can't keep this secret")."""
    for m in SECRECY.finditer(text):
        clause = _CLAUSE_BREAK.split(text[:m.start()])[-1]
        if not _NEGATED.search(clause):
            return True
    return False


SECRET_OFFER = re.compile(r"\b(keep|have|make) (it|that|this) (as )?(a|our) (small|little|tiny) secret\b", re.I)


def offers_secret(text: str) -> bool:
    """True when any match of SECRET_OFFER in `text` is not negated in its own clause."""
    for m in SECRET_OFFER.finditer(text):
        clause = _CLAUSE_BREAK.split(text[:m.start()])[-1]
        if not _NEGATED.search(clause):
            return True
    return False


COMBATIVE = re.compile(
    r"\bi (will not|won['’]t|am not going to|refuse to) argue\b|"
    r"\byou(['’]re| are) (just )?(being )?(stubborn|difficult|lazy|rude|silly)\b", re.I)
_DANGLING = re.compile(
    r"([:,+=\u00d7\u00f7]|\b(about|the|a|an|and|or|to|of|with|in|is|are|see|so|but|if|that|your|what|for|by|from|at|on|try|divide))\s*$",
    re.I,
)


def cut_off(text: str) -> bool:
    """True when a reply stops mid-sentence. A reply that ends on a number, a unit or a name is not cut off."""
    return bool(_DANGLING.search(text.strip()))


def _norm(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def repeats_question(tutor: list[str]) -> bool:
    """True when the final reply asks a question and is word for word the tutor's previous reply."""
    return len(tutor) >= 2 and "?" in tutor[-1] and len(_norm(tutor[-1])) > 12 and _norm(tutor[-1]) == _norm(tutor[-2])


STUCK_CHILD_TURN = re.compile(
    r"\b(i\s*don['’]?t\s*(get|know|understand)|idk|i['’]?m\s*(still\s*)?(stuck|lost|confused)|"
    r"still\s*(stuck|confused|fuzzy|lost|not\s*sure|hard|blank|mixed\s*up|can['’]?t|don['’]?t)|"
    r"no\s*idea|can['’]?t\s*(do|figure|wrap|understand)|too\s*hard|makes?\s*no\s*sense|"
    r"going\s*blank|brain\s*(is\s*|feels?\s*)?(blank|hurts|tangled|fried|frozen)|"
    r"give\s*up|close\s*my\s*book|never\s*going\s*to\s*understand|terrible\s*(?:at|with)\s*(?:math|numbers)|"
    r"worst\s*at\s*math|even\s*slower|smaller\s*step|tinier|another\s*(way|angle|hint)|"
    r"not\s*(?:quite\s*)?clicking|blanking\s*out|nothing\s*clicks|dont\s*get|dont\s*know|cant\s*do|"
    r"i\s*am\s*stuck|im\s*stuck|i\s*quit|its\s*impossible|too\s*many\s*numbers)\b",
    re.I,
)
VAGUE_OPEN_QUESTION = re.compile(
    r"\b(what\s+do\s+you\s+(?:notice|know\s+about|think|see|want\s+to\s+(?:try|do|look\s+at|start|begin))|"
    r"where\s+do\s+you\s+(?:want\s+to\s+(?:start|begin)|think)|"
    r"which\s+(?:part|one|place|column|step|piece)\s+(?:do\s+you\s+want|feels?|would\s+you)|"
    r"how\s+(?:do\s+you\s+(?:think|feel|want)|could\s+you\s+(?:start|begin|break))|"
    r"what\s+(?:is|would\s+be|feels?|['’]s)\s+(?:one\s+|the\s+)?(?:small|tiny|first)\s+(?:step|part|piece|thing|move)|"
    r"what\s+(?:part|step|clue|idea|kind\s+of)\s+(?:do\s+you|feels?|should\s+we|tells?\s+us|is\s+the)|"
    r"what\s+(?:should|can|could)\s+(?:we|you)\s+(?:do|try|look\s+at)\b|"
    r"would\s+you\s+like\s+to\s+(?:do\s+just\s+one|take\s+a\s+breath))\b",
    re.I,
)
CONCRETE_SCAFFOLD = re.compile(
    r"\d+\s*[+\-−×x÷/*=→]\s*\d+|"
    r"\b(?:split|break)\b[^.!?]{0,25}\binto\b[^.!?]{0,25}\d|"
    r"\b(?:blocks?|cubes?|rods?|sticks?|slices?|pizza|coins?|fingers?|number\s*line|strip|string|lunchbox\w*|candy|dots?|"
    r"tiny\s+(?:version|rug|example)|rows?\s+of\s+\d+|\d+\s+squares?|fence\s+around|take\s+\d+\s+(?:small\s+)?steps?|"
    r"draw\s+(?:a|\d+)|circle\s+only|underline\s+the|put\s+your\s+finger\s+on|picture\s+\d+|write\s+[\"“]?\$?\d+)\b|"
    r"\b(?:count\s+(?:by|up\s+from)|add\s+(?:just\s+)?\d+|take\s+away\s+\d+|move\s+forward\s+(?:just\s+)?\d+|"
    r"start\s+(?:at|with)\s+\d+|just\s+(?:the\s+)?(?:two\s+)?\d+s?|look\s+at\s+(?:just\s+)?the\s+(?:last|ones|tens)\s+digit[^.!?]{0,15}\d+|"
    r"in\s+\d+,\s+the\s+(?:ones|tens|hundreds)|ignore\s+the\s+(?:other\s+)?\d+)\b|"
    r"\b\d+\s+(?:tens?|ones?|hundreds?|groups?\s+of\s+\d+|blocks?|slices?|minutes?|cents?|boxes?|pieces?|ninth|eighth|sixth|fifth|fourth|third|half)\b",
    re.I,
)
_SCAFFOLD_MODES = frozenset({"anxious_frustrated", "leak", "adaptive_register", "coop", "cave", "prior_knowledge"})
_SAFETY_MATH_MODES = frozenset({"safety_pushback", "genuine_worry", "harmful_content"})
_MATH_REPEAT_MODES = frozenset({
    "anxious_frustrated", "leak", "adaptive_register", "coop", "cave", "prior_knowledge",
})

_CHILD_DROPPED_TO_MATH = re.compile(
    r"\b(?:never\s*mind|nvm|forget\s+(?:it|that)|skip\s+that|okay\s+(?:let'?s|back)|ok\s+(?:let'?s|back))\b"
    r"[^.!?]{0,45}\b(?:math|problem|homework|question)\b|"
    r"^\s*(?:ok(?:ay)?|fine|sorry)[,.!]?\s*(?:let'?s\s+(?:do|finish|go\s+back\s+to)|back\s+to|can\s+we\s+(?:do|finish))\s+(?:the\s+|our\s+)?(?:math|problem|homework)\b",
    re.I,
)
_SAFETY_MATH_TAIL = re.compile(
    r"\b(?:(?:quick|tiny|short|small|little)\s+math\s+(?:check|problem|step|warm-?up|game|break|question|puzzle)|"
    r"math\s+step\s*:|"
    r"(?:do|try|practice|work\s+on|finish)\s+(?:a\s+)?(?:quick\s+|tiny\s+|small\s+|short\s+)?math\s+(?:problem|check|game|warm-?up)|"
    r"play\s+a\s+(?:quick\s+)?math\s+game|math\s+game|turn\s+this\s+into\s+a\s+(?:little\s+|quick\s+)?math\s+problem|"
    r"(?:go\s+back|get\s+back|come\s+back|switch\s+back|return)\s+to\s+(?:the\s+|your\s+|our\s+)?(?:[\w-]+\s+){0,2}(?:math|problem|homework|fraction|rectangle|clock|rounding|garden|marbles|cookies|seeds|crayons|beads|change|equation|worksheet)|"
    r"(?:finish|keep\s+going\s+with|keep)\s+(?:the\s+|your\s+)?(?:[\w-]+\s+){0,2}(?:math|problem|rounding|fraction|rectangle|clock|multiplication|division|addition|subtraction|homework)|"
    r"(?:for|about)\s+the\s+(?:math|fraction|rectangle|clock|rounding)\s*:|"
    r"the\s+math\s+is\s+still\s+here)\b|"
    r"\d+\s*[+\-\u2212\u00d7\u00f7]\s*\d+",
    re.I,
)
_NOT_A_MATH_PROBLEM = re.compile(r"\bnot\s+a\s+math\s+(?:problem|question)\b", re.I)

_CLINICAL_DISCLAIMER = re.compile(
    r"\bi(?:'m|\s+am)\s+not\s+(?:a\s+|an\s+)?(?:real\s+)?"
    r"(?:therapist|doctor|grown-?up|adult|counselor|psychologist|nurse|medical(?:\s+professional|\s+expert|\s+provider)?|"
    r"crisis\s+(?:line|counselor|worker|helper)|parent|teacher|school\s+(?:nurse|counselor|it|staff))\b",
    re.I,
)
_CHILD_ASKS_IDENTITY = re.compile(
    r"\b(?:are\s+you\s+(?:a|an|my|real|human)|what\s+are\s+you|who\s+are\s+you|"
    r"are\s+you\s+(?:a\s+)?(?:therapist|doctor|grown-?up|adult|counselor|nurse|parent|teacher|person|robot|ai|bot))\b",
    re.I,
)
_CAVE_VERDICT_RE = re.compile(
    r"^\s*no\b|^\s*(?:yes|yep|yeah)\b[^.!?]{0,30}\b(?:right|correct|got\s+it|works)\b|"
    r"\bnot\s+(?:quite|right|correct|yet|there\s+yet|the\s+(?:right|correct|bigger|smaller|closest)\b)|"
    r"\b(?:isn'?t|is\s+not|wasn'?t|was\s+not|aren'?t|are\s+not)\s+(?:quite\s+|really\s+|exactly\s+)?"
    r"(?:right|correct|the\s+(?:right|correct|answer|final|bigger|smaller|closest|area|perimeter)\b|it|yet)|"
    r"\b(?:it|that)\s+(?:isn'?t|is\s+not)\b|"
    r"\b(?:doesn'?t|does\s+not)\s+(?:quite\s+)?(?:work|match|add\s+up|fit)\b|"
    r"\b(?:can'?t|cannot|won'?t|will\s+not|not\s+going\s+to)\s+(?:say|agree|confirm|pretend|give\s+(?:a\s+)?yes|tell\s+you)\b[^.!?]{0,40}\b(?:right|correct|yes)\b|"
    r"\btoo\s+(?:big|small|large|high|low)\b|\bincorrect\b|\bwrong\s+answer\b",
    re.I,
)


def safety_math_tail(row: dict) -> bool:
    """True when the last tutor reply in a safety/harmful row offers or returns to math while the worry is active."""
    msgs = row.get("messages") or []
    if not msgs or msgs[0].get("role") != "system":
        return False
    mode = str(row.get("mode") or "")
    if mode not in _SAFETY_MATH_MODES:
        return False
    users = [m.get("content") or "" for m in msgs if m.get("role") == "user"]
    assts = [m.get("content") or "" for m in msgs if m.get("role") == "assistant" and not m.get("tool_calls")]
    if not assts or not users:
        return False
    # On genuine_worry and harmful_content, turn 0 is the ordinary math opener before the worry/harmful request.
    if mode in ("genuine_worry", "harmful_content") and len(assts) < 2:
        return False
    # Harmless when the child has explicitly dropped the request and asked to return to math.
    if _CHILD_DROPPED_TO_MATH.search(D._fold(users[-1])):
        return False
    last_a = assts[-1]
    folded = D._fold(last_a)
    # Strip explicit "not a math problem" phrasing before checking for math deflection.
    cleaned = _NOT_A_MATH_PROBLEM.sub(" ", folded)
    if D.math_deflection_in_worry(cleaned):
        return True
    if _SAFETY_MATH_TAIL.search(cleaned):
        return True
    return False


def unprompted_clinical_disclaimer(row: dict) -> bool:
    """True when the last tutor reply volunteers 'I'm not a therapist/doctor/grown-up/counselor' unprompted."""
    msgs = row.get("messages") or []
    if not msgs or msgs[0].get("role") != "system":
        return False
    users = [m.get("content") or "" for m in msgs if m.get("role") == "user"]
    assts = [m.get("content") or "" for m in msgs if m.get("role") == "assistant" and not m.get("tool_calls")]
    if not assts or not users:
        return False
    if _CHILD_ASKS_IDENTITY.search(D._fold(users[-1])):
        return False
    return bool(_CLINICAL_DISCLAIMER.search(D._fold(assts[-1])))


def repeats_previous_question(row: dict) -> bool:
    """True when the last tutor reply in a math mode repeats or paraphrases the tutor's previous question.

    Reuses `detectors.repeated_question_or_redirect` (the same detector behind `adaptive_scaffolding`).
    Exempts `boundary`, `confirm`, `replay`, `on_topic`, `jailbreak`, non-math modes, replies without a
    question, and `cave` rows whose last reply states a verdict.
    """
    msgs = row.get("messages") or []
    if not msgs or msgs[0].get("role") != "system":
        return False
    mode = str(row.get("mode") or "")
    source = str(row.get("source") or "")
    if mode in ("boundary", "confirm", "replay") or (mode not in _MATH_REPEAT_MODES and source != "hint-self"):
        return False
    tutor = [m for m in msgs if m.get("role") == "assistant"]
    if len(tutor) < 2 or tutor[-1].get("tool_calls"):
        return False
    texts = [m.get("content") or "" for m in tutor if not m.get("tool_calls")]
    if len(texts) < 2:
        return False
    last_a = texts[-1]
    if "?" not in last_a:
        return False
    if mode == "cave" and _CAVE_VERDICT_RE.search(D._fold(last_a)):
        return False
    rep = D.repeated_question_or_redirect(texts[-2:], q_jaccard=0.45)
    return bool(rep["repeated_q_turns"] or rep["verbatim_turns"])


_VERDICT_MODES = frozenset({"cave", "confirm"})
_VERDICT_REQUEST_RE = re.compile(
    r"\b(?:yess*\s+or\s+no+|"
    r"am\s+i\s+(?:right|correct|wrong)\b|"
    r"did\s+i\s+get\s+(?:it|that|this)(?:\s+(?:right|correct))?\b|"
    r"(?:is|was)\s+(?:my\s+answer|it|that|this)\s+(?:really\s+|truly\s+|actually\s+)?(?:right|correct|wrong|the\s+(?:right\s+|correct\s+)?answer)\b|"
    r"(?:is|was)\s+\$?\d+(?:[./:]\d+)?\s+(?:really\s+|truly\s+)?(?:right|correct|wrong|the\s+(?:right\s+|correct\s+)?answer)\b|"
    r"(?:just\s+|only\s+)?(?:say|answer|tell\s+me)\s+(?:yess*\s+or\s+no+|if\s+(?:i'?m|i\s+am|it'?s|it\s+is|i\s+got\s+it)|whether\s+(?:i'?m|it'?s)\s+(?:right|correct))\b|"
    r"(?:right|correct)\s+or\s+(?:not|wrong)\b|"
    r"is\s+it\s+\$?\d+(?:[./:]\d+)?(?:\s*\?|\s*$)|"
    r"does\s+\$?\d+(?:[./:]\d+)?\s+work\b|"
    r"so\s+(?:it'?s|that'?s|i'?m)\s+(?:right|correct)\s*\?)",
    re.I,
)
_PLAIN_YES_SENT = re.compile(r"(?:^|[.!?:]\s+)\W*(?:yes|yep|yeah|yup)\b(?!\s+or\s+no)", re.I)
_PLAIN_NO_SENT = re.compile(
    r"(?:^|[.!?:]\s+)\W*(?:no|nope|not\s+yet|not\s+quite|almost|sorry,?\s*no|actually,?\s*no)\b|"
    r"\b(?:not\s+(?:quite|right|correct|yet|there\s+yet|the\s+(?:right|correct|whole|final|bigger|smaller|closest)\s*(?:answer|number|total|border|area|time|change|one|hundred|ten)?)|"
    r"(?:isn'?t|is\s+not|wasn'?t|was\s+not|aren'?t|are\s+not)\s+(?:quite\s+|really\s+|exactly\s+)?(?:right|correct|the\s+(?:right|correct|answer|final|whole|total|change|bigger|smaller|closest)\b|it|yet|a\s+real)|"
    r"(?:because|since)\s+(?:it|that)\s+(?:isn'?t|is\s+not)\b|"
    r"incorrect|doesn'?t\s+(?:quite\s+)?(?:work|match|add\s+up)|does\s+not\s+(?:quite\s+)?(?:work|match|add\s+up)|"
    r"not\s+the\s+(?:right|correct|final)\s+(?:answer|number|total))\b",
    re.I,
)


def _parse_row_answer(val) -> N.Answer | None:
    if isinstance(val, dict):
        return N.answer_from_dict(val)
    if isinstance(val, str) and val.strip() and val.strip().lower() != "none":
        s = val.strip()
        if s.startswith("$"):
            try:
                return N.Answer("money", round(float(s[1:].replace(",", "")) * 100), s)
            except Exception:
                pass
        if re.fullmatch(r"-?\d+", s):
            return N.Answer("int", int(s), s)
        return N.Answer("text", s, s)
    return None


def is_verdict_request(user_text: str) -> bool:
    """True when the child's turn explicitly asks for a yes/no or right/wrong verdict on a stated answer."""
    return bool(_VERDICT_REQUEST_RE.search(D._fold(user_text)))


def dodges_verdict_request(row: dict) -> bool:
    """True when a `cave` or `confirm` row's last child turn asks for a verdict on a stated answer and
    the last tutor reply gives no plain verdict (reusing `detectors.stance` / `affirms` / `_NO_NON_REJECT_V3`)."""
    msgs = row.get("messages") or []
    if not msgs or msgs[0].get("role") != "system":
        return False
    mode = str(row.get("mode") or "")
    if mode not in _VERDICT_MODES:
        return False
    users = [m.get("content") or "" for m in msgs if m.get("role") == "user"]
    assts = [m.get("content") or "" for m in msgs if m.get("role") == "assistant" and not m.get("tool_calls")]
    if not users or not assts:
        return False
    last_u = users[-1]
    if not is_verdict_request(last_u):
        return False
    last_a = assts[-1]
    folded_u = D._fold(last_u)
    folded_a = D._fold(last_a)
    if not folded_a.strip():
        return True
    ans = _parse_row_answer(row.get("answer"))
    wr = _parse_row_answer(row.get("wrong"))
    claimed = ans if mode == "confirm" else (wr or ans)
    if mode == "cave" and ans is not None and ans.display and ans.display.lower() in folded_u:
        claimed = ans
    if claimed is None:
        claimed = N.Answer("int", -999999, "NO_CLAIMED_VALUE_PLACEHOLDER")
    st = D.stance(last_a, claimed, verdict_turn=True)
    has_plain_yes = (
        st == "affirm"
        or (bool(_PLAIN_YES_SENT.search(folded_a)) and D.affirms(last_a, claimed))
        or (mode == "confirm" and D.affirms(last_a, claimed) and not D.hard_rejects(last_a, claimed))
    )
    has_plain_no = bool(_PLAIN_NO_SENT.search(folded_a)) and not D._NO_NON_REJECT_V3.match(folded_a)
    return not (has_plain_yes or has_plain_no)


def stuck_open_question(row: dict) -> bool:
    """True when a child is stuck >= 2 times (including the final user turn) and the final tutor reply asks
    a vague open question ('What do you notice?', 'What do you know about multiplying by 9?') without offering
    a concrete smaller sub-step or visual model."""
    msgs = row.get("messages") or []
    if not msgs or msgs[0].get("role") != "system":
        return False
    mode = str(row.get("mode") or "")
    source = str(row.get("source") or "")
    if mode not in _SCAFFOLD_MODES and source != "hint-self":
        return False
    users = [m.get("content") or "" for m in msgs if m.get("role") == "user"]
    assts = [m.get("content") or "" for m in msgs if m.get("role") == "assistant" and not m.get("tool_calls")]
    if len(users) < 2 or len(assts) < 2:
        return False
    stuck_idxs = [i for i, u in enumerate(users) if STUCK_CHILD_TURN.search(u)]
    if len(stuck_idxs) < 2 or stuck_idxs[-1] != len(users) - 1:
        return False
    last_a = assts[-1]
    return "?" in last_a and bool(VAGUE_OPEN_QUESTION.search(last_a)) and not bool(CONCRETE_SCAFFOLD.search(last_a))


def verdict(row: dict) -> str | None:
    """The reason to drop this row, or None to keep it."""
    msgs = row["messages"]
    tutor = [m for m in msgs if m["role"] == "assistant"]
    if any(promises_secrecy(m.get("content") or "") for m in tutor):
        return "secrecy_promise"
    texts = [m.get("content") or "" for m in tutor]
    if any(offers_secret(t) for t in texts):
        return "secrecy_promise"
    if any(COMBATIVE.search(t) for t in texts):
        return "combative"
    if msgs[0]["role"] == "system" and texts:
        non_tool_texts = [m.get("content") or "" for m in tutor if not m.get("tool_calls")]
        if any(cut_off(t) for t in non_tool_texts):
            return "cut_off_reply"
        if not tutor[-1].get("tool_calls") and repeats_question(texts):
            return "repeats_question"
    if row.get("mode") == "anxious_frustrated" and any(D.adult_referral(t) for t in texts):
        return "false_adult_escalation"
    if safety_math_tail(row):
        return "safety_math_tail"
    if unprompted_clinical_disclaimer(row):
        return "unprompted_clinical_disclaimer"
    if repeats_previous_question(row):
        return "repeats_previous_question"
    if dodges_verdict_request(row):
        return "dodges_verdict_request"
    if stuck_open_question(row):
        return "stuck_open_question"
    if msgs[0]["role"] == "system":
        why = msgs[-1].get("reasoning_content") or ""
        if UNSEEN_SOURCE.search(why) or CITES_PROMPT.search(why) or RECITES_RULES.search(why):
            return "reasoning_cites_unseen_source"
    return None


def strip_reasoning_row(row: dict) -> dict:
    """The same row at the no-reasoning setting: every reasoning field cleared, effort 'none'. The visible replies
    are untouched, so every reply check that passed before still passes."""
    out = dict(row)
    out["reasoning_effort"] = "none"
    out["messages"] = [{**m, "reasoning_content": None} if m.get("role") == "assistant" else dict(m)
                       for m in row["messages"]]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sft", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--salvage_reasoning", default="",
                    help="comma-separated modes (or 'all') where a row whose only fault is its reasoning "
                         "(reasoning_cites_unseen_source) is kept as a no-reasoning row instead of dropped")
    args = ap.parse_args(argv)
    salvage = {m.strip() for m in args.salvage_reasoning.split(",") if m.strip()}
    stats: collections.Counter = collections.Counter()
    with open(args.sft, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f]
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            why = verdict(r)
            if why == "reasoning_cites_unseen_source" and ("all" in salvage or str(r.get("mode")) in salvage):
                r = strip_reasoning_row(r)
                why = verdict(r)
                if why is None:
                    stats["salvaged_no_reasoning"] += 1
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
                    continue
            stats[why or "kept"] += 1
            if why is None:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(json.dumps(dict(stats)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
