---
name: humanize
description: >-
  Remove the signs of AI-generated writing from a text in any language and give it back a human voice,
  with the rules of that language: its AI vocabulary, its calques from English, its typography, its
  register. Profiles ship for English and French; any other language falls back to the shared rules and
  can get its own profile. Use when the user asks to humanize, de-slop or clean up a text that reads like
  ChatGPT or Claude output, to make it sound human or natural, « humaniser », « déslopifier », « enlever
  le slop », or when a publishing step requires a text to go through a humanizer. Rewrites prose only; never
  invents facts.
user-invocable: true
argument-hint: "[text | file path] [--lang code] [--register formal|standard|casual]"
license: MIT
---

# Humanize

One skill for every language. The shared rules are in `references/core.md`; what is specific to a
language (its AI tells, typography, voice, examples) is in `references/languages/<code>.md`.

| Language | Profile | Based on |
| --- | --- | --- |
| English | `references/languages/en.md` | `humanizer` 2.9.1, Siqi Chen (blader/humanizer, MIT) |
| French | `references/languages/fr.md` | `humaniseur-fr` 1.1.3, Samuel Berthe (samber/cc-skills, MIT) |
| any other | none yet: core rules only | `references/languages/_template.md` to add one |

## Steps

1. **Read `references/core.md`** in full. Its rules hold in every language.
2. **Find the language** of the text to rewrite (`--lang` wins; else the text itself, not the
   conversation). Read its profile in full, `references/languages/<code>.md`. No profile: say so and
   follow core § 11.
3. **Find the register** (`--register`, the request, the medium, the author's sample); ask when none
   says it (core § 1).
4. **Run the process** of core § 10 with the profile's patterns: draft, audit (the two questions, in the
   text's language), final version, summary. Deliver what the invocation mode asks for (core § 9).
5. **One pass.** Do not run the skill again on its own output (core § 7).

## Adding a language

Copy `references/languages/_template.md` to `references/languages/<code>.md` and fill it from sources on
that language (a style guide, a corpus study, native editors' observations), never by translating the
English or French lists: a tell in one language is often ordinary in another. Add the row to the table
above and to the plugin README, credit the sources, and add a few evals under `evals/<code>.json`.
