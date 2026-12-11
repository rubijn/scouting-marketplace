---
name: raindrop-daily
description: Pull the new bookmarks of a Raindrop.io collection (default "daily") into the `# Scouting` section of the daily note of the day each was saved — one block per link with its title, URL, Raindrop type, domain, tags, excerpt and note, marked "(Daily)" / "(WL)" from the daily / weekly tags — and record each link in an inventory inside the vault so it is never written twice. Reads Raindrop metadata only, never the link itself, except a TikTok page's metadata (author, caption) to replace Raindrop's useless TikTok titles. Use when the user asks to fetch, import or sync their Raindrop links, "get my raindrop links", "récupère mes liens raindrop", "raindrop → daily", or before a daily-scouting run that should start from Raindrop.
---

# raindrop-daily

The first step of the scouting chain: Raindrop → daily note. No LLM, no fetch of the link
(except TikTok, below). `/scouting:daily-scouting` then turns the blocks into notes.

## Run

Resolve the vault first ([`references/vault-resolution.md`](../../references/vault-resolution.md):
exit `2` means ask the user, never guess):

```bash
VAULT=$("${CLAUDE_PLUGIN_ROOT}/scripts/resolve-vault.sh")
S="${CLAUDE_PLUGIN_ROOT}/skills/raindrop-daily/scripts/raindrop_daily.py"
python3 "$S" --vault "$VAULT" --dry-run   # preview
python3 "$S" --vault "$VAULT"             # write
```

| Option | Effect |
| --- | --- |
| `--date YYYY-MM-DD` | Write every link to this daily note (default: the note of the day the link was saved in Raindrop, in the configured timezone) |
| `--dry-run` | Print the blocks, write nothing, inventory unchanged |
| `--mark-seen` | Record every current bookmark as seen without writing (first run on an old collection) |
| `--no-tiktok` | Do not read TikTok pages; keep the Raindrop title, cleaned to `TikTok · <author>` |
| `--vault PATH` | Vault root; without it, the nearest folder holding `.obsidian/` and `daily/` |

Python standard library only.

## Credentials and settings

- **Token**: `RAINDROP_TOKEN` in `~/.config/ai/raindrop/default.json` (mode 600), or in the
  environment. On a first run without it, the script creates that file with an empty value,
  prints its path and exits 3: tell the user to paste the token there in their own editor, and
  stop.
- **Settings**: `RAINDROP_COLLECTION` (default `daily`) and `RAINDROP_TIMEZONE`, in
  `~/.config/ai/scouting/scouting/raindrop-daily/config.json` or the environment. Write one with
  `python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/ai_config.py" set scouting scouting raindrop-daily --key RAINDROP_TIMEZONE --value Europe/Paris`.

The convention is `${CLAUDE_PLUGIN_ROOT}/references/config.md`. The former
`~/.config/scouting-marketplace/raindrop.json` is still read for one release, with a
`deprecated:` line.

`RAINDROP_TIMEZONE` (an IANA name; default: the machine's local timezone) decides which daily note a link
goes to, whatever the machine's clock: a cron on a server often runs in UTC.

The token is a Raindrop *test token* (app.raindrop.io → Settings → Integrations → create an app).
**Never print it, ask for it in chat, or copy it into a note**: if it is missing, tell the user
which file to fill and stop. Never read that file with `cat` or `Read`. `RAINDROP_COLLECTION` is a collection title (case ignored) or its numeric id.

## What it writes

Each link goes to the daily note of the day it was saved in Raindrop
(`daily/<YYYY>/<MM>/<YYYY-MM-DD>.md`; the note is created if missing), appended at the end of
the `# Scouting` (or `# Scooting`) section, created if missing:

```markdown
## <Raindrop title> (Daily + WL)
* <url>
Raindrop : video · tiktok.com · tags : #claude #skill
> <excerpt>
<the Raindrop note, as the directive lines>
```

- Tag `daily` → `(Daily)`; tag `weekly` or `wl` → `(WL)`; both → `(Daily + WL)`. The labels tell
  a later publication step (a daily or weekly digest) what the user picked.
- Every other tag is listed on the `Raindrop :` line.
- The Raindrop note becomes the block's directive lines, which `daily-scouting` applies.
- A link already present in the note is not written again, but is recorded.

## TikTok links

Raindrop titles every TikTok "Regarde la vidéo en entier maintenant ! TikTok · <author>" (or its
equivalent in the account's language). For a `tiktok.com` link the script reads the public video
page (plain HTTP, no browser, 2 s between videos) and takes from its
`__UNIVERSAL_DATA_FOR_REHYDRATION__` JSON:

- title `TikTok · <author> — <first ~80 characters of the caption>`;
- the full caption as the `>` line;
- the canonical URL `https://www.tiktok.com/@<handle>/video/<id>` on the `Raindrop :` line and in the
  inventory, used to skip the same video saved twice under two short links.

If the page cannot be read (layout change, private video), it falls back to the cleaned Raindrop
title. `--no-tiktok` skips these requests entirely.

## Inventory

`<vault>/.scouting/raindrop/inventory.json` lives in the vault, so it syncs with it and two
machines don't write the same link. One entry per Raindrop id with
`url, title, type, domain, tags, daily, weekly, created, seen, daily_note`, plus `canonical, author`
for TikTok. `daily` / `weekly` are kept for the publication step. To re-import a link, delete its
entry.

## After the run

Report the count written and the note paths. Do not run `daily-scouting` unless asked.
