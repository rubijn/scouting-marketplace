# Resolving the vault

**One rule: never hardcode a vault path, and never guess one.** Every skill, agent
and script gets its vault from the same resolver, so a machine that keeps its vaults
somewhere else works without editing a single component.

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/resolve-vault.sh"                   # the primary vault
"${CLAUDE_PLUGIN_ROOT}/scripts/resolve-vault.sh" confluence-DOCS   # a named vault beside it
"${CLAUDE_PLUGIN_ROOT}/scripts/resolve-vault.sh" --root            # the folder holding them all
```

It prints one path on stdout. The exit code tells you what to do next, and it is the
whole contract:

| Exit | Meaning | What you do |
| --- | --- | --- |
| `0` | resolved, directory exists | use it |
| `2` | nothing configured | **ask the user**, then persist — below |
| `3` | resolved, but nothing there | the vault moved or was never created — say the path you tried and stop |

## The variables

| Variable | Names |
| --- | --- |
| `OBSIDIAN_VAULT_PATH` | the primary vault itself |
| `OBSIDIAN_VAULT_ROOT` | the directory holding every vault (named vaults resolve beside each other) |
| `OBSIDIAN_VAULT_NAME` | the primary vault's folder under `OBSIDIAN_VAULT_ROOT`, when `OBSIDIAN_VAULT_PATH` is unset |

`OBSIDIAN_VAULT_PATH` alone is enough: when `OBSIDIAN_VAULT_ROOT` is absent, the parent
directory of the vault stands in for the root, so named vaults still resolve beside it.

Each is read from the environment first, then `./.env` in the directory you are
working in (paths only, never a secret), then the settings files of `config.md`:
`~/.config/ai/scouting/<plugin>/config.json`, then `~/.config/ai/scouting/config.json`, the
file shared by every plugin of this marketplace and the place a vault path belongs.

## On exit 2, ask — then persist

Writing into the wrong folder creates an orphan note nobody finds again, so a guess
is worse than a question. Ask where the vault lives, then offer to record it:

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/ai_config.py" set scouting \
  --key OBSIDIAN_VAULT_PATH --value /path/to/your/vault
```

It writes `~/.config/ai/scouting/config.json` (mode 600) and keeps the keys already there.

## Then check the template

Resolving the vault only proves the folder exists. Every component that writes a note
also confirms its own template is there before going further (see `vault-layout.md` in
the plugin's `references/`). A missing template means the vault has not been set up, or
has been reorganised: say so, point at the plugin's `vault-starter/`, and stop. Do not
invent a note shape.
