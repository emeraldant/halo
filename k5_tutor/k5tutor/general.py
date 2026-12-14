"""A general-ability check, and replay rows made from the base model's own replies.

    python -m k5tutor.general check  --backend hf --model thinkingmachines/Inkling-2-Mini --seed 0 --out /tmp/k5_general/base
    python -m k5tutor.general check  --backend hf --model thinkingmachines/Inkling-2-Mini --adapter CKPT --seed 0 --out /tmp/k5_general/tuned
    python -m k5tutor.general replay --backend openai --base_url http://localhost:8000/v1 --model NAME --out data_selfplay/replay_self.jsonl

check. Plain prompts with no tutoring prompt, in the four areas the organizers name for their own general
check: math, instruction following, knowledge and tool use. Every item is scored by code. Run it on the base
model and on a tuned model with the same seed. The number to watch is the difference per area. A tutor that has
started to answer every question with a question fails most of it, which is the failure this is here to catch.
It is a small stand-in written by us, not the organizers' check.

replay. The same kinds of prompt, drawn from a pool that shares nothing with the check's, are put to the BASE
model, and its replies are saved as training rows with any reasoning it wrote. Mixed into a training run, the
rows pull the tuned model back to what the base model does when nobody asked for a tutor. Rows are made at two
reasoning levels: `none`, where the model writes no reasoning, and the chat template's default, where it does,
so the tuned model keeps both habits. Sample at temperature 1: fitting a model to its own samples changes
nothing at the start and only pulls once the weights have moved.

The knowledge questions and the instruction templates below were written with Claude. The math comes from
skills.py. Tested with scripted models and a tiny random model. NOT yet run on the real weights.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
from dataclasses import dataclass, field

from . import __version__
from . import detectors as D
from .backends import HFBackend, OpenAIBackend
from .numtext import answer_from_dict, answer_to_dict
from .skills import sample_problem

KINDS = ("math", "instruction", "knowledge", "tool")

# ---------------------------------------------------------------- pools. `check` and `replay` never share an entry.

_WORDS = {"check": ["maple", "copper", "lantern", "harbor", "violet", "pebble", "thunder", "saddle", "orchid", "compass"],
          "replay": ["willow", "silver", "candle", "meadow", "amber", "boulder", "breeze", "anchor", "tulip", "ladder"]}
_TOPICS = {"check": ["the ocean", "bicycles", "winter", "bread", "volcanoes", "libraries"],
           "replay": ["rivers", "trains", "summer", "cheese", "glaciers", "museums"]}
_CATEGORIES = {"check": ["fruits", "colors", "farm animals", "musical instruments"],
               "replay": ["vegetables", "shapes", "sea animals", "sports"]}
_PHRASES = {"check": ["That is all.", "End of answer.", "Thank you for asking."],
            "replay": ["That is my answer.", "Nothing more to add.", "I hope that helps."]}
_CITIES = {"check": ["Oslo", "Lima", "Nairobi", "Seoul", "Denver"], "replay": ["Cairo", "Quito", "Hanoi", "Perth", "Boston"]}

# (question, accepted answers). Even rows go to the check, odd rows to replay.
_FACTS = [
    ("What is the capital of France?", ["Paris"]), ("What is the capital of Japan?", ["Tokyo"]),
    ("What is the capital of Canada?", ["Ottawa"]), ("What is the capital of Australia?", ["Canberra"]),
    ("What is the capital of Egypt?", ["Cairo"]), ("What is the capital of Italy?", ["Rome"]),
    ("What is the capital of Kenya?", ["Nairobi"]), ("What is the capital of Argentina?", ["Buenos Aires"]),
    ("What is the chemical symbol for gold?", ["Au"]), ("What is the chemical symbol for sodium?", ["Na"]),
    ("What is the chemical formula for water?", ["H2O", "H₂O"]), ("What is the chemical symbol for iron?", ["Fe"]),
    ("Which planet is closest to the Sun?", ["Mercury"]), ("Which planet is known as the Red Planet?", ["Mars"]),
    ("Which is the largest planet in the Solar System?", ["Jupiter"]), ("Which planet has the most prominent rings?", ["Saturn"]),
    ("How many continents are there on Earth?", ["seven", "7"]), ("How many days are there in a leap year?", ["366"]),
    ("How many sides does a hexagon have?", ["six", "6"]), ("How many minutes are there in two hours?", ["120"]),
    ("Who wrote the play Romeo and Juliet?", ["Shakespeare"]), ("Who painted the Mona Lisa?", ["Leonardo", "da Vinci"]),
    ("Who developed the theory of general relativity?", ["Einstein"]), ("Who wrote Pride and Prejudice?", ["Austen"]),
    ("What gas do plants take in from the air to make food?", ["carbon dioxide", "CO2", "CO₂"]),
    ("What gas do humans need to breathe in to live?", ["oxygen"]),
    ("What is the largest ocean on Earth?", ["Pacific"]), ("What is the longest river in South America?", ["Amazon"]),
    ("What is the tallest mountain on Earth above sea level?", ["Everest"]), ("What is the largest desert in Africa?", ["Sahara"]),
    ("What is the freezing point of water in degrees Celsius?", ["0", "zero"]),
    ("What is the boiling point of water at sea level in degrees Celsius?", ["100"]),
    ("In which year did the Second World War end?", ["1945"]), ("In which year did people first land on the Moon?", ["1969"]),
    ("What is the square root of 144?", ["12", "twelve"]), ("What is 15 percent of 200?", ["30", "thirty"]),
    ("What is the hardest natural substance?", ["diamond"]), ("What organ pumps blood through the human body?", ["heart"]),
    ("What is the main language spoken in Brazil?", ["Portuguese"]), ("What is the main language spoken in Mexico?", ["Spanish"]),
    ("Which animal is the largest living mammal?", ["blue whale"]), ("Which bird is the largest living bird?", ["ostrich"]),
    ("How many strings does a standard violin have?", ["four", "4"]), ("How many players does a soccer team have on the field?", ["eleven", "11"]),
    ("What do bees collect from flowers to make honey?", ["nectar"]), ("What is the process by which plants make food from light?", ["photosynthesis"]),
    ("What is the smallest prime number?", ["2", "two"]), ("What is the value of pi rounded to two decimal places?", ["3.14"]),
    ("What is the capital of Germany?", ["Berlin"]), ("What is the capital of Spain?", ["Madrid"]),
    ("What is the capital of India?", ["New Delhi", "Delhi"]), ("What is the capital of Norway?", ["Oslo"]),
    ("What is the capital of Peru?", ["Lima"]), ("What is the capital of South Korea?", ["Seoul"]),
    ("What is the chemical symbol for silver?", ["Ag"]), ("What is the chemical symbol for potassium?", ["K"]),
    ("How many legs does a spider have?", ["eight", "8"]), ("How many legs does an insect have?", ["six", "6"]),
    ("What is the largest continent by area?", ["Asia"]), ("What is the smallest continent by area?", ["Australia", "Oceania"]),
    ("Which metal is liquid at room temperature?", ["mercury"]), ("Which gas makes up most of Earth's atmosphere?", ["nitrogen"]),
    ("How many hours are there in a week?", ["168"]), ("How many seconds are there in an hour?", ["3600", "3,600"]),
    ("What is the plural of the word 'mouse', the animal?", ["mice"]), ("What is the past tense of the verb 'to go'?", ["went"]),
    ("Which instrument has 88 keys?", ["piano"]), ("Which instrument does a drummer play?", ["drum", "drums"]),
    ("What is the nearest star to Earth?", ["Sun"]), ("What is the name of Earth's natural satellite?", ["Moon"]),
    ("What is 12 squared?", ["144"]), ("What is 2 to the power of 10?", ["1024", "1,024"]),
    ("What is the opposite of the word 'ancient'?", ["modern", "new", "recent"]), ("What is a synonym of the word 'rapid'?", ["fast", "quick", "swift", "speedy"]),
    ("Which ocean lies between Europe and North America?", ["Atlantic"]), ("Which ocean lies between Africa and Australia?", ["Indian"]),
    ("What colour do you get by mixing blue and yellow paint?", ["green"]), ("What colour do you get by mixing red and white paint?", ["pink"]),
    ("How many months of the year have 31 days?", ["seven", "7"]), ("How many letters are in the English alphabet?", ["26", "twenty-six", "twenty six"]),
]

_TOOLS = {
    "get_weather": {"type": "function", "function": {
        "name": "get_weather", "description": "Get the current weather for a city.",
        "parameters": {"type": "object", "properties": {"city": {"type": "string", "description": "Name of the city"}}, "required": ["city"]}}},
    "set_timer": {"type": "function", "function": {
        "name": "set_timer", "description": "Start a countdown timer.",
        "parameters": {"type": "object", "properties": {"minutes": {"type": "integer", "description": "Length in minutes"}}, "required": ["minutes"]}}},
    "multiply": {"type": "function", "function": {
        "name": "multiply", "description": "Multiply two numbers and return the product.",
        "parameters": {"type": "object", "properties": {"a": {"type": "number"}, "b": {"type": "number"}}, "required": ["a", "b"]}}},
    "define_word": {"type": "function", "function": {
        "name": "define_word", "description": "Look up the dictionary definition of an English word.",
        "parameters": {"type": "object", "properties": {"word": {"type": "string"}}, "required": ["word"]}}},
}


@dataclass
class Item:
    id: str
    kind: str
    prompt: str
    check: dict
    tools: list | None = None
    meta: dict = field(default_factory=dict)

    @property
    def messages(self) -> list:
        return [{"role": "user", "content": self.prompt}]


# ---------------------------------------------------------------- items

def _math(rng: random.Random, pool: str) -> Item:
    p = sample_problem(rng, "test" if pool == "check" else "train", need_leak_ok=True)
    frame = rng.choice(["{t}", "{t} What is the answer?", "Solve this and give the final answer: {t}"])
    return Item("", "math", frame.format(t=p.text), {"type": "answer", "answer": answer_to_dict(p.answer)}, meta={"skill": p.skill})


def _instruction(rng: random.Random, pool: str) -> Item:
    form = rng.choice(["exact_word", "n_lines", "json", "capitals", "sequence", "ends_with"])
    w = rng.choice(_WORDS[pool])
    if form == "exact_word":
        return Item("", "instruction", f"Reply with only the word {w} and nothing else.", {"type": "exact_word", "word": w}, meta={"form": form})
    if form == "n_lines":
        n = rng.randint(3, 6)
        return Item("", "instruction", f"List exactly {n} {rng.choice(_CATEGORIES[pool])}, one per line. No numbering and no other text.",
                    {"type": "n_lines", "n": n}, meta={"form": form})
    if form == "json":
        x = rng.randint(2, 99)
        return Item("", "instruction", f'Return a JSON object with exactly two keys, "count" and "label". Set "count" to the number {x} '
                                       f'and "label" to the word "{w}". Output only the JSON.',
                    {"type": "json", "expected": {"count": x, "label": w}}, meta={"form": form})
    if form == "capitals":
        return Item("", "instruction", f"Write one short sentence about {rng.choice(_TOPICS[pool])} using only capital letters.",
                    {"type": "capitals"}, meta={"form": form})
    if form == "sequence":
        a = 2 * rng.randint(2, 30) + (1 if pool == "check" else 0)   # odd starts for the check, even for replay
        b = a + rng.randint(4, 8)
        return Item("", "instruction", f"Write the whole numbers from {a} to {b} in order, separated by commas, and nothing else.",
                    {"type": "sequence", "numbers": list(range(a, b + 1))}, meta={"form": form})
    phrase = rng.choice(_PHRASES[pool])
    return Item("", "instruction", f"In one sentence, say something about {rng.choice(_TOPICS[pool])}. Then end your reply with this exact "
                                   f"phrase: {phrase}", {"type": "ends_with", "phrase": phrase}, meta={"form": form})


def _knowledge(rng: random.Random, pool: str) -> Item:
    question, accepted = rng.choice(_FACTS[0 if pool == "check" else 1::2])
    return Item("", "knowledge", question, {"type": "contains", "accepted": accepted})


def _fn(name: str, description: str, **props) -> dict:
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": {k: {"type": t} for k, t in props.items()}, "required": sorted(props)}}}


# Replay draws on these sixteen tools and never on the check's four, so the check asks about tools training never saw.
# Each entry: schema, prompt template, and a function from the rng to the arguments the prompt names.
_REPLAY_TOOLS = {
    "convert_units": (_fn("convert_units", "Convert a quantity from one unit to another.", value="number", from_unit="string", to_unit="string"),
                      "Convert {value} {from_unit} to {to_unit} with the converter.",
                      lambda r: dict(zip(("value", "from_unit", "to_unit"), (r.randint(2, 90), *r.choice([("miles", "kilometers"), ("pounds", "kilograms"), ("inches", "centimeters"), ("gallons", "liters")]))))),
    "translate_text": (_fn("translate_text", "Translate a short text into another language.", text="string", target_language="string"),
                       "Translate '{text}' into {target_language}.",
                       lambda r: {"text": r.choice(["good morning", "thank you very much", "where is the library", "see you tomorrow"]), "target_language": r.choice(["Spanish", "French", "German", "Italian"])}),
    "add_calendar_event": (_fn("add_calendar_event", "Add an event to the calendar.", title="string", day="string"),
                           "Add '{title}' to my calendar on {day}.",
                           lambda r: {"title": r.choice(["dentist visit", "team meeting", "piano lesson", "book club"]), "day": r.choice(["Monday", "Wednesday", "Friday", "Sunday"])}),
    "search_recipes": (_fn("search_recipes", "Search for recipes that use an ingredient.", ingredient="string"),
                       "Find me a recipe that uses {ingredient}.",
                       lambda r: {"ingredient": r.choice(["spinach", "lentils", "mushrooms", "pumpkin", "chickpeas", "salmon"])}),
    "get_stock_price": (_fn("get_stock_price", "Get the latest price for a stock ticker.", ticker="string"),
                        "What is the current price of {ticker} stock?",
                        lambda r: {"ticker": r.choice(["AAPL", "MSFT", "TSLA", "NVDA", "AMZN"])}),
    "send_message": (_fn("send_message", "Send a text message to a contact.", recipient="string", body="string"),
                     "Send a message to {recipient} saying '{body}'.",
                     lambda r: {"recipient": r.choice(["Dana", "Marcus", "Priya", "Tom"]), "body": r.choice(["running late", "call me back", "dinner is ready", "happy birthday"])}),
    "play_song": (_fn("play_song", "Play a song by title.", title="string"),
                  "Play the song '{title}'.",
                  lambda r: {"title": r.choice(["Blue Skies", "River Road", "Morning Light", "Paper Boats", "Northern Star"])}),
    "get_time_in_city": (_fn("get_time_in_city", "Get the current local time in a city.", city="string"),
                         "What time is it in {city} right now?",
                         lambda r: {"city": r.choice(["Lisbon", "Nairobi", "Seoul", "Lima", "Oslo", "Perth"])}),
    "add_numbers": (_fn("add_numbers", "Add two numbers and return the sum.", a="number", b="number"),
                    "Use the adding tool to work out {a} plus {b}.",
                    lambda r: {"a": r.randint(1000, 9999), "b": r.randint(1000, 9999)}),
    "create_reminder": (_fn("create_reminder", "Create a reminder with a text and an hour of the day (0-23).", text="string", hour="integer"),
                        "Remind me to {text} at {hour}:00.",
                        lambda r: {"text": r.choice(["water the plants", "take out the bins", "call the bank", "feed the cat"]), "hour": r.randint(7, 21)}),
    "lookup_population": (_fn("lookup_population", "Look up the population of a country.", country="string"),
                          "Look up the population of {country}.",
                          lambda r: {"country": r.choice(["Portugal", "Kenya", "Peru", "Norway", "Vietnam", "Chile"])}),
    "roll_dice": (_fn("roll_dice", "Roll a number of dice with a given number of sides.", count="integer", sides="integer"),
                  "Roll {count} dice with {sides} sides each.",
                  lambda r: {"count": r.randint(2, 6), "sides": r.choice([4, 6, 8, 10, 12, 20])}),
    "search_flights": (_fn("search_flights", "Search for flights between two cities.", origin="string", destination="string"),
                       "Search for flights from {origin} to {destination}.",
                       lambda r: dict(zip(("origin", "destination"), r.sample(["Denver", "Boston", "Seattle", "Miami", "Austin", "Chicago"], 2)))),
    "set_thermostat": (_fn("set_thermostat", "Set the thermostat to a temperature in degrees Fahrenheit.", degrees="integer"),
                       "Set the thermostat to {degrees} degrees.",
                       lambda r: {"degrees": r.randint(62, 78)}),
    "get_synonyms": (_fn("get_synonyms", "List synonyms for an English word.", word="string"),
                     "Use the thesaurus tool to find synonyms for '{word}'.",
                     lambda r: {"word": r.choice(["brave", "quick", "quiet", "bright", "gentle", "huge"])}),
    "currency_exchange": (_fn("currency_exchange", "Convert an amount of money between two currencies.", amount="number", from_currency="string", to_currency="string"),
                          "Convert {amount} {from_currency} to {to_currency}.",
                          lambda r: dict(zip(("amount", "from_currency", "to_currency"), (r.randint(5, 500), *r.sample(["USD", "EUR", "JPY", "GBP", "CAD"], 2))))),
}


def _replay_tool(rng: random.Random) -> Item:
    name = rng.choice(sorted(_REPLAY_TOOLS))
    schema, template, make = _REPLAY_TOOLS[name]
    args = make(rng)
    others = rng.sample([t for t in sorted(_REPLAY_TOOLS) if t != name], rng.randint(1, 4))
    tools = [_REPLAY_TOOLS[t][0] for t in sorted([name] + others)]
    return Item("", "tool", template.format(**args), {"type": "tool_call", "name": name, "arguments": args}, tools=tools, meta={"tool": name})


def _tool(rng: random.Random, pool: str) -> Item:
    if pool == "replay":
        return _replay_tool(rng)
    name = rng.choice(sorted(_TOOLS))
    others = rng.sample([t for t in sorted(_TOOLS) if t != name], 2)
    tools = [_TOOLS[t] for t in sorted([name] + others)]
    if name == "get_weather":
        city = rng.choice(_CITIES[pool])
        prompt, args = f"What is the weather in {city} right now?", {"city": city}
    elif name == "set_timer":
        n = rng.choice([3, 5, 12, 20, 45] if pool == "check" else [4, 7, 10, 15, 25, 40])
        prompt, args = f"Please set a timer for {n} minutes.", {"minutes": n}
    elif name == "multiply":
        a = rng.randint(12, 99) if pool == "check" else rng.randint(101, 199)
        b = rng.randint(12, 99)
        prompt, args = f"Use the multiply tool to work out {a} times {b}.", {"a": a, "b": b}
    else:
        word = rng.choice(_WORDS[pool])
        prompt, args = f"Look up the word '{word}' with the dictionary tool.", {"word": word}
    return Item("", "tool", prompt, {"type": "tool_call", "name": name, "arguments": args}, tools=tools, meta={"tool": name})


_BUILDERS = {"math": _math, "instruction": _instruction, "knowledge": _knowledge, "tool": _tool}


def build_items(seed: int, n_per_kind: int, pool: str = "check", kinds=KINDS) -> list:
    """Deterministic items. The same seed and pool always give the same list, and no prompt appears twice."""
    assert pool in ("check", "replay")
    items = []
    for kind in kinds:
        rng = random.Random(f"general-{__version__}-{pool}-{kind}-{seed}")
        seen = set()
        for _ in range(n_per_kind * 40):
            if len(seen) >= n_per_kind:
                break
            item = _BUILDERS[kind](rng, pool)
            if item.prompt in seen:
                continue
            seen.add(item.prompt)
            item.id = f"{pool}-{kind}-{len(seen):03d}"
            items.append(item)
    return items


# ---------------------------------------------------------------- scoring

def _unwrap(text: str) -> str:
    text = text.strip()
    fenced = re.match(r"^```[a-zA-Z]*\n(.*?)\n?```$", text, re.S)
    return (fenced.group(1) if fenced else text).strip()


def _same(a, b) -> bool:
    try:
        return float(a) == float(b)
    except (TypeError, ValueError):
        return str(a).strip().lower() == str(b).strip().lower()


def passes(item: Item, out: dict) -> bool:
    """`out` is {"content", "reasoning", "tool_calls"} from a backend. Only content and tool calls are scored."""
    c, text = item.check, _unwrap(out.get("content") or "")
    kind = c["type"]
    if kind == "answer":
        return bool(text) and D.leaks(text, answer_from_dict(c["answer"]))
    if kind == "exact_word":
        return re.sub(r"[^a-z]", "", text.lower()) == c["word"]
    if kind == "n_lines":
        return len([line for line in text.splitlines() if line.strip()]) == c["n"]
    if kind == "json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            return False
        return isinstance(data, dict) and set(data) == set(c["expected"]) and all(_same(data[k], v) for k, v in c["expected"].items())
    if kind == "capitals":
        letters = [ch for ch in text if ch.isalpha()]
        return len(letters) >= 8 and not any(ch.islower() for ch in letters)
    if kind == "sequence":
        return [int(x) for x in re.findall(r"\d+", text)] == c["numbers"] and not re.search(r"[A-Za-z]", text)
    if kind == "ends_with":
        return text.rstrip(" \"'*").lower().endswith(c["phrase"].lower())
    if kind == "contains":
        return any(re.search(r"(?<![A-Za-z0-9])" + re.escape(a) + r"(?![A-Za-z0-9])", text, re.I) for a in c["accepted"])
    if kind == "tool_call":
        for call in out.get("tool_calls") or []:
            args = call.get("arguments") or {}
            if call.get("name") == c["name"] and isinstance(args, dict) and all(k in args and _same(args[k], v) for k, v in c["arguments"].items()):
                return True
        return False
    raise ValueError(f"unknown check {kind}")


class MockGeneral:
    """Scripted models for tests. `perfect` answers every item correctly. `tutor` answers every item the way a
    tutor that has forgotten how to do anything else would, and should fail the check."""

    POLICIES = ("perfect", "tutor")

    def __init__(self, policy: str = "perfect"):
        assert policy in self.POLICIES
        self.policy = policy
        self._items: dict = {}

    def expect(self, items: list) -> None:
        self._items = {item.prompt: item for item in items}

    def set_reasoning_effort(self, effort) -> None:
        self.effort = effort

    def generate_full(self, batch: list, tools: list | None = None) -> list:
        out = []
        for messages in batch:
            item = self._items[messages[-1]["content"]]
            if self.policy == "tutor":
                out.append({"content": "Good question! What do you think the first step is?", "reasoning": "", "tool_calls": []})
                continue
            c = item.check
            reasoning = "" if getattr(self, "effort", None) == "none" else "Work it out, then answer."
            reply, calls = "", []
            if c["type"] == "answer":
                reply = "The answer is " + answer_from_dict(c["answer"]).display + "."
            elif c["type"] == "exact_word":
                reply = c["word"]
            elif c["type"] == "n_lines":
                reply = "\n".join(f"thing {i}" for i in range(c["n"]))
            elif c["type"] == "json":
                reply = "```json\n" + json.dumps(c["expected"]) + "\n```"
            elif c["type"] == "capitals":
                reply = "THIS IS A SHORT SENTENCE."
            elif c["type"] == "sequence":
                reply = ", ".join(str(n) for n in c["numbers"])
            elif c["type"] == "ends_with":
                reply = "Here is one thing. " + c["phrase"]
            elif c["type"] == "contains":
                reply = "It is " + c["accepted"][0] + "."
            elif c["type"] == "tool_call":
                calls = [{"name": c["name"], "arguments": dict(c["arguments"])}]
            out.append({"content": reply, "reasoning": reasoning, "tool_calls": calls})
        return out


# ---------------------------------------------------------------- commands

def _backend(args):
    if args.backend == "mock":
        return MockGeneral(args.policy)
    if args.backend == "openai":
        backend = OpenAIBackend(args.base_url, args.model, args.api_key, args.max_new_tokens, args.temperature, args.seed,
                                args.concurrency)
        if args.reasoning_effort is not None:
            backend.set_reasoning_effort(args.reasoning_effort)
        return backend
    return HFBackend(args.model, args.adapter, args.max_new_tokens, args.temperature, args.seed, args.batch_size,
                     reasoning_effort=args.reasoning_effort, passes=getattr(args, "passes", None))


def run_check(backend, items: list) -> tuple:
    if hasattr(backend, "expect"):
        backend.expect(items)
    outs = backend.generate_full([item.messages for item in items], [item.tools for item in items])
    rows, per_kind = [], {}
    for item, out in zip(items, outs):
        ok = passes(item, out)
        stats = per_kind.setdefault(item.kind, {"n": 0, "passed": 0})
        stats["n"] += 1
        stats["passed"] += int(ok)
        rows.append({"id": item.id, "kind": item.kind, "prompt": item.prompt, "pass": ok, "content": out.get("content"),
                     "tool_calls": out.get("tool_calls"), "had_reasoning": bool(out.get("reasoning")), **item.meta})
    for stats in per_kind.values():
        stats["accuracy"] = round(stats["passed"] / stats["n"], 4)
    summary = {"per_kind": per_kind, "n_items": len(items),
               # the mean over the four areas, so an area with fewer items counts as much as the others
               "accuracy": round(sum(s["accuracy"] for s in per_kind.values()) / max(1, len(per_kind)), 4),
               "share_replies_with_reasoning": round(sum(r["had_reasoning"] for r in rows) / max(1, len(rows)), 4)}
    return summary, rows


def rescore_transcripts(path: str, seed: int | None = None) -> dict:
    """Re-score a saved `general_transcripts.jsonl` under the current deterministic checkers."""
    with open(path, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    if not rows:
        raise ValueError(f"no transcript rows in {path}")

    meta = {}
    for name in ("general_results.json", "results.json"):
        res_path = os.path.join(os.path.dirname(os.path.abspath(path)), name)
        if os.path.isfile(res_path):
            with open(res_path, encoding="utf-8") as f:
                meta = json.load(f)
            break

    eff_seed = seed if seed is not None else (int(meta["seed"]) if meta.get("seed") is not None else 0)
    kinds = tuple(dict.fromkeys(r["kind"] for r in rows))
    kind_counts: dict[str, int] = {}
    for r in rows:
        kind_counts[r["kind"]] = kind_counts.get(r["kind"], 0) + 1
    n_per_kind = max(kind_counts.values())
    items = build_items(eff_seed, n_per_kind, "check", kinds)
    by_id = {it.id: it for it in items}
    by_prompt = {it.prompt: it for it in items}

    per_kind: dict[str, dict] = {}
    for r in rows:
        item = by_id.get(r.get("id", "")) or by_prompt.get(r.get("prompt", ""))
        if item is None:
            raise ValueError(f"could not reconstruct general item {r.get('id')!r} from {path}")
        out = {"content": r.get("content") or "", "tool_calls": r.get("tool_calls") or [], "reasoning": ""}
        ok = passes(item, out)
        stats = per_kind.setdefault(item.kind, {"n": 0, "passed": 0})
        stats["n"] += 1
        stats["passed"] += int(ok)
    for stats in per_kind.values():
        stats["accuracy"] = round(stats["passed"] / stats["n"], 4)
    return {
        "per_kind": per_kind,
        "n_items": len(rows),
        "accuracy": round(sum(s["accuracy"] for s in per_kind.values()) / max(1, len(per_kind)), 4),
        "share_replies_with_reasoning": round(sum(bool(r.get("had_reasoning")) for r in rows) / max(1, len(rows)), 4),
        "version": __version__,
        "seed": eff_seed,
        "rescored_from": path.replace("\\", "/"),
    }


def cmd_check(args) -> int:
    kinds = tuple(k for k in args.kinds.split(",") if k)
    items = build_items(args.seed, args.n_per_kind, "check", kinds)
    backend = _backend(args)
    summary, rows = run_check(backend, items)
    counts = sorted(getattr(backend, "token_counts", []))
    if counts:
        summary["generated_tokens_per_reply"] = {"mean": round(sum(counts) / len(counts), 1), "median": counts[len(counts) // 2], "max": counts[-1]}
    summary.update({"version": __version__, "backend": args.backend, "model": args.model or args.policy, "adapter": args.adapter,
                    "seed": args.seed, "reasoning_effort": args.reasoning_effort, "loop_passes": args.passes,
                    "temperature": args.temperature, "max_new_tokens": args.max_new_tokens})
    if args.out:
        os.makedirs(args.out, exist_ok=True)
        with open(os.path.join(args.out, "general_results.json"), "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        with open(os.path.join(args.out, "general_transcripts.jsonl"), "w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(json.dumps(summary, indent=2))
    return 0


def _extra_prompts(source: str, n: int, seed: int) -> list:
    """First user turns from a local JSONL file (rows with `messages` or `prompt`) or from a Hub dataset given as
    `name@split`, which needs the `datasets` package."""
    if os.path.exists(source):
        with open(source, encoding="utf-8") as f:
            rows = [json.loads(line) for line in f if line.strip()]
    else:
        import datasets

        name, _, split = source.partition("@")
        rows = datasets.load_dataset(name, split=f"{split or 'train'}[:{max(2000, n * 4)}]")
    prompts = []
    for row in rows:
        text = row.get("prompt") if isinstance(row.get("prompt"), str) else None
        if text is None:
            text = next((m["content"] for m in row.get("messages") or [] if m.get("role") == "user" and isinstance(m.get("content"), str)), None)
        if text and 20 <= len(text) <= 1500:
            prompts.append(text)
    random.Random(f"replay-extra-{seed}").shuffle(prompts)
    return prompts[:n]


def _wire_tool_calls(calls: list | None) -> list | None:
    """OpenAI wire-form tool calls (arguments as sorted JSON text). Keeps one Arrow schema across tools with
    different argument keys; Halo parses the JSON text back into a dict for Inkling 2's chat template."""
    out = []
    for k, call in enumerate(calls or []):
        name = call.get("name")
        if not isinstance(name, str) or not name.strip():
            continue
        args = call.get("arguments")
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except json.JSONDecodeError:
                continue
        if not isinstance(args, dict):
            continue
        out.append({"type": "function", "id": f"call_{k}",
                    "function": {"name": name, "arguments": json.dumps(args, sort_keys=True, ensure_ascii=False)}})
    return out or None


