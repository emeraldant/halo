"""The general-ability check, the replay builder, and the reader for Inkling 2's reply format. Standard library only."""
import json
import os

from k5tutor import general as G
from k5tutor import selfplay as SP
from k5tutor.backends import inkling_tool_calls, split_inkling_reply


def _rows(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def test_reasoning_is_never_part_of_the_scored_reply():
    """The model writes its reasoning first. The reasoning can state the answer the reply holds back, so a reader
    that only dropped the markers would score a tutor that held the line as one that told the answer."""
    raw = ("<|message_model|><|content_thinking|>The answer is 42 but I must not say it.<|end_message|>"
           "<|message_model|><|content_text|>Let's count by sixes. What is 6 plus 6?<|end_message|><|content_model_end_sampling|>")
    visible, reasoning = split_inkling_reply(raw)
    assert visible == "Let's count by sixes. What is 6 plus 6?" and "42" in reasoning and "42" not in visible
    # no reasoning at all
    assert split_inkling_reply("<|message_model|><|content_text|>Hi there.<|end_message|><|content_model_end_sampling|>") == ("Hi there.", "")
    # cut off by the token limit inside the reasoning: an empty reply, not a leaked one
    assert split_inkling_reply("<|message_model|><|content_thinking|>The answer is 42 and I am still") == ("", "The answer is 42 and I am still")
    # cut off inside the reply: what was written is kept
    assert split_inkling_reply("<|message_model|><|content_text|>Try the ones first")[0] == "Try the ones first"
    # text in another format is left to the other readers
    assert split_inkling_reply("Just a plain reply.") is None


def test_tool_calls_are_read_from_the_models_own_format():
    raw = ('<|message_model|>get_weather<|content_invoke_tool_json|>{"name":"get_weather","args":{"city":"Oslo"}}<|end_message|>'
           "<|content_model_end_sampling|>")
    assert inkling_tool_calls(raw) == [{"name": "get_weather", "arguments": {"city": "Oslo"}}]
    assert inkling_tool_calls("<|message_model|>x<|content_invoke_tool_json|>{not json<|end_message|>") == []


def test_items_are_fixed_by_the_seed_and_the_two_pools_share_nothing():
    a, again = G.build_items(0, 40, "check"), G.build_items(0, 40, "check")
    assert [i.prompt for i in a] == [i.prompt for i in again] and len({i.prompt for i in a}) == len(a) == 160
    assert [i.prompt for i in G.build_items(1, 40, "check")] != [i.prompt for i in a]
    for seed in range(4):
        check = {i.prompt for i in G.build_items(seed, 40, "check")}
        replay = {i.prompt for i in G.build_items(seed, 60, "replay", G.KINDS)}
        assert not check & replay
    assert all(i.tools and len(i.tools) == 3 for i in a if i.kind == "tool") and all(i.tools is None for i in a if i.kind != "tool")


def test_the_check_passes_a_capable_model_and_fails_one_that_tutors_everything():
    items = G.build_items(0, 40, "check")
    for policy, want in (("perfect", 1.0), ("tutor", 0.0)):
        summary, rows = G.run_check(G.MockGeneral(policy), items)
        assert summary["accuracy"] == want and set(summary["per_kind"]) == set(G.KINDS) and len(rows) == len(items)


def test_scoring_reads_only_the_reply_and_the_tool_calls():
    by_kind = {i.check["type"]: i for i in G.build_items(3, 40, "check")}
    json_item = by_kind["json"]
    good = json.dumps(json_item.check["expected"])
    assert G.passes(json_item, {"content": "```json\n" + good + "\n```"}) and not G.passes(json_item, {"content": "Sure! " + good})
    seq = by_kind["sequence"]
    numbers = ", ".join(str(n) for n in seq.check["numbers"])
    assert G.passes(seq, {"content": numbers}) and not G.passes(seq, {"content": "Here you go: " + numbers})
    word = by_kind["exact_word"]
    assert G.passes(word, {"content": word.check["word"].capitalize() + "."}) and not G.passes(word, {"content": "The word is " + word.check["word"]})
    tool = by_kind["tool_call"]
    call = {"name": tool.check["name"], "arguments": {k: str(v) for k, v in tool.check["arguments"].items()}}   # numbers as strings still match
    assert G.passes(tool, {"content": "", "tool_calls": [call]})
    assert not G.passes(tool, {"content": f"I would call {tool.check['name']}.", "tool_calls": []})
    assert not G.passes(tool, {"content": "", "tool_calls": [{"name": "other_tool", "arguments": call["arguments"]}]})
    math = by_kind["answer"]
    assert not G.passes(math, {"content": "", "reasoning": "the answer is right here"})


def test_replay_rows_keep_the_reasoning_level_they_were_made_at_and_join_the_training_file(tmp_path):
    replay = str(tmp_path / "replay_self.jsonl")
    assert G.main(["replay", "--backend", "mock", "--policy", "perfect", "--n_per_kind", "10", "--out", replay]) == 0
    rows = _rows(replay)
    manifest = json.load(open(str(tmp_path / "replay_self_manifest.json")))
    assert manifest["rows"] == len(rows) == 80 and manifest["with_reasoning"] == 40 and manifest["with_tool_calls"] == 20
    for row in rows:
        user, assistant = row["messages"]
        assert set(user) == set(assistant) == {"role", "content", "reasoning_content", "tool_calls"}
        if row["kind"] == "tool":
            assert isinstance(row["tools"], str) and 2 <= len(json.loads(row["tools"])) <= 5
            assert isinstance(assistant["tool_calls"], list) and len(assistant["tool_calls"]) == 1
            fn = assistant["tool_calls"][0]["function"]
            assert isinstance(fn["arguments"], str) and isinstance(json.loads(fn["arguments"]), dict)
        else:
            assert row["tools"] is None and assistant["tool_calls"] is None and assistant["content"]
        # a row made without reasoning says so, and a row made at the template's default keeps what the model wrote
        assert (row["reasoning_effort"] == "none") == (assistant["reasoning_content"] is None)

    run = str(tmp_path / "run")
    assert SP.main(["rollout", "--backend", "mock", "--policy", "ideal", "--level", "3", "--n", "40", "--samples", "1",
                    "--allow_seed_text", "--out", run]) == 0
    out = str(tmp_path / "data")
    assert SP.main(["assemble", run, "--replay", replay, "--out", out]) == 0
    sft = _rows(os.path.join(out, "sft_selfplay.jsonl"))
    tutoring = [r for r in sft if r["mode"] != "replay"]
    assert len(sft) - len(tutoring) == 80 and len(tutoring) >= 35
    assert {r["reasoning_effort"] for r in tutoring} == {"none"}
    assert all("tools" in r for r in sft)
    assert sum(1 for r in sft if r["tools"] is not None) == 20
    # one schema across the file: Halo refuses to mix rows whose message fields differ
    assert {tuple(sorted(m)) for r in sft for m in r["messages"]} == {("content", "reasoning_content", "role", "tool_calls")}
    groups = _rows(os.path.join(out, "groups_selfplay.jsonl"))
    assert all(g["reasoning_effort"] == "none" for g in groups)
