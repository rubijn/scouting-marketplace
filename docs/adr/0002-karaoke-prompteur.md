# ADR 0002 — Karaoke and intonation cues in the teleprompter

- **Status:** Accepted (2026-12-30, by the owner): the clock without a microphone (§ 1) and the five cues (§ 4);
  built, released in `vertical-video` 0.5.0 after the pilot
- **Date:** 2026-12-30
- **Depends on:** —
- **Concerns:** plugin `vertical-video`, skill `prompteur`

## Context

The author records the voice of a video from `prompteur.html`: one sentence at a time, or the whole text
scrolling under a fixed reading line. Two things are missing while speaking:

- **Where am I in the sentence?** The page only knows the sentence. A thin bar fills under it, and in scroll mode
  there is not even that. Nothing shows which word should be spoken now.
- **How do I say this word?** Each line has one `tone`, a short direction for the whole sentence, and up to two
  stressed words in the accent colour. Nothing says where the voice rises, falls, slows down or stops.

What the skill already has, and what this record builds on:

- **Two clocks that disagree.** The page gives a line 0.6 s, plus its words at 4.5 words/s, plus 0.4 s per pause mark,
  and at least 1.5 s. `draft_timing.py` estimates the same line from its syllables, word by word, with constants
  fitted on real recordings (mean error about 0.3 s per line). For a line of four words and six syllables the page
  counts 1.5 s and the estimate 1.13 s. The page's clock is a comfortable slot for a sentence; spread over the words, it
  would light them later and later behind the voice.
- **One sentence per breath.** The author stops between sentences, so an error on one line does not have to carry over
  to the next.
- **An offline page.** `prompteur.html` is one file, without network access, opened from the disk.

## Decision

### 1. The highlight guides the voice, on a clock

The page shows the word to speak now, at the pace set by the author. It does not listen: no microphone, no speech
recognition (see *Rejected options*). The author follows it as in a karaoke, and corrects it with the keys that exist
today: `espace` to pause, `←` `→` to change sentence, `↑` `↓` for the pace.

### 2. One estimate of the words, the one of `draft_timing.py`

`build_prompteur.py` computes the start and end of each word with the functions of `draft_timing.py` and writes them in
the page's data. The formula is not copied into the page's JavaScript.

- The **slot** of a line (its time on the page) keeps its present formula, so the pace the author is used to does not
  change. Inside it: a short lead-in with the first word armed, the words at their estimated pace, then the rest of the
  slot joins the breath. When the words need more than the slot, the slot grows.
- `rate` keeps its meaning: at 4.5 the words run at the estimated pace, and `↑` `↓` stretch or shorten them in
  proportion. `hold` spreads its extra seconds over the words of its line.
- The syllable count is French. In another language the highlight works and is less exact until the constants are
  refitted, a limit `draft_timing.py` already states.

### 3. What the highlight looks like

- **Three states.** Spoken words fade; the background of the current word fills from left to right while it is
  spoken; the words to come keep full contrast, because the eye reads ahead of the voice. The fill gives the rhythm inside
  a long word; syllables lit one by one would flicker at speaking pace (amended 2026-12-30, by the owner).
- **Nothing moves.** The current word changes neither size, weight nor spacing: a line that reflows makes the reader
  lose their place.
- **Stressed words** (`emphasis`) keep the accent colour in the three states.
- **During the breath** a bar shrinks to zero, and the tone of the next sentence is shown before it starts.

### 4. Intonation cues, on the words

Each line of `prompteur.json` may hold a new optional list, `cues`. Each cue names an exact substring of the line and one
direction from a closed list:

| `cue` | Sign on the page | The voice |
| --- | --- | --- |
| `up` | ↗ above the words | rises, stays open |
| `down` | ↘ above the words | falls, closes the idea |
| `slow` | wavy underline | slows down on these words |
| `soft` | dotted underline | drops in volume, closer |
| `pause` | ‖ after the words | stops for `s` seconds (default 0.4) |

```json
{ "text": "It fits in one page, and nobody noticed.",
  "tone": "calm, then amused",
  "emphasis": ["one page"],
  "cues": [ { "on": "one page", "cue": "pause", "s": 0.5 }, { "on": "nobody noticed", "cue": "down" } ] }
```

- `tone` stays the direction of the sentence and `emphasis` the stress. A cue says what these two cannot.
- **At most two cues per line**, and none on most lines: a sign on every word is read instead of the text.
- Each cue has its own sign, never a colour alone.
- A legend gives the meaning of the signs: hidden by default, shown and hidden by a button or the key `L`, in a strip that
  never covers the text (added 2026-12-30: in the pilot the signs were not understood without it).
