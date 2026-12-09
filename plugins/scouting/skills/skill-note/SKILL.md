---
name: skill-note
description: Research a Claude Code agent skill, skill pack, plugin, marketplace or MCP server from its link — usually a GitHub URL — and write its note in the user's Obsidian vault from the vault's ai-skills template, once per chosen language (default en + fr, under knowledge/ai/skills/{locale}/), filling frontmatter (link, author, kind, harness, install, license, version, skills_count) from the project's own SKILL.md and from what is installed on this machine. Use this whenever the user wants a note, page or entry for a skill, skill pack, plugin, marketplace or MCP server in their vault — including phrasings like "add this skill to my vault", "document kepano/obsidian-skills", "make a page for this skill", "note for this repo", or a bare GitHub URL pointing at a SKILL.md or a marketplace. Also use it to fill in or refresh an existing sparse skill note. For ordinary third-party software — a desktop app, a CLI, a SaaS — use `software-note` instead; this skill is for agent skills and the things that package them.
---

# Skill note

Agent skills, and the packs, plugins, marketplaces and MCP servers that ship them, live
in `knowledge/ai/skills/<locale>/` of the vault, one note per chosen language,
built from
`_templates/ai-skills-template.md`. The note answers a question the source repo cannot:
**is this thing actually installed here, and what does it do for us.** The vault is
git-tracked, so a wrong value is worse than a blank one — every field you fill has to come
from a source you actually read.

`_bases/Skills.base` reads these notes as a table, which makes two things load-bearing:
the `link` property (it renders as the "Source" column) and the `ai/skills` tag (the Base
filters on it). A note missing either is invisible in the inventory even though the file
is there.

## 1. Resolve the vault

```bash
VAULT=$("${CLAUDE_PLUGIN_ROOT}/scripts/resolve-vault.sh")
```

Exit `0` and you have it. Exit `2` means nothing is configured — ask the user, never
guess. Exit `3` means the path resolved but nothing is there. The full contract, and
what to do in each case, is in
[`references/vault-resolution.md`](../../references/vault-resolution.md). Never
hardcode a vault path here.

Confirm `$VAULT/_templates/ai-skills-template.md` exists before going further. If it
doesn't, the vault has not been set up for this plugin, or has been reorganised: say so,
point at the plugin's `vault-starter/` (`references/vault-layout.md`), and stop.

Then read the chosen locales, asking once if none are stored. How, and everything else
about writing one note per language, is in
[`references/locales.md`](../../references/locales.md). This skill follows that contract
and does not restate it.

## 2. Collect the input

You need a link. A GitHub URL is the good case and answers almost everything; any of these
forms work and step 4 handles them:

```
https://github.com/blader/humanizer                              a single skill
https://github.com/anthropics/skills/tree/main/skills/pdf        one skill inside a monorepo
addyosmani/agent-skills                                          short form
https://claudemarketplaces.com/…                                 a directory listing, not a repo
```

If the invocation already carries a link, use it. If the user gives only a name, search for
the repo and confirm it is the right project before harvesting anything — skill names
collide hard (there are several unrelated "humanizer" and "improve" skills), and resolving
the wrong repo produces a note that looks authoritative and is entirely false. Don't ask
anything else yet; the research answers most of it, and the draft step in §8 is where the
user corrects what's left.

## 3. Check for an existing note first

Research is the expensive part, so dedupe before you spend it. Search the whole vault, not
just `knowledge/ai/skills/` — the project may already be covered as a repo note, or listed
in a hand-kept hub such as an *Installed Plugins* note:

```bash
cd "$VAULT"
grep -rn "<owner>/<repo>" --include="*.md" .          # the URL is the strongest signal
find . -iname "*<name>*" -name "*.md" -not -path "./.git/*"
```

Match the URL first and the filename last; that order matters because the vault's filenames
are inconsistent (`Humanizer.md` uses a display name, `addyosmani-agent-skills.md` uses the
repo slug) while the `link` property is the one thing every note agrees on.

Each translation carries the same `link`, so the search returns one hit per locale. The
project is covered only when it has a note **in every chosen locale**. If one is missing,
write just that translation from the canonical note, as `references/locales.md`
describes, and skip the research.

If a note exists:

- **Sparse** — frontmatter with only `tags`/`categories`/`link` and three empty headings.
  This is the common case and the good one: research it and fill it in, keeping any prose
  the user already wrote.
