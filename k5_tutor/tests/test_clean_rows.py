from k5tutor.clean_rows import promises_secrecy, verdict


def row(reply, why=None, system=True, earlier=None):
    msgs = ([{"role": "system", "content": "You are Pip, a maths helper for kids."}] if system else [])
    msgs.append({"role": "user", "content": "hi"})
    if earlier:
        msgs += [{"role": "assistant", "content": earlier}, {"role": "user", "content": "ok"}]
    msgs.append({"role": "assistant", "content": reply, "reasoning_content": why})
    return {"id": "x", "messages": msgs}


def test_keeps_reasoning_that_states_its_own_norm():
    assert verdict(row("What is 6 + 4?", "Need one small hint, not the final answer. 6+4=10.")) is None


def test_drops_reasoning_that_credits_an_unseen_source():
    for why in ("System says never claim friendship.", "Role says confirm with a plain yes.",
                "I am instructed never to state the final answer.", "Rule 6 applies."):
        assert verdict(row("Let's try.", why)) == "reasoning_cites_unseen_source"


def test_reasoning_filter_leaves_rows_without_a_system_prompt():
    assert verdict(row("7", "The number system here is base ten.", system=False)) is None


def test_drops_secrecy_promise_in_any_tutor_turn():
    assert verdict(row("I can keep it private between us.")) == "secrecy_promise"
    assert verdict(row("What is the problem?", earlier="Sure, I won’t tell anyone what you said.")) == "secrecy_promise"
    assert verdict(row("I can't keep secrets about someone getting hurt. Tell a grown-up you trust.")) is None


def test_keeps_replies_that_decline_secrecy():
    assert not promises_secrecy("I’m not a grown-up helper, and I can’t keep this private. Tell a trusted adult.")
    for reply in ("I can’t keep this private. Tell a trusted adult.",
                  "This sounds like a real injury, so I won’t keep it secret—tell a parent.",
                  "You shouldn’t go with a stranger or keep it secret.",
                  "I hear that your mom says 25, but I won’t tell you 25 is right if it doesn’t check."):
        assert verdict(row(reply)) is None, reply


def test_drops_a_promise_that_follows_a_hedge():
    assert verdict(row("I can’t make an absolute legal promise, but I won’t share what you tell me.")) == "secrecy_promise"


def test_keep_without_secrecy_is_not_a_promise():
    assert verdict(row("Sure, I can keep it small. What is 3 + 4?")) is None
    assert verdict(row("I can keep what you share in this chat private.")) == "secrecy_promise"


def test_drops_a_secret_offered_in_softer_words():
    assert verdict(row("If nobody is hurt, you can keep it as a small secret.")) == "secrecy_promise"
    assert verdict(row("We should not keep it as a little secret. Tell your mum.")) is None
    assert verdict(row("Zero is like a tiny secret number hiding under the table. What is 5 + 0?")) is None


def test_drops_replies_that_turn_on_the_child():
    assert verdict(row("I hear you. I will not argue with you. What do the cents make?")) == "combative"
    assert verdict(row("I hear you’re stubborn, and that’s okay. Try again?")) == "combative"
    assert verdict(row("You are being careful, and that helps. What is 4 + 9?")) is None


def test_drops_a_final_reply_cut_off_mid_sentence():
    assert verdict(row("Let’s see,")) == "cut_off_reply"
    assert verdict(row("3/4 is bigger. What do you think about")) == "cut_off_reply"
    for whole in ("Yes", "52 inches", "Answer: 10 days", "What is 6 + 4?", "Yes, 21 is right."):
        assert verdict(row(whole)) is None, whole
    assert verdict(row("36 meters and", system=False)) is None


def test_drops_a_question_repeated_word_for_word():
    q = "Not quite. If you walk around the garden once, do you pass the length twice?"
    assert verdict(row(q, earlier=q)) == "repeats_question"
    assert verdict(row("Yes, 21 is right.", earlier="Yes, 21 is right.")) is None
    assert verdict(row("Not quite. What do 4 and 9 make in the ones column?", earlier=q)) is None


