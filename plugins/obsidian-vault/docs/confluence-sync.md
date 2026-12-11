# confluence-sync — CLI reference

One vault per Confluence space, one note per page, re-runnable and incremental. The
`confluence-to-obsidian` agent designs the taxonomy; the `confluence-sync` CLI in
`scripts/confluence-exporter/` does everything mechanical.

## The workflow

Start a run — first import or re-sync, the agent works out which:

```text
/obsidian-vault:confluence-notes DOCS
```

That launcher forks into `confluence-to-obsidian`, which drives the steps below.
`claude --agent obsidian-vault:confluence-to-obsidian` runs the agent as the main loop
instead, which suits a first import: it has a config-approval gate, and a main-loop agent
can ask you directly.

```
profile  →  config/<SPACE>.yaml  →  pull  →  render
   ↑              ↑                            ↓
 facts      agent designs it,             notes + state
            user approves
```

```bash
CLI="$HOME/.claude/plugins/cache/<marketplace>/obsidian-vault/<version>/scripts/confluence-exporter"   # or a clone
cs() { uv run --project "$CLI" confluence-sync "$@"; }

cs status  DOCS               # proves credentials, shows the delta
cs profile DOCS --sample 40   # → profiles/DOCS.json
# ← the agent designs config/DOCS.yaml here, and you approve it
cs pull    DOCS --limit 20    # → .cache/DOCS/
cs render  DOCS               # → the vault + state/DOCS.json
```

`config/<SPACE>.yaml` is the seam, and it is the whole point of the split. The agent reads
the profile, samples pages, and designs the note types, tag map and folder strategy; you
approve it; everything after that is a lookup rather than a judgement call.
`config/EXAMPLE.yaml` documents the schema and is never loaded.

## Commands

| Command | Network | What it does |
| --- | --- | --- |
| `status <SPACE>` | yes | What would change. Writes nothing. |
| `profile <SPACE>` | yes | Surveys the space → `profiles/<SPACE>.json` |
| `pull <SPACE>` | yes | Fetches changed pages + attachments → `.cache/<SPACE>/` |
| `render <SPACE>` | no | Turns the cache into notes → the vault + `state/<SPACE>.json` |

Useful flags: `pull --limit N` for a phased first build, `pull --full` to re-fetch
everything, `render --force` to re-render after a converter change,
`render --rebuild-state` to reconstruct the index from note frontmatter,
`profile --sample N` to change the depth of the survey (default 40).

**`pull` is the only command that downloads content.** `render` is entirely offline, so a
conversion bug is fixed and replayed with `render --force` without re-downloading a single
page. Treat `.cache/` as the expensive artifact.

## Configuration

Settings are read from the environment, then `./.env` in the working directory (paths only),
then `~/.config/ai/scouting/obsidian-vault/config.json`, then `~/.config/ai/scouting/config.json`.
Credentials have their own file. The convention is `references/config.md`.

| Setting | Where | Meaning |
| --- | --- | --- |
| `CONFLUENCE_SYNC_PROJECT` | settings ladder, or `--project-dir` | the folder holding `config/`, `profiles/`, `state/`, `.cache/`; default: the working directory |
| `OBSIDIAN_VAULT_ROOT` / `OBSIDIAN_VAULT_PATH` | settings ladder | where the vaults live (below) |
| `CONFLUENCE_EMAIL`, `CONFLUENCE_API_TOKEN` | environment, else `~/.config/ai/confluence/default.json` (mode 600) | the Atlassian account e-mail and an API token |
| `CONFLUENCE_PROFILE` | settings ladder | the profile of the credentials file, `~/.config/ai/confluence/<profile>.json`; default `default` |
| `CONFLUENCE_BASE_URL` | settings ladder | the instance, when neither `--base-url` nor `base_url:` in the space config names one |

There is no built-in instance: a command that cannot find one from `--base-url`,
`base_url:` or `CONFLUENCE_BASE_URL` stops with exit 2 and says so.

```json
{
  "CONFLUENCE_EMAIL": "you@example.com",
  "CONFLUENCE_API_TOKEN": "…",
  "CONFLUENCE_BASE_URL": "https://example.atlassian.net/wiki"
}
```

Keep the credentials file `chmod 600`, outside any repository and any vault.

### Where the vault goes

The vault path is not derived from the sync project; it comes from the `vault:` key in
`config/<SPACE>.yaml`, resolved against the vault root:

