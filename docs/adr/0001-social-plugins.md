# ADR 0001 — A `social` plugin for short texts, and a vendored plugin for third-party skills

- **Status:** Accepted (2026-12-28, by the owner), with the amendments below
- **Date:** 2026-12-21
- **Depends on:** —

## Amendments of 2026-12-28

Decided when the ADR was accepted. They win over the text below.

1. **Six skills, `panel` included.** The vendored plugin of § 4 is postponed: no publication has missed it yet. The
   rule of § 1 to § 3 holds; the slug and the four candidates are decided when one is needed.
2. **One upstream instead of two for the five writing skills**: `social-media-skills/skills`, read in full at commit
   `f28cef2`. The hook library of `nicojunk/claude-ig` was read in part (its skill and its first two categories, commit
   `5e9b2d9`) and is not used: ready-made sentences for one trade in one language, ranked by the likes of one account,
   and a mark out of 25.
3. **No scoring grid**, for `hook` and `caption` alike. A mark given by a model does not tell a good opening from a bad one;
   the choice goes to the author, then to the retention curve.
4. **A voice sheet lives in `.scouting/voices/<name>.md`** of the project, one file per account or character. No key is
   added to the site contract.
5. **`hook` and the script skill of `vertical-video` do not overlap**: a narrated explainer keeps the hook step of
   `video-script`; `hook` serves everything else, a video without a voice included.
6. **What was left out of the upstream**: growth figures given without a source we could check, comments left under other
   accounts to borrow their audience, urgency, and its publishing service.

## Context

The chain of this marketplace stops at the video: `publishing` writes the article,
`vertical-video` the script and the storyboard, `humanizer` cleans the text. Nothing writes what
goes around a publication on a social account: the profile description, the hook, the caption,
the answer to a comment, and the voice all of them must share.

Public skills cover this ground. Four repositories were read on 2026-12-21 (file lists and, for
some, one or two skills in full; none is installed here):

| Upstream | Stars | License | Last commit | Holds |
| --- | --- | --- | --- | --- |
| `coreyhaines31/marketingskills` | 67,516 | MIT | 2026-12-17 | 53 marketing skills, among them `marketing-psychology` and `copywriting` |
| `wondelai/skills` | 3,656 | MIT | 2026-12-19 | 67 skills, most of them one business book turned into a method, among them `contagious` and `made-to-stick` |
| `social-media-skills/skills` | 642 | MIT | 2026-10-15 | About 100 skills for social accounts: `profile-optimization`, `hook-writer`, `caption-writer`, `reply-and-comment-writer`, `voice-builder`, one per platform |
| `nicojunk/claude-ig` | 29 | MIT | 2026-09-06 | 13 skills for one photo and video platform, a hook library, a scoring grid; installs through a script piped to a shell |

Two things keep them from being installed as they are:

- **Trust.** A skill is text that steers an agent with the user's access, sometimes with scripts
  beside it. A star count says how many people looked, not what the text does. The two small
  repositories were read by few people; one installs through a remote script; one names a
  commercial service of its authors in several skills.
- **Fit.** Their voice is brand marketing in English. The texts this marketplace helps to write
  are in several languages, pass through `humanizer`, and follow honesty rules the upstreams do
  not all share (no invented figure, no false scarcity).

The rule of `AGENTS.md`, "Third-party skills are never copied here", already has one exception,
decided for `humanizer`: a first-party skill written from two MIT upstreams, with their license
texts and authors kept. This record turns that exception into a rule.

The owner decided on 2026-12-21 that these skills live in this marketplace, not in a new one:
`humanizer` is here, the projects that use it already declare this marketplace, and the generic
repository tools are in place.

## Decision

### 1. Three outcomes for a third-party skill

| Outcome | When | What happens |
| --- | --- | --- |
| **Vendor** | The upstream passes every criterion of § 2 | Copied unchanged at a pinned commit by `tools/vendor.py`, into the vendored plugin of § 4 |
| **Rewrite** | The skill is useful but its upstream fails a criterion that a rewrite removes: too few users, an install script, a bundled promotion, scripts that are not needed | A first-party skill is written from the method, with the credit of § 3 |
| **Reject** | The skill fails on content: a hidden instruction, a path to send data out, a license that forbids reuse | Not used; the reason is written in the merge request that looked at it |

A skill is never installed through its upstream's own install script.

### 2. Criteria for vendoring

All of them, checked at the commit that will be pinned:

1. The license allows redistribution and its text is in the upstream repository.
2. The upstream has at least 1,000 stars, or belongs to the owner of this marketplace. The
   count is a floor that removes unread repositories; it proves nothing by itself.
3. A commit in the last twelve months.
4. Every file of the skill was read in full: each script (what it runs, writes, sends), and the
   text for instructions foreign to the skill's job (sending data, calling a service,
   recommending a product, changing settings, asking for a secret). When a pinned commit moves,
   the diff between the two commits is read.
5. The folder works without a file outside it and without a network call when it loads.
6. No hooks and no MCP server.

### 3. Credit for a rewritten skill

On the model of `plugins/humanizer`:

- the plugin `README.md` has a `## Based on` section that names each upstream, its URL, its
  license and what was taken from it (a method, a checklist, a list);
- the plugin ships each upstream's license text as `LICENSES/<owner>-<repo>.txt`;
- no file is copied from the upstream; a passage kept word for word is quoted as such.

### 4. Two plugins

**`social`**, first-party. Five skills to start, each written from the upstream methods named in
the Context and from what the owner's own publications taught:

| Skill | Writes | Mainly from |
| --- | --- | --- |
| `voice` | The voice sheet of an account or of a character: tone, vocabulary, habits, what it never says, examples. A file in the project, read by the four others | `voice-builder` |
| `profile` | The name shown, the profile description within the platform's limit, the link line | `profile-optimization` |
| `hook` | Several hooks for one piece of content, each with its type, to be compared on retention | `hook-writer`, the hook library of the 29-star repository |
| `caption` | The caption of a publication: first line, body, hashtags, the mentions the platform or the law asks for | `caption-writer` |
| `reply` | Proposed answers to a comment, in the account's voice | `reply-and-comment-writer` |

A sixth skill, `panel`, was added by the owner on 2026-12-22: a simulated audience panel, run
blind in fresh sub-agent sessions, that reports how a design, a text or a storyboard is likely to
be read before it is published. It writes an analysis for the author, not a text to publish, so
the rules below on `humanize` do not apply to it; the rule on honesty does, and it always states
its limits. Method and sources: `.ai/handoff/2026-12-22-1005-panel-skill.md`.

Rules common to the five:

- **They propose, they never publish or send.** No skill of this plugin calls a platform.
- **They end with `humanize`** of the `humanizer` plugin, in its embedded mode, in the language
  of the text. When `humanizer` is not installed, the skill says so in its answer and delivers
  the text unhumanized, marked as such. `humanize` is run once on a text, never on its own
  output.
- **Honesty.** No invented figure, review, testimonial or scarcity; a product is described as
  it is; a paid or affiliate link, and content made with AI, are disclosed where the platform or
  the law asks for it. A persuasion method is used only where what it says is true.
- **Platform limits** (length of a profile description, of a caption, number of hashtags) are
  data in `references/`, dated, with their source; a limit without a source is marked as such.
- **No account, no brand, no project is named** in a skill: the voice sheet carries what is
  specific.

**A vendored plugin**, whose slug the owner chooses before the first commit (it cannot change
afterwards; `ext` is proposed). `tools/vendor.py` and `tools/vendor/sources.json` are added with
`marketplace-init --with vendor`; `MARKETPLACE_VENDOR_PLUGIN` names the plugin in
`marketplace.config.json`. First candidates, each to pass § 2 before it is added:
`marketing-psychology` and `copywriting` from the 67,516-star repository, `contagious` and
`made-to-stick` from the 3,656-star one. Vendored skills are slash-only, the tool's default.

### 5. The rule of `AGENTS.md` changes

"Third-party skills are never copied here" becomes: a third-party skill is vendored unchanged
in the vendored plugin under § 2, or rewritten under § 3, or stays a dependency named in a
plugin `README.md`. The `humanizer` exception becomes the first case of § 3.

### 6. A limit on the first lot

Five skills and four vendored candidates, no more, until two real accounts have used them. The
upstreams hold more than a hundred others; one is added when a publication needed it and went
without.

## Rejected options

- **A new marketplace for social skills.** One more repository to keep current, and `humanizer`
  on the other side of a marketplace boundary. Reconsidered if the plugin outgrows this one.
- **Install the upstream plugins as they are.** No review before an update reaches the user, the
  upstream's slugs and voice, and for two of the four the trust problem of the Context.
- **Vendor all four upstreams.** Two fail criterion 2, one of them also the install script.
- **Rewrite everything, the two large upstreams included.** Loses fixes made by many people for
  skills that already fit.
- **One skill that writes everything.** A profile description, a hook and an answer to a comment
  have different limits and different failure modes; one trigger for all of them fires at the
  wrong time.

## Consequences

- Rewritten skills are first-party: their bugs are the owner's and the upstream's later
  improvements are not received.
- Every vendored skill costs one full reading, and another at each move of its pinned commit.
- The catalog description of the marketplace ("from links … to … vertical videos") no longer
  covers everything; it is updated with the first release of `social`.
- A project keeps what is specific to it (a character's voice, a brand's vocabulary) in its own
  repository, as a voice sheet or as a project skill that calls these ones.
- The 1,000-star floor is a starting value from four measurements; it is written here so that a
  change of it is a decision.

## Tasks

- [x] Accept, amend or reject this ADR; choose the slug of the vendored plugin
      (accepted 2026-12-28; the slug waits for that plugin).
- [x] `AGENTS.md`: the rule of § 5, the plugin `social` in the table, the catalog description.
- [x] `plugins/social`: manifest, catalog entry, `README.md` with `## Based on`, `LICENSES/`,
      `CHANGELOG.md`.
- [x] Where a voice sheet lives in a project and its format, written in `references/` of
      `voice` and read the same way by the four other skills.
- [x] Skill `voice`.
- [x] Skill `profile`, with the platform limits in `references/`.
- [x] Skill `hook`.
- [x] Skill `caption`.
- [x] Skill `reply`.
- [x] Skill `panel` (added 2026-12-22), from `.ai/handoff/2026-12-22-1005-panel-skill.md`, once its
      open points are settled with the owner.
- [ ] Each skill tried on a real case, in two languages, with and without `humanizer` installed.
      2026-12-28, on two real accounts, nothing published: `voice`, `hook` and `caption` in French with `humanizer`
      and in English without it; `reply` in French; `profile` in English; `panel` on six thumbnails, one segment of ten.
      The instructions were corrected after it. Left: `reply` in English, `profile` in French, a whole panel, and a first
      use by the owner.
- [ ] (postponed) `marketplace-init --with vendor`; the vendored plugin, `tools/vendor/sources.json`,
      `MARKETPLACE_VENDOR_PLUGIN`.
- [ ] (postponed) The four candidates read under § 2; those that pass are vendored, each with the reading
      noted in its merge request.
