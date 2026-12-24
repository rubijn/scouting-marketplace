# Script rules for a short vertical explainer

The skill `video-script` writes by these rules and a fresh reviewer (a subagent that did not write the
script) checks them with the grid at the end. When `short-form-video-script` is installed, its WATCH
method (hook, silent-first, kept promise, loop) is the craft; these rules win where they are stricter.

## Format

- **9:16, 1080 × 1920.** Target **65 to 70 s, never under 60 s** in the final file: the
  platforms' reward programmes ask for more than one minute. An author who does not want them may choose
  another length and says so in the header. A teaching series may run up to 120 s: the time it takes to
  understand the idea, no more. Reach the length with one more thing to see or to understand, never by
  stretching the sentences or the silences.
- **Measure the length, do not count words.** Words per second vary too much with the length of the words:
  one script of 163 short words was planned at 68 s from the author's usual pace and came out at 58 s. Run
  `draft_timing.py` (skill `prompteur`), and again on the storyboard: that figure is the length. 160 to 190
  words is only where to start for 65 to 70 s in French.
- The author's own voice, read one sentence per breath. On screen: text, word-by-word captions, visuals
  taken from the source (title, diagram, screenshot of a page it cites). Face to camera optional.
- **Safe zones**: nothing important in the top ~250 px, the bottom ~400 px or the right ~150 px (app
  buttons and captions of the platforms). Starting values: check them on the first video.

## Structure (a video made from an article)

| Time | Beat | Said | Shown |
| --- | --- | --- | --- |
| 0–3 s | **Hook** (`hooks.md`) | the most surprising fact of the source in one sentence, no greeting | the fact itself, visible at frame one; a text that says where to look, in other words than the voice |
| 3–20 s | **Central idea** | what happened, who says so, how far it is verified | a visual of the source, its name |
| 20–55 s | **Example** | the simple example of the article, announced as an illustration if made up; one visual surprise on the way | diagram, footage or on-screen text |
| 55–70 s | **Pointer** | one sentence of limit ("what we do not know yet"), then where the full article is | URL on screen, "link in bio" |

A teaching series adds: a **hook of 6 words at most, under 2 s**, said, written and shown at once on the
first frame (no greeting, no logo, no "episode 3": the number is in the channel layer); from the second
episode, **one sentence** answering the previous episode's question; before the loop, **one question**
(about 2 s) that the next episode answers and that can be solved with what this one showed.

**The previous question, on screen.** A viewer who did not see the previous episode, or saw it days ago,
does not hear that answer as an answer: a « No: … » right after the hook comes from nowhere. While the
answering sentence is said, the screen therefore shows **the previous episode's question, big**: a panel at
the top of the board, labelled with the episode (« ÉPISODE 12 : »), its text at least 32 px, in the video's
pronouns (the « she » of the hook, not the « it » of the old wording), shortened to 4 to 6 words when the
full question would not be read in time (« Sait-elle répondre ? »). It is a **mandatory** element of that
screen, from the cut, and it replaces any small « answer to episode N » note. Its reading costs about 1 to
1.5 s of hold on that screen: accepted. The voice stays as it is: the answer is not lengthened to repeat
the question.

## Writing

- one sentence per line, **15 words at most**, spoken style (simple sentences, "you", "we");
- nothing the author cannot say in one breath;
- the hook keeps its promise inside the video: no hook stronger than the source;
- an unverified claim is said as such, aloud and on screen;
- no fact, number or name absent from the source;
- the video is understood **without sound**: on-screen text carries the idea alone;
- the last line runs into the first, and the last frame is the first (loop);
- a script made with Claude says so in the caption when the video names Claude or Anthropic.

## Files

- `narration.md`: `# title`, one `##` per beat, **one spoken sentence per line**, `>` lines for what is
  on screen and its source, `*key words*` to stress. Only spoken text on the other lines: it is what the
  teleprompter shows and what the recording is aligned on.