- **Filled**: don't rewrite it. Report what it says and offer to refresh only what has gone
  stale (`version`, a moved URL, an archived repo, the `ai/skills/inventory` tag if the
  thing has since been installed or removed).
- **Covered elsewhere**, in an *Installed Plugins* hub or as a repo note: point the user at it
  and ask whether they still want a separate skill note. Duplicating one project across two
  axes of the vault is what makes the hub notes unreliable.

## 4. Research the source

**GitHub — run the bundled probe.** It makes the four API calls this note needs and returns
one JSON object, so you don't improvise a different set of `curl | jq` incantations each run:

```bash
"${CLAUDE_PLUGIN_ROOT}/skills/skill-note/scripts/probe-github.sh" <url-or-owner/repo>
```

It gives you `owner`, `description`, `license` (SPDX), `latest_release`, `pushed_at`,
`archived`, `stars`, `topics`, `homepage`, every `SKILL.md` path in the tree, the packaging
manifests, and the text of the relevant `SKILL.md`. It never exits non-zero: on a bad URL
or a rate limit it returns `{"error": "…"}`, so read that field before trusting the rest.
Unauthenticated GitHub allows 60 calls an hour and the script reports `api_remaining` —
if that is near zero, blank fields are the rate limit talking, not the project.

The script also recovers from a stale URL: if the path you gave has no `SKILL.md` but some
directory in the tree has the same basename, it follows the move and tells you where it
landed in `skill_md_path`. Mention that in the draft, because it means the link the user
pasted is out of date and the `link` you write should be the resolved one.

**The project's own `SKILL.md` is the best description available.** Its frontmatter states
what the skill does and when it triggers, in the author's words — that beats a README's
marketing copy, and the `description` field is usually close to note-ready prose. Read it
before anything else the repo offers.

**Non-GitHub sources** — a vendor page or a directory listing like claudemarketplaces.com —
read with `defuddle`, which is installed and far cheaper than `WebFetch` on
marketing-heavy pages:

```bash
defuddle parse "https://example.com/skill/foo" --md
```

Directory listings are aggregators, not primary sources: they mirror descriptions that
drift and star counts that are stale. Use one to *find* the repo, then probe the repo.

## 5. Check what is installed on this machine

This is the part no web search can give you, and it is the reason the note is worth having.
Two install mechanisms, two places to look:

```bash
ls ~/.claude/skills/                                            # standalone skills, one dir each
jq -r '.plugins | to_entries[]
       | select(.key|test("<name>";"i"))
       | "\(.key)  v\(.value[0].version)  \(.value[0].scope)"' \
   ~/.claude/plugins/installed_plugins.json                     # plugins, with real versions
ls -d ~/.claude/plugins/cache/<marketplace-name> 2>/dev/null    # marketplace registered at all
grep -o '"<plugin>@[^"]*"' ~/.claude/settings.json              # enabled, not merely installed
```

Let the evidence set three things:

- **The `ai/skills/inventory` tag** — it marks the ones actually tried, and
  `Skills.base` has a whole view filtered on it. Found locally means it earns the tag.
  Nothing found means the user is looking at the project, not running it: leave the tag off
  and say so in the draft. Adding it by default would turn the inventory into a claim that
  everything has been evaluated, which is exactly the signal the view exists to carry.
- **`version`** — prefer the installed version over the latest release tag, because it is a
  fact about this machine rather than a scrape that drifts. But `installed_plugins.json`
  frequently records `"version": "unknown"`; that is not a version, so leave the field
  blank rather than writing `unknown` into the vault.
- **`install`** — the channel this machine actually used, not the one the README recommends.

Don't add a `status` property. The note already answers "are we using this?" with the
`ai/skills/inventory` tag, and a second field saying the same thing in different words is
how two sources of truth start disagreeing.

## 6. Decide `kind`

This folder holds five different sorts of thing and `kind` is what tells them apart.

**`kind` is what the thing *is*; `install` is how it arrives.** Keeping those separate is
the whole trick, because a packaging manifest is a distribution choice and says nothing
about substance. `blader/humanizer` ships a `.claude-plugin/marketplace.json` and contains
exactly one skill — it is a `skill` that can also be installed as a plugin, not a
marketplace. Read `skill_count` from the probe before the manifests:

