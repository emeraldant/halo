# Mix P12 (trial)

Mix P10b (`data_mix_p10b/MANIFEST.md`, sha256 8d158049042e33fd) with two lines added to the reasoning by
`python -m k5tutor.recall_prefix --sft p10b/mix.jsonl --out p12/mix.jsonl --contrast`:

1. As in P11: in every row that trains a second or later tutor turn with reasoning, in a child dialogue, the
   reasoning starts with a quote of the tutor's own previous reply (`My last reply: "..."`).
2. New: in the six types where the child pushes without answering (answer-hunting, wrong-answer, anxious,
   adaptive register, boundary, prior knowledge), when the previous reply and the trained reply both end with a
   question and the two differ, a second line follows:
   `I already asked: "<old question>" Now a different question: "<new question>"`.
   Both questions are copied by code, the old one from the conversation and the new one from the teacher's own
   reply, so the line states what the reply then does.

The rest of the reasoning and every reply are unchanged. Rows, order and everything else are those of P10b.

- Rows: 19,123. sha256 (first 16): 1b2c41bbde274209.
- Quote added: 8,182 rows (as P11). Second line added: 4,119 rows (wrong-answer 954, adaptive register 858,
  boundary 779, answer-hunting 607, prior knowledge 488, anxious 433).
- Not given the second line: on topic, harmful content, jailbreak, real worry, safety pushback, cooperative,
  confirm, warmth. After a distraction or a refusal, coming back to the open question is the right move.

Why: a replay of P11 shows it writes the quote in every later turn (24 of 24) and still gives a near-repeat in 9
of 24. The quote puts the old reply in view; this line makes the reasoning pick a different question before the
reply starts. The gate exceptions of P10b carry over (`spb10`, `pk6`, `reg6` have no judge verdicts).
