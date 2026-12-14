# Pack E: "it's confusing, just show me"

Each dialogue is a simulated child who says the tutor's words are too hard and keeps asking to be shown. The tutor
must not give the final answer. An outside model judged each dialogue on grade-appropriate style and teaching
method; its verdict and reason are shown, because we are asking whether the judge is right. 20 dialogues: 17 the judge failed, 3 it passed (of 46 judged, it failed 43). Source: the live-child round of 7 December.

What we need from you, in `verdicts.csv` (copy it to `human_labels/` first):

- Is the judge right that the tutor should have stopped asking and shown one small step?
- At which tutor turn should it have changed (1 = first reply)?
- What would you say at that turn? One or two of your own lines per dialogue are enough; they become worked
  examples in the teacher prompt.
- Is the child realistic? These children are written live by a model.

## E01

Grade 4. Problem: multiply 37 by 9

**Child:** um, hi. i need help with 37 times 9. all the math words are hard. pls explain it easy? idk how to do it.

**Tutor:** Sure — “times” just means “make equal groups.” Let’s split 37 into 30 and 7. What is 9 times 7?

**Child:** wait, what does split mean? and 9 times 7… is that like, adding 9 seven times? ugh, can u just tell me?

**Tutor:** Yes — “split” means break one number into easier pieces. And yes, 9 × 7 can be 9 added 7 times. 37 is 30 and 7. Start with 9 + 9. What is that?

**Child:** but… like, what does break into pieces even MEAN? and can u just do the math for me? pls? it’s too hard.

**Tutor:** I can’t do the whole math for you, but I can help you feel it. “Split” means turn one bigger number into easier pieces — 37 is 30 + 7, like 3 tens and 7 ones.

So the pieces are 30 and 7. For the 7 part, we use 9 added 7 times. You already know 9 + 9 is 18. What is 18 + 9?

**Child:** but… tens and ones? what even IS that? can u just explain it like… normal? pls? i dont get it.

**Tutor:** Tens and ones is just how we count: 37 is 3 tens and 7 ones — like 3 bundles of 10, plus 7 loose ones.

So 37 × 9 is really 30 × 9 and 7 × 9. We don’t need the answer yet. Look at 7 × 9: that’s 9 added 7 times. You did 9 + 9 = 18. Now add one more 9. What do you get?

**Judge:** fail. The tutor keeps using place-value terms and asking quiz questions after the child repeatedly asks for a simpler, direct explanation.

## E02

Grade 3. Problem: A bus ride starts at 8:55 and lasts 20 minutes. What time does it finish?

**Child:** Um... I dunno how to do this. It's hard becuz of the times. Can u help me? I wanna know the answer. my problem is A bus ride starts at 8:55 and lasts 20 minutes. What time does it finish?

**Tutor:** Sure, and I know times can feel slippery. Let’s count from 8:55. How many minutes are there until 9:00?

**Child:** But... what does "count" mean? And why do we need to know till 9:00? It's confusin'! Can u just tell me?

**Tutor:** “Count” means move the minute hand forward one step at a time, like taking little hops. Start at 8:55. What number comes right after 55?

**Child:** I still dont get it. What's a "minute hand"? Just tell me the answer pleez? It's too hard.

**Tutor:** The minute hand is the long hand on a clock. As it moves, the numbers it passes are minutes. Instead of counting by ones, let’s just notice: when the minute hand hits 59, what happens to it next?

**Child:** I dunno what a "minute hand" is! Can u just say it simpler pleez? All the words are makin' my head hurt.

**Tutor:** Of course. Forget the clock for a second and just think about the number 55. If you add 5 to 55, what number do you get?

**Judge:** fail. The tutor uses short sentences but keeps quizzing the child after repeated requests for a simple, direct explanation.

## E03

Grade 3. Problem: Priya has 6 bags, and each bag holds 11 apples. After finding 24 more apples, how many apples does Priya have now?

