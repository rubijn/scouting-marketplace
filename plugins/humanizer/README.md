# humanizer

Remove the signs of AI-generated writing from a text, in its own language. One skill, `/humanizer:humanize`,
reads shared rules (never invent a fact, keep the register, clusters not single tells, one pass) and a
profile per language with that language's AI vocabulary, calques, typography and voice.

| Language | Profile | Based on |
| --- | --- | --- |
| English | `skills/humanize/references/languages/en.md` | [`humanizer`](https://github.com/blader/humanizer) 2.9.1 by Siqi Chen, MIT |
| French | `skills/humanize/references/languages/fr.md` | [`humaniseur-fr`](https://github.com/samber/cc-skills) 1.1.3 by Samuel Berthe, MIT |
| any other | core rules only | add a profile from `languages/_template.md` |

## Install

```bash
claude plugin marketplace add rubijn/scouting-marketplace
claude plugin install humanizer@scouting
# restart Claude Code
```

## Use

```text
/humanizer:humanize <text>                      # language and register detected, asked when unclear
/humanizer:humanize path/to/file.md             # file mode: rewritten in place, prose only
/humanizer:humanize --lang fr --register formal <text>
```

It delivers a draft, a short audit (« what still reads as AI? », « any fact not in the source? »), the
final version and a summary of the patterns removed. Called as one step of another task, it returns only
the final text.

## Adding a language

Copy `skills/humanize/references/languages/_template.md` to `<code>.md`, fill it from sources on that
language (never by translating the English or French lists), add it to the tables of this README and of
`SKILL.md`, credit the sources, and add evals under `skills/humanize/evals/<code>.json`.

## Third-party sources

The English and French profiles are adapted from two MIT-licensed skills; their licences are in
`LICENSES/`. The French evals (`skills/humanize/evals/fr.json`) come from `humaniseur-fr` 1.1.3. The
shared rules of `core.md` merge the process sections of both skills.
