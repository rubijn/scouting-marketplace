---
name: daily-scouting
description: Turn the link list under the `# Scouting` (or `# Scooting`) and `# Ideas` headings of an Obsidian daily note into properly-filed vault notes — each link fetched, classified, and either routed to `skill-note` or `software-note` or written here as a repo or lecture note (videos, TikTok, YouTube, papers, articles), with the source's figures and key video frames — every note in each chosen language (asked once, default fr + en, filed under `{folder}/{locale}/`), applying any directive written around the link, saving every `TODO:` as a note in `todo/` with status, priority and tags (listed by `Todo.base`), then rewriting the daily lines as wikilinks so a re-run is a no-op. Writes without asking when the intent is obvious. Use this whenever the user points at the daily note or its links as a batch rather than at one named tool — "process my daily links", "scout my daily note", "turn today's links into notes", "do my scouting for 2026-08-11", "empty the scooting section", "file the links I dropped this morning", or a bare date with no other context. For a single tool, app, skill or repo named on its own, use `software-note` or `skill-note` directly; this skill is the batch runner that dispatches into them.
argument-hint: "[YYYY-MM-DD]"
---

# Daily scouting

The daily note is a capture buffer: links get pasted into it during the day with no
metadata and no filing, and the value only materialises when each one becomes a note the
vault can find again. This skill drains that buffer — one link at a time, in document
order — and leaves the daily note holding wikilinks instead of URLs.

Two properties make the run safe to repeat, and both are worth protecting when changing
anything here. **A processed link is a wikilink**, so a second run over the same day
finds nothing left to do. And **a failure is attributable**: links are handled strictly
one at a time, so "the third link fetched a 404" is a sentence this skill can actually
say, rather than a batch that half-succeeded in an order nobody recorded.

Most of the work is *not* done here. Two sibling skills already know how to write their
own kind of note, and dispatching to them beats reimplementing their judgement — see §6.

## 1. Resolve the vault

```bash
VAULT=$("${CLAUDE_PLUGIN_ROOT}/scripts/resolve-vault.sh")
```

Exit `0` and you have it. Exit `2` means nothing is configured — ask the user, never
guess. Exit `3` means the path resolved but nothing is there. The full contract, and what
to do in each case, is in
[`references/vault-resolution.md`](../../references/vault-resolution.md). Never hardcode
a vault path here.

### Languages

Every note this run produces, whoever writes it, exists once per chosen language in a
locale folder: `scouting/<locale>/repos/` for what this skill writes, and
`knowledge/software/<locale>/` or `knowledge/ai/skills/<locale>/` for what the sibling
skills write. Read the chosen locales **before touching any link**, and ask once if none
are stored, so the question comes at the start of the run and not halfway through it.
How to read, ask and persist them, which locale is canonical, how translations are named
and what gets translated are all in
[`references/locales.md`](../../references/locales.md). This skill follows that contract
and does not restate it.

## 2. Find the day's note

The date comes from `$ARGUMENTS` when the invocation carries one, else today:

```bash
DAY="${ARGUMENTS:-$(date +%F)}"
NOTE="$VAULT/daily/${DAY:0:4}/${DAY:5:2}/$DAY.md"        # daily/<YYYY>/<MM>/<YYYY-MM-DD>.md
[ -f "$NOTE" ] || [ ! -f "$VAULT/daily/$DAY.md" ] || NOTE="$VAULT/daily/$DAY.md"   # flat layout
```

Daily notes live in `daily/<YYYY>/<MM>/` (Obsidian's daily-notes format
`YYYY/MM/YYYY-MM-DD`); a vault on the flat `daily/<YYYY-MM-DD>.md` layout keeps
working. `[[YYYY-MM-DD]]` links resolve by name either way, so the `daily:` property does not
change. Accept only `YYYY-MM-DD`. If neither file exists, stop and say which paths you tried —
a daily note that isn't there is usually the user meaning a different day, and inventing
one turns a typo into an empty note nobody files.

## 3. Read the sections

Two top-level sections hold work, matched **case-insensitively**:

| Heading | Spellings accepted | What it holds |
| --- | --- | --- |
| `# Scouting` | `# Scooting` (older days), `# scooting`, `# scouting` | links to file as notes |
| `# Ideas` | `# ideas`, with `## <topic>` subheadings | links the user wants to *do* something with — the directive matters more than the link |

**Never rewrite a heading**: the user's own daily notes are the spec, not spelling, and
correcting `Scooting` would silently orphan every earlier day. A section runs to the next
heading of the same or higher level, or to end of file; a `## <topic>` inside `# Ideas` is
a label for everything under it.

### Blocks

Read the section as **blocks** — a group of lines about one subject — and every line as one
of five kinds (the examples come from one real scouting day, written half in French, half
in English, as daily notes often are):

| Line | Kind | Example |
| --- | --- | --- |
| A URL, bare or behind a `* ` / `- ` bullet | **link** — an item to process | `* https://github.com/Panniantong/agent-reach` |
| A line starting with `TODO:` (any case: `Todo:`, `todo:`) | **todo** — saved as a todo note, §8 | `TODO: installer et tester` |
| A sentence that asks for something or tells you something about the source | **directive** — read and applied, §3.1 | `L'auteur cite 8 plugins sans les nommer, retrouve-les à partir de la vidéo` |
| A short noun phrase, no instruction in it | **label** — the block's subject, a hint | `Agents sociaux`, `OCR`, `Free models` |
| A line starting with `Raindrop :`, written by `raindrop-daily` | **metadata** — type, domain, canonical URL and the Raindrop tags. The tags `#todo` and `#do_poc` ask for a todo note, §8.1; the other tags are hints for the subject tags | `Raindrop : video · tiktok.com · tags : #ai #todo #do_poc` |

Blank lines and the user's other text are left exactly where they are.