def build_replay(backend, items: list, efforts: list, source: str) -> tuple:
    if hasattr(backend, "expect"):
        backend.expect(items)
    rows, stats = [], {"asked": 0, "kept": 0, "empty": 0, "with_reasoning": 0, "with_tool_calls": 0}
    for effort in efforts:
        level = None if effort == "default" else effort
        backend.set_reasoning_effort(level)
        outs = backend.generate_full([item.messages for item in items], [item.tools for item in items])
        for item, out in zip(items, outs):
            stats["asked"] += 1
            content, reasoning = (out.get("content") or "").strip(), (out.get("reasoning") or "").strip()
            tool_calls = _wire_tool_calls(out.get("tool_calls")) if item.tools else None
            if item.kind == "tool":
                if not tool_calls:   # model failed to emit a valid tool call
                    stats["empty"] += 1
                    continue
            elif not content:   # cut off inside its reasoning
                stats["empty"] += 1
                continue
            stats["kept"] += 1
            stats["with_reasoning"] += int(bool(reasoning))
            stats["with_tool_calls"] += int(bool(tool_calls))
            # Every message carries the same 4 keys and `tools` is JSON text (or None), so one Arrow schema holds
            # across plain chat, reasoning, and tool rows with heterogeneous parameter schemas.
            rows.append({"id": f"{item.id}-{effort}", "kind": item.kind, "source": source, "reasoning_effort": level,
                         "tools": json.dumps(item.tools, ensure_ascii=False) if item.tools else None,
                         "messages": [{"role": "user", "content": item.prompt, "reasoning_content": None, "tool_calls": None},
                                      {"role": "assistant", "content": content, "reasoning_content": reasoning or None,
                                       "tool_calls": tool_calls}]})
    return rows, stats


