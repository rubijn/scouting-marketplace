# Production of a storyboard video

The order of the steps and who validates what. The author validates three times; Claude never publishes.

| # | Step | Who | Skill / tool | Output |
| --- | --- | --- | --- | --- |
| 1 | Script: `video.<lang>.md` and `narration.md`, its opening chosen with `hooks.md` (blind panel if the author wants it), its length measured, then the humaniser of the video's language | Claude | `video-script` | script files |
| 2 | Pedagogical review by a fresh subagent with the grid R1–R13; fixes | Claude | `video-script` | remarks and fixes, shown to the author |
| 3 | HyperFrames composition (channel style, captions anchored under the diagram), elements revealed along the voice; stills of each screen's final state; reading times computed | Claude | `hyperframes`, your `gen.py`, `storyboard` | `gen.py`, `video/`, `storyboard.json`, `storyboard.html`, `planches/` |
| 4 | **Validation 1**: script, screens, mandatory elements and times, in one pass; facts `[to verify]` settled; on the first episode, the reading constants calibrated with the chrono | **author** | `storyboard` | validated `storyboard.json` |
| 5 | Silent montage on the validated times (`*.brouillon.mp4`, a name no publishing step accepts); the author watches it once if they wish | Claude | `prompteur` (`draft_timing.py`), `gen.py` | draft MP4, not versioned |
| 6 | Teleprompter, then the recording, one sentence per breath | Claude, then **author** | `prompteur` | `prompteur.html`, raw recording |
| 7a | **Choice of the takes**: every take of every sentence on one page, a proposal with its reason, sentences to record again; then the raw montage of the chosen takes | Claude, then **author** | `voice-takes` | `takes.json`, `.check/takes/index.html`, `voix.choix.wav` |
| 7b | Voice preparation from that montage (loudness, local word-level transcription, alignment); the text follows the voice; the voice **laid** on the validated times | Claude | your `prep_voice.py`, `prompteur` (`fit_voice.py`) | `voix.<lang>.wav`, `timing.json`, `timing.final.json`, `voix.final.wav` |
| 8 | Composition on that timing, HyperFrames `check` without error, local render at a pinned CLI version with telemetry off, SRT from the real timing | Claude | `gen.py`, `storyboard check`, `video-script` (`srt_from_timings.py`) | `<slug>.<lang>.mp4`, `video.<lang>.srt` |
| 8b | Optional, when a movement is to be chosen or tuned: several versions rendered, compared moment by moment; the choice applied in the sources | Claude, then **author** | `motion-takes` | `motion-takes.json`, `.check/motion/index.html` |
| 9 | **Mandatory review** of the voiced montage, reading times checked screen by screen; numbered proposals | Claude | `video-review` | `review.md` |
| 10 | **Validation 2**: each proposal accepted or refused, and the author's own remarks written on the frames of the video; accepted ones applied in the sources, master rendered again, review run again | **author**, then Claude | `video-review`, `video-notes` | decisions in `review.md`, `.check/notes/`, final master |
| 11 | `master.json` (hashes of the validated storyboard, the voice, `review.md` and the MP4); the project's video dry run and the checklist | Claude | `storyboard master`, `commands.video_dry` | `master.json`, dry-run output |
| 12 | **Validation 3**: publication, by the author, with the project's own tool | **author** | — | — |

A video made the simple way (from an article, no storyboard) skips steps 2, 4, 5 and 11: script, record,
choose the takes (`voice-takes`), compose on the prepared voice, render, SRT, review. Propose the storyboard anyway for any new video:
reading times are the same problem whatever the source.

## Rules that hold across the steps

- **The text always follows the voice.** Once the voice is recorded, any gap between what was said and
  `narration.md` is fixed in the **text** (narration, `prompteur.json`, the script), never in the voice,
  without asking: captions must read exactly what is heard. A fact the voice got wrong is the exception:
  say so and ask for a retake. The text change drops the storyboard validation: list the gaps and ask the
  author to validate again before `fit_voice.py`.
- **Retakes.** The author sometimes reads a sentence twice and says a restart cue before the new take.
  `voice-takes` finds them, transcribing **without a prompt** (a prompt makes the model skip the slip), and the
  author hears each take before choosing. Never build a montage from takes they could not compare. Then check
  the prepared voice with `takes.py cues`: a whole-file transcription hides a cue left inside a sentence.
- **Nothing leaves the machine.** Transcription, OCR and render are local. Recordings and MP4 never go
  into git.
- **Never publish.** Only dry runs (`commands.video_dry`). The author posts.
