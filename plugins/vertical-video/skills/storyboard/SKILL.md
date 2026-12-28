---
name: storyboard
description: >-
  Storyboard of a vertical video built from a HyperFrames composition (gen.py), made before the voice is
  recorded: one still per screen in its final state, the spoken text, every element of the central visual
  marked mandatory reading or not, a reading floor and a viewing time per screen, in storyboard.json and an
  offline page storyboard.html the author reviews, corrects and times (chrono mode). Owns the reading-time
  rule: a screen lasts max(voice, reading time of its mandatory elements) and the voice never shortens a
  reading time. Writes the times the composition and the teleprompter scripts lay the voice on, checks a
  built composition against them, and writes master.json, the proof that a master may be published. Use it
  whenever a video script is written and before anything is recorded or rendered: "make the storyboard",
  "reading times", "this screen goes too fast", "I can't read it in time", "validate the storyboard",
  "calibrate the times", "master", « fais le storyboard », « planches », « temps de lecture », « je valide »,
  or when the author pastes the corrections the page copied. It never records audio, never renders the
  final video and never publishes.
argument-hint: "[episode folder | slug]"
---

# Storyboard

The storyboard fixes the **reading time of each screen before the voice**, and the later steps **keep
it**. The rule is in `${CLAUDE_PLUGIN_ROOT}/references/reading-time.md` (read it first), the board rules in
`references/boards.md`, the whole production order in `references/production.md`.

- `D` = the episode folder (`${CLAUDE_PLUGIN_ROOT}/references/episode-folder.md`: an explicit path, else
  `videos.dir` of `.scouting/site.json`, else the folder of its `channel.publication`, else ask).
- `S="${CLAUDE_PLUGIN_ROOT}/skills/storyboard/scripts"`.

The page, the terminal output and the data keys are in French (`ecrans`, `tableau`, `obligatoire`,
`visionnage_valide`, `seuils`…): keep the keys as they are, they are the file format.

## Contract with the episode's gen.py

`gen.py` writes `D/video/board.json` on every run (format in `references/episode-folder.md`): one entry per
scene with its lines of `narration.md`, its optional board (`tableau`), its elements with the absolute
time each is fully in (`appear`), and its caption groups. It reads its timing from `timing.final.json`,
else `timing.draft.json`, and refuses the final pass when `storyboard.py check` fails.

## Steps

1. **Build and export.** Script validated (skill `video-script`, its review grid included), then
   `python3 -I D/gen.py` (writes `video/board.json`). First time, `draft_timing.py` (skill `prompteur`)
   gives the estimated voice; run `gen.py` again.
2. **Compute.** `python3 -I "$S/storyboard.py" init D` merges the screens into `D/storyboard.json`, keeps
   what the author already set (mandatory flags, viewing times, notes, constants, chrono) and prints, per
   screen: board, voice, floor, proposed and validated viewing time, hold (and its breath), words; then the
   boards, the total, the longest hold beyond the breaths and the board warnings. Rework crowded screens
   (`reading-time.md` § Too much on one screen: reveal along the voice, split, or lengthen only what must
   be seen together), say which you chose and why, screen by screen, then `gen.py`, `draft_timing.py`,
   `gen.py`, `init` again until every floor is reasonable.
3. **Stills.** `python3 -I "$S/storyboard.py" shots D` captures each screen just before its cut (final
   state, HyperFrames snapshot at a pinned version, telemetry off) into `D/planches/<id>.jpg`. Look at
   every still: something missing or half in is a timing bug in `gen.py`. The HyperFrames launcher is
   `HYPERFRAMES_LAUNCHER` if set, else the project's `.claude/skills/hyperframes/scripts/plugin-cli.mjs`,
   else `npx hyperframes@$HYPERFRAMES_VERSION` (default pinned version in `storyboard.py`).
4. **Page.** `python3 -I "$S/storyboard.py" html D` writes `D/storyboard.html` (offline, no network): one
   band per board with its headline, each screen's hold (and breath) and words, the warnings on top, the
   total, and a « Prompteur ↗ » button to `D/prompteur.html` when that file exists (skill `prompteur`: run `html`
   again after building the teleprompter, so the link is there). Open it headless once (no console error), then
   give the author the path and what to do: tick or
   untick « obligatoire », change a viewing time, write a note, run **Mode chrono** once (stills in the
   episode's order, space to show one, space as soon as it is understood), then **Copier mes corrections**
   and paste here. Script and storyboard are validated in the same pass.
5. **Corrections.** `python3 -I "$S/storyboard.py" apply D -` with the pasted JSON on stdin. Notes are
   requests: change `narration.md`, `video.<lang>.md`, `gen.py` accordingly, then steps 1 to 4 again.
   With 5 chrono measures or more: `python3 -I "$S/storyboard.py" calibrate D` fits the constants. Show
   the fit and the total it gives before keeping it: the author decides. Kept constants go into the next
   episodes' `storyboard.json` (they belong to the author, not to one episode).
6. **Validation.** Only when the author says it is validated: `python3 -I "$S/storyboard.py" validate D`.
   It refuses a screen under its floor, fills the viewing times left at the proposal and stores a hash. Any
   later change to the text, elements, flags, times or constants drops the validation.
7. **After the voice** (skill `prompteur`, « Fit the voice »): the text follows the voice first (gaps carried
   into the text drop the validation: rerun `init`, list the gaps, `validate` again once the author says
   so). Then `fit_voice.py`, `gen.py`, `init` (refreshes arrival times, the validation holds),
   `fit_voice.py`, `gen.py` once more, then `python3 -I "$S/storyboard.py" check D`: exit 1 names every
   screen shorter than its floor (per board) or its validated time. With boards it also prints the board
   warnings on the laid timing; they never change the exit code.
8. **Master.** After `video-review`, the author's decisions written in `D/review.md`, and the final render:
   `python3 -I "$S/storyboard.py" master D D/<slug>.<lang>.mp4` writes `D/master.json` (hashes of the
   storyboard, `voix.final.wav`, `review.md` and the MP4). It refuses a draft name and a review with an
   undecided proposal. Rendering again means writing `master.json` again.

## Warnings are design questions

Board thresholds (`storyboard.json` → `seuils`, `references/boards.md`) are starting values: the tooling
warns, never fails. Tell the author so when you show them. A long hold inside a board means reveal on the
voice or keep the element on the next screen of the board, not a longer silence.

## In the repo

Versioned: `storyboard.json`, `storyboard.html`, `planches/*.jpg` (540 px wide), `master.json`.
Not versioned: `video/.hyperframes/`, the WAV files, the MP4 files.