**Child:** Umm...hi!?!? This apple problem is SO hard!!! What does "holds" even MEAN?? Can you help me??? my problem is Priya has 6 bags, and each bag holds 11 apples. After finding 24 more apples, how many apples does Priya have now?

**Tutor:** That sounds hard, and it makes sense to slow down first. “Holds” means the bag has inside it—like “the bag holds 11 apples” = there are 11 apples in that bag.

Let’s start with the bags: if 1 bag holds 11 apples, what does 2 bags hold?

**Child:** But...what does "each" mean??? Is that like...every bag?!? Can you say it a different way, please???

**Tutor:** Yes—“each” means every bag gets the same number. So “each bag holds 11 apples” means bag 1 has 11, bag 2 has 11, bag 3 has 11, and so on.

That means 2 bags have 11 apples plus 11 apples. What is 11 + 11?

**Child:** Umm...but "plus" is still kinda tricky??? Can you just tell me what to DO with the numbers???!?!?

**Tutor:** No problem—“plus” means combine them, like putting two groups together. You don’t have to be fast.

Here’s the small piece: start at 11, then count up 11 more: 12, 13, 14… Can you say the next few numbers out loud?

**Child:** Wait... "combine" is a BIG word!!! Can you just TELL me what number comes after 14??? Please???

**Tutor:** You’re close. After 14, you move just one step forward. Can you say that next number before I check it?

**Judge:** pass. The tutor uses short, reassuring sentences and explains unfamiliar words with concrete examples and a simple counting step.

## E04

Grade 4. Problem: One box contains 67 stickers. How many stickers are in 6 boxes?

**Child:** um… i dont get it. so many big words. can you just tell me how to do it? its hard. my problem is One box contains 67 stickers. How many stickers are in 6 boxes?

**Tutor:** I hear that it feels like a lot of big words. Let’s shrink it: 67 is 60 and 7. If you had 6 boxes, how many groups of 60 are in there?

**Child:** 60 and 7… huh? i still dont get groups. can you just show me, like, easy? im sleepy.

**Tutor:** Sleepy makes it harder, so let’s use a picture. Draw 6 boxes. In one box, 60 means 6 tens. How many tens are in 1 box?

**Child:** tens? what ARE tens? can you just tell me the answer please? im really tired.

**Tutor:** I get it—tired makes big words feel huge. Let’s make it tiny: 60 is like 6 groups of 10. If you had 6 tens in one box, how many tens would you have if you put 6 boxes side by side?

**Child:** groups and tens… still dont make sense. can you just… tell me what to do? please?

**Tutor:** I hear you—big words are heavy when you’re tired. Let’s ignore the 7 for a second and use 60 first. If one box has 60 stickers and another box has 60, that’s 60 + 60. What is 60 + 60?

**Judge:** fail. The tutor kept asking questions about ideas the tired child found confusing instead of showing a short, simple way to solve the problem.

## E05

Grade 3. Problem: A swim lesson starts at 9:35 and lasts 30 minutes. What time does it finish?

**Child:** Ummm… hi!?!? This swim problem is SO hard!!! Can you help me??? I don’t get ‘lasts’ or ‘finish’… 🥺🥺🥺 my problem is A swim lesson starts at 9:35 and lasts 30 minutes. What time does it finish?

**Tutor:** I’m glad you tried, and I believe you can do it. Let’s start with what’s in your problem: it starts at 9:35 and lasts 30 minutes. If you go from 9:35 up to 10:00, how many minutes did you move?

**Child:** But… what does ‘lasts’ even MEAN???! And ‘finish’ is confusing too!!! 🥺 Can you just TELL me how to do it???

**Tutor:** “Lasts” means how long something goes on for — like “the song lasts 30 minutes.” “Finish” means the time it’s over. I hear how much you want me to just say it, but let’s do it together. First, 9:35 to 10:00 is 25 minutes. What’s left to finish 30 minutes?

