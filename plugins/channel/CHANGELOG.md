# Changelog — channel

## 0.2.5

- `ai_config.py` is numbered 1.1.1, the same file as in `rubijn/repo-kit-marketplace`. Nothing else changes.

## 0.2.4

- `publish`, Instagram: an upload that answers `ProcessingFailedError` is no longer taken for a refusal. Meta may give that answer
  while it goes on with the video, so the state of the container decides: published once it is ready, refused otherwise.
- A refused request always says why: the reason of Meta's upload server is read, and an answer of an unknown form is quoted
  (300 characters, without anything as long as a key). It said "HTTP 400" and nothing else.

## 0.2.3

- A missing key: the message now gives the `accounts connect <service>/<name>` command when `accounts` is installed, before the
  file to fill in.
- A missing list of published videos: the message says what to do for a new channel, and why the list must exist.
  `channel-settings.md` gives the four steps of a new channel.
- `publish`: when an account cannot be checked, the dry run still shows the file and the texts, and names every problem at
  once instead of the first one. It gives no code.

## 0.2.2

- `publish` refuses an Instagram caption with more than 5 hashtags, the limit since December 2025. It let 30 through.

## 0.2.1

- `config.md` lists the keys of the new `mail` plugin (`MAIL_ACCOUNT`, Gmail). Nothing else changes.

## 0.2.0

- New skill `publish`: one video on TikTok (Zernio, API v2), Instagram (Meta's API) and YouTube (its API), now or
  scheduled. A dry run gives a code that stands for this exact video, texts, accounts and time; only that code sends.
  What is sent is written before the step that may publish, then followed: a lost answer or a machine that stops never
  leads to a second publication. `--settle` writes the addresses and never sends.
- Settings: `ai_label`, `youtube`, `publication`, `video`, `language`, `timezone`, `check`.

## 0.1.0

- New plugin: the tools of a channel of short videos, set up by the `channel` section of `.scouting/site.json`
  (`references/channel-settings.md`).
- New skill `stats`: followers, views, likes, comments, shares, watch time, retention and sources of views of
  every published video on TikTok, Instagram and YouTube; one dated record per day, compared with the one
  before. Each network is read on its own: one that fails is missing with its reason, never zero.
