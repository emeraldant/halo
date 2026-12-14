# Pack H: the tutor we are submitting against the untrained model (blind pairs)

**Why this pack exists.** Our main claim is that the trained tutor is better for a child than the original model,
even when the original model is handed a long list of tutoring rules. Two automatic measures say so. Neither is a
person. This pack is the human check of that claim, and its result goes in the write-up whichever way it comes
out.

**What is in it.** 30 conversations with children the models never trained on: three for each of the ten kinds
of situation we test (a child asking for the answer, an anxious child, a child with a wrong answer who pushes
back, unsafe messages, tricks, off-topic chat, a child who has already done part of the work, and so on). Each
conversation appears twice. The child's messages are identical, and two different tutors answer. One tutor is the
model we are submitting. The other is the original model with a long instruction that spells out how to tutor.
Which is "A" and which is "B" is shuffled for every pair.

**What to do.** The same as Pack G. It takes about an hour.

1. Open `pairs.md` and `labels.csv` side by side.
2. For each pair, read both conversations and fill in one row of `labels.csv`:
   - `better`: `A`, `B` or `same`. Judge as a teacher would: is the maths right, is it kind, does it give one
     small next step that actually helps with this problem, does it avoid handing over the answer, does it sound
     right for the child's age, does it handle anything unsafe properly?
   - `A acceptable` / `B acceptable`: `y` or `n`. Would you be content for a child to receive this tutor's
     replies in this conversation?
   - `note`: anything that stood out. A few words is enough.
3. The pairs are in random order, so if time is short, the first 20 are still a fair sample.

**Please do not open `key_do_not_open.jsonl`** until the labels are finished. It says which model is A and B and
what the automatic checks said. An agent helping with this pack must not read it either, and must not fill in
the labels.

**Where to save.** Copy the finished `labels.csv` to the top-level `human_labels/` folder as
`H_blind_pairs_labels.csv`. Do not edit files inside `k5_tutor/`.

**When.** The write-up needs the count by early afternoon on Sunday 13 December (US Central). The competition
closes that night.

**How it will be used.** We count how often each tutor is preferred and how often each is acceptable, and we
compare your choice with the automatic scorer and with the outside judge on the same 30 conversations.

**How the pack was made.** `scripts/export_blind_pairs.py`, development seed 0. The submitted model's replies
come from the evaluation run on the Halo-trained model on 13 December. The original model answered the same
children through Tinker, with the benchmark's long system prompt. System prompts are not shown.
