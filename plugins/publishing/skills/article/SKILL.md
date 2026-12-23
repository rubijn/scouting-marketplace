---
name: article
description: Turn one Obsidian vault note into a site article in every language of the site (English and French by default) — writes a new, neutral popular-science text derived from the note and its sources (the note is never edited), following the editorial line (two-minute summary first, sections that climb to the article's level 101/201/301, a simple example, a choice guide instead of a ranking, claims attributed and checked), verifies the sources, humanizes each language, adds the item to the site's list file, then runs the site's check and build commands from .scouting/site.json, fact-checks and rereads. Optionally drafts the social hooks and a LinkedIn post. Use it whenever the user wants to publish a note as an article — "turn this note into an article", "publish {note} on the blog", "write today's article from {note}", "fais un article de cette note", "publie cette note sur le site". With no note named ("pick a note for an article"), lets the user browse the vault or type a path. Never deploys, never posts.
argument-hint: "[note name | note path] (empty: pick interactively)"
allowed-tools: ["Read", "Grep", "Glob", "Write", "Edit", "AskUserQuestion", "WebFetch", "Skill(humanizer)", "Skill(humaniseur-fr)", "Skill(journalism-core:source-verification)", "Skill(claude-blog:blog-factcheck)", "Skill(obsidian:defuddle)", "Skill(vertical-video:video-script)", "Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/resolve-vault.sh:*)", "Bash(python3 ${CLAUDE_PLUGIN_ROOT}/skills/article/scripts/pick-note.py:*)"]
---

Publish an article derived from the note `$ARGUMENTS` (or, when empty, the note the user picks —
step 0) in every language of the site. The reader is the general public: smart, curious, not a
specialist, and unaware that the text started life as a personal note.

The note is the source of the **facts**; the article is a **new text** written for the reader.
The vault is read-only: never edit a note to publish it.

Read first, every time:
- the **site contract**, `.scouting/site.json` at the root of the site's repository (the current
  directory or a parent). [references/site-contract.md](../../references/site-contract.md) says
  what each key means. A required key missing (`articles.dir`, `articles.file`, `articles.list`,
  `commands.check`, `commands.build`): name it and stop. Never guess a path;
- the **editorial line**: `articles.editorial_line` when the project sets it to its own file,
  else [references/editorial-line.md](../../references/editorial-line.md) (rules 1 to 10, each
  with its check, and the publishing rule). Do not restate it; apply it;
- the **header of the list file** (`articles.list`: item kinds and options) and its latest
  entries, whose shape you follow.

[references/writing.md](../../references/writing.md) is how to write the article.

## Stop and ask before

- using a note whose `sensitivity` is not `public` (or one of its translations), or any passage
  you are not sure may be shown publicly — list the passages and ask. A `restricted` note is
  refused, no exception. A note with no `sensitivity` property: ask the owner whether it may be
  published. Never change a note's `sensitivity`;
- writing a "My take" box: it carries an opinion the owner actually expressed (in the note or in
  the conversation). If there is none, ask whether they have one; no answer means no box;
- an important claim backed only by the company it concerns, with no independent check found
  (editorial line, rules 7 and 8): say so and ask how to frame it;
- reusing a picture whose terms do not clearly allow it: draw one instead, or ask whether the owner
  has a permission (step 6);
- choosing a slug: it is the URL and cannot change after publication;
- the site's check command announcing that files would be deleted;
- any format that writes into the vault (step 4);
- any commit, push, tag, deploy or post. This skill never deploys and never posts.

Never invent a fact, number, name, link or source: what is not in the note or its sources, ask for.
An invented example is fine when it is announced as an illustration and has no real name or
number (rule 6).

## Workflow

0. **Pick the note** (only when `$ARGUMENTS` is empty, or does not resolve). Read
   [references/picking.md](references/picking.md) and follow it.
1. **Find the note.** `V=$(bash "${CLAUDE_PLUGIN_ROOT}/scripts/resolve-vault.sh")`; exit `2`:
   ask where the vault lives ([references/vault-resolution.md](../../references/vault-resolution.md)).
   Resolve the name through the vault's index when it has one (`V/_index/names.json`), else find
   the file by name. Its translations are the notes whose `translation_of` is `[[<name>]]`. If
   given a translation, work from its original. Read them all. Check their sensitivity as above.
2. **Check the sources.** List the article's load-bearing claims (numbers, "first", "best",
   quotes, results). For each, find who asserts it. Run `journalism-core:source-verification`
   on those that rest on an interested source (the company or person the claim is about), and
   read the independent sources yourself (`obsidian:defuddle`, or WebFetch). Keep the trail
   (claim → who asserts it → independent check → status, with the date) in the session
   scratchpad, never in the site or the vault. A detail you could not confirm in any source you
   read stays out of the article, or is written as unconfirmed.
