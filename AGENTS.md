# AGENTS.md

Instructions for AI agents working in `scouting-marketplace`. Read this file in full before
changing anything. `CLAUDE.md` imports it.

## What this repo is

A public Claude Code plugin marketplace. `.claude-plugin/marketplace.json` is the catalog;
each directory under `plugins/` is one plugin, installable on its own:

| Plugin | Does |
| --- | --- |
| `obsidian-vault` | imports a Confluence space into an Obsidian vault and keeps it in sync (`confluence-notes`, agent `confluence-to-obsidian`, CLI `confluence-sync`) |
| `scouting` | turns the links of a daily note into filed vault notes (`raindrop-daily`, `daily-scouting`, `skill-note`, `software-note`) |
| `publishing` | writes a bilingual popular-science article from a vault note, and a digest of links (`article`, `digest`) |
| `vertical-video` | scripts, storyboards, teleprompts and reviews a short vertical video (`video-script`, `storyboard`, `prompteur`, `video-review`) |

The chain: links collected during the day → `scouting` files them as notes → `publishing`
writes articles and digests from those notes → `vertical-video` turns an article into a video.
Each plugin works alone; a skill that calls a skill of another plugin says so and degrades
when it is absent.

## The repo is public: no leaks

Nothing here may name an employer, a customer, an internal system, a private vault, a person's
machine or an e-mail address. Examples use neutral names (`my-vault`, `example.com`,
`confluence-DOCS`). No reference to the decision records of another repository: when a rule
matters, write it here, in the skill or its `references/`.

`python3 tools/validate.py` enforces generic patterns and, locally, the private patterns of
`.leak-patterns` (gitignored). Never copy those patterns into a tracked file.

## Commands

```bash
python3 tools/sync-shared.py                     # copy shared/ into the plugins
python3 tools/validate.py                        # house checks + leak gate
claude plugin validate . --strict                # the catalog
claude plugin validate plugins/<name> --strict   # one plugin
```

Test end to end without pushing:

```bash
claude plugin marketplace add "$PWD" --scope local
claude plugin install <plugin>@scouting
# restart Claude Code
```

## Rules

- **Skills only, no `commands/`.** A skill uses `allowed-tools`; an agent uses `tools`.
  An agent reaches the slash menu through a launcher skill (`context: fork`,
  `agent: <plugin>:<agent>`, `disable-model-invocation: true`, no `allowed-tools`).
- **A skill's `description` is its trigger contract**: when it applies, not what it is. No
  `<` or `>` in it (write `{topic}`). The folder name, frontmatter `name` and
  `/<plugin>:<skill>` must match.
- **`${CLAUDE_PLUGIN_ROOT}`** is the only way to reference a file of the plugin. Never a
  hardcoded path, never a file of another plugin.
- **Shared files** live once under `shared/` and are copied by `tools/sync-shared.py`. Never
  edit a copy inside a plugin.
- **Bump the version for any change to a plugin**, in the same commit: its `plugin.json`,
  its catalog entry (both must agree) and a section of its `CHANGELOG.md`. Clients load a
  cache keyed by version; an unbumped change is invisible.
- **The plugin `name` is an immutable slug.** Relabel with `displayName`.
- **Third-party skills are never copied here.** They are dependencies, listed in the plugin
  README with their source and licence.

## Configuration, one place per machine and per project

**Machine** (`~/.config/scouting-marketplace/.env`, shared by every plugin, never committed):

| Key | Used by | Meaning |
| --- | --- | --- |
| `OBSIDIAN_VAULT_PATH` | all | the primary vault |
| `OBSIDIAN_VAULT_ROOT`, `OBSIDIAN_VAULT_NAME` | all | alternative: folder of vaults + primary vault name |
| `SCOUTING_LOCALES` | `scouting` | note languages, e.g. `en,fr` (asked once when empty) |
| `SCOUTING_DOMAIN_TAGS` | `scouting` | optional domain tags the user files notes under, e.g. `work,personal` (empty: none) |

Secrets live in their own files, never in a vault or a repo:
`~/.config/scouting-marketplace/raindrop.json` (Raindrop token),
`~/.config/scouting-marketplace/confluence.json` (Confluence e-mail and API token).
Every component reads these through the resolver or the documented path; none asks for a
secret in chat.

**Project** (`.scouting/site.json` at the root of the site's repository, committed there):
the site contract `publishing` and `vertical-video` read. The site itself is not part of this
marketplace; any static generator works if the project fills this file. The full reference,
with every key, is `plugins/publishing/references/site-contract.md`; the `videos.*` keys are
described in `plugins/vertical-video/references/episode-folder.md`. Minimal example:

```json
{
  "site": { "name": "My Daily", "url": "https://daily.example.com", "languages": ["en", "fr"] },
  "articles": { "dir": "content/articles", "file": "{slug}.{lang}.md", "list": "content/editions.yaml" },
  "digests": { "dir": "content/digests", "file": "{id}.yaml" },
  "videos": { "dir": "content/social/{slug}", "style": "content/social/style/style.json", "series": "content/social/my-series" },
  "commands": { "check": "make check", "build": "make build", "digest_dry": "make digest-dry ID={id}", "video_dry": "make video-dry SLUG={slug}" }
}
```

- Missing required key: the skill names it and stops. It never guesses a path. An optional key
  absent: its step is skipped and the report says so.
- **Only dry runs.** A command that deploys, publishes or sends is never put in this file.
- Both references must agree: a key added to one is added to the other in the same commit.

## Vault layout

`plugins/scouting/references/vault-layout.md` is the contract for the folders, templates and
bases the scouting skills write to, and `plugins/scouting/vault-starter/` holds the templates
and bases to copy into a new vault.