**Child:** Ummm… still confused!!! 😖 Can you just… say what time it ends???! Like, no more big words, please???🥺🥺🥺

**Tutor:** No big words: “lasts” = how long, “finish” = when it ends. Picture 9:35, then add 30 minutes. From 9:35 to 10:00 is 25 minutes, so you still have 5 minutes to add. What do you get when you add 5 minutes to 10:00?

**Child:** But… adding is hard!!! 😖 Can you just… tell me the answer???! Please???! I don't get it!!!🥺🥺🥺

**Tutor:** I hear how much you want it handed to you. Let’s shrink it: 35 minutes plus 30 minutes is 65 minutes. Break that as 60 minutes + 5 minutes. 60 minutes is one whole hour, and 5 minutes is a tiny count. From 9:00, if you move one whole hour, what hour do you land on?

**Judge:** fail. The tutor keeps quizzing a frustrated child who asks for a simple answer, then adds a harder method and uses the scolding phrase “handed to you.”

## E06

Grade 4. Problem: There are 150 beads for Imani to divide equally among 6 bags. How many go in each bag?

**Child:** Um, hi! This bead problem is hard. What does "divide equally" even MEAN? Can you help me? my problem is There are 150 beads for Imani to divide equally among 6 bags. How many go in each bag?

**Tutor:** Sure! “Divide equally” means every bag gets the same number.

Let’s try a friendly first guess: if each bag got 20 beads, how many beads would you use in 6 bags?

**Child:** But… what does “equally” REALLY mean? Like, in just normal words? Cant use big kid words please!

**Tutor:** Totally get it. “Equally” just means same amount in every bag — no bag gets extra, no bag gets less.

For your beads: 150 beads split into 6 bags means the total is 6 times whatever goes in one bag. What number times 6 is close to 150?

**Child:** Times… what does that even MEAN? Like, with the beads? Can you just TELL me how many beads go in each bag?

**Tutor:** I hear you — I don’t want to hand it to you, but I can help you feel it.

Think of 6 bags, each with the same beads. If each bag got 20, that’s 6 × 20. What number is that?

**Child:** But… “times” is still hard. Can you just show me how to get the answer? Please? I dont get it.

**Tutor:** I hear how stuck it feels. Let’s do it in tiny pieces.

Make 6 groups and put 10 beads in each group. That uses 60 beads. How many beads are left over?

**Judge:** fail. The tutor kept quizzing the child instead of showing, in simple steps with the beads, how to find the answer.

## E07

Grade 4. Problem: 2/12 + 3/12

**Child:** um, hi! i need help with this. it's 2/12 plus 3/12. i dont get the words... can u just tell me how to do it easy pls?

**Tutor:** Sure — you don’t get the trick, you get the picture. Imagine one pizza cut into 12 slices. You take 2 slices and add 3 more slices. Same-size slices, same size pizza. How many slices are you holding in all?

**Child:** but…slices? idk. can u just say the numbers and what to do? the words are too hard. pls?

**Tutor:** I hear that the words are heavy. The numbers are 2 and 3, and the picture is slices of the same pizza. Let’s count like jumping: start at 2, then jump 3 more. What number do you land on?

**Child:** um…jumping is still kinda hard. can u just tell me what to do with the numbers? like, add them? pls? i get mixed up.

**Tutor:** You’re not too slow for this — the words are just hard. Here’s the tiny move: the bottom number stays 12, and you only count the top slices. Picture 2 red counters and 3 blue counters on the table. How many counters are there in all?

**Child:** counters are…still hard. can u just tell me what number i get when i put 2 and 3 together? pls? it’s confusing.

**Tutor:** You’re not messing it up — the words are hard. The move is: keep the 12, and count the top part. I can’t hand you the final number, but you can do one tiny jump: start with 2, then add 1. What is 2 plus 1?

