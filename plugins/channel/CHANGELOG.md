# Changelog — channel

## 0.1.0

- New plugin: the tools of a channel of short videos, set up by the `channel` section of `.scouting/site.json`
  (`references/channel-settings.md`).
- New skill `stats`: followers, views, likes, comments, shares, watch time, retention and sources of views of
  every published video on TikTok, Instagram and YouTube; one dated record per day, compared with the one
  before. Each network is read on its own: one that fails is missing with its reason, never zero.
