# Changelog — obsidian-vault

## 0.1.0

First public release.

- `confluence-notes` launcher and `confluence-to-obsidian` agent: profile a space, design
  its config for review, build and re-sync its vault.
- `confluence-sync` CLI: `profile`, `status`, `pull`, `render`; ADF to Obsidian Markdown,
  incremental by page version, archive instead of delete.
- No built-in Confluence instance: the base URL comes from `--base-url`, the space config or
  `CONFLUENCE_BASE_URL`.
- Settings in `~/.config/scouting-marketplace/.env` (`OBSIDIAN_VAULT_PATH`,
  `OBSIDIAN_VAULT_ROOT`, `OBSIDIAN_VAULT_NAME`, `CONFLUENCE_SYNC_PROJECT`), credentials in
  `~/.config/scouting-marketplace/confluence.json`.
