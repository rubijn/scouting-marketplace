---
name: video-review
description: >-
  Critical review of a rendered vertical video (TikTok, Reels, Shorts; science and tech explainer) before it
  is posted: measures rhythm, still stretches, cuts, loudness, pauses and subtitle timing with ffmpeg, reads
  every on-screen text with local OCR (Apple Vision, macOS), measures layout (caption anchoring and
  collisions with the graphics, safe zones, small or low-contrast text, diagram size), then looks at the
  frames and writes a report of timestamped findings in the video's language, each with the fix to make in
  the sources. Use when the author asks to review, critique, check, audit or evaluate a video ("what's wrong
  with this video", « relis la vidéo », « analyse le rythme »), before a video is published, and always
  before the master of a storyboard episode. It reviews; it never edits the video sources or publishes.
argument-hint: "[episode folder | slug | path to an mp4]"
---

# video-review

A critic, not an editor. When the author has remarks of their own to write on the video, that is `video-notes`. The scripts measure; you look and judge; the report says what to change and
where. Everything runs locally (ffmpeg, Apple Vision through `swiftc`, Pillow through `uv`): no frame, voice
or text leaves the machine.

**macOS only for the OCR**: `extract.py` compiles `ocr.swift` (Apple Vision) on first run and needs the
Xcode Command Line Tools. On another system, run `measure.py` alone, skip the OCR-based steps and read every
on-screen text on the frames by eye; say so in the report.

## Inputs

- `D` = the episode folder (`${CLAUDE_PLUGIN_ROOT}/references/episode-folder.md`). The video is the newest
  `$D/*.<lang>.mp4`, else `$D/video.mp4`, else the newest `$D/*.mp4`. Any other `.mp4` path also works;
  then put the work dir next to it.
- Optional, read when present: `$D/video.<lang>.srt`, `$D/words.json` or `$D/timing.final.json`
  (word timings), `$D/video.<lang>.md` (script, on-screen text, checklist), `$D/narration.md`, the scene
  sources (`$D/video/`), the channel style (`videos.style` of `.scouting/site.json`), the source article
  (`articles.dir` of the contract) for the facts.
- `S="${CLAUDE_PLUGIN_ROOT}/skills/video-review/scripts"`, `W=$D/.check/review` (git-ignored).
- Criteria: `${CLAUDE_PLUGIN_ROOT}/skills/video-review/references/criteria.md`; report template:
  `references/report-template.md` next to it.

## Steps

1. **Extract.** `uv run -q "$S/extract.py" <video> --out $W` → frames every 0.5 s and just after each cut,
   contact sheets (`$W/sheets/`), OCR of every frame (`$W/ocr.jsonl`), cuts (`$W/cuts.json`). First run
   compiles `ocr.swift` into `~/.cache/video-review/`.
2. **Layout.** `uv run -q "$S/layout.py" $W --srt $D/video.<lang>.srt` → `$W/layout.md` (caption block per
   line count and its anchor, collisions, floating captions, safe zones, small text, contrast, edges, unsure
   OCR), `$W/texts.md` (every distinct on-screen text), `$W/annotated/` (flagged frames: green caption, blue
   text, red line = top of the nearest graphic, red bands = unsafe zones). Default unsafe bands: top 250 /
   bottom 400 / right 150 px (`--safe` to change). `layout.md` also gives the box of the central diagram
   (px, % of the useful width `--useful 120,780`, % of the height); `--small N` sets the smallest text height
   (default 24 px) and `--diagram-min W,H` flags a small diagram. When the channel's `style.json` has a
   `schema`, pass its values (`references/channel-style.md` of the plugin).
3. **Measure.** `uv run -q "$S/measure.py" <video> --out $W --words <word timings> --srt <srt>` →
   `$W/measures.md`: format, duration, scene changes, longest shot, still stretches (whole picture and
   graphics with captions masked), opening, black frames, loop, loudness, true peak, silent holes, speech
   rate, subtitle rules. Leave out `--words` / `--srt` when the file does not exist.
4. **Look.** Numbers are evidence, not the verdict. Read, in this order: every contact sheet in
   `$W/sheets/` (the whole film at 1 frame/s); every image in `$W/annotated/`, then the full frame of each
   flag you keep; for each scene, the frame just after its entrance ends and the frame before the next cut
   (are things still entering when the voice already said them? does a highlight box fit its text? does
   anything clip, jitter, overlap?). Do not report a flag you have not seen on a frame. A measured flag that
   looks fine is dropped, with one line under « Écarté » saying why.
5. **Text pass.** Read `$W/texts.md`, the SRT and the caption texts in `$W/layout.json` against
   `criteria.md` § Texte. The OCR runs without language correction (typos stay visible) but drops accents and
   misreads formulas: check every accent, number and symbol on the frame itself before calling it a mistake.
   Compare on-screen text with the script and the facts with the source.
6. **Judge.** Go through every axis of `criteria.md`. Each finding gets a time code, a severity (🔴 blocking:
   wrong fact, typo, unreadable or hidden text, broken sync · 🟠 to fix: a viewer notices it · 🟢 suggestion),
   the rule it breaks, and a concrete fix that names the source to change (scene and selector, style file,
   `narration.md`, the SRT generator…), never "improve the rhythm".
7. **Write** `$D/review.md` from `report-template.md`, in the video's language (the template is French;
   translate its headings for another language, but keep a « Décision de l'auteur » or « Author's decision »
   column: `storyboard.py master` looks for it). Plain sentences. Overwrite the previous review: git keeps the
   history.