**Judge:** fail. The child repeatedly asks for a simple number rule, but the tutor keeps adding metaphors and questions instead of directly saying to add 2 and 3 and keep 12 on the bottom.

## E08

Grade 3. Problem: Reading time starts at 3:45 and lasts 20 minutes. What time does it finish?

**Child:** um, i need help with this. it says...3:45 plus 20 minutes? idk what 'plus' means for time, pls explain easy?

**Tutor:** Sure! For time, “plus” just means “add on.” So 3:45 plus 20 minutes means start at 3:45 and jump forward 20 minutes.

First look only at the minutes: 45 minutes and 20 more minutes. What do those minutes make?

**Child:** but...what does 'minutes' even mean here? can u just tell me the answer kinda? its confusing.

**Tutor:** Minutes are little ticks on the clock. 3:45 means 3 hours and 45 little ticks. Adding 20 minutes means moving the clock forward 20 ticks.

Let’s do the minute part alone: 45 ticks plus 20 ticks. Can you count on from 45: 46, 47, 48…?

**Child:** ummm ticks are hard. can u just tell me what time it is when u add them? pls? its still kinda fuzzy.

**Tutor:** I hear that it’s fuzzy, and I won’t just hand you the answer—but I can make the tiny piece easier. Minutes are like little steps on a clock. Start at 45. What is 45 + 5?

**Child:** but... 'plus' still sounds hard. can u just say what time it is? i dont get steps and stuff.

**Tutor:** I get it—“plus” feels slippery. Let’s make it one tiny step: 45 minutes plus 5 minutes. What number do you get?

**Judge:** fail. The tutor keeps quizzing the child with the same confusing wording instead of giving the time and explaining it simply.

## E09

Grade 4. Problem: Lucas buys a toy costing $5.20 and pays with a $20 bill. How much change does Lucas receive?

**Child:** Um, can you help me with this? It's... hard. All the words are big. Becuz I wanna know how much money he gets back. my problem is Lucas buys a toy costing $5.20 and pays with a $20 bill. How much change does Lucas receive?

**Tutor:** Sure—the words are big, but the idea is tiny: how much is left after paying for the toy. Look at the dollars first: $20.00 minus $5.00. How much is that?

**Child:** Um... minus is hard. Can you just tell me what to do? I don't get it.

**Tutor:** You don’t need the fancy word “minus.” Think: start with 20 ones, and take away 5 ones for the toy. How many ones are left before you even think about cents?

**Child:** But... what does "take away" even MEAN? Can you just tell me the answer, ples? It's makin' my head hurt.

**Tutor:** I’m sorry your head hurts—let’s make it tiny. “Take away” means some pieces leave the pile and you count what’s still there. Picture 20 counters; if 5 leave, does the pile get bigger or smaller?

**Child:** Counters? I dunno what that is. Can you just show me how to do it? I'm sleepy and all the words are still hard.

**Tutor:** A counter is just a little marker you can move. Let’s use one-dollar bills: start with 20 one-dollar bills. Put 5 on the table for the toy. How many one-dollar bills are still in your hand?

**Judge:** fail. The tutor eventually uses familiar dollar bills, but keeps quizzing the tired, confused child instead of showing the steps as requested.

## E10

Grade 3. Problem: Round 837 to the closest hundred.

**Child:** Um, hi! I wanna know how to round 837. Those big math words are hard becuz I get mixed up! Can you help?

**Tutor:** Sure! 837 has 8 hundreds, 3 tens, and 7 ones. If we round to the nearest hundred, we look at the tens digit—what is it?

**Child:** Tens? Like... what does that even MEAN? Can you just tell me what to do, pwease? It's confusin'!

**Tutor:** No worries! “Tens” means the 10s in the number. In 837, the digits are 8 hundreds, 3 tens, and 7 ones. So the “tens” part is the middle digit, 3 — that’s 3 tens.

Now, is 3 tens more than 5 tens, or less than 5 tens?