| `vault:` | Resolves to |
| --- | --- |
| absolute path | itself |
| bare name (`confluence-DOCS`) | `<root>/confluence-DOCS` |
| absent | `<root>/confluence-<SPACE>` |

The root is `OBSIDIAN_VAULT_ROOT`, else the parent of `OBSIDIAN_VAULT_PATH`: the same
ladder as `scripts/resolve-vault.sh`, which skills and agents call. The Python copy is
`config.vault_root()`; `tests/test_vault_resolution.py` runs the shell script and asserts
the two agree. See [`../references/vault-resolution.md`](../references/vault-resolution.md).

### Verbosity

`-v` is a shared parent parser, so it works before or after the subcommand and the counts
accumulate:

| Flag | Shows |
| --- | --- |
| `-v` | progress |
| `-vv` | every HTTP request and classification |
| `-vvv` | timings, response sizes, rate-limit headers, full cursors |

**Reach for `-vvv` first when a sync hangs** — a repeating cursor is visible immediately.

## What a synced note looks like

```markdown
---
categories:
  - "[[Project]]"
tags: [confluence, confluence/docs, type/runbook, network/vpn]
confluence_id: "100200300"
confluence_version: 12
---

> [!abstract] Purpose
> Yours. Survives every sync.

<!-- confluence-to-obsidian:begin -->
…regenerated on every run; never edit in here…
<!-- confluence-to-obsidian:end -->

## Notes

Also yours.
```

Anything outside the markers — prose, hand-added tags, extra frontmatter keys — survives.
Anything inside is overwritten silently, so fix the config or the converter instead of the
note.

## Guarantees

- **Idempotent.** `pull && render` twice in a row produces an empty `git diff`.
- **Never destructive.** A page that vanishes from Confluence is moved to `_archive/` and
  tagged, never deleted.
- **Never fabricates.** Macros with no static form (`children`, `include`, Jira tables)
  render as a link back to the live page. Unknown ADF nodes keep their text and are
  reported in `state/<SPACE>.json` → `unconvertible`.
- **Read-only upstream.** Nothing here writes to Confluence.

## Design decisions

**ADF over storage XHTML.** `body-format=atlas_doc_format` is a typed tree; storage format
hides everything behind `<ac:structured-macro>`. Pages with no ADF body (Server-era
content) fall back to `body-format=view` through `storage.py`, which needs the `html` extra
and is visibly lossier — `profile` measures how big that population is.

**Version numbers, not timestamps, are the change key.** CQL's `lastmodified` is only
day-granular; `version.number` from the light listing is exact.

**A vanished page is archived, never deleted.** A short listing — a permissions change, a
partial response — would otherwise wipe live notes.

**Spans are flattened by repetition.** GFM has no colspan/rowspan; repeating the value
keeps a matrix-like table greppable where blanks would lose which row a value belonged to.

**JSON state, not SQLite.** A few hundred pages per space needs no query planner, and the
vault beside it is reviewed through `git diff`.

**The ADF body is fully typed, but `attrs` is not.** Child nodes live only under `content`
and `marks`; `attrs` is arbitrary macro payload that reuses key names for its own purposes
(an extension can carry a dict-valued `attrs.type`). Walk `content`/`marks` only.

**No built-in instance.** The base URL comes from the space config or the user's settings,
so a sync can never reach an instance nobody named.

## Bugs the tests pin down

**Never pass `params={}` to httpx.** httpx *replaces* a URL's query string whenever
`params` is supplied, so an empty dict strips the `cursor=` off a `_links.next` URL and the
same page is fetched forever. `api.get()` passes `params=clean or None`, and `paginate()`
raises on a repeated cursor. A space under 250 pages never paginates, which hides it.

**Log arguments are evaluated eagerly.** `response.elapsed` raises `RuntimeError` on an
unread response, so the trace call sits behind `logger.isEnabledFor(...)`.

**Space keys are case-sensitive in the `keys=` filter but not to the user.** A key typed
with the wrong casing would create a second state file, convinced the whole space is new.
`get_space()` falls back to a case-insensitive scan, warns, and every command
canonicalises to `space["key"]` before touching state.

## Tests

```bash
cd scripts/confluence-exporter
uv run --group dev pytest      # no network
uv run --group dev ruff check .
```

`tests/test_adf.py` covers the converter node by node; `tests/test_pipeline.py` runs
cache → vault end to end against a fixture shaped like a typical how-to page.
