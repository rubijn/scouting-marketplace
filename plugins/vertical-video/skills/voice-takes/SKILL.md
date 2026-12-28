---
name: voice-takes
description: >-
  Compare the takes of a recorded voice before anything is edited: cuts every attempt at every sentence of
  narration.md out of the raw recordings, in any order and in any file, and opens an offline page
  (one card per sentence, one player per take, the proposed take and why, what was said differently from the
  script, « à refaire », a remark, the chosen takes played in a row, a button that copies the choices). Then
  builds the raw montage of the chosen takes for the voice preparation. Use it every time the author has
  recorded a voice, even a single take, and before any voice montage: "I put the audio in the folder", "cut
  each sentence", "which take is better", "I recorded it again", « j'ai mis les audio dans le dossier »,
  « j'ai enregistré », « j'ai réenregistré », « coupe chaque phrase », « quelle prise tu préfères », « monte
  la voix », or when the author pastes the choices the page copied. It never records, never changes a
  recording, never publishes.
argument-hint: "[episode folder | slug]"
---

# Voice takes

The author reads a script several times; choosing the takes from a table of timings is guesswork for them.
This skill gives them a page where every take of a sentence is one click away, with a proposal already made.
**Every voice montage goes through this page**: no montage is built from takes the author could not hear.

- `D` = the episode folder (`${CLAUDE_PLUGIN_ROOT}/references/episode-folder.md`). It needs `D/narration.md`.
- `T="${CLAUDE_PLUGIN_ROOT}/skills/voice-takes/scripts/takes.py"`.
- `W="uv run --with faster-whisper --with numpy python -I"` (in zsh, write it out: `$W` is not split).

The page and the keys of `takes.json` are in French, like the plugin's other pages.

## Steps

1. **Cut.** `uv run --with faster-whisper --with numpy python -I "$T" split D [--lang fr]`. It takes every
   recording of `D` and `D/audio` (`--raw a.wav b.wav` for others), ignores a file whose sound is the same as
   another's, transcribes locally **without the script as a prompt** (a prompt hides slips), listens again to
   any voice the first pass skipped, and writes `D/takes.json`, the cuts and the page in `D/.check/takes/`.
   On an Apple chip it uses the graphics processor (a few seconds a minute of voice); `--device cpu` elsewhere.
   A model not yet on the machine is downloaded once; the voice itself never leaves it.
2. **Read the output before proposing anything.** For each line: the takes, `accord` (closeness to the text,
   1 = same words), inner pauses, `ton` (spread of the pitch in semitones: higher is livelier), loudness, and
   `script → heard`. Then:
   - a line with **no take**, or whose best `accord` is low: listen for a cause (another sentence order, a
     sentence skipped) before calling it missing;
   - `outside the text`: restart cues and false starts. None may end up inside a chosen take;
   - a difference that the transcription alone may have invented (homophones, names, a web address) is a
     question, not a fault: say « on entend plutôt … ».
3. **Propose.** The script's own choice is only a start (no long hole inside, closest text, last take).
   Correct it in `D/takes.json`: for each line set `choix` (a take's `id`), `pourquoi` (one short sentence in
   the author's language, comparing with the other take) and `refaire: true` for a line no take saves. What
   counts, in this order: the right words; the sentence understood at first hearing; the hook short; a
   livelier take for a punch line; a silence after a question kept; levels close to the neighbours'. When the
   author named a take for a line, it is that one. Then `python3 -I "$T" page D`.
4. **Show.** Open the page headless once (no script error; every `audio` has a duration — an `ERR_ABORTED` on a WAV is only the browser stopping after the header), then open it for the
   author (`open D/.check/takes/index.html` on macOS) and give the path. In the reply: the table `# | phrase |
   prise | pourquoi`, then the questions, numbered: sentences to record again and **how to say them**, wording
   that differs from the script, words you are not sure to have heard. Say that the proposal rests on
   transcription and measures, not on listening: the author's ear decides.
5. **New recordings.** Run `split` again: transcriptions are kept by sound, so only the new file costs time,
   and lines already given a reason or a remark keep their choice. Update steps 2 to 4 for the lines concerned.
   **A take added by hand** in `D/takes.json` is recognised by the name of its clip: any `wav` other than the
   names `split` gives its own cuts (`NN-N.wav`, such as `03-2.wav`). Name it `03-main.wav`, put the clip in
   `D/.check/takes/`, and give the take an `id` unique in its line and every key the other takes have. `split`
   then keeps the take, its clip and the choice of it, as long as the line's text is the same in `narration.md`;
   otherwise it prints the take it left out. A clip named like a cut is deleted.
6. **Choices.** The author clicks « Copier mes choix » and pastes. `python3 -I "$T" apply D -` with that text
   on stdin. A line marked « à refaire » waits for a new recording; a remark is a request, answer each one.
   An author who says the proposal is fine has chosen: go on.
7. **Montage.** `uv run --with numpy python -I "$T" montage D` writes `D/voix.choix.wav`: the chosen takes in
   order, levels matched to their median (6 dB at most), the room's own silence between them. It is the raw
   file for the voice preparation (`references/production.md`, step 7), which sets the pauses. The text then
   follows the voice, as usual.
8. **Last check.** On the prepared voice, `… "$T" cues D voix.<lang>.wav` looks for a restart cue left inside
   a sentence and a click at the start. Whole-file transcription merges such a cue into the sentence; short
   windows find it. Listen to each passage it names, and ask the author to listen to the voice once in full
   before the master.

## In the repo

Versioned: `takes.json` (choices, reasons, times: the recipe of the montage). Not versioned: the recordings,
`.check/`, `voix.choix.wav`. Never delete, move or rewrite a recording.
