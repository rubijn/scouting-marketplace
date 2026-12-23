# publishing

Turn the notes of an Obsidian vault into a public, multilingual tech-watch site: one neutral,
popular-science article per note, and a digest of the period's best links. The plugin writes and
checks; it never deploys and never posts.

| Skill | Does |
| --- | --- |
| `/publishing:article [note]` | writes an article derived from one vault note, in every language of the site, following an editorial line (two-minute summary, levels 101/201/301, neutral body, sources checked), adds it to the site's list, runs the site's check and build. Makes the article's visual when the site asks for one. Optionally drafts the social hooks and a LinkedIn post |
| `/publishing:digest {YYYY-MM-DD or YYYY-Www}` | selects and ranks the period's links filed from the daily notes, writes the digest file in every site language, adds it to the list, runs the site's check and digest dry run. Optionally drafts the LinkedIn post of a week digest |

The note is the source of the facts; the article is a new text. The vault is never modified.

## Install

```bash
claude plugin marketplace add rubijn/scouting-marketplace
claude plugin install publishing@scouting
# restart Claude Code
```

It reads notes filed by the `scouting` plugin of the same marketplace, but any vault whose notes
carry `link`/`source`, `summary` and (optionally) `sensitivity` in their frontmatter works.

## Configuration

**Machine:** the vault, `OBSIDIAN_VAULT_PATH` in `~/.config/ai/scouting/config.json`. Asked on first
use when missing; see `references/vault-resolution.md` and `references/config.md`.

**Project:** the site is not part of this plugin. Any static site generator works, as long as its
repository has a `.scouting/site.json` that says where articles and digests go and which commands
check them. Full description: [`references/site-contract.md`](references/site-contract.md).

```json
{
  "site": {
    "name": "My Daily",
    "url": "https://daily.example.com",
    "languages": ["en", "fr"],
    "article_url": "{url}/{lang}/{slug}/",
    "digest_url": "{url}/{lang}/digest-{id_lower}/"
  },
  "articles": {
    "dir": "content/articles",
    "file": "{slug}.{lang}.md",
    "list": "content/editions.yaml",
    "diagrams": "content/diagrams/{slug}/{n}.{lang}.html",
    "diagrams_guide": "docs/diagrams.md",
    "visual_guide": "docs/visuals.md"
  },
  "digests": { "dir": "content/digests", "file": "{id}.yaml", "linkedin": "{id}.linkedin.en.md" },
  "social": { "dir": "content/social/{slug}", "hooks": "list", "linkedin": "linkedin.en.md" },
  "commands": {
    "check": "make check",
    "build": "make build",
    "preview": "make preview",
    "visual": "make visual SLUG={slug}",
    "social_dry": "make social-dry",
    "announce_dry": "make announce-dry",
    "digest_dry": "make digest-dry ID={id}",
    "linkedin_dry_article": "make linkedin-dry SLUG={slug}",
    "linkedin_dry_digest": "make linkedin-dry ID={id}"
  }
}
```

Required: `articles.dir`, `articles.file`, `articles.list`, `commands.check`, plus
`commands.build` for articles and `digests.dir`/`digests.file` for digests. Everything else is
optional: an absent key skips its step. Only dry-run commands belong in this file; deploying and
sending stay with the owner.

The editorial line is [`references/editorial-line.md`](references/editorial-line.md). A project
can replace it with its own file (`articles.editorial_line`).

## Dependencies

None is required: a skill that is not installed is skipped and the report says so, and its check
is done by reading instead.

| Skill | Source | Licence | Used for |
| --- | --- | --- | --- |
| `humanizer` | [blader/humanizer](https://github.com/blader/humanizer) | MIT | removes AI-writing patterns from English text |
| `humaniseur-fr` | [samber/cc-skills](https://github.com/samber/cc-skills) | MIT | the same for French |
| `journalism-core:source-verification` | [jamditis/claude-skills-journalism](https://github.com/jamditis/claude-skills-journalism) | see the repository | checks who asserts a claim and with what interest |
| `claude-blog:blog-factcheck` | [AgriciDaniel/claude-blog](https://github.com/AgriciDaniel/claude-blog) | see the repository | finds each claim in its cited source |
| `obsidian:defuddle` | [kepano/obsidian-skills](https://github.com/kepano/obsidian-skills) | MIT | reads a web page as clean Markdown |
| `vertical-video:video-script` | this marketplace | MIT | turns the final article into a video script |

Tools: `python3` (picking a note), `bash` (the vault resolver).

## Files

```
skills/article/SKILL.md            the article workflow
skills/article/references/         picking a note, diagrams, the visual
skills/article/scripts/pick-note.py  lists the notes that can be published
skills/digest/SKILL.md             the digest workflow
references/editorial-line.md       the default editorial line
references/writing.md              how to write the article
references/digest-format.md        the digest file, selection and scoring
references/social.md               hooks and LinkedIn drafts
references/site-contract.md        .scouting/site.json
references/vault-resolution.md     where the vault is (copied from shared/)
scripts/resolve-vault.sh           the vault resolver (copied from shared/)
```
