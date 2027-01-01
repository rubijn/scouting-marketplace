# The episode folder

Every skill of this plugin works on one **episode folder** `D`: everything about one video lives there.

## Finding it

1. An explicit path given by the user (`/vertical-video:storyboard content/social/my-video`) wins.
2. Otherwise the project's site contract, `.scouting/site.json` at the repository root:
   `videos.dir` with `{slug}` replaced by the video's slug (`"content/social/{slug}"`). The user names
   the slug, or the skill lists the existing folders and asks.
3. Without `videos.dir`, the folder of `channel.publication`, which the plugin `channel` uses for the same video
   (`videos/{slug}/publication.md` gives `videos/{slug}`).
4. None of them: ask for the folder. Never guess a path, never create one outside the project.

Keys of `.scouting/site.json` this plugin reads (all optional; see the marketplace `AGENTS.md`):

| Key | Used by | Meaning |
| --- | --- | --- |
| `videos.dir` | all | episode folder pattern, `{slug}` placeholder |
| `videos.style` | `video-script`, `video-review` | the channel's `style.json` (colours, safe zones, `schema` thresholds); see `channel-style.md` |
| `videos.series` | `prompteur`, `storyboard` | optional folder of a series: shared code, `prompteurs.html` index |
| `channel.publication` | all | its folder is the episode folder when `videos.dir` is absent |
| `channel.language`, else `site.languages` | `video-script` | the video language when the user does not say (the first of the list) |
| `site.url` | `video-script` | the "full article" line of the caption |
| `articles.dir`, `articles.file` | `video-script` | where the article a video is made from lives |
| `commands.video_dry` | `video-review`, `storyboard` | a dry run that prints the file, caption and target accounts of a video, sending nothing |

A `commands` entry is only ever run in its dry form. Publishing is never done by this plugin.

## What is in it

```
D/
├── video.<lang>.md        script: header, timed table (time | said | on screen | visual), hooks, caption, checklist
├── narration.md           the spoken text only: # title, one ## per beat, one sentence per line, > visual notes
├── prompteur.json/.html   teleprompter data and page (skill prompteur)
├── gen.py                 YOUR composition script (HyperFrames scenes), see below
├── video/board.json       written by gen.py on every run: screens, elements, captions
├── storyboard.json/.html  reading times, validation (skill storyboard)
├── planches/*.jpg         one still per screen (540 px wide)
├── takes.json             takes of every sentence, the chosen one and why (skill voice-takes)
├── motion-takes.json      versions of the animations compared, moments and choices (skill motion-takes)
├── timing.draft.json      estimated voice laid on the storyboard (silent montage)
├── timing.json            the prepared recording: every word aligned on narration.md
├── timing.final.json      the recording laid on the validated storyboard
├── video.<lang>.srt       subtitles (srt_from_timings.py)
├── review.md              critical review and the author's decisions (skill video-review)
├── master.json            hashes of the published master (storyboard.py master)
└── not versioned: raw recordings, voix.choix.wav, voix.<lang>.wav, voix.final.wav, *.mp4, video/.hyperframes/, .check/
```

Add `*.wav`, `*.m4a`, `*.mp3`, `*.mp4`, `*.mov`, `.check/` and `video/.hyperframes/` to the project's
`.gitignore`: media never go into git.

## What you bring: the composition and the voice preparation

This plugin does not ship a renderer. Each episode has its own `gen.py`, a HyperFrames composition
written with the `hyperframes` skill, usually copied from the closest previous episode and adapted.
A series can share its code in `videos.series` (for example `serie.py`).

**`gen.py` contract.** On every run it writes `D/video/board.json`:

```json
{"total": 42.1, "screens": [{"id": "s5", "tableau": "T2", "start": 9.71, "dur": 2.82, "lines": [5],
  "head": ["Every token", "has a number"],
  "elements": [{"id": "s5-nums", "label": "a number under each word", "text": "1802 29117 1065",
                "relations": 1, "appear": 11.6, "default": true}],
  "captions": [{"s": 9.83, "n": 5, "text": "Every token has a number,"}]}]}
```

- one entry per scene; `tableau` = its board (optional, `boards.md`); `lines` = indices of its lines
  in `narration.md`; `appear` = absolute time the element is fully in (end of its entrance);
- `text` = what a viewer actually reads (the numbers, the words), not a description;
- it reads its timing in this order: `timing.final.json`, then `timing.draft.json`; it refuses the
  final render when `storyboard.py check` fails.

**Voice preparation** (`prep_voice.py` or the equivalent in the series code) turns the raw recording
(`voix.choix.wav`, the takes chosen with `voice-takes`) into `voix.<lang>.wav` and `timing.json`:

- retakes still in the file cut (`--cut A-B`), loudness normalised to −14 LUFS;
- a **local** word-level transcription (for example faster-whisper `large-v3-turbo`, proper nouns in
  the initial prompt): the voice never leaves the machine;
- every word aligned on the text of `narration.md`, written as
  `{"total": s, "lines": [{"text": "...", "words": [["word", start, end], ...]}]}`;
- pauses between sentences shortened to the scripted breaths (`reading-time.md` § Breaths).

`draft_timing.py` (skill `prompteur`) writes the same shape without a voice, so `gen.py` builds the
silent montage and the voiced one with the same code.