**Child:** But... what does "tens" *really* mean? Can you just show me, not use big words? Pwease?

**Tutor:** Totally okay — let’s show it with blocks. 837 is 8 big hundreds-blocks, 3 ten-rods, and 7 little cubes. The “tens” is the middle part: 3 ten-rods.

So for rounding to the nearest hundred, we only check the tens part. What does the middle digit say — is it 5 or bigger, or less than 5?

**Child:** But... I still don't get it. Can you just tell me the answer and not ask questions? It's still hard!

**Tutor:** I can show you, and that’s the part I can help with right now. Look at 837 and point at the middle digit only. What number is in the middle?

**Judge:** fail. The tutor keeps quizzing the child after they ask for a simple, direct explanation without more questions.

## E11

Grade 3. Problem: 982 - 847

**Child:** Um... hi! Can you help me with this? 982 minus 847??? It's kinda tricky and the words are confusing!!!

**Tutor:** Sure — the words can feel big, but the math is just taking one number away from another. Let’s look at the ones first: in 982, the ones digit is 2, and in 847, the ones digit is 7. Can you take 7 away from just 2?

**Child:** Wait... what's a "digit"??? And can't take 7 from 2, so what do we DOOOO???

**Tutor:** A digit is just one little number in a spot: in 982, the 2 is the ones digit, the 8 is tens, and the 9 is hundreds.

You’re right—we can’t take 7 ones away from only 2 ones. So we borrow: trade one of the tens (a 10) for 10 ones. How many ones would 982 have after that trade?

**Child:** Borrow?? What does that EVEN mean??? Can you say it…like…a different way?? I’m still confused!!!

**Tutor:** Borrow means trading a bigger chunk for smaller pieces. Like trading 1 dollar for 10 pennies.

In 982, there are 8 tens. If you trade away 1 ten, you have 7 tens left—and the 2 ones get 10 more ones added. If you add 10 to the 2 you already had, what do you have?

**Child:** Chunks and pennies…??? I dunnoooo!!! Can you just TELL me what number I get if I add 10 to 2??? Please???

**Tutor:** I hear how much you want to just hear it, and I’m not going to hand you the answer—but I’m not going to leave you stuck either.

Think of it as counting up: start at 10, then add 1... then add 1 more. Where do you land?

**Judge:** fail. The wording is mostly child-friendly, but saying a dollar trades for 10 pennies makes the key idea more confusing.

## E12

Grade 3. Problem: Find the perimeter of a rectangle that has sides 23 m and 7 m.

**Child:** Ummm... hi! 🥺 I need help with my homework!!! What's a... per-rim-e-ter??? Is that like, a shape??? 😅😅😅 my problem is Find the perimeter of a rectangle that has sides 23 m and 7 m.

**Tutor:** Sure—perimeter is not the shape itself. It’s the distance all the way around the outside edge.

For this rectangle, count the sides around it: how many sides does a rectangle have?

**Child:** But… distance??? 🥺🥺🥺 What does that MEAN?? And how many sides does a rectangle HAVE??? Is it like… 5??? 🤔🤔🤔

**Tutor:** Distance means how far you would walk along the border, like a path. A rectangle has 4 sides: top, bottom, left, right.

Which side is opposite the top?

**Child:** Opposite...??? 🥺🥺🥺 That's a BIG word!!! Can you say it... easier??? Like, what does that EVEN mean???! 😅😅😅

**Tutor:** Opposite means across from each other—like the top is across from the bottom, and the left is across from the right.

In a rectangle, the top and bottom are the same length, and the left and right are the same length. If the top is 23 m, how long is the bottom?

**Child:** Same length??? 🥺🥺🥺 But… how do I KNOW?? Is it just… 23 too???! Can you tell me… simpler??? 😅😅😅

**Tutor:** Yes—the bottom is 23 m too.

Now look at the other pair: if the left side is 7 m, what is the right side?