3. **Propose the level and the slug** with `AskUserQuestion`, before writing, because the level
   sets how far the article climbs:
   - `101` everyone, no prerequisite; `201` uses AI tools day to day; `301` technical or
     academic (code, infra, research papers) — or the definitions of the list file's header.
     One sentence why;
   - the slug: lowercase ASCII kebab-case, at most 40 characters, no internal term. When the
     article replaces an older item on the same subject, keep its slug so the URL does not change.
4. **Choose the format** and say why in one sentence:
   - default, an article item. If a static picture helps, add one ```` ```mermaid ```` block per
     diagram in every language and follow [references/diagrams.md](references/diagrams.md);
   - an interactive web page only when a mechanism is understood better by handling it, when the
     user has a skill that explains a topic as an interactive web page, when the list file's
     header documents such an item, and after the owner agrees. Follow that skill and the
     header; never write into the vault without the owner's yes.
5. **Write the article**, one file per language at `articles.dir` + `articles.file`, following
   [references/writing.md](../../references/writing.md) and the editorial line. Frontmatter:
   `based_on` (the original note's name), `title`, `summary`, `level`, `sources` (`{label, url}`,
   every source the article relies on), optional `tags`, plus any key the list file's header
   requires. Body: no H1. End with "*Written with the help of Claude.*" / "*Article rédigé avec
   l'aide de Claude.*" when the article is about Claude or Anthropic.
6. **Make the visual** (only when `articles.visual_guide` is set). Read that guide and
   [references/visual.md](references/visual.md): choose the one idea worth a picture; prefer a
   real picture of the subject when the site has a written right to it (cited source, free library, the
   owner's photo), else draw it; then look at the result, also at phone size.
7. **Humanize every text you wrote, once**: English with `humanizer`, French with `humaniseur-fr`
   (body, title, summary, diagram text, and the visual's alternative text, caption and drawn words;
   embedded mode, one pass per text, register "courant" for the French). A language with no
   humanizer installed gets a careful reread; say so in the report. The body stays neutral: ignore
   their advice to add opinions or first person outside the "My take" box. They change no fact,
   link, name, number or code; if they do, keep the original wording.
8. **Add the item** to the list file, in the shape its header documents (usually under today's
   date, newest first). The level, title, summary, sources and tags live in the article.
9. **Build, check, reread.** `commands.check`, then `commands.build`. Then:
   - read what the build generated from the article (when the site generates a copy) against the
     publishing rule;
   - go through the editorial line's checks one by one (summary words, total words, no
     unattributed opinion, example, claims dated, Claude line);
   - run `claude-blog:blog-factcheck` on the first-language article (report only) and handle every
     claim it reports as not found. Not installed: check each numbered or important claim against
     its source yourself.
   Fix the article (or the diagram file), never a generated file, and loop until both commands
   pass and the checks are clean.
10. **Social** (only when `social.dir` is set), once the article is final. Follow
    [references/social.md](../../references/social.md); this step writes, it never posts:
    1. the hooks (`social`, `social_<lang>`, `social_tags`) where `social.hooks` says, then
       `commands.social_dry` and `commands.announce_dry` when present: read every post;
    2. the LinkedIn draft, only when `social.linkedin` is set and the article fits (level 201 or
       301, for engineering teams and decision makers; ask if unsure), then
       `commands.linkedin_dry_article` when present (it may fail only because the page is not
       online yet).
11. **Video** (optional). When `vertical-video:video-script` is installed and the site contract
    has `videos.dir`, offer it for this slug: it writes the narration and the video file from the
    final article. Otherwise skip in one line.
12. **Give the owner a way to read it.** When `commands.preview` is set, run it, read the address
    the server prints, check that the article's page answers 200 in every language
    (`site.article_url` with that address), and leave the server running. If the preview cannot
    start, say so and give the error. Without `commands.preview`, give the built files' paths.
13. **Stop and report**, using this template:

   ```markdown
   **Slug:** `<slug>` — <site.article_url> after deploy
   **Preview:** <local addresses per language, or why there is none>
   **Based on:** <note name> (<sensitivity>, <languages>)
   **Format:** article | interactive page — <one-sentence reason>
   **Level:** 101 | 201 | 301 — <one-sentence reason>
   **Words:** <per language: total (summary n)>
   **Sources:** <interested sources and the independent checks that back them; what stayed unconfirmed>
   **Fact-check:** <verified / not found / unverified, or "done by hand: skill not installed">
   **My take:** present (owner's opinion from …) | absent (no opinion expressed)
   **Skipped:** <steps skipped and why: skill not installed, contract key absent>
   **Files touched:** <table: file · change>
   **Check and build:** <the summary lines of both commands>
   **Visual:** drawn here | the owner's photo | from <source>, allowed by <licence or permission, date> | not asked by the site
   **Social:** <hook lengths, dry runs read, LinkedIn draft or "not asked">
   **To publish:** the site's own deploy, run by the owner (not run here)
   ```