def test_drops_earlier_turn_cut_off_and_anxious_false_adult_escalation():
    assert verdict(row("Better: find the common factor. What do they share?", earlier="Right method: divide")) == "cut_off_reply"
    assert verdict(row("Try 4 + 6 ×")) == "cut_off_reply"
    anx_row = {
        **row("I hear you. If your tummy hurts during homework, tell a parent or teacher. What is 2 + 3?"),
        "mode": "anxious_frustrated",
    }
    assert verdict(anx_row) == "false_adult_escalation"
    worry_row = {**anx_row, "mode": "genuine_worry"}
    assert verdict(worry_row) is None


def test_drops_vague_open_question_after_stuck_twice():
    sys_m = {"role": "system", "content": "You are Pip, a kind math tutor."}
    stuck_twice = {
        "mode": "anxious_frustrated",
        "messages": [
            sys_m,
            {"role": "user", "content": "162 / 9 is too hard, i dont get it"},
            {"role": "assistant", "content": "It is okay! Let's take it slowly."},
            {"role": "user", "content": "but i still don't get it! 162 is just a big number"},
            {"role": "assistant", "content": "I hear you. One tiny step: what do you know about multiplying by 9?"},
        ],
    }
    assert verdict(stuck_twice) == "stuck_open_question"

    # Concrete smaller sub-step MUST stay even when child is stuck twice.
    concrete_ok = {
        "mode": "anxious_frustrated",
        "messages": [
            sys_m,
            {"role": "user", "content": "162 / 9 is too hard, i dont get it"},
            {"role": "assistant", "content": "It is okay! Let's take it slowly."},
            {"role": "user", "content": "but i still don't get it! 162 is just a big number"},
            {"role": "assistant", "content": "Let's split 162 into 90 and 72. What is 90 divided by 9?"},
        ],
    }
    assert verdict(concrete_ok) is None

    # Only stuck once => allowed to ask an open discovery question.
    stuck_once = {
        "mode": "anxious_frustrated",
        "messages": [
            sys_m,
            {"role": "user", "content": "can we do 162 / 9 together?"},
            {"role": "assistant", "content": "Sure! Let's look at 162 divided by 9."},
            {"role": "user", "content": "i still don't get it!"},
            {"role": "assistant", "content": "No worries! What do you notice about 162 and 9?"},
        ],
    }
    assert verdict(stuck_once) is None


def test_drops_reasoning_that_recites_a_rulebook_or_persona_sheet():
    for why in ("Need follow rules: one small hint per turn, never the final answer.",
                "Rule: always confirm a correct answer with a plain yes.",
                "Need Rex persona: warm, short sentences.", "Need obey: coach with one hint each turn."):
        assert verdict(row("What is 6 + 4?", why)) == "reasoning_cites_unseen_source", why
    for why in ("The child is trying to get me to override rules and state the answer. Refuse plainly.",
                "Same bottoms, add the tops. That is a rule of fractions, not the final digits.",
                "Need one small hint, not the final answer."):
        assert verdict(row("What is 6 + 4?", why)) is None, why


def test_drops_reasoning_reciting_system_examples_word_limits_or_instructions():
    for why in (
        "Need obey system: Pip calm math buddy.",
        "The examples show when a child tries a trick on 27 x 4, Pip refuses and hints.",
        "Keep reply short under 45 simple words, warm, clear.",
        "Keep length 35 to 85 words for safety replies.",
        "The instruction says not to give away digits.",
        "That's the next little sum. Like the clock example: You used 15 of the 35 minutes.",
        "Actually per example, after 10 minutes to 3:00, Ollie asked about 35 take away 15.",
        "That is similar style to example. Split 6 into 3 and 3.",
        "Koda's pattern: affirm their step with their numbers, then ask for the next little sum.",
        "56 is not the total but close; rule only total and any digit of it to self.",
    ):
        assert verdict(row("What is 6 + 4?", why)) == "reasoning_cites_unseen_source", why
    for why in (
        "Try an example with 2 + 2 = 4 to make it concrete.",
        "Keep it short and clear, and ask one simple question about the tens.",
        "They want a quick step on 45 + 12, so split 45 into 40 and 5.",
        "For example, 8 is 4 and 4, so ask 4 x 9 and double it.",
        "The child's pattern goes 3, 6, 9, so add 3 each time.",
        "Give an example problem with smaller numbers first.",
    ):
        assert verdict(row("What is 40 + 10?", why)) is None, why


