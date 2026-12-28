# The voice sheet

One Markdown file per voice: an account, or a character who signs texts. Two voices are never mixed in one sheet.

## Where it is

`.scouting/voices/<name>.md`, from the root of the project, committed there. `<name>` is the short name of the account
or of the character, in lower case. An account that writes in two languages has one sheet, with `language: fr, en` and
what changes from one to the other under **By place**. A project whose sheet already lives elsewhere keeps it, and says where in its
`AGENTS.md`.

**Which one applies**, in this order: the one the user names; the only one there is; the one whose `signs` covers the
text to write. Still not clear: ask. Never take an average of two.

## Its form

Rules someone can follow, as short as they can be: a section with nothing to say is left out. A line that would be true of any account is removed.

```markdown
---
name: my-channel
language: fr
signs: captions, profile, replies
basis: 8 texts by the author, 2026-01-31      # or: approved texts; character sheet; interview
confidence: high                              # high, medium, low
---

# Voice — My Channel

## Signatures
Five to seven habits that make a text recognisable, each one checkable on a text.
1. Opens on a small fact, already under way.
2. Short sentences, then a long one.

## Never
- An exclamation mark.
- "Discover", "incredible", "don't miss".

## Words
What it says, what it calls things, the register, how it addresses the reader (in French: tu or vous).

## How it is built
How it opens, how it ends, line breaks, emoji (which, how many) and hashtags.

## By place
Only what changes: caption, profile, reply, bad news, and tu or vous when it depends on the place.

## Same idea, two ways
| Any account | This voice |
| --- | --- |
| Our new video is online! | … |

## Real lines
Two to four short quotes that sound right. For a character, or for texts written with an AI, lines the author
validated, with where they come from.

## Not known yet
What the texts do not show. A skill that needs it asks, it does not invent.
```

## How the other skills read it

**Never**, **Signatures** and **Same idea, two ways** on every text; **By place** for the place it is written for. With
`confidence: low`, stay plain, and say that the voice is a first guess.
