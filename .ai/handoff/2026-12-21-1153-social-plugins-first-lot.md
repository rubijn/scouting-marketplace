# Handoff: build the `social` plugin, first lot

- Git: branch `docs/adr-0001-social-plugins`, created from `origin/main` at `2e3318b` (Merge
  pull request #6, humanizer plugin). Uncommitted when this memo was written: `docs/adr/0001-social-plugins.md`,
  `.ai/README.md`, this memo, and the changes to `AGENTS.md` and `marketplace.config.json`.
  Nothing is committed or pushed.
- Written on 2026-12-21 by a session that worked in another project and stopped here on purpose:
  the development continues in this repository, in a session of its own.

## What was decided, and where it is written

Everything is in [`docs/adr/0001-social-plugins.md`](../../docs/adr/0001-social-plugins.md). Read
it first; this memo does not repeat it. In one line: a first-party plugin `social` with five
skills (`voice`, `profile`, `hook`, `caption`, `reply`), and a vendored plugin for four
well-known third-party skills, under a written rule (vendor, rewrite or reject).

The ADR is **Proposed**. The owner decided the principle and the place (this marketplace, not a
new one). The details are the previous session's proposal and are not validated: the five skill
names, the six criteria, the 1,000-star floor, the limit of the first lot.

## What the next session does

1. **Put the ADR to the owner** before writing a skill: accept, amend or reject, and the slug of
   the vendored plugin (`ext` is proposed; a slug cannot change later). Use one question per
   open point rather than a general "is it fine".
2. **Commit the ADR and this memo** on this branch and open the pull request, once the owner
   agrees with the text.
3. **Build `social`**, on a new branch, in the order of the ADR's tasks. Start with `voice`
   and the format of a voice sheet: the four other skills read it, so its shape comes first.
   Then `profile`, which a real account is waiting for (a profile description limited to
   80 characters on one platform; check the limit at its source before writing it in
   `references/`).
4. **The vendored plugin last.** It does not block the five skills.

## Things the next session should know

- **Nothing was installed and no upstream skill was read in full**, except
  `short-form-video-script` of the 642-star repository, which is not in the first lot. The
  table of the ADR's Context comes from repository metadata and file lists read on 2026-12-21.
  Each upstream skill named in the "Mainly from" column must be read in full before its method
  is used, with the reading rule of the ADR (§ 2, point 4).
- **`humanize` in embedded mode** is described in
  `plugins/humanizer/skills/humanize/references/core.md` (§ 9 for the modes, § 7 for "one pass
  only", § 8 for precedence: a format's own rules win over the humanizer). A skill of `social`
  that calls it must follow these three sections.
- **Rewrite, do not copy.** The credit rule is § 3 of the ADR; `plugins/humanizer/` is the
  model (its `LICENSES/` folder, its README).
- **`tools/vendor.py` is not in this repository yet.** It comes with
  `marketplace-init --with vendor` (plugin `conventions` of `rubijn/repo-kit-marketplace`),
  which today writes the tool only: the vendored plugin's manifest, `VENDOR.md`,
  `tools/vendor/sources.json` and the `MARKETPLACE_VENDOR_PLUGIN` key are still written by
  hand. A change proposed upstream would write them too and add a review skill; it is not
  accepted, so do not wait for it.
- **Two worktrees of this repository exist beside it** (`-humanizer`, `-storyboard-link`). They
  are other work: leave them alone.
- **`marketplace.config.json`**: `MARKETPLACE_LEAK_RECORDS_ALLOWED` now lists `docs/adr/`,
  `.ai/` and `AGENTS.md`, so that these files may name a decision record of this repository.
  A skill still may not.

## Open points

- The slug of the vendored plugin.
- Where a voice sheet lives in a project (a folder under `.scouting/`, next to `site.json`, is
  the natural candidate; not decided).
- Whether `hook` and `caption` should share a scoring grid. One upstream has a 100-point grid;
  the previous session did not read it.
- Whether the short-video script skill of `vertical-video` and the future `hook` overlap: the
  first already writes hooks for a narrated explainer.

## Suggested skills

- `skill-creator`: to write each of the five skills and measure their triggers.
- `marketplace-lint` and `marketplace-init` (plugin `conventions`): the marketplace rules, and
  `--with vendor` for the tool.
- `ask-decisions`: to put the ADR's open points to the owner, one dialog each.
- `humanize`: to see its embedded mode at work before calling it from a skill.
- `commit-mr`: commit, push and pull request, with the branch rules of this repository.
