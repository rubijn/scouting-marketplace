# channel

The tools of a channel of short videos on TikTok, Instagram and YouTube, the same for every channel. What makes
a channel its own stays in its repository: its content, its style, its records and one settings file.

## Skills

| Skill | Does |
| --- | --- |
| `/channel:publish` | publishes or schedules a finished video on the three networks, after a dry run and an explicit yes on this video and these texts; never twice, even when the machine stops halfway |
| `/channel:stats` | reads the audience figures of every published video on the three networks, writes a dated record and shows what changed since the one before. Read-only |

## Install

```bash
claude plugin marketplace add rubijn/scouting-marketplace
claude plugin install channel@scouting
# restart Claude Code
```

## Configure

Write the `channel` section of `.scouting/site.json` at the root of the channel's repository: one connection per
network, the texts of a video, the list of the published videos and the folder of the records. The page
[`references/channel-settings.md`](references/channel-settings.md) has the full example, every key, and what
each network asks for.

A key is never in that file. It comes from the environment, from an `accounts` command such as
[rubijn/accounts](https://github.com/rubijn/accounts) (optional, keys in the macOS keychain), or from
`~/.config/ai/<service>/<name>.json`: see [`references/config.md`](references/config.md).

## Dependencies

Python 3.11 or later, nothing else. TikTok goes through [Zernio](https://zernio.com), a third
party that is free for a few accounts; Instagram through Meta's API and YouTube through its own, both free.
