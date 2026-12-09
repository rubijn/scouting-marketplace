---
name: software-note
description: Research a third-party software tool and write its note in the user's Obsidian vault from the vault's software template, once per chosen language (default en + fr, under knowledge/software/{locale}/), filling frontmatter (link, docs, repo, vendor, license, platform, install, version, status) from the web and from what is installed locally. Use this whenever the user wants a note, page, or entry for a piece of software, app, tool, CLI, or SaaS in their vault — including phrasings like "add X to my vault", "document DBeaver", "make a software page for Grafana", "note for this tool", or a bare tool name plus a vendor URL. Also use it to fill in or refresh an existing sparse software note.
---

# Software note

Third-party tools that earn a note of their own live in `knowledge/software/<locale>/` of
the vault, one note per chosen language, built from
`_templates/software-template.md`. The note is a *decision
record*, not a brochure: it says what the tool is, how it got installed here, what
licence it is under, and where the credentials live. A vault is often git-tracked, so a
wrong value is worse than a blank one — every field you fill has to come from a source
you actually read.

## 1. Resolve the vault

```bash
VAULT=$("${CLAUDE_PLUGIN_ROOT}/scripts/resolve-vault.sh")
```

Exit `0` and you have it. Exit `2` means nothing is configured — ask the user, never
guess. Exit `3` means the path resolved but nothing is there. The full contract, and
what to do in each case, is in
[`references/vault-resolution.md`](../../references/vault-resolution.md). Never
hardcode a vault path here.

Confirm `$VAULT/_templates/software-template.md` exists before going further. If it
doesn't, the vault has not been set up for this plugin, or has been reorganised: say so,
point at the plugin's `vault-starter/` (`references/vault-layout.md`), and stop.

Then read the chosen locales, asking once if none are stored. How, and everything else
about writing one note per language, is in
[`references/locales.md`](../../references/locales.md). This skill follows that contract
and does not restate it.

## 2. Collect the inputs

You need the software name. A website is optional but saves a search and removes the
main failure mode — resolving the wrong product for an ambiguous name.

If the invocation already carries them ("make a software note for DBeaver, dbeaver.io"),
use them. Otherwise ask for both in one turn, marking the URL optional. Don't ask
anything else yet; the research answers most of it, and the draft step is where the user
corrects what's left.

## 3. Check for an existing note first

Research is the expensive part, so dedupe before you spend it. Search the whole vault,
not just `knowledge/software/`, because the tool may already be documented as a service
in a runbook or as a repo note:

```bash
cd "$VAULT"
find . -iname "*<name>*" -name "*.md" -not -path "./.git/*"
grep -rniE "^(name|link):.*<name>" --include="*.md" .
```

Filename matching must be case-insensitive — `dbeaver` and `DBeaver.md` are the same
note, and vaults hit that collision. A translation matches too
(`DBeaver (fr).md`). A tool is covered only when it has a note **in every chosen locale**.
If one is missing, write just that translation from the canonical note, as
`references/locales.md` describes.

If a note exists:

- **Sparse** (blank frontmatter, placeholder callout):
  this is the good case. Research it and fill it in, preserving any prose the user
  already wrote.
- **Filled**: don't rewrite it. Report what it already says, and offer to refresh only
  the fields that have gone stale (`version`, `status`, a moved URL).
- **Documented elsewhere** as a service or repo: point the user at it and ask whether
  they still want a separate software note. Duplicating a tool across two axes of the
  vault is what makes the maps unreliable.

## 4. Research

Two sources, and they answer different questions. Use both.

**The web — what the tool is.** If you have no URL, `WebSearch` for the official site and
be sceptical of the result: common names collide with unrelated products, so confirm the
site actually describes the thing the user meant before harvesting anything from it. Then
read the pages with `defuddle` (installed, and far cheaper than `WebFetch` on
marketing-heavy sites):

```bash
defuddle parse "https://example.com/" --md
```

Worth reading, in this order — stop as soon as the fields are covered:

| Page | What it settles |
| --- | --- |
| homepage | the one-sentence description, `vendor` |
| docs / install page | `docs`, `install`, `platform` |
| pricing / licence page | `license` |
| GitHub / GitLab repo | `repo`, `license` (authoritative — read `LICENSE`, not the blurb), `version` (latest release) |

