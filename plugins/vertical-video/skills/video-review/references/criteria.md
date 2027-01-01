# Review criteria · vertical science and tech explainer

Each axis lists what to check and where the evidence is. Rules come from `short-form-video-script` (WATCH)
and the plugin's references: `script-rules.md` (format, writing, checklist in `video.<lang>.md`),
`channel-style.md`, `reading-time.md`, `boards.md`. Score each axis from 1 to 5 in the report.

## 1. Accroche (0–3 s)

- The first frame already carries the hook in big text, no logo, no intro (`sheets/sheet_00.jpg`).
- Something moves or changes before 3 s (`measures.md` « opening »).
- The hook is said in full before 3 s (« words in the first 3 s ») and matches the on-screen text.
- The promise of the hook is kept later (the « Promesse tenue » beat of the script); no bait.

## 2. Rythme

- One beat = one picture change; the graphics change every 2–4 s with captions masked
  (« still graphics »). A still stretch over 4 s is a finding unless the voice is the point.
- No scene over 8 s without motion inside (« shot length »).
- Silent holes ≥ 0.7 s inside the speech (« silent holes », « gaps between words »): a breath before
  a payoff can be a choice; three in a row is dead air. Say which to cut.
  In a storyboard episode the scripted breaths (1.0 s after a question or a key sentence, 0.6 s between
  sentences, `respiration` in `prompteur.json`) are wanted: report only what goes beyond them (SKILL.md,
  « Storyboard episodes », Holds).
- Speech rate 140–200 words/min (French; adjust for the video's language); too slow drags, too fast loses the captions.
- Duration: past 35 s each second must earn its place; name the beat to cut if one repeats.
- The ending loops back to the first frame (« loop »), and the last line runs into the first.

## 3. Animation

- Elements enter on the word that names them (`T.word` / `T.cue`), not after: compare the frame of
  the word in `words.json` with the frame where the element is fully in.
- Entrance done before the eye needs it: a card still sliding when the caption already moved on is late.
- A curve per role, the same from one scene to the next (`channel-style.md`, « Motion », or the channel's own table): the
  same arrival on everything is 🟢 on a video made before the channel had a table, 🟠 after. A bar, a gauge or a counter that
  passes the value the voice says, even for one frame, is 🔴. A bouncing opacity, or a text that still moves while it
  is read, is 🟠.
- No jitter, no snap back, no element that pops without
  a transition while its neighbours ease in.
- Highlight boxes, underlines and strike-throughs fit their text on the settled frame.
- Counters, charts and ticks reach their final value and hold it long enough to be read
  (≥ 0.8 s for a number, ≥ 1.5 s for a chart).
- The board transition does not hide the first word of the next scene.

## 4. Composition

- Caption block: anchor, gap to the graphic, line count (`layout.md` « Caption block »). Collisions
  are 🔴 when text is covered, 🟠 when touching; a floating caption is 🟠.
- Nothing important in the unsafe bands (top 250, bottom 400, right 150 px), except the channel
  layer at the top.
- One idea per screen: headline + one evidence card + caption. Count the text blocks on the settled
  frame; more than four competing blocks is too many.
- Hierarchy: the claim (accent line of the headline) is the biggest thing; labels are smaller and
  muted; the eye path goes top → card → caption.
- Alignment: left edges of headline, card and chip share the safe-left line; nothing overflows its
  card or the frame (« edge »).
- Readability on a phone: text under 24 px OCR height (« small »), contrast under 3:1 (« contrast »).
  Mono labels in the muted colour are the usual suspects.
- Empty space used on purpose: a frame with a big dead area while the caption is crushed against
  the card is a layout to rebalance.

## 5. Texte (orthographe, typographie, cohérence)

- Spelling and grammar of every on-screen text (`texts.md`) and caption; agreement of past
  participles (« trouvée », « vérifiée »).
- French capitals keep their accents (É, È, À, Ç): check on the frame, OCR drops them.
- French typography: non-breaking space before « : ; ? ! » and inside « guillemets », « … » (one
  character) rather than « ... », thousands separated by a space (1 000), abbreviations with a
  period (nov.), no English quotes or apostrophe mixes (' vs ’) within one video.
- Same spelling of names everywhere; dates and numbers identical in the voice, the caption, the card
  and the article.
- Captions say what the voice says (the recording is the truth); a caption that cuts a word group
  in an odd place (« UN / PROGRAMME ») is 🟢 unless it changes the meaning.
- SRT: ≤ 32 characters a line, ≤ 2 s a cue, no overlap, ends with the voice (`measures.md`).

## 6. Fond (exactitude)

- Every claim on screen matches the article and its dated facts; « serait », « selon » kept where
  the article hedges.
- Sourced claims carry the « Source · … » chip; computed values (charts, counts) are right.
- AI disclosure, no fabricated statistic, no promise the video does not keep (`script-rules.md`, checklist).

## 7. Son

- Loudness -16 to -12 LUFS (target -14), true peak ≤ -1 dBTP.
- Voice starts at once; no clicks or cut breaths at the edit points of the recording (listen near
  the `--cut` points noted in `video.<lang>.md` if the author allows playback, otherwise note it as to
  check).
- Music or effects never cover the voice (earshot, if installed).
