# Social drafts: hooks and LinkedIn

Optional. Both skills write these drafts only when the site contract asks for them
(`social.*`, `digests.linkedin`). They **write, never post**: sending stays with the owner and
the site's own tooling.

The editorial line applies to every draft without exception: neutral, sourced, unverified claims
said as such, the Claude line when the text is about Claude or Anthropic, nothing on the vault, the
owner's employer or their work.

## The hook of an article (Bluesky, X, Slack…)

Written in the article's item of the list file (`social.hooks: list`) or in its frontmatter
(`social.hooks: frontmatter`):

| Key | Content |
|---|---|
| `social` | the hook in the site's first language |
| `social_<lang>` | the same hook for each other language (e.g. `social_fr`), written, not translated word for word |
| `social_tags` | 2 to 4 kebab-case tags (`open-weights` becomes `#OpenWeights`) |

- **At most 200 characters**, never cut: a hook too long is rewritten. 200 leaves room for a
  level line, hashtags and a URL under the 280 (X) and 300 (Bluesky) limits.
- **2 or 3 sentences**: what happens, why it is surprising, and the state of checking when the
  claim is unverified. No title repeated (link cards already show it).
- **Tone**: neutral, factual, present tense. No "I", no unattributed superlative, no bait question,
  no emoji, no hashtag inside the hook.
- **Vocabulary at level 101**, even for a 301 article: the hook brings readers in, the article
  climbs.
- **Tags**: specific first (the subject, the company or product, the field), one generic at most
  (`ai`), never a trending tag unrelated to the article.
- One `humanizer` pass (or the humanizer of the language), then the site's dry runs
  (`commands.social_dry`, `commands.announce_dry`) when present: read every post they print.

**Check:** each hook ≤ 200 characters; every fact of the hook is in the article; the dry runs show
each post within its limits with at least 2 hashtags.

## LinkedIn drafts

For a site whose owner posts on their LinkedIn profile **by hand**. LinkedIn's API terms do not
allow posting this kind of content automatically, so the draft is pasted by the owner.

- **When**: an article that speaks to engineering teams and decision makers (level 201 or 301;
  infrastructure, security, method), at most one a week; and the week digest. Ask the owner when
  unsure. A day digest is not posted there.
- **Where**: `social.dir` + `social.linkedin` for an article; `digests.dir` + `digests.linkedin`
  for a digest.
- **File**: a short header (what it is, the page URL, the source, the dated facts, the Claude line
  when needed, "Validated by the owner: no"), then the post exactly as it will be pasted, in a
  ```` ```text ```` block.

| Element | Rule |
|---|---|
| Voice | The owner speaks on their profile. "I" only for an opinion they actually gave (note, conversation), never an invented experience. Otherwise, attributed facts |
| Opening | The first two lines carry the fact and what is at stake: LinkedIn shows them before "see more". No bait question, no "excited to share", no suspense |
| Length | Article 600 to 1,300 characters; digest 900 to 1,600 |
| Form | Paragraphs of 1 to 3 sentences with a blank line between them; a numbered list for a digest; no Unicode bold, no decorative emoji |
| Link | In the body, on the last line before the hashtags |
| Hashtags | 2 or 3 at the end, from `social_tags` (article) or `tags` (digest), specific first |
| Mentions | No @mention of a person or company |
| Ending | No call to like, share or comment |
| Forbidden | The employer's name, products, customers or systems; anything that would make the post read as the employer's position; the vault; a fact absent from the article or the digest page; a claim stronger than the article |

**Digest post**: a first line `This week in AI, <period>: …` (or the site's field) saying what the
picked links have in common for engineering teams and decision makers; five items picked for that
reader (security, infrastructure, method, tools first), each 1 to 3 sentences of facts from the
item's summary; then a line announcing the page with every link (`Every link, with a two-line
summary, and five more:` or the count that is true) and its URL.

One `humanizer` pass, then the site's LinkedIn dry run when present
(`commands.linkedin_dry_article` / `commands.linkedin_dry_digest`). It may fail only because the
page is not online yet: say so.

**Owner's checklist before pasting:** the dry run passes; every fact is in the article or the
digest page; nothing on the employer or the owner's work; the first line stands alone; the link
leads to the right page, online.