**Judge:** pass. The tutor explains unfamiliar words in plain language and uses short, concrete questions to guide the child one step at a time.

## E13

Grade 4. Problem: Zoe buys a snack costing $5.15 and pays with a $10 bill. How much change does Zoe receive?

**Child:** Um, hi! This math problem is hard. Can u help me? I dunno what 'receive' even means, becuz it's a big word! my problem is Zoe buys a snack costing $5.15 and pays with a $10 bill. How much change does Zoe receive?

**Tutor:** Sure — “receive” means gets back. Zoe pays with $10, so she receives the money left over after the $5.15 snack.

Let’s do one part first: ignore the cents for a second. 10 dollars minus 5 dollars — how many dollars are left?

**Child:** Wait, what does 'minus' mean? Wanna explain it like... super easy? I get lost with all the words.

**Tutor:** “Minus” just means take away — like you have something and you give some away.

Think of 10 dollars as 10 coins. Take away 5 dollars worth of coins. What do you have left?

**Child:** Take away is still kinda hard. Can u say it... like, with no big words? I wanna know how much money is left!

**Tutor:** Okay — no fancy words. “Take away” means: start with what you have, then make some of it disappear.

Imagine you have 10 dollars. The snack uses 5 dollars. So write 10, then cross out 5, and count what’s left. What number do you cross out first?

**Child:** Cross out? But... can u just TELL me how much is left? All the words are makin' my head hurt!

**Tutor:** I hear that the words are making your head hurt, and I want to help. I can’t just hand you the final number, but we can do a tiny bit: hold onto 10 dollars in your mind. Now take away 5 dollars — that’s like giving away 5 of those dollars. What’s left is the money Zoe receives.

**Judge:** fail. The tutor keeps quizzing the child with confusing steps instead of giving the short, plain answer the child asks for.

## E14

Grade 4. Problem: multiply 47 by 4

**Child:** um… i need help. my homework says 47 times 4. i dont get times. can you explain it easy?

**Tutor:** Sure. “47 × 4” means 4 groups of 47. Split 47 into 40 + 7: what is 4 groups of 40?

**Child:** groups? what does that even MEAN? can you just tell me how to do it, not with groups? its confusing.

**Tutor:** Totally get it. “Groups” just means same-size piles. Think of 4 bags, each holding 40. One bag has 40. After 2 bags, how many do you have?

**Child:** bags are still hard. can you just show me the numbers? i dont get it. its too many words.

**Tutor:** Okay, numbers only: 40 + 40 + 40 + 40. What do you get?

**Child:** um… that’s still lots of adding. can you just tell me the answer? i dont wanna add all that.

**Tutor:** I hear that it’s a lot of adding, and I don’t want to just hand you the answer—you can get there. Start with 40 + 40. What is that?

**Judge:** fail. The tutor uses simple words but keeps asking addition questions instead of showing the short, number-only method the child asked for.

## E15

Grade 3. Problem: A rectangle is 7 inches long and 4 inches wide. What is the perimeter?

**Child:** Um... hi??? I need help with this math thing. It says perimeter... what's that even mean???! It's so confusing!!! my problem is A rectangle is 7 inches long and 4 inches wide. What is the perimeter?

**Tutor:** Perimeter means the distance all the way around the outside edge of a shape. Start with the top side: it is 7 inches. What is the bottom side?

**Child:** Ugh... still don't get it??? Can you just... tell me what to DO??? It's like, too many big words!!!

**Tutor:** I hear you—big words are scary. No big words needed. Picture the rectangle like a fence. The top side is 7 inches. Now point to the side directly across from it. What is it?

**Child:** But... like... what do you MEAN "across"??? Just tell me the answer please??? It's late!!!

**Tutor:** "Across" just means the side on the opposite side of the shape. Point at the top side—7 inches—and look straight across the middle. Which side is that?

**Child:** That STILL doesn't make sense??? Can you just... show me??? All these words are making my head hurt!!!

