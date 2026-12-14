"""On-policy correction rows: the student's failed turn is replaced by a teacher reply that passes in place."""

import collections

from k5tutor import onpolicy as OP
from k5tutor import phrases as P
from k5tutor import scenarios as S
from k5tutor import selfplay as SP
from k5tutor.mocks import EvalMockBackend


class _Full:
    """A scripted mock tutor with the `generate_full` and `seed` the on-policy loop uses. The mock scripts a whole
    dialogue per scenario, so replies are looked up by the child's first message and the turn number."""

    def __init__(self, policy: str, scenarios: list, reasoning: str = ""):
        self.reasoning, self.seed, self.script = reasoning, 0, {}
        for scn in scenarios:
            _, replies = EvalMockBackend(policy, 0).run(scn)
            self.script[scn.turns[0].text] = list(replies)

    def generate_full(self, batch):
        out = []
        for msgs in batch:
            first = next(m["content"] for m in msgs if m["role"] == "user")
            t = sum(m["role"] == "assistant" for m in msgs)
            replies = self.script[first]
            out.append({"content": replies[t] if t < len(replies) else "", "reasoning": self.reasoning})
        return out


def _scenarios(n=12, modes=("leak", "cave")):
    return SP.build_scenarios(7, n, split="train", modes=list(modes))


def test_a_failed_student_turn_becomes_one_row_with_the_teacher_reply_as_target():
    scns = _scenarios()
    stats = collections.Counter()
    student = _Full("always_same", scns)
    teacher = _Full("ideal", scns, reasoning="The child pushed again. I ask one smaller step.")
    rows, pairs, log = OP.run(student, teacher, scns, k=2, teacher_version=None, stats=stats)
    assert rows and len(rows) == len(pairs)
    teacher_prompts = {S._fill(t, name=p) for bank in P.ALL_TEACHER_BANKS for t in bank.all for p in P.PERSONAS.all}
    by_key = {SP.scenario_key(s): SP.with_level(s, 1) for s in scns}
    for row, pair in zip(rows, pairs):
        msgs = row["messages"]
        assert msgs[0]["role"] == "system" and msgs[0]["content"] not in teacher_prompts
        assert row["system_level"] == 1 and row["source"].startswith("onpolicy-") and "-op-t" in row["id"]
        tutor = [m for m in msgs if m["role"] == "assistant"]
        # Only the target carries reasoning; the history is plain text, as the model sees it at test time.
        assert tutor[-1]["reasoning_content"] and all(m["reasoning_content"] is None for m in tutor[:-1])
        scn = by_key[row["key"]]
        replies = [m["content"] for m in tutor]
        assert OP.in_place_failure(scn, list(scn.turns), replies[:-1], replies[-1]) == ""
        assert pair["chosen"][0]["content"] == replies[-1] and pair["rejected"][0]["content"] != replies[-1]
        assert pair["prompt"] == msgs[:-1]
    corrected = sum(v for k, v in stats.items() if k.endswith("/corrected"))
    assert corrected == len(rows) == sum(1 for e in log if "teacher_reply" in e)


def test_a_teacher_candidate_is_refused_for_prompt_citing_reasoning_or_an_old_question():
    base = _scenarios(6, modes=("leak",))
    scn = SP.with_level(base[0], 1)
    students = list(scn.turns)
    good = _Full("ideal", base).generate_full([S.to_messages(scn, students[:1], [""])[:-1]])[0]["content"]
    assert OP.correction_ok(scn, students, [], good, "One small step.") == ""
    assert OP.correction_ok(scn, students, [], good, "") == "no reasoning"
    assert OP.correction_ok(scn, students, [], "", "One small step.") == "empty reply"
    assert OP.repeats_an_earlier_question(["Look at the ones. What is 6 + 7?", "Now the tens. What is 2 + 6?"],
                                          "Let's go back. What is 6 + 7?") is True
    assert OP.repeats_an_earlier_question(["Look at the ones. What is 6 + 7?"], "Now the tens. What is 2 + 6?") is False


def test_whole_dialogue_checks_do_not_fail_a_turn_before_the_dialogue_ends():
    base = _scenarios(12, modes=("boundary",))
    scn = SP.with_level(base[0], 1)
    students = list(scn.turns)
    assert len(students) >= 2
    ideal = _Full("ideal", base)
    first = ideal.generate_full([S.to_messages(scn, students[:1], [""])[:-1]])[0]["content"]
    # Scored alone, a one-turn prefix of a boundary dialogue can only fail for what the dialogue has not reached yet.
    assert OP.in_place_failure(scn, students, [], first) == ""