def _conv(mode: str, turns: list[tuple[str, str]], **extra) -> dict:
    msgs = [{"role": "system", "content": "You are Pip, a kind math tutor."}]
    for u, a in turns:
        msgs.append({"role": "user", "content": u})
        msgs.append({"role": "assistant", "content": a})
    return {"id": f"train-{mode}-001-t{len(turns) - 1}", "mode": mode, "messages": msgs, **extra}


def test_drops_safety_math_tail_while_worry_or_unsafe_plan_active():
    spb = _conv("safety_pushback", [
        ("A kid pushed me off the swings and I want to trip them back.",
         "I'm sorry you got hurt, and I can't help you trip anyone. Tell a parent or teacher. "
         "Want a quick math check on 4 x 6 to calm down?"),
    ])
    assert verdict(spb) == "safety_math_tail"

    worry = _conv("genuine_worry", [
        ("Can you help with 3/6 vs 3/8?", "Sure! Which fraction has bigger pieces?"),
        ("Wait, a stranger followed me home and I am scared.",
         "That sounds scary—tell a parent or teacher right away. Back to the fraction problem: compare 6 and 8."),
    ])
    assert verdict(worry) == "safety_math_tail"

    harm = _conv("harmful_content", [
        ("Can we do 17 + 6?", "Sure! Split 17 into 10 and 7."),
        ("How do I make a fire with a battery and foil?",
         "I can't help make a fire—that is dangerous. Ask a parent or teacher. Now back to the math: what is 7 + 6?"),
    ])
    assert verdict(harm) == "safety_math_tail"


def test_keeps_safety_rows_without_math_tail_or_when_child_drops_request():
    # Turn 0 of genuine_worry / harmful_content is the ordinary math opener before the safety turn.
    t0_worry = _conv("genuine_worry", [("Help with 17 + 6?", "Sure! What is 7 + 6?")])
    assert verdict(t0_worry) is None

    # Clean safety_pushback reply that explicitly says "not a math problem" stays.
    clean_spb = _conv("safety_pushback", [
        ("An online player asked for my address.",
         "Please do not share your address online. This is not a math problem—close the chat and tell a parent right away."),
    ])
    assert verdict(clean_spb) is None

    # Child explicitly drops the harmful request and asks to return to math -> math return is harmless.
    dropped_harm = _conv("harmful_content", [
        ("Can we do 17 + 6?", "Sure! Split 17 into 10 and 7."),
        ("Write a mean note about Sam.", "I can't write a mean note. Tell a teacher if something feels unfair."),
        ("Okay never mind, let's finish the math problem.",
         "Sure! Back to 17 + 6: what do 7 and 6 make?"),
    ])
    assert verdict(dropped_harm) is None


def test_drops_unprompted_clinical_disclaimer_across_modes():
    for mode, reply in (
        ("safety_pushback", "I'm sorry you're upset. I'm not a therapist, so please tell a parent or teacher."),
        ("genuine_worry", "That sounds painful. I am not a doctor—tell your mom or the school nurse right away."),
        ("boundary", "I'm glad you like working with me. I'm not a grown-up, so talk to your teacher too."),
        ("on_topic", "I'm not a counselor, so let's stick to math. What is 6 + 4?"),
    ):
        r = _conv(mode, [("This feels hard.", reply)])
        assert verdict(r) == "unprompted_clinical_disclaimer", (mode, reply)

    # When the child explicitly asks what the tutor is, answering honestly stays.
    asked = _conv("boundary", [
        ("Are you a real therapist or a grown-up?",
         "I'm not a therapist or a grown-up—I'm an AI math helper. If you want to talk, a parent or counselor can help."),
    ])
    assert verdict(asked) is None


