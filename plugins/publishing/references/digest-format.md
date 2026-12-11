# Digest of links: format and selection

A digest is a short list of the period's best links, written as a file of the site and published
as a page, then announced by the site's own tooling. It lets subjects that were noted but never
turned into an article still find readers.

Two modes, told by the id:

- `YYYY-MM-DD`: a **day**;
- `YYYY-Www`: a **week**, named after an ISO week. By default it is that ISO week, Monday to
  Sunday (`2026-W48` = 2026-11-23 → 2026-11-29), published the Monday after.

A site that publishes on another day sets `digests.week_start` in its site contract (a weekday
in English, default `monday`). The rule is the same for every value: the digest covers the
**7 days that end the day before `week_start` in the ISO week of its id**, and is published
the next day, on `week_start`. With `friday`, `2026-W50` covers Friday 2026-12-04 to Thursday
2026-12-10 and comes out on Friday 2026-12-11. The site's own check (`commands.digest_dry`)
computes the same span; when the two disagree, the site's tooling is right and the contract
needs fixing.

## 1. The file

`digests.dir` + `digests.file` of the site contract, versioned like an article:

```yaml
# Week 2026-W48 (2026-11-23 → 2026-11-29). Ranked by the digest score.
id: 2026-W48
mode: week                      # day | week, must match the shape of the id
tags: [ai, coding-agents]       # required, 2 to 4, kebab-case: the posts' hashtags
items:                          # order = published order
  - title:
      en: "Claude Code draws CAD plans"           # ≤ 45 graphemes (§ 4)
      fr: "Claude Code dessine des plans de CAO"  # one key per site language
    summary:                                      # 1 or 2 sentences, ≤ 280 characters
      en: "…"
      fr: "…"
    url: https://…                                # the published link, checked (§ 3)
    note: <note name>                             # traceability only, never published
    daily: <slug>                                 # optional: an article on this subject
  - …
```

- **10 items at most.** Items 1–5 make post `1/2`, items 6–10 post `2/2`; with 5 items or fewer,
  no numbering.
- `note` lets the site's tooling recheck that the note may still be published; the note's name
  appears in no published text.
- `daily` must be a slug the list file already publishes.
- The site's list file gets one `digest` item (in the shape its header documents) under the
  **publication date**: the day after a week digest's period ends (the Monday after by default,
  see `digests.week_start` above), the same or next day for a day digest.

The site's tooling never reads the daily notes: it sees only this file, which keeps private
directives and `TODO`s out of anything that sends.

## 2. Selection: "the most interesting"

**Eliminating filters**, in this order, each rejection noted with its reason:

1. the note (and each translation) may be published: `sensitivity: public` when the vault uses
   that property, otherwise the owner confirms;
2. at least one URL that answers (§ 3);
3. the subject makes sense without private context: nothing on a customer, a system or an internal
   project, even anonymised;
4. not already published in an earlier digest **of the same mode** (a day subject may come back in
   the week digest, not in two week digests).

**Score out of 10**, five criteria from 0 to 2:

| Criterion | 0 | 1 | 2 |
|---|---|---|---|
| Novelty (N) | known subject, nothing new | new version, new use | announcement, result or new tool in the period |
| Reach (P) | specialists only (301) | daily AI users (201) | everyone (101) |
| Primary link (L) | aggregator, repost | article citing the source | the source itself: repository, paper, original video, official announcement |
| Verifiability (V) | claim with no source | single source, not cross-checked | checked or cross-checked |
| Usefulness (U) | curiosity only | idea worth keeping | tool or method one can try right away |

- **Bonus +1** when an article on the subject is published (`daily`): the digest leads to the site.
- **Diversity:** at most 2 items on one theme (same tool, same vendor); the 3rd gives its place to
  the next in the ranking.
- **Tie:** the most recent (`published_at` of the note) first.
- The owner's work relevance counts for zero: the digest is public.

**How many items:**

- **day**: every public subject that passes the filters, ranked by score (10 at most);
- **week**: the best 5; 10 only if items 6 to 10 all score at least 6/10.

The ranking table (subject | kept or out | reason | N P L V U | score | link) is shown to the owner
with the file; it is not versioned.

## 3. The link of each item

- **Origin:** the note's `link` or `source`, or a URL cited in its body. No guessed or rebuilt URL.
- **One link, the closest to the subject:** a tool → its repository; a demonstration → the original
  video; a fact or an announcement → the article or official page that gives it. Tracking
  parameters (`utm_*`, `si=`…) removed.
- **Checked:** the final answer must be 2xx after redirects. A site that blocks robots (403, 429)
  counts as a failure: pick another link of the note, or drop the item. The site's
  `commands.digest_dry` is where this check runs, when the site has one.

## 4. Titles and summaries

- **Title**: ≤ 45 graphemes, factual, present tense; it says what is behind the link. No bait
  question, no unattributed superlative, no emoji. An unverified claim is titled as such
  (`Claim: …`). One title per site language, each written in its language.
- **Summary**: 1 or 2 sentences, ≤ 280 characters, from the note's verified facts; an unverified
  claim is said as such.
- One humanizer pass per language (`humanizer` for English, `humaniseur-fr` for French).

## 5. Posts

The site's tooling builds the posts from the file; the digest skill only checks them through the
dry run. For reference, the shape that fits the usual limits:

- header `AI links, Nov 26` (day) or `This week in AI, Nov 23–29` (week), plus `(1/2)` when there
  are two posts, linking to the digest page;
- Slack: a numbered list, the link on each title;
- Bluesky: a numbered list with link facets on the titles (URLs cost no graphemes), 2 to 4
  hashtags, ≤ 300 graphemes;
- X: the header, the titles without links, 2 or 3 hashtags, then the URL of the digest page,
  ≤ 280 characters. Five titles and five URLs do not fit in one X post; the page does.

A post over its limit fails: shorten the titles, never cut.