A block starts at a label (or at a link with nothing above it) and owns the links that
follow. The daily note is written fast, so blank lines are not reliable separators —
`Bench Claude effort` / link / `Une orga complete entreprise` / link / `TODO:` are two
blocks with no blank line between them. Attach lines by position:

- a **todo** or **directive** line placed **after** links belongs to the block whose links
  are just above it (`TODO: installer et tester` → agent-reach);
- a **directive** placed **before** the links, under the label, applies to every link of
  the block (`L'auteur cite 8 plugins…` → the TikTok below it);
- a short noun phrase **after** links that is followed by more links is the **label of the
  next block**, not a directive (`Une orga complete entreprise`).

**Several links in one block are one subject by default** — `Dreaming : learning when
sleep` with two YouTube videos, `Nvidia free model` with a TikTok and `build.nvidia.com` —
and produce **one** note citing every link (§7). Split them only when the fetched pages
turn out to be unrelated things, or when they route to different writers (a `software-note`
product page and a lecture video about it each get their own note, linked through
`Related`).

**Labels are a hint, not an instruction.** A URL under `repo` may be a skill pack.
Classification comes from the fetched page in §5; the label breaks a tie and names the
note when the source has no title of its own.

### 3.1 Directives

A directive is the user telling you what they want from this link, and **it is applied in
addition to the normal scouting work, not instead of it**: the note still gets written,
filed and translated; the directive shapes what goes into it. Read every directive before
fetching anything, because it can change the route (`Analyser ce design` on a TikTok makes
a design-analysis lecture note, not a summary of the video's topic).

Two kinds, and the difference decides whether you act on it now:

| Directive asks for… | Do | Examples |
| --- | --- | --- |
| **Something the note can hold** — summarise, explain, draw the diagram, find what the author did not give, compare, analyse, extract a reference | **Do it in this run.** Research it and write the result into the note as its own section, headed by what was asked (`## The 13 Instagram skills`, `## Design analysis`). Say in that section what you found and where, and what you could not find | `essaye de les trouver en fonction de la video`; `resume video, get diagram and explain clearly the concept`; `Analyser ce design` |
| **Something outside the vault** — install, test locally, implement, build a demo, write a tutorial, change a skill or a repo | **Do not do it.** Save it as a todo note (§8), even without a `TODO:` prefix, and name it in the report. A scouting run has no side effects outside the vault | `trouver la ref et l'ajouter au skill explain video` → the *find the ref* half goes in the note, the *add it to the skill* half becomes a todo |

A `TODO:` line can be of the first kind too (`Todo: resume video, get diagram…`). Then do
both: write the result into the note **and** save the todo note with `status: done`,
pointing at the section that answers it (§8). The user asked for a findable record of
every TODO, so a TODO the run completed is still recorded, as done.

When a directive is in another language than the canonical note, apply its meaning and
write the result in each locale like the rest of the note. Keep the directive's own words
in the note's source callout, so a reader can see what was asked.

## 4. Dedupe before spending anything

Fetching and researching is the expensive part, so check first — per link, before you
fetch it:

```bash
cd "$VAULT"
grep -rn "<url>" --include="*.md" . | grep -v -e '^./daily/' -e '^./todo/'   # the URL is the strongest signal
```

Skip the link, and say which note already covers it, when either holds:

- **A note already carries this URL** in its `link:` (or `repo:`/`source:`) frontmatter.
  Match the URL before the filename — the vault's filenames are inconsistent while `link`
  is the one property every note agrees on.
- **The daily line is already a wikilink**, which means a previous run finished it. The
  same holds for a `TODO:` line: one that already carries a `[[…]]` link is done.

A link that is already covered still has its block's directives and TODOs: a TODO under a
link filed on an earlier day gets its todo note all the same, with `source:` pointing at
the existing note.

"Already covered" means covered **in every chosen locale**. Each translation carries the
same `link:`, so the search returns one hit per locale folder. A link that has its `en` note
but no `fr` one is not a skip: the missing translation gets written, as
`references/locales.md` describes. For a dispatched kind, dispatch it anyway, because the
sibling skill does that back-fill itself.

**Media follow the same back-fill, and only that.** A covered note whose
`_assets/<collection>/<slug>/media.json` lists a file that is no longer on disk gets that
file back. A covered note with no `media.json` gets no media: existing notes get pictures
only when the user asks, note by note or by folder (`references/media.md`).

A URL that appears only in the body of some unrelated note is not a duplicate; mention it
and carry on. If a note covers the same *project* under a different URL — a docs site
against the repo, `http` against `https`, a `/tree/main/...` path against the repo root —
that is a duplicate. Say so and skip rather than writing a second note on a different
axis of the vault, which is exactly what makes the hub notes unreliable.

## 5. Classify the link

Fetch the thing before deciding what it is. For GitHub, the probe that `skill-note` ships
answers the classification question and the frontmatter question in one call, so use it
rather than improvising `curl | jq`:

```bash
"${CLAUDE_PLUGIN_ROOT}/skills/skill-note/scripts/probe-github.sh" <url>
```

It returns `skill_count`, `manifests`, `description`, `license`, `stars`, `pushed_at`,
`archived` and `topics`, and never exits non-zero — on a bad URL or an exhausted rate
limit it returns `{"error": …}` with `api_remaining`, so read that field before trusting
the rest. For anything that is not a GitHub repo, read the page with `defuddle`, which is
installed and far cheaper than `WebFetch` on marketing-heavy pages:

```bash
defuddle parse "https://example.com/" --md
```

**Videos** carry little text, so get what exists and say what was available:

```bash
curl -s "https://www.youtube.com/oembed?url=<url>&format=json"
defuddle parse "<youtube-url>" --md          # description, chapters, often the transcript
yt-dlp --skip-download --write-auto-subs --sub-langs "en.*,fr.*" -o "$TMP/%(id)s" "<url>"   # if installed
```

TikTok has its own procedure, §5.1. A video with no transcript yields a caption and
hashtags only. Write from what you got, follow the tools, repos or papers the caption
names (that is usually where the substance is), and state in the source callout that the
video itself was not transcribed.

### 5.1 TikTok: fetch once, slowly, to disk

TikTok's edge (Akamai) blacklists an IP that sends a burst of requests. Once, a
run fetched about 60 videos in a row through Chrome and then re-fetched them from seven
parallel subagents, and the user's own browser got *Access Denied* on every TikTok page.
So TikTok is fetched **once per video, by one process, slowly, to disk**, and every later
step reads the files.

**Is `yt-dlp` installed?** Check before fetching any TikTok, as soon as §3 shows the run
has TikTok links:

```bash
command -v yt-dlp
```

- **Installed**: use it, below.
- **Not installed**: ask once, at the start of the run (not halfway through), with
  `AskUserQuestion`: *Install yt-dlp* (`brew install yt-dlp`, recommended) or *Continue
  without it*. Install only on a yes, since it changes the user's machine. Without it, fall
  back to the oEmbed caption (`curl -s "https://www.tiktok.com/oembed?url=<url>"`, which
  often returns no caption), paced the same way: one request at a time, 5 s apart, batches
  of 10. When a directive needs the transcript, open that one video in Chrome, never a loop
  of them.

**Fetch the text with `yt-dlp`**, metadata and subtitles only, never the video:

```bash
TT="$WORK/tiktok"; mkdir -p "$TT"      # $WORK = a scratch dir, never the vault
# batch.txt: up to 10 URLs, minus every id that already has "$TT/<id>.info.json"
yt-dlp --skip-download --write-info-json --write-subs --write-auto-subs \
       --sleep-requests 5 --sleep-interval 5 --max-sleep-interval 10 \
       --abort-on-error -o "$TT/%(id)s.%(ext)s" -a "$TT/batch.txt"
```

- `<id>.info.json` holds `description` (the full caption), `uploader`, `upload_date` and
  `duration`. `<id>.<lang>.vtt` is the transcript. TikTok's subtitles are often machine
  translations (an English video with `fra-FR` subtitles), so names come out mangled:
  resolve them from the caption and from search.
- **Never** `--cookies-from-browser`: it reads every Chrome cookie.
- **Batches of 10 at most.** With more than 10 TikTok links in the daily note, never fetch
  them all at once: fetch a batch of 10, write those notes, then fetch the next batch. Leave
  at least 60 s between two batches.
- **Never fetch a video twice.** A video whose `info.json` is already on disk is not asked
  for again, whether by a re-run, a retry or another step of the run.
- **One process only.** Never fetch TikTok from parallel subagents or from several tools at
  once. When the work is spread over subagents, the coordinator fetches and the subagents
  read `$TT`.
- **Stop at the first refusal.** A `403`, an *Access Denied* page, a captcha or
  `--abort-on-error` firing stops every TikTok request for the rest of the run, Chrome
  included. Finish the other links, leave the TikTok lines of the daily note as they are,
  and report it. Never retry with other headers, another user-agent or another tool: that
  is circumventing the block.

**Then look at the picture.** For a video the note is about, run the frames step of
[`references/media.md`](../../references/media.md#video-frames) after the text steps:
candidate frames from the transcript's cues, the chapters and the held slides, one contact
sheet, the few that show what the note says. TikTok frames are viewed in Chrome and never
saved, and only when a directive needs what is on screen: each one is another request to
TikTok, under the §5.1 pacing. **Describe only what the transcript says or a saved frame shows** — never what the
title suggests.

Then route on what the source actually is:

| Evidence | Route |
| --- | --- |
| `skill_count` ≥ 1, or a `.claude-plugin/` manifest, or an MCP server with no `SKILL.md` | `skill-note` |
| A product homepage, or a repo whose point is a tool you would install and run — an app, a CLI, a SaaS, a model catalog (`build.nvidia.com`) | `software-note` |
| Any other GitHub/GitLab repo — a library, a from-scratch implementation, a reference or teaching repo | write it yourself, §7 — `scouting/<locale>/repos/` |
| A video (TikTok, YouTube, Shorts), an article, a post, a paper (`huggingface.co/papers`, arXiv), a talk | write it yourself, §7 — `scouting/<locale>/lectures/` |

A video or post that **presents** a tool still routes on what the user wants from it: with
`TODO: tester en local` under it, the tool is the subject, so file the tool (follow the
caption to its repo) and keep the video as a second source in the same note. Without a
TODO or directive, the video's own argument is the subject and it is a lecture note.

`skill_count` usually decides the first row on its own. A repo full of agent skills is a
`skill-note` job even when the daily label says `repo` — the skills are the substance and
`skill-note` knows how to tell a pack from a marketplace, which is a judgement not worth
duplicating here.

**The exception is a repo where the skills are exhibits rather than the deliverable.** A
teaching repo can carry a dozen `SKILL.md` files that exist to demonstrate what a skill
looks like, and filing it as a `skill-pack` asserts something its author denies. Two
signals separate the cases, and both come free from work you have already done:

- **The skills are bound to the repo itself** — they hardcode its paths, its sample data,
  its subject matter. `weather-fetcher` writing to `orchestration-workflow/weather.svg` is
  a demo; nobody installs it to fetch weather.
- **The README says so.** `shanraisshan/claude-code-best-practice` opens its *How to Use*
  with "Read this repo as a course, not as a workflow or skill. It's reference material
  first." That is the author settling the question.

When both hold, it is a reference repo — §7 — and the skills belong in the note as worked
examples. When only one holds, or the README is silent and the skills look generally
useful, keep the first row, and say in the report which reading you rejected.

The second and third rows are the pair that needs thought. Ask what the reader would do
with it: *install this and use it* is `software-note`, which will go and check whether it
is installed on this machine and what licence it ships under. *Read this and learn from
it* is a repo note. The block's TODO usually settles it — `tester en local`,
`installer` mean *install and use*.

**Decide; do not ask.** A GitHub repo, an article, a video, a paper, a product page: the
route follows from the table, and a wrong folder is a cheap `mv` later while a question
per link turns a 15-link morning into an interview. Pick the best reading, write the
note, and name the call in the report. Ask only when you **doubt what the user wants to
do with the source** — §12.

## 6. Dispatch — and then let go

Invoke the sibling skill with the URL, through the `Skill` tool:

```
Skill(skill: "scouting:skill-note",    args: "--batch <url>")
Skill(skill: "scouting:software-note", args: "--batch <url>")
```

Both read the same locales from `references/locales.md` and write the canonical note plus
its translations. **`--batch` tells them not to stop on a draft review**: they write
directly and return their *Could not confirm* and *heads up* lines, which you carry into
the report (§13). The user asked for scouting runs that do not stop to confirm each note.

Pass the block's directives along with the URL when they shape the note
(`--batch <url> — directive: <text>`), so the sibling writes the section they ask for. If
it does not, add that section yourself with `Edit` once it returns.

**A dispatched link is done when that skill returns.** Where it filed the note, what it
named the file, which folder and which hub it linked — all of that is the sibling skill's
contract with the vault, and second-guessing it is how two components start disagreeing
about the same folder. Take the path from its own final report; if it did not name one,
find it with the §4 URL search, which now matches the note it just wrote.

Five things do remain yours after a dispatch. The **review flag** of §7 goes on every note
the sibling wrote in this run, canonical and translations: add `reviewed: false` with
`Edit` when it is missing, and never touch a `reviewed:` already there. The **mermaid rule** in §7 applies to every
note this run produces, so if the source describes a workflow, pipeline or architecture
and the written note has no diagram, add one with `Edit`. **Pros and cons** and **Devil's
advocate** (§7) are yours too: add both with `Edit`, in the canonical note and each
translation, just before the sibling's last section (`# Related`), at its heading level. The **media** of
`references/media.md` too: when the sibling returned a note without pictures, add the
source images (and a drawn SVG when that file's criteria call for one) into
`_assets/software/<slug>/` or `_assets/skills/<slug>/`, embedded with `Edit` in the
canonical note and each translation; frames do not apply to a dispatched note. And the
**review** in §10 runs
over the file on disk regardless of who wrote it — with placement treated as settled: a
placement doubt goes in the final report for the user to decide, not into a `mv`.

## 7. Repo and lecture notes you write yourself

Repos go in `scouting/<locale>/repos/<Name>.md`; videos, articles, posts and papers in
`scouting/<locale>/lectures/<Title>.md` — one file per locale chosen in §1. Scouted
material lives under `scouting/<locale>/` — `lectures/` for articles, `courses/` for
structured material — and the starter `Learning.base` classifies anything under
`scouting/` that is neither as kind `repo`, which is precisely this. Name the file
the way the project names itself (`kimi-k3-in-c.md` keeps the slug; a project with a
real display name gets it).

### One note per locale

Write the canonical note first (`scouting/en/repos/AirLLM.md`), then one translation per
other locale (`scouting/fr/repos/AirLLM (fr).md`), exactly as
[`references/locales.md`](../../references/locales.md) lays out: what gets translated,
the two frontmatter keys a translation adds, and where its wikilinks point.

The note has to be worth more than the URL it replaces. Frontmatter first, in this order:

| Key | How to fill it |
| --- | --- |
| `categories` | `- "[[Learning]]"`, quoted exactly as `_templates/learning template.md` writes it |
| `tags` | see below |
| `link` | the repo URL. Load-bearing: it is what §4 matches on the next run |
| `author` | the GitHub/GitLab owner as the project spells it |
| `language` | the dominant language, from the repo — not a guess from the topics |
| `license` | the SPDX id from the probe, which reads GitHub's own `LICENSE` detection. Blank when there is none — an unlicensed repo is a fact worth seeing |
| `stars` | the star count from the probe |
| `last_activity` | the date of the last commit, `YYYY-MM-DD`, from the probe's `pushed_at`. The starter `Learning.base` shows this property; reusing it means the note sorts alongside everything else |
| `activity` | `active` · `dormant` · `dead`, judged from `last_activity` — see below |
| `latest_release` | only if the project tags releases |
| `created_at` | today's date from `date +%F`. `{{date}}` only expands inside Obsidian's Templates plugin, so a file write must substitute it — a literal `{{date}}` left in frontmatter is a broken note |
| `rating` | `3`, always, on a new note: the user's interest from 1 to 5 stars. Not `stars`, which is the repository's star count |
| `reviewed` | `false`, always. A checkbox property: the user ticks it once they have read the note |

**`reviewed` and `rating` belong to the user.** Every note a run produces carries
`reviewed: false`, whoever wrote it (§6), in every locale, because a translation copies the
frontmatter unchanged; every note under `scouting/` also carries `rating: 3`. The vault's
`Reading list.base` lists the notes of the reading locale (§11) that still have
`reviewed: false`, and `Scouting ranking.base` sorts on `rating`. Only the user changes
them afterwards: a re-run, a back-filled translation or a media back-fill never writes
`reviewed` or `rating` on a note that already has it.

**`activity` is a judgement, and `last_activity` is the evidence for it.** Ship both:
the verdict is what a reader wants and the date is what lets them check it a year later.
Use fixed thresholds, so the word means the same thing in every note:

| `activity` | When |
| --- | --- |
| `active` | last commit under 90 days ago |
| `dormant` | 90 days to 2 years |
| `dead` | over 2 years, or `archived: true` on the repo |

`stars` and `last_activity` are the one place this skill knowingly departs from
`skill-note`, which keeps both out of frontmatter because they are true the day they are
written and quietly wrong later. That objection is real — `created_at` sits next to them
so a reader can see how stale the numbers are, and a scouting note's whole job is to
record what the project looked like when it crossed your desk.

Everything you write comes from something you read. The vault is git-tracked, so a blank
field is a note saying "nobody checked", while a guessed one reads as fact and never gets
checked again.

### Tags

Lowercase, hierarchical, unquoted, no `#`. In this order:

1. `article` — always. `Learning.base` filters on `learning` OR `tutorial` OR `article`,
   and `article` is what scouting notes use.
2. Exactly one from the type axis, by what the repo *is*: `type/library` ·
   `type/cli` · `type/tooling` · `type/infra` · `type/frontend` · `type/docs`. Reuse
   these; don't mint one for a single note.
3. Subject tags the vault already uses — `ai/llm`, `ai/inference`, `lang/python`,
   `hardware`. Check before inventing a level:

   ```bash
   grep -rh '^  - ai/' --include="*.md" . | sort -u
   ```

4. A domain tag only if the repo belongs to one place — one of the tags listed in
   `SCOUTING_DOMAIN_TAGS` (`references/vault-layout.md` § Domain tags). A general-purpose
   repo gets none, and so does every note when that list is empty.

### Body

```markdown
> [!abstract]
> What the repo is, in one or two sentences, and why it is worth a note here.

## What it does

The factual summary: what it builds, what it runs on, what is actually in the tree.

## Why it matters

The goal the author set, and what having read it gains *you* — the technique that
transfers, the constraint it proves, the thing it makes cheap. This is the section the
note exists for.

## How it works

A ```mermaid diagram whenever the source describes a workflow, pipeline or architecture.

## Pros and cons

**Pros** — what speaks for it, from the source and the checks.

**Cons** — what it costs, lacks or leaves out.

## Devil's advocate

One paragraph, written by you: the strongest case against the source, or against using it.

## Links

- Repo — https://github.com/owner/repo
- Article — …

## Related

[[Some Note]] · [[Learning]]
```

### Pros and cons, and the devil's advocate

**Every note of the run carries both sections**, in this order, just before the links: the
repo and lecture notes written here, and the notes a sibling skill wrote (§6). Todo notes do
not. They are translated like the rest (`## Pour et contre`, `## Avocat du diable` in `fr`).

- **Pros and cons** weighs the subject: the tool, the method or the argument, not the video
  or page that presents it. Two to four short points a side, each traceable to something the
  note already states or cites: a licence, a price, a measured result, a missing test. No
  filler to balance the two sides; when a side is thin, say so.
- **Devil's advocate** is your own reasoning, not a summary of the cons. In one paragraph,
  argue as well as you can against the note's main conclusion: the assumption it rests on, who
  gains from the claim, the simpler thing that would do the job, what would make it wrong. End
  with the fact or test that would settle it. When the note is already critical, argue the
  other way and defend the source.
- Open that paragraph with a marker that it is your opinion (`*Claude's view, not the
  source's.*`), so no reader or later article quotes it as a fact from the source. Invent no
  figure, quote or event to make the case; a fact you need and did not read gets checked or
  left out.

### Pictures

The note carries the source's own pictures and, for a video, its key frames, under the
contract in [`references/media.md`](../../references/media.md) — where files go, the
contact sheet you pick from, the caps, the caption under every embed, what a translation
embeds, and when a drawn SVG replaces the mermaid block. Read it the first time a note in
the run gets media, not before. Each picture goes **in the section whose claim it
supports**, usually *What it does* or *How it works*; one that supports no sentence is not
kept. A note with `sensitivity: restricted` gets none (`references/vault-layout.md`).

**The mermaid rule is not decoration.** When a source describes a pipeline, a flow, or an
architecture, prose forces the reader to rebuild the shape in their head — a diagram
hands it over directly, and it is the part of a scouted repo you actually come back for.
Draw the mechanism the source describes, not a generic box-and-arrow of the repo layout:
if the diagram would still be true of a different project, it is not carrying anything.

### Lecture notes

A lecture note uses the same frontmatter minus the repo-only keys (`language`, `license`,
`stars`, `last_activity`, `activity`, `latest_release`), plus `source:` (the URL you were
given), `published_at:` when the page dates itself, and `summary:`. The title is the source's own when it has a real one, else the block label
made into a title. The body opens with a `> [!info] Source` callout saying what was
actually read — caption only, transcript, paper abstract — quoting the directive
verbatim when there was one, and ending with the `Media:` line of `references/media.md`
when pictures were copied (or `frames viewed in Chrome, not saved` for a TikTok), then follows the repo body below with *What it says* in
place of *What it does*.

**A block with several links** cites each one in `## Links` and in the source callout.
`link:` holds the main one (the repo or product the block is about, else the first URL),
and `sources:` lists all of them, so §4 finds the note from any of its URLs on a re-run.

**A directive's result is a section of its own** (§3.1), placed after *Why it matters*,
headed by what was asked. Write what you found and how you found it; for a "find what the
author did not give" directive, a partial list with each item's evidence beats a complete
list made up to match the number the author quoted.

Leave a heading empty rather than filling it with generic prose. `Related` is wikilinks
separated by ` · `; search the vault before writing it, because a scouted repo very often
has a lecture note already sitting in `scouting/<locale>/lectures/` about the same thing, and
linking the two is most of the value of filing it at all.

**Dispatched notes are multilingual too, but not your job.** `skill-note` and
`software-note` read the same locales and write their own translations into
`knowledge/<…>/<locale>/`. Don't translate a dispatched note yourself; if a translation
is missing when the sibling returns, report it.

## 8. Save every TODO as a todo note

The user wants to find their TODOs again across days, so each one becomes **one note in
`$VAULT/todo/`**, and `_bases/Todo.base` lists them (views *Open*, *By status*, *By
priority*, *Done*; embed it in a `maps/<locale>/Todo.md` hub if you keep one). One note per TODO, because a Base lists
files: a TODO kept as a checkbox inside a scouting note has no `status` or `priority` a
view can sort on.

What becomes a todo note:

- every `TODO:` line, in any case (`Todo:`, `todo:`);
- every directive of the *outside the vault* kind (§3.1), even without the prefix;
- every block whose `Raindrop :` line carries the tag `#todo` or `#do_poc` (§8.1).

Write it after the block's scouting note exists, so `source:` can link it. Follow
`_templates/todo template.md`. **Todo notes are not translated**: they are the user's own
working list, written in the language the TODO was written in, tagged `locale/<that>`.

**Filename**: `todo/<Subject> - <TODO text>.md`, where `<Subject>` is the scouting note's
filename and the TODO text is shortened to a few words, with `/ \ : * ? " < > | # ^ [ ]`
removed — `todo/agent-reach - installer et tester.md`. If it exists, the TODO is already
saved: don't write a second one.

| Key | How to fill it |
| --- | --- |
| `categories` | `- "[[Todo]]"` |
| `tags` | `todo`; one action tag (below); the subject tags of the scouting note (`ai/agents`, `ai/llm`, …), no `article`/`type/*`; `locale/<lang>` |
| `status` | `todo`. `done` when this run completed it (§3.1), with `done_at:` today. Never `doing` — only the user starts a task |
| `priority` | `high` · `medium` · `low`, by the rule below |
| `rating` | `3` on a new todo: the user's interest from 1 to 5 stars, which `Todo.base` sorts on first. Never overwrite one already there |
| `action` | the TODO text verbatim, quoted |
| `source` | `"[[<scouting note>]]"`, the canonical note |
| `link` | the main URL of the block, so the URL search in §4 finds the todo too |
| `group` | blank; § 8.2 fills it when the todo joins an open group |
| `daily` | `"[[<YYYY-MM-DD>]]"`, the daily note it came from |
| `created_at` | the daily note's date, not today: that is when the user wrote it |
| `done_at` | blank unless `status: done` |
| `sensitivity` | only when the vault uses the `sensitivity` convention (`references/vault-layout.md`): `internal`, or the scouting note's level if stricter; else leave the key out |
| `summary` | one sentence: what to do, on what |

**Action tag** — one, from the TODO's verb:

| Tag | When the TODO says… |
| --- | --- |
| `todo/test` | installer, tester, essayer, try, install, test, bench |
| `todo/build` | implémenter, faire une démo, build, implement, prototype, faire un tutorial |
| `todo/research` | résumer, analyser, trouver, comparer, summarise, find, explain |
| `todo/write` | rédiger, documenter, write, document |
| `todo/integrate` | ajouter à un skill / un repo / la stack, intégrer, add to |

An action tag set by §8.1 (`todo/test` for a use case, `todo/build` for a POC) is not
re-derived from a verb.

**Priority** — decide, don't ask; the user changes it in the Base in one click:

- `high` — the TODO says so (`urgent`, `asap`, `important`, `!`), or the subject carries
  one of the user's domain tags (`SCOUTING_DOMAIN_TAGS`), i.e. their own work;
- `low` — the TODO sits in `# Ideas`, or hedges (`un jour`, `peut-être`, `maybe`, `si le temps`);
- `medium` — everything else.

**Body** — the template's sections, filled from what you just read, so the note is useful
on its own (400 bytes at least, § 9):

```markdown
> [!todo]
> installer et tester — [[agent-reach]]

## Context

Agent Reach gives an agent read access to social networks (…one or two sentences from the
scouting note…). Written under *Agents sociaux* in [[2026-03-14]].

## Steps

- [ ] Clone https://github.com/Panniantong/agent-reach and follow its install section
- [ ] Run it against one account and check what it returns

## Done when

It has run once locally and the result is noted in the Log.

## Log
```

Steps come from the source (its install section, its quick start), not from general
knowledge; when the source gives none, write one step that restates the TODO. For a TODO
the run completed, *Steps* is a single checked box pointing at the section that answers
it: `- [x] Done in [[Dreaming#Summary]]`.

### 8.1 Todos asked by a Raindrop tag: `#todo` and `#do_poc`

A link saved in Raindrop cannot carry a `TODO:` line, so the user tags it instead, and
`raindrop-daily` copies the tags to the block's `Raindrop :` line. Match the two tags without
case (`#TODO`, `#Do_Poc`). They say how far the user wants to go with the subject:

| Tags on the `Raindrop :` line | The user wants… | Todo note | The body adds |
| --- | --- | --- | --- |
| `#todo`, without `#do_poc` | to try the subject once | `todo/<Subject> - use case to test.md`, tag `todo/test`, `action: "#todo"` | `## Use case to test` |
| `#todo` and `#do_poc` (or `#do_poc` alone) | a proof of concept on the subject | `todo/<Subject> - POC.md`, tag `todo/build`, `action: "#todo #do_poc"` | `## POC spec` |

The suffix of the filename and the body are written in the reading locale, like every todo
note (`… - cas d'usage à tester.md` for `fr`). One todo note per block, never one per tag.

**`## Use case to test`** proposes **one** concrete use case, not a list: something the user
could do with the subject in an hour or two. Take it from the source (its own example, its
quick start), and place it in the user's work when `SCOUTING_DOMAIN_TAGS` or the block's
label and directives say what that work is. Write:

- the use case in one sentence: who does what with it, on which input;
- why this one: what it would show that reading the note does not;
- what to look at when it runs: the result that says "worth going further" or "drop it".

*Steps* are the few steps of that test, and *Done when* is the observation above, noted in
the Log.

**`## POC spec`** is a minimal specification, one line or two per item, so the user can start
without writing anything first:

| Item | Content |
| --- | --- |
| Goal | the question the POC answers, as one sentence that can turn out true or false |
| Scope | what is built, and what is left out on purpose |
| Inputs | data, accounts, machines and tools needed; what the user already has when the vault says so |
| Steps | 3 to 6 steps, from the source's own procedure |
| Success criterion | one measurable or observable result |
| Timebox | a size, not a date: half a day, one day, two days |
| Risks and prerequisites | cost, licence or terms of use, platform limits, data that must not leave |

*Steps* of the todo repeat the steps of the spec as checkboxes, and *Done when* is the
success criterion.

Both sections are **proposals**. Draw every fact from the scouting note and its sources, and
say so where the proposal rests on your own reading. When the source cannot be tried as it
describes itself (not available in the user's country, a platform the user does not have, a
use the provider's terms forbid), say it in the first line of the section and propose the
nearest variant that can be done; never spec a POC that breaks terms of use or a licence.

**When the block also has a `TODO:` line or an *outside the vault* directive**, the user has
already said what to do, so that line is the todo and its words are the `action:`:

- with `#todo` only, write no second note; add `## Use case to test` to that todo note when
  its words do not already name a use case;
- with `#do_poc`, write the POC todo as well, unless the line already asks for a POC, a demo
  or a prototype; then add `## POC spec` to that one.

**A block already filed on an earlier run** (its link line is a wikilink) still gets its tag
todo on the next run when the todo note does not exist yet, exactly as a `TODO:` line under an
already filed link does (§4).

### 8.2 Join an open group, and say when a review is due

`todo-review` gathers the todos that ask the same question under a **group** todo
(`references/vault-layout.md` § Groups of todos). A new todo that asks the question of an open
group joins it, so the list does not fill up again. Do this **once, at the end of the run**, when
every todo note exists; when the work is spread over subagents, the coordinator does it.

```bash
S="${CLAUDE_PLUGIN_ROOT}/skills/todo-review/scripts/todo_review.py"
python3 -I "$S" groups --vault "$VAULT"       # the open groups, their question, and the review line
python3 -I "$S" attach --vault "$VAULT" --todo "<todo note>" --group "<group note>" \
       --why "<what sets this candidate apart, one sentence>"
```

Look only at the todos **written in this run** that are still `status: todo`, never at a
`todo/write` one. A todo from an earlier run that has no group stays so: the user may have taken it
out. For each one:

1. Compare it with the questions `groups` prints. The test: *would the answer to that question make
   this todo pointless?* A shared tag or a shared tool is not enough.
2. When it seems to, **open the group note** and read its question, its candidates and its common
   test. The todo must be able to go through that same test.
3. Run `attach`. It fills `group:`, adds the candidate at the end of the table, or completes its row
   when it was listed without a todo, and adds a line to both Logs. `--why` is in the language of
   the group note. The candidate is the todo's `source`; pass `--candidate` when it is something else.

In doubt, leave the todo out of the group and name the likeness in the report (§13). Never mix the
user's own work (`SCOUTING_DOMAIN_TAGS`) with personal todos. When `attach` refuses (six members
already, a group under another state), report the reason and do not edit the notes by hand to get
past it. Creating a group, closing a duplicate and changing a priority stay with `todo-review`.

When the first line of `groups` says **a review is due**, repeat it in the report with the command
`/scouting:todo-review`. Do not run it.

Skip this whole step when `_templates/todo template.md` has no `group` property: the vault was set up
before groups existed.

## 9. Base membership

Obsidian Bases are filter-driven: a note joins a Base by carrying frontmatter the filter
matches, never by editing the `.base` file. **Read the candidate file in `$VAULT/_bases/`
and check the filter before claiming the note joins it** — the filters are the vault's
real contract and a note written against a remembered one is silently invisible.

| Base | Filter, as of writing | What earns it |
| --- | --- | --- |
| `Learning.base` | tag `learning` **or** `tutorial` **or** `article` | a repo note from §7 |
| `Skills.base` | tag `ai/skills` | `skill-note` supplies it |
| `Todo.base` | tag `todo` **and** folder `todo/` | a todo note from §8 |
| `Reading list.base` | tag `locale/<reading locale>` **and** `reviewed == false` | every note of the run, through `reviewed: false` (§7) |
| `Scouting ranking.base` | folder `scouting/` **and** tag `locale/<reading locale>` | a repo or lecture note from §7, ranked by `rating` |
| any Base of the user's own | read its filter | only what its filter matches. A repo the user actually clones and runs belongs wherever the vault keeps its projects, not `scouting/` |

Every note you write carries **tags**, **`categories`**, and is **400 bytes or more**. A
note missing one of those is the drift an inbox view (a Base listing untagged,
uncategorised or tiny notes) exists to catch: not a filing question, a bug in the run —
check it before reporting the link done.

Software notes are the exception that proves the rule: there is no `Softwares.base`, they
carry `categories: [[Softwares]]` and land in the `maps/<locale>/Softwares` hubs instead. That is
`software-note`'s contract and it is fine. If a note you write yourself fits no existing
Base, stop and ask — §12.

## 10. Review each note before moving on

Fresh eyes catch what a writer cannot. After a note exists on disk, spawn a subagent to
read **the file, not your summary of it**, and report back:

> Read `<vault>/<path>` and the source at `<url>`. Report whether the note is
> **accurate** (every claim traceable to the source), **complete** (a reader learns what
> the project is, what it is for, and why it matters), **correctly placed** (the folder
> matches `references/vault-layout.md`), and **correctly tagged**
> (the tags exist elsewhere in the vault; the frontmatter satisfies the Base it claims).
> Check that the pros and cons trace to the note or its source, and that the devil's advocate
> paragraph is marked as an opinion and states no unsourced fact.
> If it embeds pictures, check that every embed resolves to a file under `_assets/`, every
> caption names its source, every picture supports a sentence of the note, and the
> translations embed the same files. Quote what is wrong. Do not edit the file.

Apply what is substantive — a wrong fact, a missing field you could have sourced, a tag
that exists nowhere else, a diagram that contradicts the source. Ignore what is cosmetic:
wording preferences, heading order, whether a sentence could be tighter. A vault is
inconsistent because it is hand-built, and restyling toward a reviewer's taste is how a
scouting run turns into a diff nobody asked for.

Re-review after editing, and **cap at two rounds**. A note still contested after three
is a disagreement, not a defect: leave the file as it stands and carry the open point to
the final report. Never let one link's review block the rest of the list.

## 11. Rewrite the daily lines

Only once the note exists, replace its link line in the daily note. **Keep the bullet the
user typed** (`* ` or `- `, or none):

```diff
-* https://github.com/owner/repo
+* [[Repo Name]]
```

Use `Edit` with the URL as the match, so nothing else can move. The wikilink text is
the note's **filename without `.md`**, because that is what Obsidian resolves; if the
display name differs, `[[file-name|Display Name]]` keeps the link live.

A note written in several locales, by this skill or a sibling, gets the link of the
**reading locale first**, titled with the note's name, then every other locale after
` - `, labelled by its code. The reading locale is the **first** code of
`SCOUTING_LOCALES` (`fr` for `fr,en`); it is not the canonical locale
(`references/locales.md`). The user reads the daily note in their own language:

```diff
-* https://github.com/lyogavin/airllm
+* [[AirLLM (fr)|AirLLM]] - [[AirLLM|en]]
```

When the reading locale is the canonical one (`en,fr`, or a note sourced in French whose
canonical is `fr`), the bare name comes first: `[[AirLLM]] - [[AirLLM (fr)|fr]]`.

**A block with several links filed as one note** (§3): the first link line becomes the
wikilink, and each other link line becomes `* [[Note (fr)|Note]] (source 2)`, `(source 3)`,
pointing at the reading-locale note — so every line the user wrote is still there, and a
re-run sees no bare URL left.

**A TODO line** gets its todo note linked, keeping the prefix and the user's words:

```diff
-TODO: installer et tester
+TODO: [[agent-reach - installer et tester|installer et tester]]
```

**A todo asked by a Raindrop tag** (§8.1) has no line of its own, so the link is appended
at the end of the block's `Raindrop :` line, which is otherwise left as written:

```diff
-Raindrop : video · tiktok.com · tags : #ai #todo #do_poc
+Raindrop : video · tiktok.com · tags : #ai #todo #do_poc → [[agent-reach - POC|todo]]
```

A `Raindrop :` line that already ends with a todo link is done.

A directive that became a todo note without a `TODO:` prefix gets the link appended at
the end of its line — ` → [[<todo note>|todo]]` — and is otherwise left as written.

These are the only edits this skill is permitted to make to the daily note. Labels,
directives, blank lines, ordering, the headings, anything outside the two sections — all
untouched. That restraint is what makes the rewrite safe to run unattended: the file is
the user's own capture buffer, and the lines you replace are the ones you can prove
you finished.

## 12. Stop and ask — only when the intent is in doubt

**Do not ask whether to create a note.** A link in the scouting section is a request to
file it, and the routing table (§5) answers where. A GitHub repo, an article, a video, a
paper, a product page: write the note straight away. The same goes for the sibling
skills' draft review (`--batch`, §6), for priority and tags on todo notes, and for which
of two defensible folders a note lands in — decide, and name the call in the report.

Ask only when you **doubt what the user wants to do with the source**, because then the
note you would write could be the wrong note entirely:

- a link with no label, no directive and no TODO whose page supports two very different
  notes (a tool to install *or* an essay to learn from, with nothing to tip it);
- a directive you cannot read one way — it names something that is not in the source,
  or two directives on one block contradict;
- a URL that is unreachable, so there is nothing to decide on: say what you fetched.

Two scaffolding cases are the user's too, because they change the vault's shape rather
than add a note: **a new template** (propose the shape, don't create it) and **a new
Base** (propose the filter, don't create it).

In every case, finish everything else first and ask at the end, all questions in one
`AskUserQuestion` call, rather than stalling the run on the first one.

## 13. Report

One block, in document order, so the user can see what happened to each line, then the
todo notes:

```
2026-03-14 — 17 links in 14 blocks — locales fr,en — media 3.1 MB

1. github.com/Panniantong/agent-reach → skill-note    knowledge/ai/skills/en/Agent Reach.md
                                                       knowledge/ai/skills/fr/Agent Reach (fr).md
2. tiktok.com/@some_creator/…         → lecture        scouting/en/lectures/8 Instagram Plugins.md
     directive: "retrouve-les" → 6 of 8 found, section "The 8 plugins"
3. youtube.com/watch?v=abcd… (+1)     → lecture        scouting/en/lectures/Dreaming - Learning While Asleep.md
     media: 4 frames, 1 diagram — 0.5 MB
   daily/2026/03/2026-03-14.md: 17 link lines and 6 TODO lines rewritten

TODOs → todo/   (Todo.base)
  agent-reach - installer et tester           todo   medium  todo/test
  Dreaming - resume video, diagram            done   medium  todo/research   (done in this run)
  Video style - ajouter au skill explain video todo  low     todo/integrate  (from a directive)
  agent-reach - POC                           todo   medium  todo/build      (from #todo #do_poc)
Joined a group:  agent-reach - installer et tester → Agents sociaux - groupe (3/6)
Review due:      31 open todos written since 2026-02-20 — /scouting:todo-review

Calls made:  agent-reach — skill-note, not software-note (2 SKILL.md in the tree)
Left blank:  repo-b — license, no LICENSE file in the tree
Heads up:    TikTok 7704042… — caption only, video not transcribed
Media skipped: repo-b — no frames, yt-dlp not installed (brew install yt-dlp)
Still open:  repo-b — reviewer wants the diagram split in two; left as written (3 rounds)
```

Leave out the *Joined a group* and *Review due* lines when there is nothing to say (§8.2).

Report the fields you left blank, what media were copied and what was skipped and why, the routing calls you made without asking, and anything
the user should decide — a stale link, a duplicate elsewhere in the vault, a licence that
changed. Don't act on them: a scouting run should not have side effects the user did not
ask for.