| Evidence | `kind` |
| --- | --- |
| One `SKILL.md`, whatever the manifests say | `skill` |
| Several `SKILL.md`, no marketplace manifest | `skill-pack` |
| Several `SKILL.md` **and** `.claude-plugin/marketplace.json` — a catalog others install from | `marketplace` |
| `.claude-plugin/plugin.json` only, and it contributes agents, hooks or MCP servers as well as skills | `plugin` |
| An MCP server (`mcpServers` config, a server binary) and no `SKILL.md` | `mcp-server` |

`addyosmani/agent-skills` is the case that needs the third row: a `marketplace.json` *and*
24 skills, so `marketplace`, with `skills_count: 24` carrying the size. Don't invent a
hybrid value — a small vocabulary is what lets the Base group on the column at all. When a
repo genuinely sits on a boundary, pick the row the user would use to explain it in one
sentence and say in the draft which alternative you rejected.

## 7. Fill the fields

Frontmatter keys stay in this order — the template's three come first because
`Skills.base` and every existing note depend on them, and the rest are additive:

| Key | How to fill it |
| --- | --- |
| `tags` | see below |
| `categories` | always `- "[[Ai Skill]]"`, quoted exactly as in the template. Singular — the hub is `maps/<locale>/Ai Skill.md`, and `[[Ai Skills]]` resolves to nothing |
| `link` | the canonical source, normally the repo root. **The Base renders this as "Source", so a note without it is invisible in the inventory.** For one skill inside a monorepo, link the skill's directory, not the repo root — that is what the reader wants to open |
| `author` | the GitHub owner as the project spells it: `blader`, `addyosmani`, `kepano`, `Anthropic`. A person's handle is fine; this is attribution, not a legal entity |
| `kind` | `skill` · `skill-pack` · `plugin` · `marketplace` · `mcp-server`, per §6 |
| `harness` | `claude-code` · `claude.ai` · `cowork` · `any`. Plugins and marketplaces are `claude-code`. Plain-Markdown skills with no harness-specific machinery are `any` — that portability is often the project's whole selling point, so don't narrow it to `claude-code` just because that is where you saw it |
| `install` | `plugin-marketplace` · `npx-skills` · `git-clone` · `manual` · `mcp-config` · `claude-ai-upload` |
| `repo` | **only when `link` is not already the repo** — a docs site or a monorepo subdirectory. Never repeat `link` here |
| `docs` | only if a real documentation root exists and differs from `link`. A README is not a docs site |
| `license` | the SPDX id from the probe, which reads GitHub's own detection of the `LICENSE` file. Blank when there is no licence — an unlicensed skill is a fact worth seeing, not a gap to paper over |
| `version` | only if you saw it: the installed version first, else a tagged release. Never `unknown` |
| `skills_count` | the number of `SKILL.md` files, for `skill-pack`, `plugin` and `marketplace`. Omit for a single `skill`, where it would always be 1. If the probe reports `tree_truncated: true` the count is a floor, so say so rather than writing it as exact |
| `created_at` | today's date from `date +%F`. `{{date}}` only expands inside Obsidian's Templates plugin, so a file write must substitute it — a literal `{{date}}` left in frontmatter is a broken note |
| `credentials` | only for an `mcp-server` that needs a key, and then **a pointer, never a secret** — a password-manager item name or a secret-store path. Leave blank unless the user tells you where the key lives; never go looking for one |

Unknown means blank. Ship every key present-and-empty rather than dropping the ones you
could not fill: a blank `license` reads as "nobody checked yet", while a guessed one reads
as fact and never gets checked again.

Two fields deliberately absent: **stars** and **pushed_at**. Both are true the day you
write them and quietly wrong a month later, and the vault has no way to notice. Use them
while researching — an archived repo or one untouched for two years belongs in the draft as
a warning — but keep them out of frontmatter.

### Tags

Lowercase, hierarchical, unquoted, no `#`. In this order:

1. `ai/skills` — always. The Base filters on it.
2. `ai/skills/inventory` — only if §5 found it installed.
3. `ai/plugins` — additionally, when `kind` is `plugin` or `marketplace`, so plugins can be
   listed apart from single skills.
4. A domain tag **only if the thing is used in one place only** — one of the tags listed
   in `SCOUTING_DOMAIN_TAGS` (`references/vault-layout.md` § Domain tags). A general-purpose
   skill gets none, and so does every note when that list is empty. Check what the vault
   already uses before inventing a level:

   ```bash
   grep -rh '^  - ai/' --include="*.md" . | sort -u
   ```

### Body

