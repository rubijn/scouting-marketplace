# vertical-video

Script, storyboard, teleprompter and critical review of a short vertical explainer video (TikTok, Reels,
Shorts), made with your own voice and rendered locally with HyperFrames.

The idea at its core: **the reading time of each screen is fixed before the voice is recorded, and kept
after it.** A screen lasts as long as a viewer needs to read what matters on it, never just as long as the
sentence that names it.

## Skills

| Skill | Does |
| --- | --- |
| `/vertical-video:video-script` | from an article, a note or a topic: `narration.md` and `video.<lang>.md` (timed table, hooks, caption, checklist), openings compared and, on request, read by a blind simulated panel ([`references/hooks.md`](references/hooks.md)), a fresh review with a fixed grid; after the render, the SRT |
| `/vertical-video:storyboard` | one still per screen, mandatory elements, reading floors, an offline page to review and time them, validation, `check` of a built composition, `master.json` |
| `/vertical-video:prompteur` | the teleprompter page to record the voice, with a karaoke highlight and intonation cues; the silent-draft timing; laying the recorded voice on the validated storyboard |
| `/vertical-video:voice-takes` | after the recording: an offline page to hear and choose the best take of every sentence, then the raw montage of the chosen takes |
| `/vertical-video:motion-takes` | once several versions are rendered: an offline page to compare their animations, one moment at a time, zoomed, looped and slowed, and choose a version per moment |
| `/vertical-video:video-benchmark` | before writing: compares the openings of public accounts, most seen against least seen inside each account, read blind, and says which traits hold |
| `/vertical-video:video-notes` | after a render: an offline page where the author goes through the video frame by frame, circles what is wrong and writes remarks, then finds the answer to each on the next version; any video file, storyboard optional |
| `/vertical-video:video-review` | measures (ffmpeg), local OCR and layout checks, then a report of timestamped findings with the fix to make |

The pages, the terminal output of the storyboard, the teleprompter and the review report are in French, and
the voice estimate of the silent draft is tuned on French. The scripts work for another language (file
names carry `<lang>`), but expect to translate the UI strings and refit the voice estimate.

## Install

```bash
claude plugin marketplace add rubijn/scouting-marketplace
claude plugin install vertical-video@scouting
# restart Claude Code
```

## Workflow

```
video-script  →  storyboard (validation 1)  →  prompteur: record  →  voice-takes: choose the takes
   →  your voice preparation
   →  prompteur: fit the voice  →  render with HyperFrames  →  video-script: SRT
   →  motion-takes, when animations are to be chosen
   →  video-review and video-notes (validation 2)  →  storyboard master  →  you publish (validation 3)
```

The full table of steps, with who does what, is in [`references/production.md`](references/production.md).
A video without a storyboard skips the storyboard and the master.

## What you bring

This plugin does not render on its own. Each episode has:

- **a composition script** (`gen.py`), a HyperFrames composition written with the `hyperframes` skill, that
  exports `video/board.json` for the storyboard and reads the timing files this plugin writes;
- **a voice preparation** (`prep_voice.py` or equivalent): retakes cut, loudness normalised, local
  word-level transcription (faster-whisper), every word aligned on `narration.md` → `timing.json`;
- **a channel style** (colours, fonts, channel layer, captions), whose `style.json` the review reads.

Both contracts are in [`references/episode-folder.md`](references/episode-folder.md); the style rules in
[`references/channel-style.md`](references/channel-style.md).

## Configuration

Project file `.scouting/site.json` (the marketplace's site contract, see the repository `AGENTS.md`). Keys
read here, all optional:

| Key | Meaning |
| --- | --- |
| `videos.dir` | episode folder pattern, e.g. `content/social/{slug}` |
| `videos.style` | path of the channel's `style.json` |
| `videos.series` | folder of a series (shared code, teleprompter index) |
| `site.languages`, `site.url` | video language by default, the "full article" line of the caption |
| `articles.dir`, `articles.file` | where the source article lives |
| `commands.video_dry` | the project's dry run for a video (prints, sends nothing) |

Without the file, give the episode folder explicitly. Environment, optional:

| Variable | Meaning |
| --- | --- |
| `HYPERFRAMES_LAUNCHER` | path of a HyperFrames launcher taking `--cli-version V <command>` |
| `HYPERFRAMES_VERSION` | the pinned CLI version used for stills (default in `storyboard.py`) |

## Dependencies

| Dependency | Source | Licence | Used by |
| --- | --- | --- | --- |
| `hyperframes`, `hyperframes-cli`, `hyperframes-registry` (skills) | [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) | Apache-2.0 | composition, stills, render |
| `short-form-video-script` (skill, optional) | [social-media-skills/skills](https://github.com/social-media-skills/skills) | MIT | `video-script` (method) |
| `humanizer` (plugin of this marketplace), or `humaniseur-fr` for French (optional) | here / [samber/cc-skills](https://github.com/samber/cc-skills) | MIT | `video-script` |
| `earshot` (optional) | [Leonxlnx/earshot](https://github.com/Leonxlnx/earshot) | see upstream | `video-review` (sound) |
| ffmpeg, ffprobe | ffmpeg.org | LGPL/GPL | all |
| uv, Python 3.10+, Pillow | astral.sh / PyPI | Apache-2.0/MIT, MIT-CMU | `video-review` |
| faster-whisper (`voice-takes`, and in your voice preparation), numpy | [SYSTRAN/faster-whisper](https://github.com/SYSTRAN/faster-whisper) | MIT, BSD-3-Clause | takes, voice alignment |
| Node.js 22+ | nodejs.org | MIT | HyperFrames |
| `swiftc` + Apple Vision (Xcode Command Line Tools) | Apple | — | `video-review` OCR, **macOS only** |

### Using HyperFrames safely

Its defaults talk to the vendor's services. Here it is used this way, and the skills assume it:

- the CLI runs only at a **pinned version** (never a floating latest, never a global install);
- **telemetry disabled** (`telemetry disable`, `HYPERFRAMES_NO_TELEMETRY=1`), no usage notes or feedback sent;
- **local render only**: no `share`, `publish`, `cloud` or serverless render, no vendor account or voice,
  no paid feature;
- no command that sends frames to a third-party API;
- a registry block is read before it is used, like any third-party code.

## Privacy

Recording, transcription, OCR and render run on your machine. Recordings and MP4 files never go into git.
No skill of this plugin publishes: posting stays your own step.