8. **Stop.** Give the verdict, the three fixes that matter most and the path of the report. Do not change the
   video sources or re-render unless the author asks; then the fixes go through the normal pipeline
   (`${CLAUDE_PLUGIN_ROOT}/references/production.md`) and you run this review again.

## Storyboard episodes: the mandatory review

An episode with `D/storyboard.json` needs this review between the render of the voice-fitted montage and the
master, and the author decides on every proposal. On top of the steps above:

- **Reading times.** Run `python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/storyboard/scripts/storyboard.py" check D`
  and copy its result under « Mesures ». A screen under its floor or its validated time is 🔴. Then look at
  the frame just before each cut: every element marked « obligatoire » is fully in, and has been for its
  reading time (the rule is in `references/reading-time.md`; do not re-derive it). A long hold with a frozen
  picture (over about 4 s) is 🟠, with a fix that adds a small motion, not one that shortens the screen.
- **Holds.** A hold is the silence after a screen's last sentence while the picture stays. Its **scripted
  breath** is wanted and never reported (`respiration_s` of the screen in `storyboard.json`). Report a hold 🟠
  when it goes more than 1 s past its breath without a board change, or when holds past their breaths add up
  to more than 10 % of the duration (`storyboard.py check` prints both; thresholds in `seuils`). The fix is in
  the composition (reveal along the voice, keep an element on the next screen of the board), never a faster
  voice and never a cut breath.
- **Words outside captions.** Count the readable words of each settled frame in `$W/texts.md` /
  `layout.json`, captions, headline and channel layer apart: more than 8 labels on a frame is 🟠 (starting
  value), and so is a label that repeats the spoken sentence instead of naming a part of the diagram.
- **Diagram size.** Run `layout.py` with the `schema` values of the channel's `style.json` (starting values
  `--diagram-min 0.80,0.35 --small 32`) and copy the « Diagram box » line under « Mesures ». Under 80 % of the
  useful width is 🟠. Report the height measure; flag it only below what the author has accepted for the
  channel. A diagram text under 32 px is 🟠.
- **Proposals to decide.** Number every finding as a proposal (P1, P2…) and fill « Propositions à trancher »;
  the author writes « oui » or « non » (and a word if needed) in the decision column. Apply only the accepted
  ones, through the sources, then render again and run this review again. `storyboard.py master` refuses a
  `review.md` without that column or with an empty decision.

**Silent montage** (`*.brouillon.mp4`): optional, only if the author asks. Skip loudness, true peak, silent
holes, speech rate and the SRT (`measure.py` without `--words` and `--srt`), do not report the draft mark,
report sync only when a picture comes more than about 1 s after its word, and write `D/review.brouillon.md`
so `D/review.md` stays the review of the voiced montage.

## Known patterns

- **Caption anchored on its bottom.** A caption block placed by its bottom edge climbs onto the card above
  with 3–4 lines and floats far below it with 1. `layout.md` names the anchor from the measured positions.
  The fix is in the caption layer of the style: anchor the block's top at a fixed gap under the scene's
  lowest element, and cap captions at 2 lines (`references/channel-style.md`).
- **Source chip under the card.** A « Source · … » chip right above the caption counts as the graphic in the
  gap measure: a collision there is real.
- **Highlight box drawn before the font is measured.** An accent box shorter or longer than its line of text
  is an animation/measure bug, visible on one frame only: look at every headline's settled frame.

## Optional: deeper sound review

If `earshot` is installed (`uv tool install "earshot[mcp] @ git+https://github.com/Leonxlnx/earshot"`; its
first run downloads about 1.1 GB of open models, ask the author first), `earshot critique <video>` adds
timestamped sound fixes (sync of effects to cuts, mix). Not required: `measure.py` covers loudness, peaks and
pauses.

## Limits

- The OCR is good on condensed capitals and mono labels, weak on formulas and very small text
  (`ocr-unsure` flags); those are read by eye.
- "Graphic above the caption" is any drawn pixel brighter than a dark grid background: on a light or busy
  background the gap measure is meaningless, say so and judge by eye.
- Still-stretch detection ignores the progress bar (top 40 px); a slow continuous animation counts as movement.
- Taste stays a judgement: say what you see and why it costs attention or retention; never invent platform
  statistics.
