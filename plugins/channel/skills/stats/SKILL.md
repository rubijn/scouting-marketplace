---
name: stats
description: >-
  Read the audience figures of the short videos of a channel on TikTok, Instagram and YouTube, in one pass and
  read-only: followers, then for each published video its views, likes, comments, shares, watch time, retention
  and where its views come from; write a dated record in the project and show what changed since the record
  before it. Use it whenever the user wants the numbers of their own channel: "how are my videos doing", "take
  the stats", "compare the last videos", « où en sont les vues », « fais le relevé », « les chiffres de la
  chaîne », « quelle vidéo marche le mieux ». The project must have a `channel` section in
  .scouting/site.json; without it, the skill helps to write it. Not for the accounts of other people (that is
  video-benchmark of the vertical-video plugin), nor for the visits of a website. It never publishes, replies or
  changes anything on a network.
argument-hint: "[--quick] [--dry-run]"
---

# Channel statistics

`S="${CLAUDE_PLUGIN_ROOT}/skills/stats/scripts/stats.py"`. Python 3.11 or later, nothing to install.

## Steps

1. **Settings.** The script finds `.scouting/site.json` from the current directory. If it says that a key is
   missing, read `${CLAUDE_PLUGIN_ROOT}/references/channel-settings.md`, propose the exact lines to add, and
   write them after the user's yes. Never guess an account or a connection. Never ask for a key in the chat:
   the same page says where keys live.
2. **Read.** `python3 -I "$S"` writes `<channel.stats>/<date>.json` and prints it against the record before it.
   `--dry-run` writes nothing: use it when the user only asks a question. `--quick` skips the calls YouTube
   needs for each video. `--json` prints the record. Everything is a read; no network is changed.
3. **Exit 2: a network was not read.** Give its reason and what to do about it. The others are still valid.
   Never replace a missing figure by zero, by an estimate or by the figure of another day.
4. **Posts the list does not hold.** The script prints them. Show them: a video published by hand is usually
   one line to add to `channel.published`; an old or deleted trial stays out. The user decides.
5. **Report**, in the user's language: what changed since the last record, then what the figures say, then what
   they do not. A table for the comparison, no more than the columns that matter for the question.
6. The record is a file of the project. Commit it only when the user asks.

## Reading the figures honestly

- **Same age first.** A video of two days and one of two weeks are not compared on views. Say the age.
- **Few videos, few views: a clue, not a proof.** One video per idea does not separate the idea from the day,
  the hour or the subject. Say so instead of drawing a rule from it.
- **Medians, not averages.** One video that took off, or was boosted with money, hides all the others. The
  networks' counters may include paid views: ask before praising an outlier.
- **YouTube Analytics lags by 2 to 3 days.** `views` is the live counter; `reported_views`, watch time and
  sources come from the reports and cover less. No retention curve means too few views, not a bad video.
- **Watch time and early retention say more than views** when the views are all alike: `TT 2 s` to `TT 5 s` are
  the share still there, `IG skip` the share that swiped away at once (lower is better).
- YouTube's relative retention compares with videos of the same length: 0.5 is their median.