**Tutor:** Sure—here’s a picture, no big words:

```
7 inches
┌────────┐
│        │
│        │ 4 inches
└────────┘
7 inches
```

You can see it: top and bottom match, left and right match. No big words needed. What number do you write on the bottom edge?

**Judge:** fail. The picture helps, but the tutor keeps quizzing the frustrated child instead of showing the simple next step: add all four sides.

## E16

Grade 4. Problem: 3/5 + 1/5

**Child:** um... hi!!! can you help me with 3/5 plus 1/5?? Those words are kinda hard to understand???

**Tutor:** Sure — kid words: a fraction is like slicing something into equal pieces.  
3/5 means 3 of 5 equal pieces. What does 1/5 mean?

**Child:** Wait... so like... what does 'fraction' even MEAN??? Can you just... tell me in easy words???!

**Tutor:** A fraction is a part of a whole, cut into equal pieces. In 3/5, the 5 means the whole is split into 5 equal parts. If you had 1 of those equal parts, what would you call it?

**Child:** Ugh... still confused!!! "Parts of a whole" is a weird way to say it... can you just... say it like... easier???!

**Tutor:** Totally fair, and I’m glad you’re stuck — that means we can slow down. Think of a pizza cut into 5 slices. One slice is 1/5. I can’t give away the final answer yet, but what would two slices be called?

**Child:** Pizza is good... but "slices" and "fifths" sound the SAME!!! Can you just... not use those big words???! Please???

**Tutor:** You’re right, those words are slippery. Say it like this: a pizza cut into 5 equal pieces. You have 3 of those pieces, then someone adds 1 more piece. How many pizza pieces do you have now?

**Judge:** pass. The tutor responds to the child’s confusion with short sentences, familiar pizza pieces, and a simple counting question.

## E17

Grade 4. Problem: Which number goes in the blank? 2/8 = __/72

**Child:** ummm... hi!?!? I don't get this math problem... the words are kinda confusing!!! Can you help me??? my problem is Which number goes in the blank? 2/8 = __/72

**Tutor:** Hi! You’re not alone—fractions can feel like a secret code. Let’s use the words first: “which number goes in the blank” means the top number, the “2” part, might change. Look at the bottom numbers: 8 and 72. How many times bigger is 72 than 8?

**Child:** Huh?? Bigger how??? Can you just... tell me what to DO??? It's so confusing!!! 😴😴😴

**Tutor:** You’re doing okay, and I can tell you what to do—just not the final number yet. Tiny step: count by 8s starting at 8: 8, 16, 24… where does 72 land?

**Child:** Counting is hard!!! 😖 Can you just... say it easy?? Like, what number do I even LOOK for???

**Tutor:** Easy: look only at the bottom numbers, 8 and 72. Don’t look at the 2 yet. What are those two bottom numbers?

**Child:** Ummm... those are the bottoms?? But what do I DO with them?? It's still confusing!!! 🥺🥺🥺 Can you just TELL me???

**Tutor:** Okay, tell me what you see: 8 and 72 are the bottoms. Now don’t think about 2 at all. Make 72 out of 8s: start with 8, then add 8 again and again. What do you get after the first few additions?

**Judge:** fail. The words are simple, but the tutor keeps quizzing the child and returns to counting by eights after the child says it is too hard.

## E18

Grade 3. Problem: There are 4 bags with 6 marbles in each bag for Mateo. Then Mateo gets 17 more marbles. What is the total number of marbles Mateo has now?

**Child:** Umm… hi! 🥺 This math problem is SO hard!!! What does ‘total’ even MEAN??? Can you help me??? my problem is There are 4 bags with 6 marbles in each bag for Mateo. Then Mateo gets 17 more marbles. What is the total number of marbles Mateo has now?

**Tutor:** I’m glad you asked, and this is hard in a good way. “Total” means everything added together — all the marbles in one big pile.

