# social

The short texts around a publication, in the voice of the account, and a simulated audience to test them. It
proposes; **it never posts**, answers or edits a profile.

| Skill | Does |
| --- | --- |
| `/social:voice` | writes the voice sheet of an account or of a character, from real texts; the others read it |
| `/social:profile` | the name shown, the description within the limit, the link, what to pin |
| `/social:hook` | several openings for one video, post or cover, each working in its own way |
| `/social:caption` | the caption of each platform, the YouTube title, the hashtags, the mentions that are due |
| `/social:reply` | proposed answers to comments, and which ones to leave alone |
| `/social:panel` | shows a design, a thumbnail, an opening or a text to a simulated audience, blind |

Start with `voice`: a sheet of one page, `.scouting/voices/<name>.md` in the project
([its form](skills/voice/references/voice-sheet.md)).

## Install

```bash
claude plugin marketplace add rubijn/scouting-marketplace
claude plugin install social@scouting
claude plugin install humanizer@scouting   # optional, recommended
# restart Claude Code
```

## With the other plugins

Each one is optional; without it, the skill says so and goes on.

- `humanizer`: the last pass on every text.
- `vertical-video`: `video-script` keeps its own hook step for a narrated explainer, and uses `panel` when it is here.
  `video-benchmark` studies the openings of other accounts.
- `channel`: `caption` writes the texts in the file `publish` sends, after the owner's yes; `stats` reads the retention
  that tells whether a hook worked.

## What a panel is worth

One model plays the whole audience. It is good at finding a reading the author had not seen, and says nothing of how
many people will like, watch or buy. The skill states it in each report.

## Based on

| Source | Licence | What was taken |
| --- | --- | --- |
| [`social-media-skills/skills`](https://github.com/social-media-skills/skills) by Frank Heijdenrijk, commit `f28cef2` | MIT, in `LICENSES/` | the method of five skills, written again: a voice taken from evidence, with its "never" list and a test on a new subject; the profile read as a path; hooks by the way they work; the first line before the rest; the answer chosen by the kind of comment |
| [Maier et al., 2025](https://arxiv.org/abs/2510.08338) | paper | `panel` asks in words and codes afterwards: asked directly for a number, a model gives unrealistic distributions |
| [Argyle et al., 2022](https://arxiv.org/abs/2209.06899) | paper | a detailed profile for each person changes the answers |
| [Bisbee et al., 2024](https://doi.org/10.1017/pan.2024.5) | paper | the limits: less variety than among real people, answers that move with the wording and with time |

The idea of a panel of invented buyers with a budget and a reason to say no comes from
[a short video of Signal Service](https://www.tiktok.com/@signalservice_/video/7707781677036113185); its prompt was not read.

## Dependencies

Python 3.11 or later for `panel`, nothing else.
