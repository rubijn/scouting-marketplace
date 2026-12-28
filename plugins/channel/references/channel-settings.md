# The settings of a channel

One file: `.scouting/site.json` at the root of the channel's repository, the site contract of this marketplace.
This plugin reads its `channel` section and nothing else. Every tool of the plugin works for a new channel once
this section is written: no script to copy.

```json
{
  "channel": {
    "name": "My Channel",
    "accounts": {
      "tiktok": "zernio/my-channel",
      "instagram": { "publish": "meta/my-channel", "stats": "zernio/my-channel" },
      "youtube": "youtube/my-channel"
    },
    "handles": { "tiktok": "my.channel" },
    "published": "episodes/published.json",
    "stats": "episodes/stats"
  }
}
```

Paths are relative to the root of the repository and stay inside it.

| Key | Required | Meaning |
| --- | --- | --- |
| `channel.name` | no | the name printed at the top. Default: the folder of the repository |
| `channel.accounts` | yes | one connection `service/name` per network, among `tiktok`, `instagram`, `youtube`. A network that is not there is not read. When a connection may publish but not read the figures, or the reverse, give two: `{"publish": "…", "stats": "…"}` |
| `channel.handles` | when a connection reaches several accounts of a network | the account name on that network |
| `channel.published` | yes | the list of the published videos, below |
| `channel.stats` | `stats` | the folder of the records, one `<YYYY-MM-DD>.json` per day |

## Connections

`service/name` names a connection, never a key. The name is yours, usually the one of the channel.

| Service | Networks | What it needs | Variables |
| --- | --- | --- | --- |
| `zernio` | `tiktok`, `instagram` | an API key of [Zernio](https://zernio.com), with the account connected there | `ZERNIO_API_KEY` |
| `meta` | `instagram` | the token of a system user of Meta Business, with the professional account assigned to it, `instagram_basic` and, for the figures, `instagram_manage_insights` | `META_ACCESS_TOKEN` |
| `youtube` | `youtube` | an OAuth client and the refresh token of the channel, with `youtube.readonly` and `yt-analytics.readonly` | `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN` |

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
