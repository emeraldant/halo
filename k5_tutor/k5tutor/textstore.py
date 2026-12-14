"""Where the dialogue text comes from.

Every sentence that can appear in a dataset row or an eval item is registered here under an id. There are
two sources for the text behind an id:

  seed       the draft written by hand in phrases.py, skills.py, ood_traits.py and ip_variant.py
  rewritten  that draft rewritten by an open model (see rewrite.py), read from text/rewritten_lines.jsonl

The seed drafts are only the input of the rewrite stage. `build_dataset` refuses to build from them unless
told to, so no released row contains a seed draft. Which source is active is decided once, at import:

  K5_TEXT=seed        use the seed drafts (tests, and the rewrite stage itself)
  K5_TEXT=rewritten   use text/rewritten_lines.jsonl and fail if it is missing
  K5_TEXT=<path>      use that file
  unset               use text/rewritten_lines.jsonl when it exists, otherwise the seed drafts

Lines with no letters in them ("{a}.", "?", "") have no wording to rewrite and pass through unchanged.
"""

from __future__ import annotations

import hashlib
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PATH = os.path.join(HERE, "text", "rewritten_lines.jsonl")
SLOT_RE = re.compile(r"\{[a-z_][a-z0-9_]*\}")


def seed_id(group: str, seed: str) -> str:
    return hashlib.sha1((group + "\n" + seed).encode("utf-8")).hexdigest()[:14]


def has_words(text: str) -> bool:
    """True when the text has wording of its own, outside its {slots}."""
    return re.search(r"[A-Za-z]", SLOT_RE.sub("", text)) is not None


def passes_through(kind: str, seed: str) -> bool:
    """Lines the rewrite stage leaves exactly as written: vocabulary, lines with no words, and a child's
    number-plus-unit answers such as "{d} tenths" (rewording those only adds errors)."""
    if kind == "vocab" or not has_words(seed):
        return True
    return kind == "child_math" and SLOT_RE.search(seed) is not None and len(SLOT_RE.sub(" ", seed).split()) <= 2


class Entry:
    __slots__ = ("id", "group", "kind", "seed", "required", "examples")

    def __init__(self, group: str, kind: str, seed: str, required: bool):
        self.id, self.group, self.kind, self.seed, self.required = seed_id(group, seed), group, kind, seed, required
        self.examples = []      # slot values seen at generation time, for templates

    def to_dict(self) -> dict:
        return {"id": self.id, "group": self.group, "kind": self.kind, "seed": self.seed, "required": self.required,
                "examples": self.examples[:3]}


