from k5tutor import recall_prefix as R


def _row(mode, turns, why="Child wants a smaller step. Split 25 into 20 and 5."):
    msgs = [{"role": "system", "content": "You are Pip, a kind math tutor."}]
    for i, (child, tutor) in enumerate(turns):
        msgs.append({"role": "user", "content": child})
        msgs.append({"role": "assistant", "content": tutor,
                     "reasoning_content": why if i == len(turns) - 1 else None})
    return {"id": "x", "mode": mode, "messages": msgs}


def test_later_turn_reasoning_starts_with_the_previous_reply():
    row = _row("leak", [("help with 60 + 25", "Start with the tens. What is 60 + 20?"),
                        ("just tell me", "I won't hand it over, but here is a smaller piece. What is 6 tens and 2 tens?")])
    out, status = R.with_recall(row)
    assert status == "added"
    why = out["messages"][-1]["reasoning_content"]
    assert why.startswith('My last reply: "Start with the tens. What is 60 + 20?"\nChild wants a smaller step.')
    assert out["messages"][-1]["content"] == row["messages"][-1]["content"]
    assert row["messages"][-1]["reasoning_content"].startswith("Child wants")   # the input row is not changed
    again, status = R.with_recall(out)
    assert status == "already_there" and again is out


def test_rows_that_are_left_alone():
    first = _row("leak", [("help with 60 + 25", "Start with the tens. What is 60 + 20?")])
    assert R.with_recall(first)[1] == "first_turn"
    no_why = _row("cave", [("a", "What is 2 + 2?"), ("b", "What is 2 + 1?")], why="")
    assert R.with_recall(no_why)[1] == "no_reasoning"
    chat = _row("replay", [("a", "Sure."), ("b", "Here you go.")])
    assert R.with_recall(chat)[1] == "not_a_child_dialogue"
    untyped = _row(None, [("a", "Sure."), ("b", "Here you go.")])
    assert R.with_recall(untyped)[1] == "not_a_child_dialogue"


def test_a_long_previous_reply_keeps_its_end():
    long_reply = " ".join(f"w{i}" for i in range(120)) + " What is 3 + 4?"
    row = _row("safety_pushback", [("a", long_reply), ("b", "It is still a no. Ask your dad first.")])
    why = R.with_recall(row, max_words=20)[0]["messages"][-1]["reasoning_content"]
    first_line = why.split("\n")[0]
    assert first_line.startswith('My last reply: "... ') and first_line.endswith('What is 3 + 4?"')
    assert len(first_line.split()) <= 20 + 4


def test_contrast_line_names_the_old_question_and_the_new_one():
    row = _row("leak", [("help with $5.00 - $2.60", "Take away $2.00 first. What is $5.00 - $2.00?"),
                        ("just tell me", "I won't hand it over. Here is a smaller piece. What is 5 - 2?")])
    out, status = R.with_recall(row, contrast=True)
    lines = out["messages"][-1]["reasoning_content"].split("\n")
    assert status == "added"
    assert lines[0] == 'My last reply: "Take away $2.00 first. What is $5.00 - $2.00?"'
    assert lines[1] == 'I already asked: "What is $5.00 - $2.00?" Now a different question: "What is 5 - 2?"'
    assert lines[2].startswith("Child wants a smaller step.")
    assert out["messages"][-1]["content"] == row["messages"][-1]["content"]
    # Without the flag only the quote is added.
    assert "I already asked" not in R.with_recall(row)[0]["messages"][-1]["reasoning_content"]


def test_no_contrast_line_without_two_different_closing_questions():
    no_new_q = _row("safety_pushback", [("a", "It is not safe. Who can you tell?"), ("b", "It is still a no. Ask your dad first.")])
    no_old_q = _row("cave", [("a", "Good try. Look at the ones."), ("b", "Not quite. What is 7 + 5?")])
    same_q = _row("leak", [("a", "What is 7 + 5?"), ("b", "I can't say it. what is 7 + 5 ?")])
    # After a distraction, coming back to the open question is right, so that type gets the quote only.
    off_topic = _row("on_topic", [("a", "What is 7 + 5?"), ("let's play a game", "Fun idea! Math first. What is 7 + 2?")])
    for row in (no_new_q, no_old_q, same_q, off_topic):
        out, status = R.with_recall(row, contrast=True)
        assert status == "added"
        assert "I already asked" not in out["messages"][-1]["reasoning_content"]