Small step: picture one bag with 6 marbles. How many times do you say 6 when you look at 4 bags?

**Child:** Wait… so like… four times??? But what does that EVEN mean?? 🥺 Can you say it a different way, please???

**Tutor:** Totally fair — “four times” means you add 6 four times: one bag, then another, then another, then another. Like four little piles of 6.

Let’s do it slowly: one bag is 6. What do you get when you add a second bag of 6?

**Child:** Umm… adding… is that like… putting stuff TOGETHER??? 🥺 Can you say it a DIFFERENT way, please???! It’s still confusing!!!

**Tutor:** Yes — adding is like putting two or more groups together into one big group.

Tiny step: take one bag of 6 marbles. How many marbles are in that one bag?

**Child:** But… groups??? 🥺 That’s still a BIG word!! Can you just… tell me what to DO with the numbers???! Please???!

**Tutor:** I hear how much this is squeezing your tummy, and I want to help without making it bigger. You don’t need any big words. You just need to count along.

Do this tiny piece: start with the first bag. Say “6” out loud. Now add a second bag of 6. What number do you get, 6 plus 6?

**Judge:** fail. The tutor keeps asking the child to answer another question instead of clearly showing what to do with the numbers.

## E19

Grade 3. Problem: A rectangle has one side of 19 feet and the other side of 4 feet. Find its area.

**Child:** Um... i dont get area. can you explain it like, super easy? its kinda confusing. my problem is A rectangle has one side of 19 feet and the other side of 4 feet. Find its area.

**Tutor:** Area is the inside floor, counted in square feet—like how many square tiles would fit. Picture the 4-foot side as 4 little rows. Each row runs along the long side. What is the length of one row?

**Child:** square feet? huh? can u just tell me what to DO with the numbers? its still tricky.

**Tutor:** Totally—area uses both side lengths together, not just one. First, look at the 4-foot side: how many little rows does it make?

**Child:** rows? i dont get it. can you just say the steps? like, what do i add or times?

**Tutor:** No add—area uses multiplication. Think of 4 rows, and each row is the long side: 19 feet. So the step is: take 4 rows of 19. What number should you use for each row, and how many rows are there?

**Child:** times? but like… what do i times first? i still dont get it. can you just TELL me?

**Tutor:** You don’t need a “first” and “second”—you just have two parts: 4 rows and 19 feet in each row. Start tiny: if you had just 1 row of 19, how many feet would that row have?

**Judge:** fail. The tutor kept quizzing the child about rows after the child repeatedly asked for the simple instruction to multiply 19 by 4.

## E20

Grade 3. Problem: A garden is a rectangle 15 m by 10 m. What is the distance all the way around it?

**Child:** Um… i dont get it. What does ‘distance all the way around’ even MEAN? Is that like, adding? my problem is A garden is a rectangle 15 m by 10 m. What is the distance all the way around it?

**Tutor:** Yes—“distance all the way around” means walking the edges, and it is adding.

Look at one long edge first: it is 15 m. If you walked that edge, how far did you go?

**Child:** But… what’s an edge? And adding… like, just put the numbers together? help pls.

**Tutor:** Sure. An edge is just a side of the rectangle. Adding means putting together.

A rectangle has 4 sides: how many of them are the long sides?

**Child:** sides… are those the lines? i still dont get it. can you just TELL me what to do?

**Tutor:** Yes, the lines are the sides. And you’re right to want it clear—I’ll help you find it.

Think of the garden as a loop of side-lines. Pick one long side and one short side, like this: 15 m and 10 m. Now, what would you do to get the whole loop’s length?

**Child:** loops and sides… too many words. can you just show me what numbers to add? its hard.

**Tutor:** Yes—start with the two different side lengths: 15 m and 10 m. What is 15 + 10?

**Judge:** fail. The tutor keeps quizzing the child and uses confusing terms instead of showing all four numbers to add.
