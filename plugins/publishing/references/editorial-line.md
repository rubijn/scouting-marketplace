# Editorial line of an article

The default rules for every article the `article` skill writes. A project can replace this file
with its own (`articles.editorial_line` in `.scouting/site.json`); the skill then applies that one.

Each rule ends with how to check it. They apply one by one; none is a matter of taste.

## Why a derived article

A personal note is a full synthesis, written for its owner, with their opinions and their
context. Published as is, it keeps the biases of a personal synthesis: the author's setup as the
frame of reading, a personal ranking presented as the conclusion, a single source taken at face
value, sometimes the very company the claim is about. Rewriting the note for the public would
impoverish it.

So an article is a **separate text, derived from the note**, written for the reader. The note
stays intact and remains the source of the facts; the article is the source of the published
text.

## 1. Derived article

```
reading and watching → full note in the vault (the owner's synthesis, left UNTOUCHED)
                         └─► simplified article, a separate text derived from the note ─► site
```

- The article lives in the site's repository, one file per language (`articles.dir` and
  `articles.file` of the site contract). Its frontmatter carries at least `based_on` (the source
  note's name), `title`, `summary`, `level`, `sources`.
- The site's list file publishes it with one item. A note marked as not public never serves as
  a base, even rephrased.
- The vault is read-only for publishing: no step modifies the note.
- The article takes its substance **from the note's sources**, not from the owner's opinion of
  them. Whatever does not serve the reader is cut, even when it is true.

**Check:** the article exists in every site language with `based_on`, `title`, `summary`,
`level`, `sources`; the vault has no change after publishing; the site's check command passes.

## 2. Progressive

`level` says how far the article climbs:

| Level | Intended reader |
|---|---|
| 101 | everyone, no prerequisite |
| 201 | uses AI tools day to day |
| 301 | technical or academic: code, infrastructure, research papers |

A site on another field redefines the three readers in its list file's header; the principle
stays: one text, three depths.

**Check:** `level` is 101, 201 or 301; no section goes beyond it.

## 3. Structure

"The essentials in two minutes, the rest for whoever wants more."

- At the top, **the essentials in about 150 words**, readable by a 101 reader whatever the
  article's level: what it is about, why it matters now, what to remember.
- Then sections that **climb**, up to the announced `level`.
- Target length: **1,200 to 1,800 words** per language.

**Check:** the first block has 120 to 180 words and no unexplained technical term; the total is
between 1,200 and 1,800 words (body words, without frontmatter, code blocks and lone punctuation
such as table pipes).

## 4. Neutrality

- The body is neutral; every fact has its source.
- An opinion is attributed to whoever holds it ("according to X", "for Y"), never presented as a
  fact.
- Instead of a personal ranking: a **choice guide** ("if your situation is X → Y").

**Check:** no first-person singular in the body; no superlative ("the best", "to avoid") without
attribution; no personal ranking section; sorting facts from opinions finds no unattributed
opinion.

## 5. "My take"

- An **optional** box at the end of the article, in the first person, **3 to 5 lines**, with its
  limit ("read, not tested"). It comes right before the Claude line (rule 8) when that line is
  present: only that line follows it.
- Absent when the owner has no real opinion: it is never written to fill space.
- "We" stays allowed in the body for a calculation or a manipulation done for the article.

**Check:** at most one box, placed last (only the Claude line may follow), 3 to 5 lines, with an
explicit limit; its content comes from an opinion the owner expressed (in the note or in the
conversation), not from a deduction.

## 6. A simple example

A concrete example comes as early as possible, in the essentials or the first section. An invented
example is allowed if it is **announced as an illustration**, with no real number or real name.

**Check:** an example appears in the first two sections; if invented, it is announced ("imagine",
"suppose") and holds no real name or number.

## 7. Unverified claim

A claim nobody has yet checked independently is presented **as announced**: who makes it, and
where independent checking stands ("announced by X; not yet checked by third parties as of
12 November 2026").

**Check:** every important unverified claim names its author and the state of checking, with a
date.

## 8. Interested source

- A source from the company concerned (press release, blog, paper by its teams) is **never
  alone** behind an important claim. Independent checks are cited first; when there are none,
  rule 7 applies.
- When the article is about Claude or Anthropic, a closing line says so: "Written with the help of
  Claude." / « Article rédigé avec l'aide de Claude. »

**Check:** in `sources`, every important claim has at least one independent source, or is worded
per rule 7; the Claude line is present when the article is about Claude or Anthropic.

## 9. Writing

`references/writing.md` applies in full: plain reading (short sentences, a technical word
explained at its first use, explicit headings, essentials first), cutting the machinery, the
publishing rule, each language written rather than translated, French typography, one humanizer
pass on every text.

**Check:** a reread against `writing.md` passes.

## 10. Tools and their place

| Step | Skill (when installed) | Role |
|---|---|---|
| Read the sources | `obsidian:defuddle`, else WebFetch | read each source the note cites, not only the note |
| Check before writing | `journalism-core:source-verification` | who speaks, with what interest, what independent coverage (rules 7 and 8) |
| Write | `article` + `references/writing.md` | produce the article per this line |
| Humanize | `humanizer` (EN), `humaniseur-fr` (FR) | one pass per text: body, titles, summaries, captions |
| Check before publishing | `claude-blog:blog-factcheck` | every numbered or important claim found in its source; report only |

A missing skill is skipped and said in the report; its check is then done by reading.

**Check:** no claim reported "not found" by the fact-check is left unhandled.

## The publishing rule

Everything published is read by the general public, who know nothing of the owner's notes.

- No reference to the vault or its machinery: "this vault", "the note says", the vault's name, its
  indexes, its sensitivity levels, daily notes, "filed as its own note".
- Personal context stays generic: "a setup like mine", "an existing Obsidian vault", "sensitive
  work notes", never an employer's name, its customers, products or internal systems.
- A generic "Obsidian vault" (the product concept) is fine.
- Fix the source, not the output: the article file is the source of the published text; never edit
  a generated file, never edit a note to publish it.
- When a passage cannot be made generic without losing its meaning, or when you are unsure it may
  be shown publicly: stop and ask the owner. Do not guess.
