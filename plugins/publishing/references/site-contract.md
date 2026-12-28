# The site contract: `.scouting/site.json`

The site is not part of this plugin. Any static site generator works, as long as the site's
repository has a `.scouting/site.json` at its root that tells the skills where things go and which
commands check them. Both skills read it first, from the current directory or the nearest parent.

## Full example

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
    "editorial_line": "references/editorial-line.md",
    "diagrams": "content/diagrams/{slug}/{n}.{lang}.html",
    "diagrams_guide": "docs/diagrams.md",
    "visual_guide": "docs/visuals.md"
  },
  "digests": {
    "dir": "content/digests",
    "file": "{id}.yaml",
    "week_start": "monday",
    "linkedin": "{id}.linkedin.en.md"
  },
  "social": {
    "dir": "content/social/{slug}",
    "hooks": "list",
    "linkedin": "linkedin.en.md"
  },
  "videos": {
    "dir": "content/social/{slug}",
    "style": "content/social/style/style.json"
  },
  "channel": {
    "name": "My Channel",
    "accounts": { "tiktok": "zernio/my-channel", "instagram": "meta/my-channel", "youtube": "youtube/my-channel" },
    "published": "content/published.json",
    "stats": "content/stats"
  },
  "mail": { "account": "gmail/my-channel", "name": "My Channel" },
  "commands": {
    "check": "make check",
    "build": "make build",
    "preview": "make preview",
    "visual": "make visual SLUG={slug}",
    "social_dry": "make social-dry",
    "announce_dry": "make announce-dry",
    "digest_dry": "make digest-dry ID={id}",
    "linkedin_dry_article": "make linkedin-dry SLUG={slug}",
    "linkedin_dry_digest": "make linkedin-dry ID={id}",
    "video_dry": "make video-dry SLUG={slug}"
  }
}
```

## Keys

Paths are relative to the site's repository root. `{slug}`, `{lang}`, `{id}`, `{id_lower}`
(the id in lowercase), `{n}` (diagram number) and `{url}` (`site.url`) are filled in by the
skill.

| Key | Required by | Meaning |
|---|---|---|
| `site.name`, `site.url` | both | the site's name and public address |
| `site.languages` | both | the article languages; the first is the one the hooks and the fact-check use. Default `["en"]` |
| `site.article_url`, `site.digest_url` | both | the public address of a page, for the report. Default `{url}/{lang}/{slug}/` and `{url}/{lang}/digest-{id_lower}/` |
| `articles.dir`, `articles.file` | `article` | where an article file goes |
| `articles.list` | both | the file that lists what is published. Its header (comments at the top) documents the item kinds; the skills read it and follow the shape of the latest entries |
| `articles.editorial_line` | `article` | optional: a project file that replaces the plugin's `references/editorial-line.md`. A value starting with `references/` means the plugin's own file |
| `articles.diagrams`, `articles.diagrams_guide` | `article` | optional: where the static HTML of a diagram goes, and the project's document that says how to write it. Without them, a diagram stays a mermaid block or a table |
| `articles.visual_guide` | `article` | optional: the project's document that says which picture every article needs, where its files go and how to draw one. Absent: no visual step |
| `digests.dir`, `digests.file` | `digest` | where a digest file goes |
| `digests.week_start` | `digest` | optional: the weekday a week digest is published on and its period starts from, in English (`monday` … `sunday`). Default `monday`: the ISO week, published the Monday after. `friday`: Friday to Thursday, published that Friday (`references/digest-format.md`) |
| `digests.linkedin` | `digest` | optional: file name of the LinkedIn draft of a week digest, in `digests.dir`. Absent: no LinkedIn draft |
| `social.dir` | `article` | optional: folder of the article's social files. Absent: no social step |
| `social.hooks` | `article` | `list` (default): the hooks go into the article's item of the list file (`social`, `social_<lang>`, `social_tags`); `frontmatter`: into the article's frontmatter |
| `social.linkedin` | `article` | optional: file name of the article's LinkedIn draft in `social.dir`. Absent: no LinkedIn draft |
| `videos.*` | `vertical-video` | read by the `vertical-video` plugin, not by this one |
| `channel.*` | `channel` | read by the `channel` plugin, not by this one: the accounts of the channel, the list of its published videos and the folder of its statistics. Every key is in that plugin's `references/channel-settings.md` |
| `mail.*` | `mail` | read by the `mail` plugin, not by this one: the mailbox of the project and the name shown on its drafts. Both keys are in that plugin's `README.md` |
| `commands.check`, `commands.build` | both | the site's validation and build. Required for `article`; `check` is required for `digest` |
| `commands.preview` | `article` | optional: serves the built site locally, so the owner can read the page |
| `commands.visual` | `article` | optional, with `articles.visual_guide`: draws the visual of an article into local files. Without it, the guide says how |
| `commands.social_dry`, `commands.announce_dry` | `article` | optional: print the social posts without sending them |
| `commands.digest_dry` | `digest` | optional but recommended: validates a digest (URLs, lengths) and prints its posts without sending |
| `commands.linkedin_dry_article`, `commands.linkedin_dry_digest` | both | optional: check a LinkedIn draft without posting |

## Rules

- **A missing required key**: the skill names the key and stops. It never guesses a path.
- **An optional key absent**: its step is skipped, and the report says so in one line.
- **Only local commands and dry runs.** The skills run the commands listed here and nothing else from the site. A
  command that deploys, publishes or sends is never put in this file: it stays with the owner.
- **The list file belongs to the site.** The skills add one item in the shape the file already
  uses; they never reformat it.
