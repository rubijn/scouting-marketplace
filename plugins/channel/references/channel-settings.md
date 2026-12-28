# The settings of a channel

One file: `.scouting/site.json` at the root of the channel's repository, the site contract of this marketplace.
This plugin reads its `channel` section and nothing else. Every tool of the plugin works for a new channel once
this section is written: no script to copy.

```json
{
  "channel": {
    "name": "My Channel",
    "language": "en",
    "timezone": "Europe/Paris",
    "ai_label": true,
    "accounts": {
      "tiktok": "zernio/my-channel",
      "instagram": "meta/my-channel",
      "youtube": "youtube/my-channel"
    },
    "handles": { "youtube": "UCxxxxxxxxxxxxxxxxxxxxxx" },
    "youtube": { "category": "24", "made_for_kids": false },
    "publication": "episodes/{slug}/publication.md",
    "video": "episodes/{slug}/*.mp4",
    "published": "episodes/published.json",
    "stats": "episodes/stats"
  }
}
```

Paths are relative to the root of the repository and stay inside it.

**A new channel, in four steps:** this section; the list of the published videos, a file with `{}` in it; the
connections (below); then a dry run of `publish` on a first video, which says what is still missing and sends nothing.

| Key | Required | Meaning |
| --- | --- | --- |
| `channel.name` | no | the name printed at the top. Default: the folder of the repository |
| `channel.accounts` | yes | one connection `service/name` per network, among `tiktok`, `instagram`, `youtube`. A network that is not there is not read. When a connection may publish but not read the figures, or the reverse, give two: `{"publish": "…", "stats": "…"}` |
| `channel.handles` | when a connection reaches several accounts of a network | the account name on that network. For `youtube`, the id of the channel (`UC…`): `publish` then refuses to send to another one |
| `channel.ai_label` | `publish` | `true` when the videos hold AI-generated pictures or voices to declare, else `false`. Sent to every network. No default: it is a declaration |
| `channel.youtube` | `publish`, YouTube | `category`, the number YouTube gives it (`22` people, `23` comedy, `24` entertainment, `27` education, `28` science), and `made_for_kids`, a legal declaration: no default |
| `channel.publication` | `publish` | the file that holds the texts of a video, `{slug}` being its short name |
| `channel.video` | no | where the final file is, `*` allowed; it must match one file. Otherwise `--video` |
| `channel.language` | no | sent to YouTube as the language of the video |
| `channel.timezone` | no | the time zone of `--at`. Default: the one of the machine |
| `channel.check` | no | a command of the project that must succeed before a video goes out, `{slug}` allowed: `make check-video SLUG={slug}`. It reads and sends nothing |
| `channel.published` | yes | the list of the published videos, below |
| `channel.stats` | `stats` | the folder of the records, one `<YYYY-MM-DD>.json` per day |

## Connections

`service/name` names a connection, never a key. The name is yours, usually the one of the channel.

| Service | Networks | What it needs | Variables |
| --- | --- | --- | --- |
| `zernio` | `tiktok`, `instagram`, `youtube` (publish only) | an API key of [Zernio](https://zernio.com), with the account connected there | `ZERNIO_API_KEY` |
| `meta` | `instagram` | the token of a system user of Meta Business, with the professional account assigned to it: `instagram_basic`, `instagram_content_publish` to publish, `instagram_manage_insights` for the figures. It cannot schedule | `META_ACCESS_TOKEN` |
| `youtube` | `youtube` | an OAuth client and the refresh token of the channel, with `youtube.readonly`, `youtube.upload` to publish and `yt-analytics.readonly` for the figures | `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN` |

TikTok is the only network that needs a third party: it keeps the posts of a tool it has not audited private, and does
not audit a tool made for one's own accounts. Instagram and YouTube have their own API, free, for both uses.

The keys are looked for in the environment, then through an `accounts` command when one is installed, then in
`~/.config/ai/<service>/<name>.json` (`config.md`). The scripts read them in their own process and never print
them.

« Application does not have permission for this action » from Meta: the token lacks `instagram_manage_insights`.
Create one that has it, or read the figures through `zernio`.

## `channel.published`: the list of the videos

One JSON file, by network, then by video, with the public address:

```json
{
  "tiktok": { "my-first-video": "https://www.tiktok.com/@my.channel/video/7000000000000000001" },
  "instagram": { "my-first-video": "https://www.instagram.com/reel/AbCdEfGhIjK/" },
  "youtube": { "my-first-video": "https://www.youtube.com/shorts/abcdefghijk" }
}
```

- The same short name on every network is what puts the figures of one video on one line. A second version of a
  video is another video: `my-first-video-v2`.
- A network without a given video simply does not list it.
- `"2026-01-31 post abc123"` is accepted when the network gave no address yet: the id of the publishing tool.
  `publish.py --settle` replaces it with the address.
- It must exist, even empty (`{}`): a missing list stops both skills, since a wrong path would let a video go out twice.
- `publish` writes this file. What was sent and not yet seen online is under `pending`, by video then by network: never
  edit it by hand, it is what prevents a second publication. Commit the file after each publication.

## `channel.publication`: the texts

One ```` ```text ```` block under a heading for each network, and a title for YouTube. Everything else in the file is free.

````markdown
## TikTok

```text
The caption, with its #hashtags
```

## YouTube

Title: `The title, 100 characters at most`

```text
The description
```
````

A network without its own heading takes the block under `## Caption` (or `## Légende`); the YouTube title is then the
`# ` heading of the file, without « Short video: » or « Vidéo courte : ».

## The record

`<channel.stats>/<date>.json`, one per day; a second run of the same day replaces the first.

```
taken_at
videos.status                       "ok", or "unavailable" with a reason
videos.networks.<network>           account, source, followers, videos, views (total, median, min, max), likes, …
videos.missing_networks, _reasons   what could not be read, and why
videos.videos.<video>.<network>     url, published, views, likes, comments, shares, avg_watch_s, …
videos.posts_not_in_video_published addresses of the accounts that the list does not hold
```

`null` means that the network gives no figure: never a zero. The project may add its own keys next to `videos`
in the same file (the visits of a site, a newsletter): the script keeps them.
