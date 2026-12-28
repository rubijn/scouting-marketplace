# AGENTS.md

Instructions for AI agents working in `scouting-marketplace`. Read this file in full before
changing anything. `CLAUDE.md` imports it.

## What this repo is

A public Claude Code plugin marketplace. `.claude-plugin/marketplace.json` is the catalog;
each directory under `plugins/` is one plugin, installable on its own:

| Plugin | Does |
| --- | --- |
| `obsidian-vault` | imports a Confluence space into an Obsidian vault and keeps it in sync (`confluence-notes`, agent `confluence-to-obsidian`, CLI `confluence-sync`) |
| `scouting` | turns the links of a daily note into filed vault notes (`raindrop-daily`, `search-links`, `daily-scouting`, `skill-note`, `software-note`); `search-links` finds links by searching TikTok, YouTube and Instagram in the user's Chrome |
| `publishing` | writes a bilingual popular-science article from a vault note, and a digest of links (`article`, `digest`) |
| `vertical-video` | scripts, storyboards, teleprompts and reviews a short vertical video, compares the takes of its voice, and gives the author a page to annotate any rendered video (`video-script`, `storyboard`, `prompteur`, `voice-takes`, `video-review`, `video-notes`); `video-benchmark` compares the openings of public accounts before writing |
| `channel` | the tools of a channel of short videos, the same for every channel: publishes a video on TikTok, Instagram and YouTube after a dry run and an explicit yes (`publish`), reads the audience figures of the published ones (`stats`) |
| `mail` | reads, searches and drafts in a Gmail mailbox from any project; it has no command that sends (`mail`) |
| `humanizer` | removes the signs of AI writing from a text in any language, one profile per language (`humanize`) |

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

`tools/validate.py` and `tools/bump.py` are the generic repository tools of the
`marketplace-init` skill (plugin `conventions` of `rubijn/repo-kit-marketplace`), each with a
`TOOL_VERSION`: never edit them here. The `marketplace-lint` skill fails a modified copy
(TLS-01) and `marketplace-init --update-tools .` refreshes them. This repository's choices
(license, resolver reference, leak gate) are keys of `marketplace.config.json`; a check it lacks
is proposed upstream. CI: `.github/workflows/validate.yml`.

## Decided and built

Decisions are recorded in `docs/adr/` (`NNNN-slug.md`, each with a `Tasks` checklist; an
unticked task is not built). The ADRs are the reference; this table summarises them. Where it
disagrees with an ADR, the ADR wins and this table needs fixing.

| Topic | ADR | Built now? |
| --- | --- | --- |
| A `social` plugin for short texts (voice sheet, profile, hook, caption, reply) and a vendored plugin for third-party skills, under one rule: vendor, rewrite or reject | 0001 | No: proposed on 2026-12-21, not accepted (0/13); nothing is built |

`.ai/` holds the working material of agents, versioned: see [`.ai/README.md`](.ai/README.md).
The last memo of `.ai/handoff/` says where the last session stopped.

## Commands

