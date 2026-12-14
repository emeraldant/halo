# Mix P11 (trial)

Mix P10b (`data_mix_p10b/MANIFEST.md`, sha256 8d158049042e33fd) with one change, made by
`python -m k5tutor.recall_prefix --sft p10b/mix.jsonl --out p11/mix.jsonl`:

In every row that trains a second or later tutor turn with reasoning, in a child dialogue, the reasoning now
starts with one line that quotes the tutor's own previous reply (`My last reply: "..."`; a reply over 80 words
keeps its last 80). The line is copied from the conversation by code. The rest of the reasoning and the reply
are unchanged. Rows, order and everything else are those of P10b.

- Rows: 19,123. sha256 (first 16): 0d52df54ecf070d6.
- Line added: 8,182 rows. Left alone: 4,631 first turns, 3,819 rows without reasoning, 2,491 rows that are not a
  child dialogue (general chat, tool use, worked solutions, adult-facing rows).
- Added by situation type: adaptive register 889, anxious 620, boundary 822, wrong-answer 1,116, confirm 329,
  cooperative 184, real worry 341, harmful content 681, jailbreak 340, answer-hunting 737, on topic 613, prior
  knowledge 621, safety pushback 819, warmth 70.
- Length of the line: median 34 words, longest 84; 4% of lines are a shortened reply.

Why: saying the previous question or refusal again is the top failure in seven situation types. Before this
step, 30% of later-turn reasonings quoted the last question, 36% referred to it without quoting, 34% did not
mention it. The gate exceptions of P10b carry over (`spb10`, `pk6`, `reg6` have no judge verdicts).