**The local machine — how it got installed *here*.** This is the part a web search can't
give you, and it is the reason the note is worth having. It also produces a `version`
that is a fact rather than a scrape:

```bash
brew list --versions <name> 2>/dev/null          # formula or cask, and the version
brew info --cask <name> 2>/dev/null | head -5    # confirms brew-cask vs brew
command -v <name> && <name> --version 2>&1 | head -3
ls -d /Applications/*<Name>* 2>/dev/null
docker image ls --format '{{.Repository}}:{{.Tag}}' 2>/dev/null | grep -i <name>
```

Let the evidence set two fields:

- `install` — the channel this machine actually used, not the one the vendor recommends.
- `status` — installed and current means `in-use`. Nothing found locally means the user
  is looking at it, not running it: propose `evaluating` and let them correct it. Don't
  silently inherit the template's `in-use` default, because that turns the whole vault
  into a claim that everything is deployed.

## 5. Fill the fields

Frontmatter keys stay in the template's order. The template's trailing `%%` comment block
is *scaffolding for a human filling the note by hand* — a written note drops it.

| Key | How to fill it |
| --- | --- |
| `categories` | always `- "[[Softwares]]"`, quoted exactly as in the template |
| `tags` | see below |
| `name` | the vendor's own spelling, not the user's typing |
| `aliases` | a list, only for a name people genuinely use (`k8s`, `pg`). Leave blank otherwise |
| `link` | homepage |
| `docs` | documentation root, only if it differs from the homepage |
| `repo` | **only when the source is public.** Blank for closed source — an issue tracker or a mirror is not the repo |
| `vendor` | the company or org behind it. Blank for a community project with no legal entity |
| `license` | `proprietary` · `MIT` · `Apache-2.0` · `GPL-3.0` · `freemium`. Prefer the SPDX id from the actual licence file. `freemium` describes the *business model*, so use it when that is the salient fact (free tier plus paid plan) rather than the code licence |
| `platform` | YAML list from `macos` · `linux` · `windows` · `web` · `ios` · `android` |
| `install` | `brew` · `brew-cask` · `apt` · `docker` · `npm` · `pip` · `dmg` · `web` |
| `version` | only if you saw it — `brew list --versions` or `--version` locally, or a tagged release. A version that drifts silently is worse than none |
| `status` | `in-use` · `evaluating` · `watching` · `dropped` |
| `credentials` | **a pointer, never a secret** — a password-manager item name or a secret-store path. Leave blank unless the user tells you where the key lives; never go looking for one |
| `created_at` | today's date from `date +%F`. `{{date}}` only expands inside Obsidian's Templates plugin, so a file write must substitute it — a literal `{{date}}` left in frontmatter is a broken note |

Unknown means blank. The template ships every key present-and-empty on purpose: a blank
`vendor` reads as "nobody filled this in yet", while a guessed one reads as fact and
never gets checked again.

### Tags

Lowercase, hierarchical, unquoted, no `#`. Three parts:

1. `software` — always.
2. Exactly one from the type axis, by what the thing *is*:
   `type/tooling` (a desktop app or utility) · `type/cli` · `type/service` (SaaS you call)
   · `type/library` · `type/infra` · `type/frontend` · `type/docs`.
   Reuse these; don't mint a new one for a single note.
3. A domain tag **only if the tool is used in one place only** — one of the tags listed in
   `SCOUTING_DOMAIN_TAGS` (`references/vault-layout.md` § Domain tags). A general-purpose
   tool gets none, and so does every note when that list is empty. Nested forms may exist
   (`work/docker`); check what the vault already uses with
   `grep -rh '^  - <tag>' --include="*.md" .` before inventing a level.

### Body

Follow the template's headings. Fill what you know and leave the rest as empty headings —
a note with three honest sections is still a useful note.

- **What it is** — one or two sentences in the `> [!abstract]` callout: what it does, and
  why it earns a note in *this* vault. That second half is the point; "open-source
  database tool" is a description anyone could write, "the SQL client used against the
  production Postgres replicas" is why the note exists.
- **Techno** — Kind / Built with / Runs on. Add a line (`Sync`, `Auth`, `Storage`) when
  there's a real fact for it.