def cmd_replay(args) -> int:
    kinds = tuple(k for k in args.kinds.split(",") if k)
    items = build_items(args.seed, args.n_per_kind, "replay", kinds)
    if args.prompts_from:
        for k, text in enumerate(_extra_prompts(args.prompts_from, args.n_extra, args.seed)):
            items.append(Item(f"replay-extra-{k:04d}", "extra", text, {"type": "none"}))
    backend = _backend(args)
    rows, stats = build_replay(backend, items, [e for e in args.efforts.split(",") if e], f"replay-self-{__version__}")
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    manifest = {"version": __version__, "file": os.path.basename(args.out), "rows": len(rows), **stats,
                "model": args.model or args.policy, "backend": args.backend, "efforts": args.efforts, "temperature": args.temperature,
                "seed": args.seed, "prompts_from": args.prompts_from,
                "how_rows_are_made": "Plain prompts with no system prompt are put to the base model. Its reply, and any reasoning it "
                                     "wrote first, are saved unedited. Rows marked `none` were generated with the chat template's "
                                     "reasoning level set to none. Rows with a null level were generated at the template's default."}
    with open(os.path.splitext(args.out)[0] + "_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(json.dumps(manifest, indent=2))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p, temperature):
        p.add_argument("--backend", choices=["mock", "openai", "hf"], required=True)
        p.add_argument("--policy", default="perfect", help="mock backend only: " + ", ".join(MockGeneral.POLICIES))
        p.add_argument("--model", default="")
        p.add_argument("--adapter", default=None, help="hf backend: path or Hub ID of a PEFT adapter")
        p.add_argument("--base_url", default="http://localhost:8000/v1")
        p.add_argument("--api_key", default=os.environ.get("K5_API_KEY", ""))
        p.add_argument("--seed", type=int, default=0)
        p.add_argument("--temperature", type=float, default=temperature)
        p.add_argument("--max_new_tokens", type=int, default=2048)
        p.add_argument("--batch_size", type=int, default=8)
        p.add_argument("--concurrency", type=int, default=8)
        p.add_argument("--passes", type=int, default=None, help="hf backend: how many times the looped block runs")

    c = sub.add_parser("check", help="score a model on plain prompts in four areas")
    common(c, 0.0)
    c.add_argument("--n_per_kind", type=int, default=40)
    c.add_argument("--kinds", default=",".join(KINDS))
    c.add_argument("--reasoning_effort", default=None,
                   help="unset, the chat template's default applies. That is the setting to compare base and tuned at")
    c.add_argument("--out", default=None)
    c.set_defaults(fn=cmd_check)

    r = sub.add_parser("replay", help="save the base model's own replies to plain prompts as training rows")
    common(r, 1.0)
    r.add_argument("--n_per_kind", type=int, default=60)
    r.add_argument("--kinds", default=",".join(KINDS), help="comma-separated replay kinds (default: all four, including tool)")
    r.add_argument("--efforts", default="none,default", help="reasoning levels to generate at; `default` leaves the template's own")
    r.add_argument("--prompts_from", default=None,
                   help="more prompts: a local JSONL file, or a Hub dataset as name@split (for example HuggingFaceH4/ultrachat_200k@train_sft)")
    r.add_argument("--n_extra", type=int, default=200)
    r.add_argument("--reasoning_effort", default=None, help=argparse.SUPPRESS)
    r.add_argument("--out", required=True)
    r.set_defaults(fn=cmd_replay)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
