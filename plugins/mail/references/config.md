# Configuration: where a setting and a secret live

One convention for every plugin of this marketplace. A component never invents its own file.

## Settings

A setting is a path, an id, a URL, a switch or a list. It is one flat `UPPER_SNAKE_CASE` key in
a `config.json`. Levels, lowest precedence first; a higher level replaces the whole value:

| # | Level | File | Written by |
| --- | --- | --- | --- |
| 1 | code default | in the script | the plugin |
| 2 | plugin default | `<plugin>/config.json` | the plugin, committed |
| 3 | skill default | `<plugin>/skills/<skill>/config.json` | the plugin, committed |
| 4 | marketplace, user | `~/.config/ai/scouting/config.json` | the user |
| 5 | plugin, user | `~/.config/ai/scouting/<plugin>/config.json` | the user |
| 6 | skill, user | `~/.config/ai/scouting/<plugin>/<skill>/config.json` | the user |
| 7 | environment | a variable named like the key | shell, CI |
| 8 | argument | a script option | the caller |

`scouting` is the marketplace name of the catalog, `<plugin>` the plugin name: both are
immutable, so the paths never move.

| Key | File | Meaning |
| --- | --- | --- |
| `OBSIDIAN_VAULT_PATH`, `OBSIDIAN_VAULT_ROOT`, `OBSIDIAN_VAULT_NAME` | `scouting/config.json` | the vault, see `vault-resolution.md` |
| `SCOUTING_LOCALES` | `scouting/scouting/config.json` | note languages, e.g. `fr,en`; the first is the reading language |
| `SCOUTING_DOMAIN_TAGS` | `scouting/scouting/config.json` | optional domain tags, e.g. `work,personal` |
| `RAINDROP_COLLECTION`, `RAINDROP_TIMEZONE` | `scouting/scouting/raindrop-daily/config.json` | the Raindrop collection to read (default `daily`) and the timezone of a day (default: the machine's) |
| `CONFLUENCE_BASE_URL` | `scouting/obsidian-vault/config.json` | the Confluence instance, when a space config names none |
| `CONFLUENCE_PROFILE` | `scouting/obsidian-vault/config.json` | the profile of the Confluence secret file, `~/.config/ai/confluence/<profile>.json` (default `default`) |
| `CONFLUENCE_SYNC_PROJECT` | `scouting/obsidian-vault/config.json` | the working folder of `confluence-sync` (space configs, profiles, state) |
| `MAIL_ACCOUNT` | `scouting/mail/config.json` | the mailbox used outside a project that names its own, e.g. `gmail/me` |

Read and write them with the resolver, never by hand-parsing a file:

```bash
C="${CLAUDE_PLUGIN_ROOT}/scripts/ai_config.py"
python3 -I "$C" show scouting <plugin> [<skill>]             # every key, its value, its level
python3 -I "$C" set  scouting [<plugin> [<skill>]] --key K --value V
python3 -I "$C" path scouting [<plugin> [<skill>]]           # the file of that level
"${CLAUDE_PLUGIN_ROOT}/scripts/resolve-vault.sh" --key K       # one value, from bash
```

Directories are created mode 700 and files mode 600. `AI_CONFIG_HOME` replaces `~/.config/ai`
as a whole, for tests and containers; `XDG_CONFIG_HOME` is not read.

**A project path.** `./.env` of the directory you work in may hold *paths* (`OBSIDIAN_VAULT_PATH`,
`CONFLUENCE_SYNC_PROJECT`); it is read after the environment and before the user files. Never a
secret there.

## Secrets

A token, an API key or a password is never a setting. A key ending in `_TOKEN`, `_API_KEY`,
`_SECRET`, `_PASSWORD` or `_PRIVATE_KEY` found in a `config.json` is an error. A secret lives in
one JSON file per service, mode 600, that the user fills in their own editor:

| Service | File | Keys |
| --- | --- | --- |
| Raindrop | `~/.config/ai/raindrop/default.json` | `RAINDROP_TOKEN` |
| Confluence | `~/.config/ai/confluence/default.json`, or `<profile>.json` with `CONFLUENCE_PROFILE` | `CONFLUENCE_EMAIL`, `CONFLUENCE_API_TOKEN` |
| Zernio | `~/.config/ai/zernio/<name>.json`, the name a channel gives it in `channel.accounts` | `ZERNIO_API_KEY` |
| Meta | `~/.config/ai/meta/<name>.json`, same | `META_ACCESS_TOKEN` |
| YouTube | `~/.config/ai/youtube/<name>.json`, same | `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN` |
| Gmail | `~/.config/ai/gmail/<name>.json`, the name a project gives it in `mail.account` | `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` |

A key is looked for in three places, in this order:

1. **the environment**, a variable of the same name: how CI works with no file, and how a command
   started by `accounts run <project> -- …` receives its keys;
2. **the `accounts` command**, when one is installed and knows the connection `<service>/<profile>`:
   `accounts get <service>/<profile> --json` writes `{"VARIABLE": "value"}`, and exits 2 for a
   connection it does not know. It is optional: any tool that follows this contract works.
   `AI_ACCOUNTS=off` turns it off, `AI_ACCOUNTS=<command>` names another one;
3. **the file** above.

`accounts` is used only when it gives every required key: two sources are never mixed. A failure is
a `warning:` line on stderr, then the file is read. Once a key is in `accounts`, delete its file: a
forgotten copy is one more secret in clear. **No component reads a keychain, a password manager or a
secret file by itself**: it calls `ai_config.secrets()`.

A secret file readable by other users is refused: `chmod 600` it. No component asks for a secret in
chat, prints one, or reads such a file with `cat`, `source` or the `Read` tool: the script that needs
the secret reads it in-process.

## State

Generated data (caches, locks, run records) is not configuration: it goes to
`~/.local/state/ai/scouting/<plugin>/[<skill>/]`. Two exceptions, on purpose: the Raindrop
inventory lives in the vault (`<vault>/.scouting/raindrop/inventory.json`) so that it follows the
vault from one machine to the next, and the `confluence-sync` working folder is the one
`CONFLUENCE_SYNC_PROJECT` names.

## Former files

Version 0.1.0 read `~/.config/scouting-marketplace/.env`, `raindrop.json` and `confluence.json`
in that folder. They are still read for one release when the new file is absent, with a
`deprecated:` line on stderr that names the new path. Nothing moves or deletes them for you.
