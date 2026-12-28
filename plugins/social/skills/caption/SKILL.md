---
name: caption
description: >-
  Write the texts that go with a publication: the caption for each platform, the title and description of a YouTube
  video, the hashtags, and the mentions the platform or the law asks for. Use it once a video, a picture or a post is
  ready, or nearly: "write the caption", "the text for TikTok and Instagram", "a title for YouTube", "which hashtags",
  « écris la légende », « le texte de publication », « un titre pour YouTube », « quels hashtags ». Not for the opening of
  the video itself (hook), nor for a LinkedIn draft from an article (publishing), and it never publishes (that is
  publish of the channel plugin).
argument-hint: "[content or folder] [platforms]"
---

# Caption

It adds what the picture does not say. It does not describe what everyone sees, and does not tell the end:
a hint that is only understood afterwards is allowed.

Read `${CLAUDE_PLUGIN_ROOT}/references/rules.md`, the voice sheet, `${CLAUDE_PLUGIN_ROOT}/references/platform-limits.md`, the
content, and two or three captions the account already published.

## Steps

1. **Four things to know**: the platforms, what the content shows, the one idea of the caption, and the one thing hoped
   for (a comment, a save, a visit, nothing). Ask only for what the project does not say.
2. **The first line** is all that most people read, over the video or before the cut. Write five, keep the
   two that rest on different ideas: they make the two captions of step 8. No greeting, no hashtag, no "new video".
3. **The rest** pays for the first line, as short as it can be. At most **one** request, and a real one: a question people
   want to answer. No "comment YES", no "like if". Ending without a request is fine.
4. **Each platform gets its own text**: the room, the links and the hashtags differ, and so does what people come for.
   When the project has one caption for all, write one. YouTube also needs a title: clear to someone who sees neither the
   picture nor the caption, and silent on the punchline.
5. **Hashtags**: three to five where the platform uses them, each one true of the content: the subject first, then
   the words its public really follows. Never a trend that has nothing to do with it. A platform's own rule or the project's wins.
6. **Mentions**: content made with AI, a paid partnership, a gift or an affiliate link, a licence that asks for credit
   (music, picture, font). Say which goes in the text and which is a setting of the platform.
7. **Count, then humanise**, as `rules.md` says, and count again.
8. **Propose** the two captions, each with its text for every platform, and recommend one.

## Where it goes

When `.scouting/site.json` names a `channel.publication`, that file holds the texts the publishing step will send. After
the owner's yes, write them there, **the way the project's other files do**:

- **one block for all** (`## Caption` or `## Légende`): replace the text of that block. Never add a block per network beside
  it: the project's own checks may read only the first one, and the other would go out unchecked;
- **one block per network**: a `text` block under `## TikTok`, `## Instagram` and `## YouTube`, with the title above the
  YouTube text on a line of its own, backticks included: ``Title: `The title` `` (or ``Titre : `Le titre` ``);
- **another language** than the one of that file: give the text in your answer, and ask where it goes.

Run the project's own check afterwards, if it has one. Change nothing else in the file, never mark a text as validated in
the owner's place, and never touch the texts of a video already published.
