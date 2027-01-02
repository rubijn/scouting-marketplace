# Changelog — obsidian-vault

## 0.5.4

- `ai_config.py` is numbered 1.1.1, the same file as in `rubijn/repo-kit-marketplace`. Nothing else changes.

## 0.5.3

- A missing key: the message now gives the `accounts connect <service>/<name>` command when `accounts` is installed, before the
  file to fill in.

## 0.5.2

- `config.md` lists the keys of the new `mail` plugin (`MAIL_ACCOUNT`, Gmail). Nothing else changes.

## 0.5.1

- `config.md` lists the keys of the new `channel` plugin (Zernio, Meta, YouTube). Nothing else changes.

## 0.5.0

- Secrets: when an `accounts` command is installed and knows the connection `<service>/<profile>`, it is asked
  before the file `~/.config/ai/<service>/<profile>.json` is read; the environment still wins. Nothing changes
  without that command. `AI_ACCOUNTS=off` turns it off (`references/config.md`, `ai_config.py` 1.1.0).

## 0.4.0

- An agent can start `confluence-notes` (`disable-model-invocation` removed). A first run still
  needs a configuration that the user approves.

## 0.3.0

- New setting `CONFLUENCE_PROFILE`: the Confluence credentials are read from
  `~/.config/ai/confluence/<profile>.json` (default `default`), so a machine that already keeps
  them under another profile name reuses that file.

## 0.2.0

- **Configuration convention** (`references/config.md`). Settings move to JSON files under
  `~/.config/ai/scouting/`: the vault in `config.json`, `CONFLUENCE_SYNC_PROJECT` and
  `CONFLUENCE_BASE_URL` in `obsidian-vault/config.json`. Credentials move to
  `~/.config/ai/confluence/default.json` (`CONFLUENCE_EMAIL`, `CONFLUENCE_API_TOKEN`); a file
  readable by other users is now refused.
- New `scripts/ai_config.py` (`show`, `set`, `init`, `check`, `path`) and
  `resolve-vault.sh --key NAME`.
- The former `~/.config/scouting-marketplace/.env` and `confluence.json` are read for this
  release when the new files are absent, with a `deprecated:` line.
- Tests: the shell resolver tests add the interpreter's directory to their minimal `PATH`, so
  they pass on images that keep `python3` outside `/usr/bin`.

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
