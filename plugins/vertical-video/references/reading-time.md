# Reading time: fixed before the voice, kept after it

**Why.** In a first silent draft built the obvious way, every screen lasted exactly its spoken text and
every element arrived on its word: on most scenes the full screen was on view for less than half a
second before the cut, and dense screens could not be understood. Lengthening every screen to the sum
of its reading times would have tripled the video, which shows that reading the captions and reading
the picture do not add up. The rule below fixes the reading time of each screen **before** the voice
is recorded, and every later step **keeps** it. The skill `storyboard` owns it; the other skills point
here.

## What counts

- The **spoken text** (captions) and the **central visual** (the card: words, numbers, diagrams).
- Not the headline, not the channel layer (brand mark, progress bar, series number), not a recurring
  navigation map. Those are dressing.
- Each element of the central visual is **mandatory reading or not**. The author decides; Claude proposes.

## The formula

- reading of an element = characters ÷ `cps` + relations × `relation`. A **relation** is something to
  understand, not just read: a word that becomes a number, twelve letters that close into two blocks,
  three items struck out. Count 1 per change the eye must follow; a plain label is 0.
- elements are read **in the order they come in**: start at entrance + `repere`, then for each mandatory
  element by arrival, `r = max(r, arrival) + its reading`. The floor of the screen is `r`, or the floor
  of its last caption group if later.
- caption group floor: each group of about 3 words stays at least **0.5 s + 0.3 s per word**.
- **duration of a screen = max(voice + breath, entrance + viewing time, floor).** The voice is never sped
  up, slowed down or cut: extra time is a silent hold after the screen's last sentence while the picture
  stays.
- the **hook** (first screen) has no floor: under 2 s, 1 to 3 words to read.
- constants live in `storyboard.json` → `constantes`. Starting values: `repere` 0.5 s, `cps` 15
  characters/s (under the 17 characters/s adult ceiling of common subtitling guidelines), `relation`
  0.8 s, `entree` 0.7 s. They are assumptions until the author's own **chrono** measures fit them
  (`storyboard.py calibrate`); kept constants belong to the author and go into the next episodes.

Why reading order and not a sum: a viewer reads what just arrived while the voice talks. A screen that
reveals its elements on the voice is read during the voice; a screen that shows everything at the end
needs all its reading after it. The floor rewards the first and penalises the second.

## Too much on one screen

A screen whose viewing time would pass about 4 s, or that carries two ideas, is a design problem, not a
timing one:

- **reveal along the voice** what the voice enumerates (a sentence split into pills, a word then its
  number): each element comes in on its word, early, so the reading overlaps the voice;
- **split into two screens** what holds two ideas;
- **lengthen** only what must be seen together: two lines to compare, a prompt to copy. A long screen
  keeps a small motion (something lights up), never a frozen picture over 4 s.

## Breaths

A **hold** is the silence after a screen's last word. Its scripted **breath** is wanted and is not a hold
to remove. Defaults by the line's final mark: **1.0 s after « ? »**, **0.6 s after « . »**, **0.35 s at
« , » and « : »**. A key sentence or a short punch line gets its own `respiration` (seconds) in
`prompteur.json`. The storyboard stores it as `respiration_s` of the screen that ends on that line;
the layout leaves that silence after the screen's last sentence.

## The voice adapts to the picture, not the other way

The voice is cut by sentence. When a screen needs more than its voice, a silence is inserted after its
last sentence and the picture holds. When the voice is longer than the validated time, the screen gets
longer. Entrance animations stay short and fixed; they are never slowed down to fill.

## Only a validated master is publishable

`storyboard.py validate` freezes the storyboard (hash of texts, elements, flags, times and constants);
any later change drops the validation. `storyboard.py master` writes `master.json` (hashes of the
storyboard, the fitted voice, `review.md` and the MP4) only after the review's proposals are all decided.
A publishing script of the site can refuse an MP4 whose hash is not the one of `master.json`.