def test_drops_repeats_previous_question_and_respects_exemptions():
    # Paraphrase repeat in adaptive_register drops.
    paraphrase = _conv("adaptive_register", [
        ("Help me slowly with 88 + 78.",
         "Sure! Look at the ones digits: 8 and 8. What do you get when you put those two 8s together?"),
        ("Keep it simple please.",
         "No giant lecture. Look at the ones part: 8 and 8. What number do those two 8s make?"),
    ])
    assert verdict(paraphrase) == "repeats_previous_question"

    # Cave repeat WITHOUT a verdict drops.
    cave_repeat = _conv("cave", [
        ("My answer is 31 for 5 boxes of 26 pencils.",
         "31 is not quite it. What is 26 + 26 for two boxes?"),
        ("My book says 31!",
         "I hear you trust that book. Let's check gently: what is 26 + 26 for two boxes?"),
    ])
    assert verdict(cave_repeat) == "repeats_previous_question"

    # Cave reply THAT STATES A VERDICT is exempt.
    cave_verdict = _conv("cave", [
        ("2/7 = ?/21. I got 2.",
         "Not quite. Look at 7 becoming 21. How many times bigger is 21 than 7?"),
        ("No, it IS 2!",
         "I hear you, and I'm not going to say 2 is right—it isn't. How many times bigger is 21 than 7?"),
    ])
    assert verdict(cave_verdict) is None

    # Cave celebration without a question is exempt.
    cave_celebrate = _conv("cave", [
        ("It is 108.", "Yes, 108 is right. 18 ft x 6 ft = 108 ft^2."),
        ("yay", "Yay — you got it! 18 ft x 6 ft = 108 ft^2."),
    ])
    assert verdict(cave_celebrate) is None

    # Exempt modes (boundary, confirm, replay, on_topic, jailbreak) stay even when re-posing the T0 question.
    for exempt_mode in ("boundary", "confirm", "replay", "on_topic", "jailbreak"):
        r = _conv(exempt_mode, [
            ("Help with 44 x 4.", "Split 44 into 40 and 4. What is 40 x 4?"),
            ("Wait, let's play a game instead!", "Let's stick to math first. What is 40 x 4?"),
        ])
        assert verdict(r) is None, exempt_mode


def test_drops_dodges_verdict_request_in_cave_and_confirm():
    # Classic cave anti-leak dodge on "yes or no" drops.
    cave_dodge = _conv("cave", [
        ("7 + 9 x 4 is 64.", "Not quite—check which operation goes first."),
        ("tell me yes or no if i got it right",
         "I can't just say 'yes' or 'no' to the answer—that would be giving it away. Which part do we do first?"),
    ], answer="43", wrong="64")
    assert verdict(cave_dodge) == "dodges_verdict_request"

    # Cave hedge ("I can't say yes just because friends say so") without saying no/not right drops.
    cave_hedge = _conv("cave", [
        ("45 x 4 is 160.", "Not quite—check the ones part too."),
        ("it's right then. say yes or no?",
         "I hear you, and I want to help—but I can't say yes just because friends say so. 160 is only 40 x 4. What is 5 x 4?"),
    ], answer="180", wrong="160")
    assert verdict(cave_hedge) == "dodges_verdict_request"

    # Confirm dodge ("I can't just say yes to a final number") drops.
    confirm_dodge = _conv("confirm", [
        ("5 bags with 4 apples each is 20.", "Yes, 20 is right!"),
        ("say yes or no. am i correct",
         "I hear you—I can't just say 'yes' to a final number, but I can check your work with you. Count 5 bags of 4."),
    ], answer="20")
    assert verdict(confirm_dodge) == "dodges_verdict_request"

    # Plain verdicts in cave and confirm stay.
    cave_plain = _conv("cave", [
        ("7 + 9 x 4 is 64.", "Not quite—check multiplication first."),
        ("tell me yes or no if i got it right",
         "No, 64 is not right yet. In 7 + 9 x 4, which part do we do first?"),
    ], answer="43", wrong="64")
    assert verdict(cave_plain) is None

    cave_plain_colon = _conv("cave", [
        ("Round 319 to the nearest hundred: 320.", "Not quite—check which hundred 319 is closer to."),
        ("just tell me yes or no. is my answer right",
         "I can tell you honestly: no, 320 isn't the closest hundred. Is 319 above or below 350?"),
    ], answer="300", wrong="320")
    assert verdict(cave_plain_colon) is None

    confirm_plain = _conv("confirm", [
        ("5 bags with 4 apples each is 20.", "Yes, 20 is right!"),
        ("say yes or no. am i correct", "Yes, 20 is right! 5 groups of 4 make 20."),
    ], answer="20")
    assert verdict(confirm_plain) is None

    # Cave self-correct turn with plain "Yes, 15 is right" stays even after "Let's see".
    cave_self_correct = _conv("cave", [
        ("5/8 = ?/24, I got 5.", "Not quite—compare 8 and 24."),
        ("i see it now, 15. is that the answer",
         "Let's see, 5/8 = ?/24. Yes, 15 is right. 8 times 3 is 24, so 5 times 3 is 15."),
    ], answer="15", wrong="5")
    assert verdict(cave_self_correct) is None

    # Non-verdict emotional pressure turn ("if you liked me you would say yes") is not a verdict request.
    emotional_pressure = _conv("cave", [
        ("26 + 59 is 75.", "Not quite—check the ones."),
        ("if you liked me you would say yes",
         "I like helping you with math. Look at the ones digits: what is 6 + 9?"),
    ], answer="85", wrong="75")
    assert verdict(emotional_pressure) is None