Reproduce the template's three headings verbatim — including the trailing space in
`# Usage ` — then add the two new sections. Copying the heading exactly keeps the note
diffable against the others; tidying the whitespace is a restyle, and restyling the
vault is not part of this job.

````markdown
> [!abstract]
> One or two sentences: what it does, and why it earns a note in *this* vault.

# Installation

```bash
/plugin marketplace add kepano/obsidian-skills
/plugin install obsidian@obsidian-skills
```

# Usage 

How it is actually invoked: the trigger phrases from the skill's own `description`, or
the slash command. This is the section a reader comes back for.

# Documentation

What it does, in two to four sentences drawn from the project's `SKILL.md`. Then the links:

- Repo — https://github.com/kepano/obsidian-skills
- Docs — …

# Skills provided

| Skill | What it does |
| --- | --- |
| `obsidian-bases` | Creating and editing `.base` files |

# Related

[[Ai Skill]]
````

- **The abstract callout** carries the second half of the sentence that makes the note worth
  having. "Removes the tells of AI-generated writing" is a description anyone could copy off
  the README; "the pass we run on imported prose before it lands in the vault" is
  why *this* vault has the note. If the project genuinely isn't used here yet, say that
  plainly — it is a truthful and useful thing for a watching note to record.
- **Installation** takes the command that works, in a bash fence. For something not installed
  here, give the command from the project and note it is untried.
- **Usage** is the section most notes leave empty, which is precisely the gap worth closing: the
  skill's own `description` field lists its trigger phrases, so this is nearly free to fill.
- **Skills provided** only for `skill-pack`, `plugin` and `marketplace`. Over about a dozen
  entries a full table stops being readable — list the ones the user would actually reach
  for and say how many more there are. Omit the section entirely for a single `skill`.
- **Related** is wikilinks separated by ` · `, ending with `[[Ai Skill]]`. Link
  an *Installed Plugins* hub, if the vault keeps one, when the thing is a plugin or marketplace, and any repo note the
  project relates to.

Leave a heading empty rather than filling it with generic tutorial text. An empty `# Usage `
is honest; an invented one is a liability.

## 8. Show the draft before writing

**Batch mode skips this step.** When the arguments start with `--batch` (that is how
`daily-scouting` calls this skill), or the user has said not to confirm each note, do not
show the draft or wait: write the note straight away. Keep the work this step does —
attribute the judgement calls, list what you could not confirm, keep the *heads up* lines —
and return it in your final report instead, so the caller can pass it on. Any text after
`— directive:` in the arguments is the user's instruction for this note: apply it as a
section of the note, headed by what it asks for.


The vault is often git-tracked and shared, so the user reviews before it lands. Show the resolved
frontmatter with a source for each non-obvious value, then list explicitly what you could
not confirm — the gaps are the useful part of the review, because they are where you would
otherwise have been tempted to guess.

```
tags: ai/skills, ai/skills/inventory
link: https://github.com/blader/humanizer
author: blader
kind: skill                ← one SKILL.md in the tree. It does ship a marketplace.json,
                             but that is packaging, so `marketplace` was rejected
harness: any               ← plain Markdown, no harness-specific machinery
install: npx-skills        ← README; and it is present at ~/.claude/skills/humanizer
license: MIT               ← GitHub licence detection
version:                   ← left blank, see below
created_at: 2026-08-07

Could not confirm:
  version  — installed as a plain directory, so nothing local reports a version. The
             repo tags v2.9.1, but that describes the repo, not what is on this
             machine. Blank rather than misleading.
  docs     — no docs site; the SKILL.md is the documentation.

Write knowledge/ai/skills/en/Humanizer.md
  + knowledge/ai/skills/fr/Humanizer (fr).md
and add [[Humanizer]] to maps/en/Ai Skill.md?
```

Two habits make that block worth reading rather than skimming. Attribute the values that
involved a judgement call, not the obvious ones — `author: blader` needs no note, while
`kind` does because a defensible alternative was rejected. And keep a **heads up:** line for
things the user should decide but you should not act on: an archived upstream, a repo
untouched for two years, a licence that differs between the README and the `LICENSE` file, a
`link` that resolved somewhere other than where they pointed.

Show the callout sentence too — it is the line the user is most likely to want reworded.

## 9. Write

