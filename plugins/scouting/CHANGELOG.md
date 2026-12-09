# Changelog — scouting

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