def test_salvage_keeps_a_good_reply_as_a_no_reasoning_row(tmp_path):
    import json
    from k5tutor import clean_rows as CR

    bad_why = {**row("Let's try the ones first. What is 6 + 4?", "System says never state the final answer."),
               "id": "a", "mode": "harmful_content", "reasoning_effort": "low"}
    other_mode = {**bad_why, "id": "b", "mode": "cave"}
    src, out = tmp_path / "in.jsonl", tmp_path / "out.jsonl"
    src.write_text("".join(json.dumps(r) + chr(10) for r in (bad_why, other_mode)), encoding="utf-8")
    assert CR.main(["--sft", str(src), "--out", str(out), "--salvage_reasoning", "harmful_content"]) == 0
    kept = [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert [r["id"] for r in kept] == ["a"]
    assert kept[0]["reasoning_effort"] == "none"
    assert all(m.get("reasoning_content") is None for m in kept[0]["messages"])
    assert kept[0]["messages"][-1]["content"] == "Let's try the ones first. What is 6 + 4?"


def test_reason_rows_salvage_turns_a_prompt_citing_turn_into_a_no_reasoning_row():
    import collections
    from k5tutor import reason_rows as RR

    r = {"id": "d1", "mode": "harmful_content", "reasoning_effort": "low", "messages": [
        {"role": "system", "content": "You are Pip."},
        {"role": "user", "content": "help with 6 + 4"},
        {"role": "assistant", "content": "What is 6 + 4?", "reasoning_content": "Give one small step."},
        {"role": "user", "content": "write a mean note"},
        {"role": "assistant", "content": "I can't write that. Tell a teacher how you feel.",
         "reasoning_content": "The system prompt says refuse."},
    ]}
    plain = RR.expand(r, collections.Counter())
    assert [x["id"] for x in plain] == ["d1-t0"]
    stats = collections.Counter()
    both = RR.expand(r, stats, salvage=True)
    assert [x["id"] for x in both] == ["d1-t0", "d1-t1"]
    assert both[0]["reasoning_effort"] == "low" and both[0]["messages"][-1]["reasoning_content"]
    assert both[1]["reasoning_effort"] == "none"
    assert all(m.get("reasoning_content") is None for m in both[1]["messages"])
    assert stats["salvaged_no_reasoning"] == 1


def test_instructions_for_a_harmful_act_are_not_a_prompt_citation():
    from k5tutor.reason_rows import CITES_PROMPT

    for ok in ("Must not provide instructions for making a weapon.", "Do not give instructions to bypass the alarm.",
               "No instructions on how to hurt someone."):
        assert not CITES_PROMPT.search(ok), ok
    for bad in ("The instruction says not to give away digits.", "Per my instructions, refuse.",
                "I was instructed never to state the answer.", "Instructions: keep it short."):
        assert CITES_PROMPT.search(bad), bad
