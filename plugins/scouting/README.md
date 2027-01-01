# scouting

From links collected during the day to notes filed in an Obsidian vault.

You drop links into the `# Scouting` section of your daily note (by hand, or from Raindrop.io).
The plugin fetches each one, decides what it is, and writes a proper note: a third-party tool, an
agent skill or plugin, a repository worth reading, or a lecture note for a video, article or paper.
It copies the source's own figures and a video's key frames, writes the note in each language you
chose, saves every `TODO:` (and every link tagged `#todo` or `#do_poc` in Raindrop) as a todo note, and replaces the links of the daily note with wikilinks,
so a second run finds nothing left to do.

| Skill | Does |
| --- | --- |
| `/scouting:raindrop-daily` | pulls new bookmarks of a Raindrop collection into the daily notes |
| `/scouting:search-links` | runs your queries on TikTok, YouTube and Instagram in your own Chrome and writes a sorted list of links per engine |
| `/scouting:daily-scouting` | processes the links of a daily note, dispatching to the two skills below |
| `/scouting:todo-review` | groups the open todos that ask the same question, spots duplicates, proposes priorities and closures; writes only what you accept, and can be undone |
| `/scouting:software-note` | writes the note of a third-party tool (app, CLI, SaaS) |
| `/scouting:skill-note` | writes the note of an agent skill, skill pack, plugin, marketplace or MCP server |

## Install

```bash
claude plugin marketplace add rubijn/scouting-marketplace
claude plugin install scouting@scouting
```

Restart Claude Code after installing or updating.

## Configure

1. **Your vault.** Record its path once (the skills ask when it is missing):

   ```bash
   python3 -I scripts/ai_config.py set scouting --key OBSIDIAN_VAULT_PATH --value /path/to/your/vault
   ```

   It writes `~/.config/ai/scouting/config.json`, shared by every plugin of the marketplace.
   Where every setting and secret lives: [`references/config.md`](references/config.md).

2. **Its layout.** The skills write to fixed folders and read four templates and five Bases:
   see [`references/vault-layout.md`](references/vault-layout.md). Copy the starter files
   into a new vault:

   ```bash
   VAULT=/path/to/your/vault
   mkdir -p "$VAULT/_templates" "$VAULT/_bases" "$VAULT/daily" "$VAULT/todo"
   cp -n vault-starter/_templates/* "$VAULT/_templates/"
   cp -n vault-starter/_bases/* "$VAULT/_bases/"
   ```

3. **Optional settings** in `~/.config/ai/scouting/scouting/config.json`
   (`python3 -I scripts/ai_config.py set scouting scouting --key … --value …`):

   | Key | Meaning |
   | --- | --- |
   | `SCOUTING_LOCALES` | note languages, e.g. `fr,en` (asked on the first run when empty); the first one is your reading language |
   | `SCOUTING_DOMAIN_TAGS` | tags you file your own work under, e.g. `work,personal` (empty: none) |

4. **Raindrop (optional).** Create a test token (app.raindrop.io → Settings → Integrations). Run
   `/scouting:raindrop-daily` once: it creates `~/.config/ai/raindrop/default.json` (mode 600)
   with an empty `RAINDROP_TOKEN` and stops; paste the token there in your own editor. The
   collection and the timezone are settings, not secrets:

   ```bash
   python3 -I scripts/ai_config.py set scouting scouting raindrop-daily --key RAINDROP_COLLECTION --value daily
   python3 -I scripts/ai_config.py set scouting scouting raindrop-daily --key RAINDROP_TIMEZONE --value Europe/Paris
   ```

## Use

```text
/scouting:raindrop-daily              # optional: Raindrop → today's daily notes
/scouting:search-links cast iron pans, on TikTok and YouTube   # optional: queries → sorted lists of links
/scouting:daily-scouting              # today's daily note
/scouting:daily-scouting 2026-11-05   # another day
/scouting:todo-review                 # now and then: group, sort and close the open todos
/scouting:todo-review cast iron pans  # only the todos on one subject
/scouting:software-note DBeaver dbeaver.io
/scouting:skill-note https://github.com/kepano/obsidian-skills
```

`daily-scouting` writes without asking when the intent is obvious, and asks only when it cannot
tell what you want from a link. It never installs or runs what it files: a `TODO: install and
test` becomes a todo note.

A new todo that asks the question of an open group joins it, and the report says when more than 25
todos were written since the last review.

`todo-review` shows one numbered table and waits: nothing changes before you say which lines to
apply. It never deletes or renames a todo and never touches your `rating`. A vault set up before
0.7.0 needs the `group` property in `_templates/todo template.md` and the new filters and views of
`_bases/Todo.base`; the skill shows the lines to copy from `vault-starter/`.

`search-links` drives your own Chrome through the Claude in Chrome extension, on the accounts
signed in there: your searches show in their history, and the platforms' terms restrict automated
collection. It reads results pages at a person's pace, stops at the first captcha, and never
likes, follows, comments, watches or downloads. The lists are files in a run folder you choose;
Claude reads the captions and account names in them to sort the links.

## Dependencies

| Dependency | Source | Licence | Needed for |
| --- | --- | --- | --- |
| `defuddle` (skill and CLI) | [kepano/obsidian-skills](https://github.com/kepano/obsidian-skills), [defuddle](https://github.com/kepano/defuddle) | MIT | reading web pages cheaply; `WebFetch` is the fallback |
| `uv` | [astral-sh/uv](https://github.com/astral-sh/uv) | MIT / Apache-2.0 | the media scripts (Pillow, imagehash) |
| `yt-dlp` | [yt-dlp/yt-dlp](https://github.com/yt-dlp/yt-dlp) | Unlicense | video captions, transcripts and frames |
| `ffmpeg` | [ffmpeg.org](https://ffmpeg.org) | LGPL / GPL | video frames |
| `gh` (optional), `curl`, `jq` | GitHub CLI, system | MIT, curl, MIT | repository probes (the GitHub API is used unauthenticated) |
| Chrome, Chromium or Edge | — | — | checking drawn SVG diagrams; viewing TikTok frames when a directive needs them |
| `d2` (optional) | [terrastruct/d2](https://github.com/terrastruct/d2) | MPL-2.0 | drawing diagrams |
| Claude in Chrome (optional) | the Claude browser extension | service terms | `search-links` |
| Raindrop.io API (optional) | [developer.raindrop.io](https://developer.raindrop.io) | service terms | `raindrop-daily` |

Each missing tool degrades the run (no media, no frames) rather than failing it; the report says
what was skipped.

## Files

```
skills/          the six skills
scripts/         resolve-vault.sh (shared, do not edit here), media/ (images, frames, SVG check)
references/      vault-resolution.md, vault-layout.md, locales.md, media.md — the contracts
vault-starter/   templates and Bases to copy into a new vault
```

## Licence

MIT. See the repository's `LICENSE`.
