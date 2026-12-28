# channel

The tools of a channel of short videos on TikTok, Instagram and YouTube, the same for every channel. What makes
a channel its own stays in its repository: its content, its style, its records and one settings file.

## Skills

| Skill | Does |
| --- | --- |
| `/channel:stats` | reads the audience figures of every published video on the three networks, writes a dated record and shows what changed since the one before. Read-only |

## Install

```bash
claude plugin marketplace add rubijn/scouting-marketplace
claude plugin install channel@scouting
# restart Claude Code
```

## Configure

Write the `channel` section of `.scouting/site.json` at the root of the channel's repository: one connection per
network, the list of the published videos and the folder of the records. The page
[`references/channel-settings.md`](references/channel-settings.md) has the full example, every key, and what
each network asks for.

A key is never in that file. It comes from the environment, from an `accounts` command such as
[rubijn/accounts](https://github.com/rubijn/accounts) (optional, keys in the macOS keychain), or from
`~/.config/ai/<service>/<name>.json`: see [`references/config.md`](references/config.md).

## Dependencies

Python 3.11 or later, nothing else. The networks are read through [Zernio](https://zernio.com) (TikTok, and
Instagram if you wish; a paid service), Meta's API and the YouTube APIs.
