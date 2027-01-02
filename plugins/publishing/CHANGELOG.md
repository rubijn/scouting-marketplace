# Changelog — publishing

## 0.5.4

- `ai_config.py` is numbered 1.1.1, the same file as in `rubijn/repo-kit-marketplace`. Nothing else changes.

## 0.5.3

- A missing key: the message now gives the `accounts connect <service>/<name>` command when `accounts` is installed, before the
  file to fill in.

## 0.5.2

- `site-contract.md`: the `mail` section, read by the new `mail` plugin.
- `config.md` lists the keys of the new `mail` plugin (`MAIL_ACCOUNT`, Gmail). Nothing else changes.

## 0.5.1

- `site-contract.md`: the `channel` section, read by the new `channel` plugin.
- `config.md` lists the keys of the new `channel` plugin (Zernio, Meta, YouTube). Nothing else changes.

## 0.5.0

- Secrets: when an `accounts` command is installed and knows the connection `<service>/<profile>`, it is asked
  before the file `~/.config/ai/<service>/<profile>.json` is read; the environment still wins. Nothing changes
  without that command. `AI_ACCOUNTS=off` turns it off (`references/config.md`, `ai_config.py` 1.1.0).

## 0.4.1

- `article`, step 6: a real picture of the subject now comes first, from a cited source, a free library
  or the owner, when the site has a written right to it; a drawing otherwise. The credit names the
  licence and the changes, and a photo's metadata are removed.

## 0.4.0

- `article`: new step 6, the visual of the article, only for a site that sets the new optional key
  `articles.visual_guide`. A picture of a cited source is reused only with a written right to do so,
  else the skill draws one (`skills/article/references/visual.md`). Its texts go through the
  humanizers, and the report says where the picture comes from.
- Site contract: new optional keys `articles.visual_guide` and `commands.visual`.

## 0.3.1

- `references/config.md`: documents the `CONFLUENCE_PROFILE` setting of `obsidian-vault`.

## 0.3.0

- `digest`: the week of a week digest is configurable. New optional key `digests.week_start`
  in the site contract (default `monday`: the ISO week, published the Monday after). With
  `friday`, a digest covers Friday to Thursday and is published that Friday.

## 0.2.0

- **Configuration convention** (`references/config.md`). The vault path moves to
  `~/.config/ai/scouting/config.json`; new `scripts/ai_config.py` (`show`, `set`, `init`,
  `check`, `path`). The former `~/.config/scouting-marketplace/.env` is read for this release
  when the new file is absent, with a `deprecated:` line.

## 0.1.0

First public version.

- `article`: a vault note becomes a neutral, popular-science article in every language of the
  site, following the editorial line in `references/editorial-line.md`; sources checked,
  languages humanized, the site's check and build run; optional social hooks and LinkedIn draft.
- `digest`: the period's links filed from the daily notes, selected and scored, written as a
  digest file in every site language; the site's check and digest dry run; optional LinkedIn
  draft for a week digest.
- The site is described by `.scouting/site.json` (`references/site-contract.md`): no site
  generator, path or command is built in.
- Third-party skills (humanizers, source verification, fact-check, defuddle) are used when
  installed and skipped otherwise.
