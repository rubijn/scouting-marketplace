---
name: prompteur
description: >-
  Build the teleprompter the author reads from while recording the voice of a vertical video: a
  self-contained, minimal web page (prompteur.html) in the episode folder, with the current sentence in big
  type, the word to speak filling as in a karaoke, a tone hint, the words to stress and intonation cues, play/pause at reading pace with a breath between sentences,
  previous/next sentence and a scroll mode, all from the keyboard. Input: the episode's narration.md; Claude
  writes prompteur.json (sentences, tone, emphasis, cues), the script renders the page. Use it whenever a video
  script is validated and the author is about to record ("prepare the teleprompter", "I'm going to record",
  « je vais enregistrer », « prépare le prompteur », « fais-moi un prompteur pour {épisode} »), and again
  whenever narration.md changes after a teleprompter exists. Also estimates the voice for the silent montage
  built from the storyboard ("silent draft", « brouillon muet ») and lays the recorded voice on the validated
  storyboard without ever shortening a reading time ("fit the voice", « cale la voix », « j'ai enregistré »).
  It never records audio and never publishes.
argument-hint: "[episode folder | slug]"
---

# Prompteur

The author records the voice of each video themselves, reading `narration.md` one sentence per breath,
with a clear pause between sentences: the voice is later cut and aligned on those sentences. Reading from a
text file is awkward; this skill gives them a page made for it. The page is in French.

- `D` = the episode folder (`${CLAUDE_PLUGIN_ROOT}/references/episode-folder.md`).
- `S="${CLAUDE_PLUGIN_ROOT}/skills/prompteur"`.

## Steps

1. **Check the input.** `D/narration.md` exists and is the validated script: one `##` per beat, one spoken
   sentence per line, visual notes on `>` lines. If the author has not validated the script yet, say so:
   the teleprompter shows exactly that text, and the recording is aligned on it. When the episode has a
   `storyboard.json`, the script is validated with it: `storyboard.py check` must not report « not
   validated » (skill `storyboard`).
2. **Data skeleton.** `python3 -I "$S/scripts/build_prompteur.py" D --init` writes `D/prompteur.json` with
   every spoken line, its section, an empty `tone`, an empty `emphasis` and empty `cues`. If the file already exists
   (narration changed), edit it by hand instead so the tones already written are kept; the build in step 4
   tells you which line no longer matches.
3. **Tones, stresses and cues.** Fill each line of `prompteur.json`:
   - `tone`: a short direction the author can act in one glance, 3 to 8 words, in the video's language,
     about delivery, not content (« posé, comme une évidence qui surprend », « on ralentit, chaque mot
     compte », « question sincère, regard caméra »). Vary them so the voice has a curve (hook strong, body
     lively, payoff slower, question open, loop line suspended to flow into the hook). Leave a tone empty
     rather than repeat the previous one.
   - `emphasis`: 0 to 2 exact substrings of the line to stress (accent colour). Only the word that carries
     the idea; never a whole line.
   - `cues` (optional): how to say precise words, `{"on": exact substring, "cue": …}`, two per line at most and none on most
     lines (a sign on every word is read instead of the text). `up` ↗ the voice rises, `down` ↘ it falls, `slow` (wavy
     underline) slower, `soft` (dotted underline) lower in volume, `pause` ‖ silence after the words, `"s"` seconds
     (default 0.4). Only what `tone` and `emphasis` cannot say. `slow` and `pause` also slow the highlight.
   - Pacing, for the whole page: `rate` = speaking pace inside a sentence (default 4.5 words/s), plus 0.6 s
     to start each line, plus 0.4 s per pause mark (? ! , : ; …), at least `minLine` (default 1.5 s);
     `pause` = breath between lines (default 1.2 s). A line read slowly on purpose (an enumeration) gets
     `hold`: extra seconds for that line only. If the author says lines go too fast or too slow, change
     `rate` or `hold`, not the formula.
   - `respiration` (optional, seconds): the silence wanted **after** this line in the video, when it differs
     from the default by final mark (`references/reading-time.md` § Breaths). Write it for a short punch line
     or a key sentence. The storyboard keeps it after the screen's last sentence and never counts it as a hold.
   Never change `text`: it must stay identical to `narration.md`.
4. **Build.** `python3 -I "$S/scripts/build_prompteur.py" D` writes `D/prompteur.html`, a single file with
   no network access (no CDN, no font download), so it opens offline. It stops if a line differs from
   `narration.md` or an emphasis is not in its line, or if a cue is wrong. When the episode has a `storyboard.json`, run
   `storyboard.py html D` (skill `storyboard`) right after: the storyboard page then links the teleprompter
   (« Prompteur ↗ »), and the author opens it from there.
5. **Look at it.** Open `D/prompteur.html` headless (or in a browser), check there is no console error, that
   the first sentence is shown with its tone, and that the next/previous lines are there. Then give the
   author the path and the controls: `espace` play/pause (3-2-1 before the first start) · `←` `→` sentence ·
   `↑` `↓` pace · `=` `−` text size · `R` or « ⟲ Début »: back to the first line, timer reset, countdown and
   play · `F` full screen · `M` sentence by sentence or continuous scroll · click a grey line to jump to it.
   `K` highlight on or off · `L` or « Légende »: the meaning of the signs, shown or hidden. In scroll mode the whole text
   moves up under a fixed reading line, which stays on the row being spoken; the page remembers the last mode.
   The highlight runs on a clock, without a microphone: `rate` (`↑` `↓`) sets its pace. It is an estimate made for French,
   less exact on sentences of more than about ten words: tell the author to lead and to change the pace, not to chase it.
   Once a voice is recorded and aligned, `build_prompteur.py D --compare timing.json` prints the gap line by line.
6. **Series index** (optional). For a series (`videos.series` of `.scouting/site.json`, or a folder the
   author names), rebuild the page that links every teleprompter after each build:
   `python3 -I "$S/scripts/build_index.py" <series-dir>/prompteurs.html <episode-dir>...` (episode folders
   in order). It shows each episode's hook, line count, estimated reading time, a « tons à écrire » tag while
   tones are missing and « voix enregistrée » once a `voix.*.wav` exists.

## Silent montage and fitting the voice (storyboard workflow)

The reading-time rule and `layout()` belong to the skill `storyboard`; this skill owns two steps of it.

**Silent montage, before recording.** `python3 -I "$S/scripts/draft_timing.py" D` estimates the voice from
`narration.md` (formula in the script's docstring; it was fitted on a French voice, about 0.3 s off per
line: refit its constants for another language). Without `D/storyboard.json` it writes the natural
estimate the first storyboard is built from; with one, it lays that estimate on the screens (viewing times
and reading floors kept, silent hold after a screen's last line) and writes `D/timing.draft.json`. The
episode's `gen.py` builds the silent montage from it: no voice, no SRT, a visible draft mark, rendered to a
name that ends in `.brouillon.mp4` (never `.<lang>.mp4`, so no publishing step and no `master` accepts it).
Render it only once the storyboard is validated; the author watches it once if they wish.

**Fit the voice, after recording.** First the takes are chosen (skill `voice-takes`, always). Then the voice preparation (`references/episode-folder.md` § What you bring)
cuts the recording and aligns every word: `voix.<lang>.wav`, `timing.json`. Then
`python3 -I "$S/scripts/fit_voice.py" D [--voice voix.<lang>.wav]` (default `voix.fr.wav`) lays the
recording on the validated storyboard: each screen keeps the recorded pace and gaps of its sentences,
starts 0.12 s before its first word and lasts max(voice, validated viewing time, reading floor); the missing
time is silence after its last sentence while the picture holds. Never speed up, slow down or cut the voice
to make a screen fit. It writes `timing.final.json` and `voix.final.wav`, which `gen.py` prefers. Then
`gen.py`, `storyboard.py init`, `fit_voice.py`, `gen.py` again, and `storyboard.py check`: it must pass
before the render and the review.

**Retakes and the text that follows the voice**: `references/production.md` § Rules that hold across the
steps. Compare the word timings with `narration.md` line by line, carry every gap into `narration.md`, the
`text` of `prompteur.json` (then rebuild `prompteur.html`) and the script, then align again.

**Holds are capped, breaths are not.** A hold is the silence after a screen's last sentence; the part that
is its scripted breath is wanted. What goes beyond it should stay under 1 s inside a board and under 10 % of
the episode (`references/boards.md` § 4). `fit_voice.py` prints every hold beyond that;
`fit_voice.py D --max-hold` refuses them (exit 1, nothing written; `--max-hold 1.2` for another value,
default `seuils.tenue_max_s` of `storyboard.json`). A refused hold is fixed in the composition (reveal the
elements along the voice, or keep the element on the next screen of the board), never in the voice.

## In the repo

`prompteur.json` and `prompteur.html` are versioned next to `narration.md`: they are small and the page must
open without running anything. The recording itself is never versioned.
