# Changelog — scouting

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
