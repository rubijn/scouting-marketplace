# obsidian-vault

Import a Confluence space into an Obsidian vault and keep it in sync: one vault per space,
one note per page, re-runnable and incremental.

| Component | Kind | Does |
| --- | --- | --- |
| `/obsidian-vault:confluence-notes <SPACE>` | skill (launcher) | starts the agent for one space |
| `confluence-to-obsidian` | agent | profiles the space, designs note types, tags and folders into a config you approve, then drives the CLI |
| `confluence-sync` | Python CLI (`scripts/confluence-exporter/`) | `profile`, `status`, `pull`, `render`: fetch, convert ADF to Markdown, write notes, track state |

The split is deliberate: the agent makes the judgement calls once, in
`config/<SPACE>.yaml`; the CLI applies them to every page on every sync without tokens.
Details: [`docs/confluence-sync.md`](docs/confluence-sync.md).

## Install

```bash
claude plugin marketplace add rubijn/scouting-marketplace
claude plugin install obsidian-vault@scouting
# restart Claude Code
```

## Configure

1. **Vault.** In `~/.config/scouting-marketplace/.env`, set `OBSIDIAN_VAULT_PATH` (your
   main vault) or `OBSIDIAN_VAULT_ROOT` (the folder holding your vaults). Each space gets
   its own vault beside the main one, `confluence-<SPACE>` by default. See
   [`references/vault-resolution.md`](references/vault-resolution.md).
2. **Sync project.** Set `CONFLUENCE_SYNC_PROJECT` in the same file: the folder that will
   hold your space configs, profiles, sync state and download cache. The agent asks for it
   on the first run if it is missing.
3. **Credentials.** Create an Atlassian API token at
   <https://id.atlassian.com/manage-profile/security/api-tokens>, then write
   `~/.config/scouting-marketplace/confluence.json` (`chmod 600`):

   ```json
   {"CONFLUENCE_EMAIL": "you@example.com", "CONFLUENCE_API_TOKEN": "…", "CONFLUENCE_BASE_URL": "https://example.atlassian.net/wiki"}
   ```

Then run `/obsidian-vault:confluence-notes <SPACE-KEY>`.

## Dependencies

| Dependency | Source | Licence | Why |
| --- | --- | --- | --- |
| `obsidian:obsidian-markdown`, `obsidian:obsidian-bases` | [kepano/obsidian-skills](https://github.com/kepano/obsidian-skills) | MIT | the agent writes Obsidian Markdown and Bases; install that plugin too |
| `uv` | [astral-sh/uv](https://github.com/astral-sh/uv) | MIT / Apache-2.0 | runs the CLI and its dependencies (`httpx`, `pyyaml`; `markdownify` for the `html` extra) |
| Atlassian API token | your Confluence Cloud account | — | read access to the spaces you sync; nothing is ever written to Confluence |
| `git` | — | — | the vault is a git repository so every sync is reviewable with `git diff` |

## Guarantees

Read-only on Confluence; a page that disappears is archived, never deleted; your own text
outside the managed markers survives every sync; nothing is committed or pushed for you.