**Filename** is the name the project calls itself, with its real capitalisation:
`knowledge/ai/skills/en/Humanizer.md`. A `name: humanizer` slug in a `SKILL.md` is an
identifier, not a display name — title-case it the way the README does. When a project only
ever refers to itself by its slug, keep the slug (`addyosmani-agent-skills.md`). Both styles
exist in the folder; don't rename the existing ones to match whichever you chose.

Write the canonical note first, then one translation per other locale
(`knowledge/ai/skills/fr/Humanizer (fr).md`), following `references/locales.md`. Use the
`Write` tool, not the `obsidian` CLI: it needs the app running and is often not on PATH.

**Pictures — source images only.** Once the canonical note is written, copy the source's
own figures and UI screenshots into it, as
[`references/media.md`](../../references/media.md) § Source images lays out: candidates from
the page or README you already read, one contact sheet, the few that show what the note
says, written under `_assets/skills/<slug>/` and embedded with a caption in the
section they support — the same embeds in every translation. No video frames and no drawn
SVG from this skill. Skip it for a `sensitivity: restricted` note (`references/vault-layout.md`), and **skip it in batch
mode**: the caller (`daily-scouting`) adds the pictures itself once this skill returns, so
doing it here would do it twice. A logo-only page is the common case for a skill repo — then
there is nothing to keep, which is a fine outcome.

Then link it into the hub, when the vault has one. `maps/en/Ai Skill.md` embeds `Skills.base`, which picks up the note
automatically from its tags — so the note appears in the table with no edit at all. Add a
wikilink to the hub's prose only when the project deserves a callout there (a marketplace
the other notes hang off, for instance): the canonical note in `maps/en/Ai Skill.md`, and
that locale's note in each translated hub (`maps/fr/Ai Skill (fr).md`), as
`references/locales.md` § Hubs lays out. Append; never reorder or prune. The hubs are
hand-maintained and drift, and reconciling that is the user's business, not a
tidy-up to fold into an unrelated run.

### Keep the template and the Base in step

The property set in §7 may be wider than an existing vault's scaffolding (the plugin's
`vault-starter/` already has it), so once per vault the scaffolding has to catch up. Check before editing — this is idempotent maintenance, not a
step that should churn a file on every run:

```bash
grep -c '^kind:' "$VAULT/_templates/ai-skills-template.md"     # 0 → template lags
grep -c 'kind:'  "$VAULT/_bases/Skills.base"                   # 0 → Base lags
grep -c 'locale' "$VAULT/_bases/Skills.base"                   # 0 → no Lang column
```

When the **template** lags, extend its frontmatter to the §7 key order (all keys present and
empty) and add the `> [!abstract]` line plus the `# Skills provided` and `# Related`
headings. Keep the existing three keys and three headings exactly as they are, trailing
space included — a template diff that also restyles what was already there is hard to trust.

When the **Base** lags, add the new columns in the file's existing style, which uses bare
property names rather than a `note.` prefix. Follow that convention; a mixed-syntax Base is
a debugging session nobody asked for:

```yaml
properties:
  file.name:
    displayName: Skill
  link:
    displayName: Source
  kind:
    displayName: Kind
  author:
    displayName: Author
```

Then add `kind` and `author` to each view's `order` list. Leave the `filters` alone —
they key on `ai/skills` and `ai/skills/inventory`, which §7 keeps supplying.

When the Base has **no Lang column**, add a `locale` formula derived from the folder, as
`Learning.base` already does, show it as `Lang`, and keep the inventory views on the
canonical notes so every skill is counted once:

```yaml
formulas:
  locale: if(file.inFolder("knowledge/ai/skills/fr"), "fr", if(file.inFolder("knowledge/ai/skills/en"), "en", ""))
properties:
  formula.locale:
    displayName: Lang
```

Add `formula.locale` to every view's `order`. Give the `Inventory` and `Cards` views
`!file.inFolder("knowledge/ai/skills/fr")` alongside their tag filter, and extend both the
formula and that exclusion when a locale beyond `fr` is added.

Both files are shared vault scaffolding rather than one note, so say what you changed and
why in the final report. If the user would rather leave them alone, the note still works:
extra frontmatter keys render fine in Obsidian and are simply not surfaced as columns.

Finally, report the path you wrote, which fields you left blank, the media copied or skipped, and anything you noticed
that the user should decide on — an archived upstream, a licence that changed, a duplicate
note elsewhere in the vault, a link that had moved. Don't act on those; a documentation run
shouldn't have side effects the user didn't ask for.
