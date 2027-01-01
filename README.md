# scouting-marketplace

Claude Code plugins for a tech-watch blog: collect links in an Obsidian vault, turn them into
filed notes, then into bilingual articles, link digests and short vertical videos.

```
links of the day ──► scouting ──► vault notes ──► publishing ──► articles, digests
 (Raindrop, a daily note)                           │
                                                    └──► vertical-video ──► script, storyboard,
                                                                            teleprompter, review
Confluence space ──► obsidian-vault ──► a synced vault
```

## Plugins

| Plugin | Skills | Use it to |
| --- | --- | --- |
| [`scouting`](plugins/scouting) | `raindrop-daily`, `search-links`, `daily-scouting`, `todo-review`, `skill-note`, `software-note` | pull the day's bookmarks into a daily note, or find links by searching video platforms in your own Chrome, then file every link as a proper note: a tool, an agent skill, a repo, a video, an article, a TODO; now and then, group and sort the TODOs |
| [`publishing`](plugins/publishing) | `article`, `digest` | write a neutral popular-science article in two languages from one note, or a digest of the best links of a day or a week |
| [`vertical-video`](plugins/vertical-video) | `video-benchmark`, `video-script`, `storyboard`, `prompteur`, `voice-takes`, `motion-takes`, `video-review`, `video-notes` | turn an article into a short vertical video you voice yourself: script, reading-time storyboard, teleprompter, a page to choose the best take of each sentence, critical review of the render, a page to write your own remarks frame by frame |
| [`social`](plugins/social) | `voice`, `profile`, `hook`, `caption`, `reply`, `panel` | write the short texts around a publication in the voice of the account, and show a thumbnail, an opening or a text to a simulated audience before it is published; it proposes, it never posts |
| [`channel`](plugins/channel) | `publish`, `stats` | publish the videos of a channel on TikTok, Instagram and YouTube, once each and only after your yes, then follow them: one dated record of their audience figures, compared with the one before |
| [`mail`](plugins/mail) | `mail` | read, search and draft in a Gmail mailbox from any project; it never sends |
| [`humanizer`](plugins/humanizer) | `humanize` | remove the signs of AI writing from a text in its own language: shared rules plus one profile per language (English, French), extensible to others |
| [`obsidian-vault`](plugins/obsidian-vault) | `confluence-notes` (agent `confluence-to-obsidian`) | import a Confluence space into an Obsidian vault and keep it in sync |

Each plugin installs on its own. A skill that calls a skill of another plugin says so and
carries on without it.

## Install

```bash
claude plugin marketplace add rubijn/scouting-marketplace
claude plugin install scouting@scouting
claude plugin install publishing@scouting
claude plugin install vertical-video@scouting
claude plugin install social@scouting
claude plugin install channel@scouting
claude plugin install mail@scouting
claude plugin install humanizer@scouting
claude plugin install obsidian-vault@scouting
```

Restart Claude Code after installing or updating a plugin.

## Configure

Settings live under `~/.config/ai/scouting/`, one `config.json` per level (marketplace, plugin,
skill), never committed. Record the vault once:

```bash
C=plugins/scouting/scripts/ai_config.py   # from a clone of this repository
python3 -I "$C" set scouting --key OBSIDIAN_VAULT_PATH --value /path/to/your/vault
python3 -I "$C" set scouting scouting --key SCOUTING_LOCALES --value en,fr
```

The skills ask for a missing setting and offer to record it, so this step is optional. Secrets
(a Raindrop or Confluence token) go in their own file per service,
`~/.config/ai/<service>/default.json`, mode 600, filled in your own editor. The whole
convention is one page: [`shared/references/config.md`](shared/references/config.md).

A new vault starts from `plugins/scouting/vault-starter/` (templates and bases). The blog
itself stays in your own repository: `publishing` and `vertical-video` read its paths and
commands from a `.scouting/site.json` file at its root. See [AGENTS.md](AGENTS.md) for the
full configuration and the site contract, and each plugin's README for its dependencies.

## Third-party skills

Nothing here is copied from another project. The plugins use, when installed, skills
published by others: [kepano/obsidian-skills](https://github.com/kepano/obsidian-skills),
[samber/cc-skills](https://github.com/samber/cc-skills) (`humaniseur-fr`),
[social-media-skills/skills](https://github.com/social-media-skills/skills)
(`short-form-video-script`), [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes),
and others listed in each plugin's README with their licence.

## Contributing

Read [AGENTS.md](AGENTS.md). Before a pull request:

```bash
python3 tools/sync-shared.py
python3 tools/validate.py
claude plugin validate . --strict
```

## License

[MIT](LICENSE)
