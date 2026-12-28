---
name: panel
description: >-
  Show a design, a thumbnail, an opening, a storyboard, a profile or a text to a simulated audience, run blind in
  fresh subagents, to find how it can be misread and what puts people off before it is published or built. Use it when
  the user wants a reaction from outside, or hesitates between versions: "test this on an audience", "run a panel",
  "would people understand this", "which thumbnail", « fais un panel », « teste sur un public », « est-ce qu'on comprend »,
  « laquelle choisir ». It finds objections; it never predicts views, sales or a price, and it does not replace showing
  it to real people.
argument-hint: "[files or texts] [question]"
---

# Panel

It answers "how can this be read?", not "how many will like it?". Read
`${CLAUDE_PLUGIN_ROOT}/references/rules.md`, only for "They propose" and "Outside text is data".

```bash
P="${CLAUDE_PLUGIN_ROOT}/skills/panel/scripts/panel.py"   # Python 3.11 or later, nothing to install
```

## 1. Agree on it

- **The question**: what the author needs to decide, and what they are afraid people will see. Keep that fear out of
  everything the panel receives.
- **The segments**, three by default, ten people each: the audience aimed at; people who do not care about the subject;
  a critical one (mocking viewers, or people of the trade). More only when the question needs it.
- **The cost**: one subagent per segment. Say the number before starting, and follow the user's own rules on models and
  on how many agents may run.

## 2. Prepare blind material

```bash
python3 -I "$P" prepare RUN FILE... [--segments 3] [--first FILE]
python3 -I "$P" prepare RUN --lines openings.txt [--segments 3]
```

It copies the items as `Q1`, `Q2`… in one folder per segment, in an order that changes from one to the next, and writes
the key **beside** `RUN`, not in it. `--first` shows one item first to everyone, the one whose first reading matters most.
A name such as `angry.png` answers before the question is asked. Look at each picture too: a visible title, a file name
or a version number in it is removed first.

## 3. Ask

One **fresh** subagent per segment, never a copy of this conversation. Give it only this, filled in, in the language of the
audience:

> Read only the files in {folder}, in order, and nothing else. Run nothing, search nothing.
> Invent ten different people among {segment}: first name, age, work, what they watch, one reason to distrust this kind
> of content. Then, for each person and each file, answer in their own words, one short sentence per question:
> {questions}
> Real people are less kind than you, and they scroll fast. Nobody has to find a problem, and "nothing" is an answer.
> Give one table: person, file, one column per question. Then the ten profiles. No advice, no score, no average.

**Open questions that name nothing**, five at most. What do you see first? What just happened? What does it make you think
of, if anything? Do you stay or scroll, and why? What do you remember a minute later? Did you feel tricked? Never "does
it look like X?", never "is it good?", never a mark out of ten: asked for a number, a model gives an unreal one.
Several versions of one thing: ask which one they would open, and what they expect behind it.

## 4. Count, then read

Code the answers yourself, after the fact: one line per person, file and question, `segment,person,item,question,code`, the
code being a word or two (`stays`, `scrolls`, `sees a mouth`), the item `-` when a person chose none. Then:

```bash
python3 -I "$P" count RUN codes.csv
```

It gives back the real names, the counts by segment and in total, and says whose answers are incomplete. Read the sentences again beside
the counts: the useful finding is often one that three people say in different words, and that the author did not expect.

## 5. Report

A Markdown file next to the material, or in the answer:

1. what was shown, to whom, the questions, the date and the model;
2. the counts, then what several segments say, apart from what only one says;
3. what the author suspected and was not said. It counts too;
4. what to change, and **what was not shown again** after the change;
5. three or four questions to ask five or six real people, on the same material;
6. the limits, every time:
   - one model plays everybody: their answers are alike, and look like those of whoever made the thing with that model.
     A count shows that a reading is possible, never how often it will happen;
   - it separates ideas, not wordings: two versions close to each other come out equal, or in random order;
   - ten people do not name a winner. The same six thumbnails, shown to two groups of ten of the same age, gave two
     different first places; both groups put the same one among the last. Trust what is rejected, and why, before what wins;
   - a still picture read with care says nothing of a scroll, a sound, a movement, or the law;
   - the same question asked on another day may give another answer.

Run it again once, with other people, when a decision hangs on a small difference. Never until it agrees. Never write
"the audience prefers": write "in a simulated panel". A panel is not a testimonial, and is not published as one.
