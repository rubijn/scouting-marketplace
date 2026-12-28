---
name: voice
description: >-
  Write or update the voice sheet of an account or of a character: the few habits, words and refusals that make
  its texts recognisable, taken from real texts, or from a character sheet or a short interview when there are none.
  One file in the project, which the other skills of this plugin read. Use it when the user wants texts to sound
  like them, like their brand or like one of their characters: "build my voice", "make it sound like me", "how does
  this character write", "it doesn't sound like us", « fais la fiche de voix », « trouve le ton du compte », « comment
  écrirait ce personnage », « ça ne me ressemble pas ». Not for rewriting one text (that is humanize), nor for a voice
  recorded or synthesised.
argument-hint: "[account or character] [texts or folder]"
---

# Voice sheet

A voice is found in texts, not in adjectives. "Warm and authentic" tells a writer nothing; "opens on a small fact,
never uses an exclamation mark" does. Read `${CLAUDE_PLUGIN_ROOT}/references/rules.md` and
`${CLAUDE_PLUGIN_ROOT}/skills/voice/references/voice-sheet.md` first.

## Steps

1. **Whose voice**, and what it will sign. One sheet per voice. If one exists, start from it and say what changes.
2. **Gather.** Look first at what the project holds: published captions, replies, articles, scripts. Five to ten texts
   are enough, three is the floor (confidence medium at most below five). Best: what the person said or wrote without help. Leave out what somebody else wrote.
   - **Texts written with an AI, then approved and published by the author:** usable, since they were accepted, but they
     also carry the habits of the AI. Keep a habit only when it is a choice (a rule of the project, a correction the author
     made). `basis: approved texts`, confidence medium at most, and ask for three texts typed without help.
   - **No text by the author:** ask three things, one at a time: a text they like and why, words they would never use,
     who they talk to. `basis: interview`, confidence medium at most.
   - **A character:** read its sheet, its story and the scenes it is in. What it wants, how it reacts and what it
     refuses become the way it writes. The proof of a point is then a scene, not a quote. The author decides, so propose;
     `basis: character sheet`, confidence medium until the author has validated lines of it.
   - **Texts that disagree:** show the two voices with a quote of each and ask which one to keep.
3. **Read them for six things**, and keep a quote, or a scene, for each point: the words; the sentences (length, openings,
   fragments); the devices (questions, images, humour and its target); the build (opening, end, line breaks); the
   distance to the reader; what is never there. The last one often says the most.
4. **Keep five to seven signatures.** Test each: would a text that breaks it sound wrong? If not, cut it.
5. **Try it.** Write one short text on a subject the source never treated, from the sheet alone, and put it in front
   of the author, beside a real one when there is one. "What sounds wrong?" is the only question. Fix the rule that would have prevented
   it, not the text. Two rounds at most: after that, better texts are missing, not rules.
6. **Show the sheet** and write the file after the author's yes. Quotes in it come from the texts, word for word, and
   name no private person.

A living person other than the user: only with their agreement, and never to write as if they had signed.
