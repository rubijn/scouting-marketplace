# Changelog — vertical-video

## 0.6.0

- New skill `motion-takes`: compares several renders of the same video to choose or tune its animations.
  `motion_takes.py find` lists where the renders differ (time, strength, zone); `build` writes an offline page that
  shows one moment at a time, zoomed, in a loop and in slow motion, and switches from one version to the other in
  place. The author picks a version per moment, writes remarks and copies the choices. Optional step 8b of
  `production.md`.
- `channel-style.md`, new section « Motion »: a curve per role instead of one curve everywhere, and what never passes
  its target. `video-review` checks it (`criteria.md`, § Animation).

## 0.5.0

- `prompteur`: karaoke. The word to speak fills from left to right, sentence by sentence and in scroll mode, on the word
  estimate of `draft_timing.py`; no microphone. `K` turns it off. In scroll mode the reading line stays on the row being
  spoken, and the breath is a bar that shrinks to the first word of the next sentence.
- `prompteur`: intonation cues on the words, new optional list `cues` of `prompteur.json` (`up`, `down`, `slow`, `soft`,
  `pause`, two per line at most), with a legend shown by « Légende » or `L`. A file without `cues` builds as before.
- `build_prompteur.py --compare timing.json`: the gap between the page's words and a recorded voice, line by line.

## 0.4.2

- The settings of the plugin `channel` serve here too: without `videos.dir`, the episode folder is the one of
  `channel.publication`; `video-script` takes its language from `channel.language`.
- `video-script` ends with `/humanizer:humanize` in any language, when it is installed.
- `prompteur`: a missing `narration.md` gives a sentence instead of a Python trace.

## 0.4.1

- `voice-takes`: running `split` again keeps the takes added by hand in `takes.json`, their clips and the choices
  that name them. Such a take is recognised by its `wav`, any name other than those of the script's own cuts
  (`NN-N.wav`). A take whose sentence is no longer in `narration.md` is printed instead of vanishing.

## 0.4.0

- New skill `video-notes`: an offline page where the author goes through a rendered video frame by frame, circles
  what is wrong on the picture and writes remarks, saved to a file or copied with the frame, the time and the shot;
  the page of the next version lists each remark with its answer. Works on any video file: shots from
  `video/board.json` or a simple list, else detected cuts; a viewing copy is made when a browser could not play the
  source frame for frame. `production.md`, step 10, uses it.

## 0.3.0

- New skill `video-benchmark`: lists the videos of public accounts with their counters, samples the most and
  least seen of each account under blind codes, cuts a strip of the first three seconds of each, has two fresh
  subagents note yes-or-no traits without any counter, then tests each trait inside each account (difference of
  rank, reshuffling test, readers' agreement) and against YouTube's "most replayed" graph where it exists. It
  reports what holds, what is not shown and the limits. `hooks.md` § 1 points to it.

## 0.2.0

- New skill `voice-takes`: every attempt at every sentence cut out of the raw recordings, compared on an offline
  page (one player per take, the proposed take and why, what differs from the script, « à refaire », remarks, the
  chosen takes played in a row), the choices pasted back, then `voix.choix.wav` for the voice preparation. Every
  voice montage now goes through this page (`production.md`, step 7).
- `takes.py cues`: finds a restart cue left inside a prepared voice, in short windows.

## 0.1.3

- New reference `hooks.md`: what holds viewers on a subject (most seen against least seen), the first frame
  readable at phone size, 8 openings on different angles, a blind simulated panel and what it cannot say,
  what to read after publishing. `video-script` uses it and offers the panel; review grid R13.
- Default length of a video made from an article: 65 to 70 s, never under 60 s (was 30 to 60 s).
- The length is measured with `draft_timing.py`, no longer deduced from a number of words.

## 0.1.2

- `storyboard`: the page `storyboard.html` has a « Prompteur ↗ » button to the episode's `prompteur.html`
  when that file exists; `prompteur` runs `storyboard.py html` again after its build so the link is there.
- `video-script`: in a series, the screen of the sentence that answers the previous episode shows that
  episode's question, big and labelled (« ÉPISODE N : »), as a mandatory element; review grid R12.

## 0.1.1

- `prompteur`: `draft_timing.py` counts the thousands group of a number such as « 15 000 » as
  one syllable (« mille »), not as three digits read one by one.

## 0.1.0

First public version.

- Skills `video-script` (new: script and subtitles of a short vertical video), `storyboard`, `prompteur` and
  `video-review`, generalized from a working production setup: the episode folder comes from an explicit
  path or `videos.dir` of `.scouting/site.json`, no project-specific path, no series-specific path.
- The rules the skills apply are standalone references: `reading-time.md`, `boards.md`, `script-rules.md`
  (format, writing rules, review grid R1–R11, publishing checklist), `channel-style.md` (captions,
  HyperFrames safe use), `production.md`, `episode-folder.md` (the `gen.py` and voice-preparation contracts).
- `storyboard.py`: HyperFrames launcher found through `HYPERFRAMES_LAUNCHER`, the project's skill copy or a
  pinned `npx`; `master` accepts any `*.<lang>.mp4` and an « Décision de l'auteur » column (the former
  « Décision du propriétaire » is still read).
- `fit_voice.py --voice`, `build_index.py` detects any `voix.*.wav`, `srt_from_timings.py` reads word
  timings (`timing.final.json`, `timing.json`) and takes `--lang`; `measure.py --words` also reads those
  timing files.
