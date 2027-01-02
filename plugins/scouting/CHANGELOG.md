# Changelog — scouting

## 0.8.1

- `ai_config.py` is numbered 1.1.1, the same file as in `rubijn/repo-kit-marketplace`. Nothing else changes.

## 0.8.0

- `daily-scouting`: a new todo that asks the question of an open group joins it (`group` filled, candidate
  added to the table, a line in both Logs), and the report says when a review is due: more than 25 open todos
  written since the last one. It never creates a group, closes a todo or changes a priority.
- `todo_review.py`: two commands, `groups` (the open groups and their question) and `attach` (one todo into
  one group; it refuses a closed or full group and a todo under way).
- `todo-review`: the record of a review now lists the todos it knew (`known`), so a backlog filed late counts as
  new. Before, todos were counted by `created_at`, the day of the daily note, and a backlog was missed.

## 0.7.0

- New skill `todo-review`: reads every open todo note, gathers those that ask the same question under
  one group todo (tag `todo/group`: candidates, common test, stopping rule), spots duplicates, and
  proposes priorities (ten `high` at most) and closures in one numbered table. It writes only the lines
  the user accepts, refuses the whole plan when a note changed meanwhile, remembers refusals, and
  `undo` puts the notes back. No todo is deleted or renamed; `rating` is never changed.
- `vault-starter`: the todo template has a `group` property. In `Todo.base`, *Open* and *By priority*
  leave out the members of a group and the `todo/write` notes; new views *To write* and *Groups*. An
  existing vault copies these lines by hand.

## 0.6.3

- A missing key: the message now gives the `accounts connect <service>/<name>` command when `accounts` is installed, before the
  file to fill in.

## 0.6.2

- `config.md` lists the keys of the new `mail` plugin (`MAIL_ACCOUNT`, Gmail). Nothing else changes.

## 0.6.1

- `config.md` lists the keys of the new `channel` plugin (Zernio, Meta, YouTube). Nothing else changes.

## 0.6.0

- Secrets: when an `accounts` command is installed and knows the connection `<service>/<profile>`, it is asked
  before the file `~/.config/ai/<service>/<profile>.json` is read; the environment still wins. Nothing changes
  without that command. `AI_ACCOUNTS=off` turns it off (`references/config.md`, `ai_config.py` 1.1.0).

## 0.5.1

- `search-links`: an account name that holds a `|` no longer shifts the columns of
  `links-{engine}.md` and `accounts-{engine}.md`; `links.tsv` keeps the name as it is.

## 0.5.0

- New skill `search-links`: runs a list of queries on TikTok, YouTube and Instagram in the
  user's own Chrome, reads what each results page shows (link, account, views, likes, length,
  date, caption), then sorts the links against what the user is looking for. It writes, per
  engine, every link by label, the kept links one per line and the accounts behind them. A
  local receiver writes what the page collected to disk without passing it through the model.
  Read-only and slow on purpose; it stops at the first captcha. `links.py daily` prints the kept
  links as bare bullets for the `# Scouting` section of a daily note.

## 0.4.0

- `daily-scouting`: every note of a run, dispatched ones included, now carries two sections
  before its links. `Pros and cons` weighs the subject from what the note states. `Devil's
  advocate` is one paragraph of Claude's own reasoning against the note's main conclusion,
  marked as an opinion and ending with what would settle it. Both are translated; existing
  notes are not back-filled.

## 0.3.2

- `daily-scouting`: the Raindrop tags of a block now ask for a todo note. `#todo` alone
  writes `todo/<Subject> - use case to test.md` with one proposed use case to try; `#todo`
  with `#do_poc` writes `todo/<Subject> - POC.md` with a minimal POC spec (goal, scope,
  inputs, steps, success criterion, timebox, risks). The todo link is appended to the
  block's `Raindrop :` line, so a re-run writes nothing.

## 0.3.1

- `references/config.md`: documents the `CONFLUENCE_PROFILE` setting of `obsidian-vault`.

## 0.3.0

- `daily-scouting`: every note a run produces, dispatched ones included, carries
  `reviewed: false` in every locale, a checkbox the user ticks once read. A run never
  overwrites a `reviewed:` already present.
- `daily-scouting`: a new note under `scouting/` and a new todo carry `rating: 3`, the user's
  interest from 1 to 5 stars; never overwritten afterwards.
- `daily-scouting`: the daily note now links the reading-locale note first (the first code of
  `SCOUTING_LOCALES`), then the others after ` - `: `[[AirLLM (fr)|AirLLM]] - [[AirLLM|en]]`,
  replacing `[[AirLLM]] · [[AirLLM (fr)|fr]]`. `(source N)` lines point at that note too.
- `vault-starter/`: new `Reading list.base` (notes not read yet) and `Scouting ranking.base`
  (notes ranked by rating); `Todo.base` shows and sorts on the rating; the learning and todo
  templates carry the new properties. `references/vault-layout.md` documents them.

## 0.2.0

- **Configuration convention** (`references/config.md`). Settings move to JSON files under
  `~/.config/ai/scouting/`: the vault in `config.json`, `SCOUTING_LOCALES` and
  `SCOUTING_DOMAIN_TAGS` in `scouting/config.json`, `RAINDROP_COLLECTION` and
  `RAINDROP_TIMEZONE` in `scouting/raindrop-daily/config.json`. The Raindrop token moves to
  `~/.config/ai/raindrop/default.json` (`RAINDROP_TOKEN`, mode 600); a first run without it
  creates the file empty and exits 3.
- New `scripts/ai_config.py` (`show`, `set`, `init`, `check`, `path`) and
  `resolve-vault.sh --key NAME`; `references/locales.md` uses them instead of its own `grep`.
- **Breaking**: `raindrop-daily` no longer reads `RAINDROP_TOKEN` from the vault's `.env`: a
  secret does not belong in a synced folder.
- The former `~/.config/scouting-marketplace/.env` and `raindrop.json` are read for this release
  when the new files are absent, with a `deprecated:` line.

## 0.1.0

First public release.

- Skills `raindrop-daily`, `daily-scouting`, `software-note` and `skill-note`, generalized from a
  private setup: any vault through `scripts/resolve-vault.sh`, settings in
  `~/.config/scouting-marketplace/`, domain tags from `SCOUTING_DOMAIN_TAGS` instead of a fixed
  list, skill calls under the `scouting:` namespace.
- `references/vault-layout.md`: the folders, templates and Bases the skills rely on, the domain
  tags and the optional `sensitivity` convention.
- `vault-starter/`: four templates and three Bases to copy into a new vault.
- `raindrop-daily`: the timezone defaults to the machine's own; the inventory moves to
  `<vault>/.scouting/raindrop/inventory.json`; the vault is found by its `.obsidian/` folder.