- **Install** — the command that works on this machine, in a bash fence. For a web app,
  say there's nothing to install and give the URL.
- **Usage** — how it's used *here*: which vault, which cluster, which project. Wikilink
  the related notes. Leave empty rather than writing generic tutorial text.
- **Licence** — prose: what the free tier covers, whether the work licence is paid, where
  the account sits.
- **Links** — Website and Docs at minimum, `- Label — url` shape.
- **Related** — wikilinks separated by ` · `, ending with `[[Softwares]]`.

## 6. Show the draft before writing

**Batch mode skips this step.** When the arguments start with `--batch` (that is how
`daily-scouting` calls this skill), or the user has said not to confirm each note, do not
show the draft or wait: write the note straight away. Keep the work this step does —
attribute the judgement calls, list what you could not confirm, keep the *heads up* lines —
and return it in your final report instead, so the caller can pass it on. Any text after
`— directive:` in the arguments is the user's instruction for this note: apply it as a
section of the note, headed by what it asks for.


The vault is often git-tracked and shared, so the user reviews before it lands. Show the
resolved frontmatter with a source for each non-obvious value, then list explicitly what
you could not confirm — the gaps are the useful part of the review, because they're where
you'd otherwise have been tempted to guess.

```
name: DBeaver
link: https://dbeaver.io/
docs: https://dbeaver.com/docs/dbeaver/
repo: https://github.com/dbeaver/dbeaver
vendor: DBeaver Corp
license: Apache-2.0        ← github.com/dbeaver/dbeaver/blob/devel/LICENSE
platform: macos, windows, linux
install: brew-cask         ← brew list --versions dbeaver-community → 25.1.2
version: 25.1.2            ← installed locally
status: in-use             ← found in /Applications
tags: software, type/tooling

Could not confirm:
  credentials — no account or vault path mentioned; left blank
  aliases     — no common short name

Write knowledge/software/en/DBeaver.md
  + knowledge/software/fr/DBeaver (fr).md
and add [[DBeaver]] to maps/en/Softwares.md
  + [[DBeaver (fr)|DBeaver]] to maps/fr/Softwares (fr).md?
```

Show the callout sentence too — it's the line the user is most likely to want reworded.

## 7. Write

Filename is the display name with its real capitalisation:
`knowledge/software/en/DBeaver.md`. Write the canonical note first, then one translation
per other locale, `knowledge/software/fr/DBeaver (fr).md`, following
`references/locales.md`. Write with the `Write` tool, not the `obsidian` CLI: it needs the app
running and is often not on PATH.

**Pictures — source images only.** Once the canonical note is written, copy the source's
own figures and UI screenshots into it, as
[`references/media.md`](../../references/media.md) § Source images lays out: candidates from
the page or README you already read, one contact sheet, the few that show what the note
says, written under `_assets/software/<slug>/` and embedded with a caption in the
section they support — the same embeds in every translation. No video frames and no drawn
SVG from this skill. Skip it for a `sensitivity: restricted` note (`references/vault-layout.md`), and **skip it in batch
mode**: the caller (`daily-scouting`) adds the pictures itself once this skill returns, so
doing it here would do it twice. A logo-only page is the common case for a product homepage — then
there is nothing to keep, which is a fine outcome.

Then link it into the hub, when the vault has one. `maps/en/Softwares.md` carries an inline list of wikilinks:

```
Third-party tools worth a note of their own, in `knowledge/software/`:
[[Obsidian]], [[Grafana]], [[DBeaver]].
```

Add the new link to that list with `Edit`, canonical note only. Then do the same in each
translated hub (`maps/fr/Softwares (fr).md`) with that locale's note, `[[DBeaver (fr)|DBeaver]]`,
as `references/locales.md` § Hubs lays out. Keep the sentence's shape and don't reorder or
prune the existing entries — the map is hand-maintained and may list notes that were
never created, which is the user's business to reconcile, not yours to tidy mid-run.

Finally, report the path you wrote, which fields you left blank, the media copied or skipped, and anything you noticed
that the user should decide on — a stale link, a duplicate note elsewhere in the vault, a
licence that changed. Don't act on those; a documentation run shouldn't have side effects
the user didn't ask for.