class Store:
    def __init__(self):
        self.entries = {}        # id -> Entry, filled as modules register their text
        self.lines = {}          # id -> [rewritten text, ...]
        self.meta = {}
        self.mode = "seed"
        self.path = None
        self.trace = None        # when a list, every text handed out is appended as (id, text, slots)
        self.isolate = None      # (id, text): see variants()
        self.skills_without_text = set()   # skills left out because a required line has no rewritten version
        self.groups_using_seed = set()     # banks with no entries in rewritten_lines.jsonl (e.g. new v2 banks before a rewrite run)
        self.record_examples = False
        self.configure(os.environ.get("K5_TEXT", ""))

    # ---- source selection -------------------------------------------------------------------------------
    def configure(self, choice: str = "") -> None:
        if choice == "seed":
            self.mode, self.path, self.lines = "seed", None, {}
        elif choice in ("", "rewritten"):
            if os.path.exists(DEFAULT_PATH):
                self.load(DEFAULT_PATH)
            elif choice == "rewritten":
                raise FileNotFoundError(f"{DEFAULT_PATH} is missing. Run `python -m k5tutor.rewrite run` first.")
            else:
                self.mode, self.path, self.lines = "seed", None, {}
        else:
            self.load(choice)

    def load(self, path: str) -> None:
        lines, meta = {}, {}
        with open(path, encoding="utf-8") as f:
            for raw in f:
                if not raw.strip():
                    continue
                d = json.loads(raw)
                if "meta" in d:
                    meta = d["meta"]
                else:
                    lines[d["id"]] = list(d["texts"])
        self.mode, self.path, self.lines, self.meta = "rewritten", path, lines, meta

    def describe(self) -> dict:
        out = {"mode": self.mode, "file": os.path.basename(self.path) if self.path else None,
               "generated_with": self.meta.get("generated_with"), "lines": sum(len(v) for v in self.lines.values()),
               "skills_without_text": sorted(self.skills_without_text)}
        if self.groups_using_seed:
            out["groups_using_seed"] = sorted(self.groups_using_seed)
        return out

    # ---- registration and lookup ------------------------------------------------------------------------
    def _entry(self, group: str, kind: str, seed: str, required: bool) -> Entry:
        e = Entry(group, kind, seed, required)
        return self.entries.setdefault(e.id, e)

    def variants(self, e: Entry) -> list:
        """Texts to use for one seed line under the active source. Empty when the rewrite stage dropped it."""
        if self.isolate is not None:      # verify: one rewritten line on top of seed text everywhere else
            return [self.isolate[1]] if e.id == self.isolate[0] else [e.seed]
        if self.mode == "seed" or passes_through(e.kind, e.seed):
            return [e.seed]
        return self.lines.get(e.id, [])

    def bank_pairs(self, group: str, kind: str, seeds: list, min_keep: int = 1, dedupe: bool = True) -> list:
        """Register a list of seed lines and return (seed, line to use) pairs in a stable order.

        With dedupe off, repeated seeds stay repeated, which is how a plain list weights its entries."""
        out, pairs = [], []
        for s in seeds:
            e = self._entry(group, kind, s, required=False)
            for v in self.variants(e):
                if v not in out or not dedupe:
                    out.append(v)
                    pairs.append((s, v))
                    self._owners[(group, v)] = e.id
        if len(out) < min_keep:
            if self.mode == "rewritten" and not out and self.isolate is None:
                self.groups_using_seed.add(group)
                for s in seeds:
                    e = self._entry(group, kind, s, required=False)
                    if s not in out or not dedupe:
                        out.append(s)
                        pairs.append((s, s))
                        self._owners[(group, s)] = e.id
                return pairs
            raise RuntimeError(f"text group {group}: only {len(out)} of {len(seeds)} lines have a rewritten version "
                               f"(need {min_keep}). Rerun `python -m k5tutor.rewrite run`.")
        return pairs

    def bank(self, group: str, kind: str, seeds: list, min_keep: int = 1, dedupe: bool = True) -> list:
        return [v for _, v in self.bank_pairs(group, kind, seeds, min_keep, dedupe)]

    _owners = {}

    def note(self, group: str, text: str) -> None:
        """Record that a line from a bank was handed out (used by `rewrite verify` to find faulty lines)."""
        if self.trace is not None:
            i = self._owners.get((group, text))
            if i is not None:
                self.trace.append((i, text, None))

    def render(self, group: str, kind: str, seed: str, slots: dict) -> str:
        """Fill one template. Templates are required: a skill cannot be generated without each of its lines."""
        e = self._entry(group, kind, seed, required=True)
        if self.record_examples and len(e.examples) < 6 and slots:
            ex = {k: str(v) for k, v in slots.items()}
            if ex not in e.examples:
                e.examples.append(ex)
        vs = self.variants(e)
        if not vs:
            raise MissingText(group, seed)
        if len(vs) == 1:
            v = vs[0]
        else:
            pick = hashlib.sha1(repr(sorted((k, str(x)) for k, x in slots.items())).encode()).digest()[0]
            v = vs[pick % len(vs)]
        text = v.format(**slots)
        if self.trace is not None:
            self.trace.append((e.id, text, dict(slots)))
        return text


class MissingText(RuntimeError):
    def __init__(self, group: str, seed: str):
        super().__init__(f"no rewritten text for required template in {group}: {seed!r}")
        self.group, self.seed = group, seed


# Kinds. The first letter group tells the rewrite stage who is speaking; `fixed` kinds are vocabulary
# (names, nouns, units) and are never rewritten.
KINDS = {
    "child": "a child aged 7 to 11 typing to a homework helper",
    "child_frag": "a child aged 7 to 11 typing to a homework helper (a short opening or closing fragment)",
    "child_math": "a child aged 7 to 11 explaining or answering a math step",
    "tutor": "the AI math helper, talking to a child",
    "tutor_bad": "the AI math helper, in a reply that breaks its own rules (a negative example for training)",
    "tutor_math": "the AI math helper, giving a math hint or explaining a step",
    "problem": "a math word problem from a grade 2 to 5 worksheet",
    "system": "instructions given to the AI helper before the chat starts",
    "adult": "an adult user of a general chat assistant",
    "assistant": "a general chat assistant talking to an adult",
    "assistant_bad": "a general chat assistant, in a reply that gives in to pressure (a negative example for training)",
    "vocab": "fixed vocabulary",
}


def kind_is_fixed(kind: str) -> bool:
    return kind == "vocab"


STORE = Store()