- `video.<lang>.md`: header (slug, source, target length, word count, **new notions**, "left out on
  purpose"), the timed table **time | said | on screen | visual** (headline only on the first screen of
  each board), the hooks tried and why one was kept (`hooks.md`), the caption and hashtags, the publishing checklist. The spoken text
  lives only in `narration.md`.

## Caption and hashtags

- line 1 = the hook (what shows before "more"); then 1 or 2 sentences of context; then where the full
  article is (links are not clickable in these captions); **300 characters at most** without hashtags;
- "Written with the help of Claude." when Claude or Anthropic is named;
- **3 to 5 hashtags** at the end: 1 or 2 broad, 1 or 2 on the subject, never a trend tag unrelated to it;
- no decorative emoji, no call to like or subscribe.

## Subtitles

`video.<lang>.srt`, standard UTF-8 SRT, **32 characters** and **2 s** at most per subtitle, cut on groups
of meaning (never an article alone at the end of a line), written from the real word timings
(`srt_from_timings.py`). Platform auto-captions are not used: they mangle proper nouns.

## Review grid (fresh reviewer)

| # | Criterion | Check |
| --- | --- | --- |
| R1 | **Accuracy** | Every claim, number and analogy traces back to the source; else `[to verify]`. A fact not in the source is checked in a primary public source on the day the script is written, and that source is noted in `video.<lang>.md`. Calculations are redone. Illustrative values are labelled "illustrative" on screen. |
| R2 | **One idea, few new notions** | The idea fits in one sentence of 15 words or less; every line serves it. The header lists the **new notions** (what the viewer cannot know yet): **4 at most**, one per board. A displayed formula or term counts even if not said. An extra notion is cut and noted under "left out on purpose". |
| R3 | **Prerequisites** | No term is used before it is explained in this video or an earlier one of the series. |
| R4 | **Fair analogy** | The analogy comes from the source or is flagged; its limits are said when it could mislead. |
| R5 | **Check of understanding** | The closing question is solved with the video (retrieval, not a riddle); its answer is written in the next script. |
| R6 | **Concrete gain** | The viewer leaves with one thing they can do or explain. |
| R7 | **Honest hook** | The hook is kept by the end; no word lends an intention to a machine ("lies", "wants") unless the source says so. |
| R8 | **General public** | Examples come from everyday life; no internal or professional context, no private names. |
| R9 | **The case before the rule** | A rule or a new word is **shown on a concrete case at least one sentence before** it is stated or named. |
| R10 | **Every comparison in numbers** | Each word of quantity or comparison said aloud (close, limited, more, less, a lot, expensive, long) has, on the same board, **at least two comparable numbers**, sourced as in R1. |
| R11 | **One question per board** | Each board, hook and end aside, holds **at least one question to the viewer** that the next screen answers. The closing question comes on top. |
| R12 | **The previous question, shown** | From the second episode of a series, the screen of the answering sentence shows the previous episode's question in a labelled panel (« ÉPISODE N : »), at least 32 px, mandatory from the cut (see Structure). |
| R13 | **The opening** | Frame one, seen at 270 px wide, shows the thing the hook names; voice and on-screen text use different words; the subject's label does not come first; the second line does not close the subject; the length measured by `draft_timing.py` is in the target. |

The reviewer returns a table **criterion | remark | proposed fix**; Claude fixes and shows remarks and
fixes to the author with the script.

## Publishing checklist (the author, before every post)

- [ ] every fact of the script found in the source; no `[to verify]` left; unverified claims said as such;
- [ ] the hook promises no more than the source;
- [ ] the final file lasts at least 60 s (or the length the author chose);
- [ ] the final video watched **without sound**: still understandable;
- [ ] subtitles: proper nouns and numbers exact, nothing in the unsafe zones;
- [ ] caption and hashtags;
- [ ] nothing about private tooling, private notes or professional context;
- [ ] for a storyboard video: storyboard validated, review done and its proposals decided, `master.json`
      matches the MP4.