```bash
python3 tools/sync-shared.py                     # copy shared/ into the plugins
python3 tools/sync-shared.py --check             # the copies are current (CI runs it)
python3 tools/validate.py --base-ref origin/main # house checks + leak gate (settings: marketplace.config.json)
python3 tools/bump.py bump patch --changed       # plugin.json and catalog together, per changed plugin
python3 -I -m unittest discover -s tools/tests -t tools/tests   # the configuration resolver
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
  `agent: <plugin>:<agent>`, no `allowed-tools`).
- **An agent can start every skill.** No `SKILL.md` carries `disable-model-invocation: true`
  (`tools/tests/test_agent_invocable.py` fails otherwise). A skill that writes, spends or deletes is
  protected by its own steps: it shows what it will do and waits for the user's yes, and its
  `description` says when it applies.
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
- **Only the `channel` plugin publishes**, and only after an explicit yes of the owner on this video and this
  text, given once the dry run was shown. A yes covers one publication. No other plugin publishes, posts or
  sends.
- **No channel enters this repository.** No name, account, address or character of a real channel, examples
  and tests included: what makes a channel its own stays in its repository.
- **Third-party skills are never copied here.** They are dependencies, listed in the plugin
  README with their source and licence. One exception, decided by the owner: `humanizer` adapts two MIT
  skills into its language profiles, with their licences in `plugins/humanizer/LICENSES/`, their
  authors and versions named in the profile headers and the plugin README. Such an adaptation keeps
  its upstream licence text and never drops an author.

## Configuration: one convention

The full reference is `shared/references/config.md`, copied into each plugin's `references/`.
The rules a change must keep:

- **Settings** (paths, ids, URLs, switches) are flat `UPPER_SNAKE_CASE` keys of a `config.json`.
  User files, lowest precedence first: `~/.config/ai/scouting/config.json` (marketplace),
  `~/.config/ai/scouting/<plugin>/config.json`, `~/.config/ai/scouting/<plugin>/<skill>/config.json`.
  A plugin may ship defaults in `<plugin>/config.json` and `<plugin>/skills/<skill>/config.json`.
  The environment, then a script argument, override them. A key shared by several plugins
  (`OBSIDIAN_VAULT_PATH`) sits at marketplace level and keeps one name everywhere.
- **Secrets** (token, API key, password) are never settings: one JSON file per service, mode 600,
  `~/.config/ai/<service>/default.json` (`raindrop`, `confluence`), filled by the user in their
  own editor. A secret-shaped key in a `config.json` is an error; `tools/validate.py` fails a
  shipped one. No component asks for a secret in chat, prints one, or reads such a file with
  `cat`, `source` or `Read`.
- **`accounts` first, the file otherwise.** `ai_config.secrets()` looks in the environment, then asks the
  `accounts` command when one is installed (`accounts get <service>/<profile> --json`), then reads the file.
  No component reads a keychain or a secret file by itself. The command is optional and never named as a
  requirement: a user without it fills the file.
- **One resolver**: `shared/scripts/ai_config.py` (stdlib only; `load`, `secrets`, CLI `show`,
  `set`, `init`, `check`, `path`), copied by `tools/sync-shared.py` into every plugin that reads
  configuration; its tests are `tools/tests/test_ai_config.py`. Bash reads one key with
  `resolve-vault.sh --key NAME`. A new key is added to the table of `config.md` in the same commit.
- **State** (caches, locks, run records) goes to `~/.local/state/ai/scouting/<plugin>/[<skill>/]`,
  never next to the settings. The two exceptions are listed in `config.md`.
- **A moved file is read for one release**: the new path first, else the former one with a
  `deprecated:` line on stderr naming the new path. Nothing moves or deletes a user file.

**Project** (`.scouting/site.json` at the root of the site's repository, committed there):
the site contract `publishing`, `vertical-video`, `channel` and `mail` read. The site itself is not part of this
marketplace; any static generator works if the project fills this file. The full reference,
with every key, is `plugins/publishing/references/site-contract.md`; the `videos.*` keys are
described in `plugins/vertical-video/references/episode-folder.md`, the `channel.*` keys in
`plugins/channel/references/channel-settings.md`, the `mail.*` keys in `plugins/mail/README.md`. Minimal example:

```json
{
  "site": { "name": "My Daily", "url": "https://daily.example.com", "languages": ["en", "fr"] },
  "articles": { "dir": "content/articles", "file": "{slug}.{lang}.md", "list": "content/editions.yaml" },
  "digests": { "dir": "content/digests", "file": "{id}.yaml" },
  "videos": { "dir": "content/social/{slug}", "style": "content/social/style/style.json", "series": "content/social/my-series" },
  "channel": { "accounts": { "tiktok": "zernio/my-channel", "youtube": "youtube/my-channel" }, "published": "content/published.json", "stats": "content/stats" },
  "mail": { "account": "gmail/my-channel" },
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