- `slow` and `pause` change the clock: 1.4 times longer for the words of `slow`, `s` seconds of silence after those of
  `pause`. A comma does not stop the highlight by itself.
- Claude proposes the cues with the tones (step 3 of the skill); the author corrects them in `prompteur.json`.
- The build stops on an unknown cue, a substring that is not in the line, or a third cue.

### 5. The same in scroll mode

Both modes share one clock, one highlight and the same signs. The scroll follows the **row** that holds the current word,
not only the start of each sentence: on a sentence that wraps over three rows, the reading line stays on the spoken one. The
movement remains smooth (the present monotone curve, with one anchor per row) and the anchors are measured
again when the text size or the window changes.

### 6. On by default, and nothing breaks

- `K` turns the highlight on or off, and the page remembers it. The cues stay visible without it.
- A `prompteur.json` without `cues` builds as before, with the highlight.
- `narration.md` does not change: cues live in `prompteur.json` only, and `text` stays identical to the script.
- The page is still one offline file, without a dependency.

### 7. A pilot before the release

The pilot is one short episode whose voice is already recorded and aligned word by word, so the highlight can be compared
with a real reading. It runs on a **copy** of the episode folder: a published episode is not modified.

1. **Measured.** `build_prompteur.py --compare timing.json` prints, line by line, the gap between the estimated start of
   each word and the recorded one, both counted from the first word of the line (left out of the count: its gap
   is always zero). Target: 9 words out of 10 within 0.35 s, about one word at a normal pace.
2. **Read aloud.** The author reads the episode twice in each mode, highlight on, then once with it off, and says whether it
   helps, whether they wait for it or run after it, and which signs they did not understand.

The plugin is released only if the author prefers to record with it. If the target is met but the author keeps
falling out of step from one sentence to the next, the microphone option below is opened again.

## Rejected options

- **Speech recognition that follows the voice.** The browser's own recognition may send the voice to a server, which
  breaks the offline page; a local model means a program to install and run beside it. In both cases the word lights up
  after it was heard: that shows where the author was, not what to say next.
- **The microphone only to detect the start of each sentence.** The most credible next step: no recognition, everything
  stays on the machine, and the highlight would start with the voice. Put off, not refused: it adds a permission, a
  threshold to tune for each room, and a microphone shared with the recording. The pilot says whether it is needed.
- **Spreading the page's present slot evenly over the words.** The simplest to write, and wrong on short lines, where the slot
  is much longer than the voice.
- **Cues written inside `narration.md`** (arrows or tags in the text). The recording is aligned on that file and the
  captions come from it: a sign would end up in both.
- **A free text per word instead of a closed list.** Nobody reads a remark in the middle of a sentence; a sign has to be known
  beforehand.
- **A pitch curve drawn above the sentence.** Precise and unreadable while speaking.

## Consequences

- The author can feel led by a machine and read flat. That is the main risk; the pilot looks for it, and `K` removes the
  highlight.
- `build_prompteur.py` now depends on `draft_timing.py`: refitting its constants changes the page as well as the
  silent montage.
- `slow` and `pause` are not known to `draft_timing.py`: the silent montage ignores them. To be taken up after the pilot
  if they prove useful.
- The page's script grows, and has no test today: the word clock and the cue checks are computed in Python, where they
  can be tested.
- Existing teleprompters change only when they are rebuilt.

## Tasks

- [x] Accept, amend or reject this ADR (accepted 2026-12-30).
- [x] `build_prompteur.py`: word times from `draft_timing.py`, `cues` read and checked, `--compare`; tests.
- [x] `prompteur.template.html`: the highlight, the signs and the breath in sentence mode; key `K`; the help panel.
- [x] `prompteur.template.html`: the same in scroll mode, with one anchor per row.
- [x] Pilot, measured part: `--compare` on a copy of the episode; the result against the target. Met on the pilot, whose
      sentences are short; not met on episodes with longer sentences, and refitting the constants would not be enough. These
      voices were recorded without the highlight: only the reading aloud says whether the author keeps in step.
- [ ] Pilot, read aloud by the author in both modes; cues, signs and pace corrected after it. The page was tried and
      accepted on 2026-12-30, with the fill and the legend added; how well the author keeps in step over a whole recording
      is still to be noted, on long sentences above all.
- [x] Decide: release, amend, or open the microphone option (release, on the owner's yes, 2026-12-30).
- [x] `SKILL.md` (steps 3 to 5, `cues`, `K`), the plugin's `README.md`, `CHANGELOG.md`, minor version bump.
