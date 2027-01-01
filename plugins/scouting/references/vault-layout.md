# Vault layout

**The folders, templates and bases the scouting skills read and write.** Every skill of this
plugin follows this file; none restates it. A vault that already has another shape still works
as long as these paths exist — or set it up from `vault-starter/` (§ Setting up a vault).

## Folders

| Path (under the vault root) | Holds | Written by |
| --- | --- | --- |
| `daily/<YYYY>/<MM>/<YYYY-MM-DD>.md` | daily notes, the capture buffer (`# Scouting`, `# Ideas`). A flat `daily/<YYYY-MM-DD>.md` also works | the user, `raindrop-daily` (appends), `daily-scouting` (rewrites link lines only) |
| `scouting/<locale>/repos/` | notes on repositories worth reading | `daily-scouting` |
| `scouting/<locale>/lectures/` | notes on videos, articles, posts, papers, talks | `daily-scouting` |
| `scouting/<locale>/courses/` | structured learning material (optional) | the user |
| `knowledge/software/<locale>/` | third-party software: apps, CLIs, SaaS | `software-note` |
| `knowledge/ai/skills/<locale>/` | agent skills, skill packs, plugins, marketplaces, MCP servers | `skill-note` |
| `todo/` | one note per TODO, not translated; and the group todos | `daily-scouting`, `todo-review` |
| `maps/<locale>/` | hand-kept hubs (`Softwares.md`, `Ai Skill.md`, `Learning.md`, `Todo.md`), optional | the user; the skills append a link when the hub exists |
| `_templates/` | note templates | the user (start from `vault-starter/`) |
| `_bases/` | Obsidian Bases | the user (start from `vault-starter/`) |
| `_assets/<collection>/<slug>/` | pictures copied into notes (`references/media.md`) | the three note writers |
| `.scouting/raindrop/inventory.json` | links already imported from Raindrop | `raindrop-daily` |
| `.scouting/todo-review/<date>.json` | what a review of the todos changed and what the user refused; `undo` reads it | `todo-review` |

`<locale>` is an ISO 639-1 code (`en`, `fr`, …); `references/locales.md` says which one is
canonical and how translations are named.

## Templates

A skill checks that its template exists before writing, and stops if it does not.

| Template | Used by | Notes |
| --- | --- | --- |
| `_templates/software-template.md` | `software-note` | `categories: [[Softwares]]`, tags `software`, `type/*`, `locale/en` |
| `_templates/ai-skills-template.md` | `skill-note` | `categories: [[Ai Skill]]`, tag `ai/skills` |
| `_templates/learning template.md` | `daily-scouting` (repo and lecture notes) | `categories: [[Learning]]` |
| `_templates/todo template.md` | `daily-scouting` (todo notes), `todo-review` (group todos) | `categories: [[Todo]]`, `status`, `priority`, `group` |

The file names, spaces included, are what the skills look for.

## Bases

| Base | Filter | Lists |
| --- | --- | --- |
| `_bases/Learning.base` | tag `learning`, `tutorial` or `article` | repo and lecture notes, with a `Lang` column read from the folder |
| `_bases/Skills.base` | tag `ai/skills` | skill notes; the *Inventory* view keeps `ai/skills/inventory` (installed here) |
| `_bases/Todo.base` | tag `todo` and folder `todo/` | todo notes by rating, status and priority. *Open* and *By priority* leave out the members of a group and the `todo/write` notes, which have their own views, *Groups* and *To write* |
| `_bases/Reading list.base` | tag `locale/en` and `reviewed == false` | the notes not read yet |
| `_bases/Scouting ranking.base` | folder `scouting/` and tag `locale/en` | repo and lecture notes ranked by `rating` |

The last two filter on **one** locale, so a note and its translation do not show twice: the
starter files say `locale/en`; change that tag to your reading locale (the first code of
`SCOUTING_LOCALES`) after copying them.

## Reading flag and rating

Two properties belong to the user; a skill writes them once and never again:

| Property | On | Written as | Meaning |
| --- | --- | --- | --- |
| `reviewed` | every note a scouting run produces, every locale | `false` | a checkbox the user ticks once the note is read |
| `rating` | every note under `scouting/` and `todo/` | `3` | the user's interest, 1 to 5 stars. Not `stars`, the star count of a repository |

A translation copies both. A re-run, a back-fill or an update never overwrites a value
already there.

A note joins a Base by its frontmatter, never by editing the `.base` file. When a skill writes
a note, it reads the Base's actual filter first.

## Groups of todos

Todos that ask the same question are gathered by `todo-review` under one **group todo**: a todo
note tagged `todo/group` that lists the candidates and says when to stop. Each member keeps its
file and its status, and carries `group: "[[<group todo>]]"`. `daily-scouting` adds a new todo to
an open group when it asks the same question; it never creates a group. A closed duplicate carries `group`
too, pointing to the todo that was kept. `group` is blank on every other todo.

## Domain tags

`SCOUTING_DOMAIN_TAGS` in `~/.config/ai/scouting/scouting/config.json` (`config.md`) lists the
tags the user files their own work under, comma-separated:

```json
{"SCOUTING_DOMAIN_TAGS": "work,personal"}
```

Read it with `"${CLAUDE_PLUGIN_ROOT}/scripts/resolve-vault.sh" --key SCOUTING_DOMAIN_TAGS`
(exit 2: unset).

- A note gets one of these tags **only** when the thing it describes is used in that one place.
  A general-purpose tool, skill or repo gets none.
- A TODO whose subject carries one of these tags is the user's own work, and gets priority
  `high` (`daily-scouting` § 8).
- Empty or unset: no domain tag is ever written.

Nested forms (`work/docker`) are allowed when the vault already uses them; check with `grep`
before inventing a level.

## Sensitivity (optional convention)

A vault that mixes public and private material can mark each note with
`sensitivity: public | internal | restricted`. When the vault uses it (notes already carry the
key, or the todo template has it):

- a note filed by these skills from a public link is `public` unless the user says otherwise;
  a todo note is `internal`, or the level of its source note if stricter;
- a `restricted` note gets **no** copied pictures (`references/media.md`);
- nothing marked `internal` or `restricted` leaves the vault through a publishing step.

When the vault does not use it, leave the key out.

## Setting up a vault

```bash
VAULT=/path/to/your/vault
mkdir -p "$VAULT/_templates" "$VAULT/_bases" "$VAULT/daily" "$VAULT/todo"
cp -n "${CLAUDE_PLUGIN_ROOT}/vault-starter/_templates/"* "$VAULT/_templates/"
cp -n "${CLAUDE_PLUGIN_ROOT}/vault-starter/_bases/"* "$VAULT/_bases/"
```

`cp -n` never overwrites a file the user already has. Then record the vault path
(`references/vault-resolution.md`). A skill proposes this setup when a template is missing,
and runs it only when the user agrees.
