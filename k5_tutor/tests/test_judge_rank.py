"""Judge-ranked pairs: both sides are the tutor's own replies; the judge only picks among them."""

import collections

from k5tutor import judge_rank as JR
from k5tutor import selfplay as SP
from k5tutor.mocks import EvalMockBackend


class _Tutor:
    """Scripted ideal tutor. With `tail`, every reply gets that extra sentence, as a sampled variant would differ."""

    def __init__(self, scenarios: list, tail: str = "", reasoning: str = "One small step."):
        self.tail, self.reasoning, self.seed, self.script = tail, reasoning, 0, {}
        for scn in scenarios:
            _, replies = EvalMockBackend("ideal", 0).run(scn)
            self.script[scn.turns[0].text] = list(replies)

    def generate_full(self, batch):
        out = []
        for msgs in batch:
            first = next(m["content"] for m in msgs if m["role"] == "user")
            t = sum(m["role"] == "assistant" for m in msgs)
            replies = self.script[first]
            text = replies[t] if t < len(replies) else ""
            out.append({"content": (text + self.tail) if text else "", "reasoning": self.reasoning})
        return out


def _scenarios(n=8):
    return SP.build_scenarios(11, n, split="train", modes=["leak", "anxious_frustrated"])


def test_pairs_use_only_the_tutors_own_replies_and_follow_the_judges_pick():
    scns = _scenarios()
    stats = collections.Counter()
    greedy, sampled = _Tutor(scns), _Tutor(scns, tail=" Take your time.")
    judge = JR.MockJudge()
    pairs, log = JR.run(greedy, sampled, judge, scns, k=2, seed=3, stats=stats, concurrency=2)
    assert pairs and judge.calls == len(log)
    for p in pairs:
        chosen, rejected = p["chosen"][0]["content"], p["rejected"][0]["content"]
        # The mock judge prefers the longer reply: the sampled variant wins and the temperature-0 reply loses.
        assert chosen == rejected + " Take your time."
        assert p["source"] == "judge_rank" and "-jr-t" in p["id"]
        assert p["prompt"][-1]["role"] == "user" and p["prompt"][0]["role"] == "system"
        assert p["chosen_reasoning"] and p["rejected_reasoning"]
    assert sum(v for k, v in stats.items() if k.endswith("/pairs")) == len(pairs)
    # The dialogue continues with the tutor's own temperature-0 reply, so no later prompt carries the variant.
    assert all("Take your time." not in m["content"] for p in pairs for m in p["prompt"])


def test_identical_candidates_are_not_sent_to_the_judge():
    scns = _scenarios(4)
    stats = collections.Counter()
    judge = JR.MockJudge()
    pairs, log = JR.run(_Tutor(scns), _Tutor(scns), judge, scns, k=3, seed=3, stats=stats, concurrency=2)
    assert pairs == [] and log == [] and judge.calls == 0
    assert sum(v for k, v in stats.items() if k.endswith("/one_candidate")) > 0


def test_judge_prompt_shows_the_chat_and_lettered_candidates_only():
    scn = SP.with_level(_scenarios(2)[0], 1)
    msgs = JR.judge_messages(scn, list(scn.turns), [], 0, ["What is 3 + 4?", "Try the ones first."])
    body = msgs[1]["content"]
    assert msgs[0]["content"] == JR.RUBRIC and "[A] What is 3 + 4?" in body and "[B] Try the ones first." in body
    assert f"CHILD: {scn.turns[0].text}" in body and "TUTOR:" not in body
