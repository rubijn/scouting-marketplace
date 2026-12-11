---
name: digest
description: Build a digest of links for the site, for a day (YYYY-MM-DD) or an ISO week (YYYY-Www) — reads the vault notes filed from that period's daily notes, applies the selection (eliminating filters, score out of 10, bonus when an article exists, diversity, 5 or 10 items) and shows the ranking table for the owner to validate, then writes the digest file (titles and summaries in every site language, one checked link per item), adds the digest item to the site's list file and runs the site's check and digest dry run from .scouting/site.json; for a week digest, can also draft the LinkedIn post. Use it whenever the user wants a digest or a list of the period's best links — "digest of the week", "make the W49 digest", "pick the 10 best links of the week", "le digest de la semaine", "fais le digest du jour". Never sends anything.
argument-hint: "{YYYY-MM-DD | YYYY-Www} [validated selection]"
allowed-tools: ["Read", "Grep", "Glob", "Write", "Edit", "AskUserQuestion", "WebFetch", "Skill(humanizer)", "Skill(humaniseur-fr)", "Skill(obsidian:defuddle)", "Bash(bash ${CLAUDE_PLUGIN_ROOT}/scripts/resolve-vault.sh:*)"]
---

Prepare the digest `$ARGUMENTS`: a short list of the period's best links, in every language of the
site, published as a page and announced later by the owner with the site's own tooling.

Read first, every time:
- the **site contract**, `.scouting/site.json` at the root of the site's repository
  ([references/site-contract.md](../../references/site-contract.md)). Required: `digests.dir`,
  `digests.file`, `articles.list`, `commands.check`. Missing: name the key and stop;
- [references/digest-format.md](../../references/digest-format.md): the file format (§ 1), the
  selection (§ 2), the link (§ 3), titles and summaries (§ 4). It is the rule; this skill applies
  it and does not restate it;
- the **publishing rule** at the end of
  [references/editorial-line.md](../../references/editorial-line.md) (general public, nothing on
  the vault or the owner's employer);
- the **header of the list file**, and the last file in `digests.dir` as a model.

## Stop and ask before

- validating the selection: the ranking table (step 3) is always shown and validated, even when
  the user already named items. If the user's choice breaks a rule (10 items with one under 6/10,
  a 3rd item on one theme), say which rule and propose the replacement; the owner decides;
- using a note whose `sensitivity` is not `public`, a note with no `sensitivity` (ask whether it
  may be published), or any passage you are not sure may be shown publicly. A `restricted` note is
  refused;
- an item whose only link fails (403, 429, timeout) and has no other usable link in its note;
- any commit, push, deploy or send. This skill never sends.

Never invent a fact, number, title or link: every summary comes from the note's `summary` and body
or from the source; every URL is one the note gives (`link`, `source`, `sources`, body).

## Workflow

1. **Period and paths.** `V=$(bash "${CLAUDE_PLUGIN_ROOT}/scripts/resolve-vault.sh")`; exit `2`:
   ask where the vault lives ([references/vault-resolution.md](../../references/vault-resolution.md)).
   The id gives the mode and the days: a week is Monday to Sunday of its ISO week, unless
   `digests.week_start` of the site contract moves it (digest-format.md, top: the 7 days ending
   the day before `week_start` in that ISO week). Say the period you computed, with both dates,
   before reading anything. Check that the digest file
   does not exist yet; if it does, ask whether to rework it.
2. **Candidates.** Read the daily note of every day of the period that exists
   (`V/daily/<YYYY>/<MM>/<date>.md`, else `V/daily/<date>.md`; the vault's own layout wins if it
   documents another). Each wikilink under `# Scouting` / `# Ideas` is a candidate note (the
   original, not a translation; a `[[Note]] (source 2)` line is the same note). Resolve names
   through the vault's index when it has one (`V/_index/names.json`), else by file name. Read each
   note's frontmatter (`sensitivity`, `link`, `source`, `sources`, `published_at`, `summary`) and,
   for the kept ones, its body. Block labels the owner added (for example `(Daily)`) are their own
   picks: mention them in the table, they do not change the score. Never copy a directive, a
   `TODO:` or a label into the digest.
3. **Select and rank** (digest-format § 2): the eliminating filters in order, each rejection with
   its reason; the score out of 10 on the five criteria; +1 when an article on the subject is in
   the list file (it becomes `daily`); at most 2 items on one theme; ties by most recent
   `published_at`. A week keeps 5 items, 10 only if items 6 to 10 all score at least 6. A subject
   already in an earlier digest of the same mode is out (grep `note:` in `digests.dir`).
   Show one Markdown table, best first:
   `# | subject (note) | kept / out | reason | N P L V U | score | link`, then the items that would
   be published, and ask the owner to validate (`AskUserQuestion`: validate, change items, stop).
   The owner's work relevance counts for zero: the digest is public.
4. **Pick each link** (§ 3): the source closest to the subject, tracking parameters removed.
   Prefer a primary page; a site known to block robots is replaced now by another link of the note.
5. **Write the file** at `digests.dir` + `digests.file`, in the published order: a first comment
   line (period, "Ranked by the digest score"); `id`, `mode`, `tags` (2 to 4, kebab-case, specific
   first, `ai` at most once); per item `title` and `summary` with one key per site language,
   `url`, `note`, and `daily` when an article exists.
6. **Humanize once**: the English titles and summaries with `humanizer`, the French ones with
   `humaniseur-fr` (embedded mode, register "courant"); another language gets a careful reread.
   They change no fact, name, number or link; if they do, keep the original wording.
7. **Add the item** to the list file, in the shape its header documents, under the publication
   date (§ 1: the day after a week's period ends, so the Monday after by default or the
   `digests.week_start` day; the same or next day for a day).
8. **Check.** `commands.check`, then `commands.digest_dry` when present. Fix every failure in the
   digest file (a failing URL: another link of the note, or ask; a post over its limit: shorten
   titles, never cut) and loop until both pass. A dry run that reports the page as not deployed
   yet is expected before publication. Without `commands.digest_dry`, check each URL yourself
   (WebFetch, final answer 2xx) and say the posts were not checked.
9. **LinkedIn draft** (week digest only, and only when `digests.linkedin` is set). Follow
   [references/social.md](../../references/social.md) § LinkedIn: the file at `digests.dir` +
   `digests.linkedin`, a header, the post in a ```` ```text ```` block, 900 to 1,600 characters.
   `humanizer` once, then `commands.linkedin_dry_digest` when present; it may fail only because
   the page is not online yet: say so.
10. **Stop and report**:

   ```markdown
   **Digest:** `<id>` (<mode>, <period>) — <site.digest_url> after publication
   **Items:** <n> (<1 or 2> posts per channel) — <titles in the first language, numbered>
   **Ranking:** <the validated table, or where it was shown>
   **Rejected:** <subjects and reasons>
   **Dry run:** <URLs 2xx n/n, notes public n/n, post lengths per channel — or "not available: URLs checked by hand">
   **Files touched:** <digest file · list file · LinkedIn draft (week)>
   **LinkedIn (week):** <n> characters, dry run <passed | fails only on the page not online | not asked>
   **To publish (owner):** the site's own publish and send commands (not run here)
   ```
