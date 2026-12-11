# Notes in several languages

**One rule: every note a skill in this plugin creates exists once per chosen locale, in a
locale folder under the folder it would otherwise have gone to.** `software-note`,
`skill-note` and `daily-scouting` all follow this file instead of restating it, so a
change to the scheme is made here once.

| Writer | Canonical note | Translation |
| --- | --- | --- |
| `daily-scouting` | `scouting/en/repos/AirLLM.md` | `scouting/fr/repos/AirLLM (fr).md` |
| `software-note` | `knowledge/software/en/llm-d.md` | `knowledge/software/fr/llm-d (fr).md` |
| `skill-note` | `knowledge/ai/skills/en/Humanizer.md` | `knowledge/ai/skills/fr/Humanizer (fr).md` |

The locale lives in the path because that is where the vault reads it: `Learning.base`
and `Skills.base` derive their `Lang` column from `file.inFolder(...)`. A note whose
locale is only in its frontmatter is filed in the wrong place as far as every view is
concerned.

## Which locales

```bash
LOCALES="$("${CLAUDE_PLUGIN_ROOT}/scripts/resolve-vault.sh" --key SCOUTING_LOCALES 2>/dev/null)"
```

The same ladder as the vault (`config.md`): the environment, then
`~/.config/ai/scouting/scouting/config.json`, then `~/.config/ai/scouting/config.json`.

When `LOCALES` comes back empty, **ask before writing anything**: `AskUserQuestion`,
multi-select, `fr` and `en` both recommended, so the default is `fr,en`. Any other
ISO 639-1 code the user names is just as valid. Persist the answer as lowercase codes,
comma-separated, and tell the user where it lives so they can change it:

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/ai_config.py" set scouting scouting \
  --key SCOUTING_LOCALES --value "fr,en"
```

The command keeps the other keys of that file. Adding a language later is the same command
with the longer list. The next run back-fills the missing translations (see *Dedupe* below).

## Canonical and translations

The **reading locale** is the first code of `SCOUTING_LOCALES`: the language the user reads
their daily note in, linked first there (`daily-scouting` § 11). It is independent of the
canonical locale.

One locale is **canonical**: `en` when it is among the chosen ones, else the first listed.
Sources are overwhelmingly English, so the canonical note is written from the research and
every other locale is a translation **of that note**, never a second research pass over
the source. That way two locales can't disagree on a fact.

| | Canonical | Every other locale |
| --- | --- | --- |
| Path | `<folder>/<canonical>/<Name>.md` | `<folder>/<locale>/<Name> (<locale>).md` |
| Frontmatter | as the writing skill specifies, plus the tag `locale/<canonical>` | copied unchanged except the tag `locale/<canonical>`, which becomes `locale/<locale>`; then `locale: <locale>` and `translation_of: "[[<Name>]]"` appended last |
| Body | as the writing skill specifies | translated in full: callouts, headings, prose |

- **The ` (<locale>)` suffix is load-bearing.** Obsidian resolves `[[Name]]` by filename,
  so two files with the same name in different folders make every link to either one
  ambiguous.
- **Frontmatter stays as written in the canonical note**: tags, `link`, `license`,
  `categories`, every value. Bases filter on it and dedupe matches on `link:`, so a
  translated property is a note no query finds.
- **Every note carries exactly one `locale/<code>` tag**, `locale/en` on the canonical note
  and `locale/fr` on its French translation, so a Base can filter with
  `file.hasTag("locale/fr")`. The starter templates already include `locale/en`; swap it, never
  add a second one.
- **What does not get translated**: the H1, which stays the project's name; code, commands,
  paths and identifiers; and text quoted from the source. Translate the explanation around
  them. The vault's own template headings (`# Installation`, `## Techno`) are translated
  like any other heading.
- **Wikilinks inside a translation** point at the same-locale note when one exists, with
  the bare name as alias (`[[kimi-k3-in-c (fr)|kimi-k3-in-c]]`), and at the canonical note
  otherwise. Hub and category links (`[[Softwares]]`, `[[Ai Skill]]`, `[[Learning]]`) stay
  as they are.

## Review and approval

The user approves the **canonical draft** only. The translations are derived from it and
add no new facts, so asking again per locale is noise. Name the files you will write in the
same confirmation:

```
Write knowledge/software/en/llm-d.md
  + knowledge/software/fr/llm-d (fr).md
and add [[llm-d]] to maps/en/Softwares.md
  + [[llm-d (fr)|llm-d]] to maps/fr/Softwares (fr).md?
```

A reviewer that reads a note on disk reads the canonical one for accuracy and **every
translation for fidelity**: same facts, nothing added or dropped, frontmatter identical
apart from the two locale keys and the `locale/` tag.

## Dedupe

A note is "already covered" only when it exists **in every chosen locale**. Every
translation carries the same `link:`, so a URL search returns one hit per locale folder.
A canonical note with a missing translation is not a skip: write only the missing
translation(s) from the canonical note on disk, without fetching the source again, and
leave the existing notes alone. That is how adding a language later back-fills.

Search the whole folder, locale subfolders included. A note still sitting flat in
`knowledge/software/` from before this scheme counts as the canonical one. Say so in the
report and don't move it mid-run. Moving notes is a migration, and the user asks for that
separately.

## Hubs

Hand-maintained hubs are translated like any other note: `maps/en/Softwares.md` is
canonical and `maps/fr/Softwares (fr).md` is its translation. Each hub links **the note in
its own locale, once**:

- the canonical hub (`maps/en/…`) gets the canonical note, `[[llm-d]]`;
- each translated hub (`maps/<locale>/… (<locale>).md`), when it exists, gets that locale's
  note with the bare name as alias, `[[llm-d (fr)|llm-d]]`, in the same position.

Never put several languages of one note in the same hub: a Base already lists every locale
with its `Lang` column, and a hub that grows a link per language stops being readable.
Edit the canonical hub first and its translations after, so a translation is never newer
than its original.

## Reporting

List the canonical path first and each translation under it:

```
3. example.dev   → software-note   knowledge/software/en/Example.md
                                   knowledge/software/fr/Example (fr).md
```
