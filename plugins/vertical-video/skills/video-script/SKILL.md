---
name: video-script
description: >-
  Write the script of a short vertical explainer video (TikTok, Reels, Shorts) from an article, a note or a
  topic: narration.md (the spoken text, one sentence per breath, visual notes) and video.{lang}.md (timed
  table said / on screen / visual, compared hooks, caption and hashtags, the publishing checklist), then a
  pedagogical review by a fresh subagent with a fixed grid; after the render, the subtitles from the real
  word timings. Uses the method of short-form-video-script when it is installed. Use it whenever the author
  wants a video from an article or a note: "make a video script", "script a short for this article",
  "turn this into a TikTok", « fais le script vidéo », « écris la narration », « script de l'épisode {n} »,
  and after the render for "write the subtitles" or « fais le SRT ». It writes text only: it never records,
  renders or publishes.
argument-hint: "[article | note | topic] [episode folder | slug]"
---

# video-script

From a source to a script the author can record, then (after the render) the subtitles. The rules are in
`${CLAUDE_PLUGIN_ROOT}/references/script-rules.md`, the opening in `references/hooks.md`: read both before writing. The production order is in
`references/production.md`; the next skills are `storyboard`, `prompteur` and `video-review`.

- `D` = the episode folder (`${CLAUDE_PLUGIN_ROOT}/references/episode-folder.md`). For a video made from an
  article, the slug is the article's slug.
- The source: an article of the site (`articles.dir` and `articles.file` of `.scouting/site.json`; read the
  version in the video's language and the English one for the facts), a note the author names, or a topic
  with its sources. **No fact, number or name absent from the source.**
- The video language: what the author says, else `channel.language`, else the first of `site.languages`, else ask.

## Steps

1. **Read the source** in full, and its own sources for any claim the hook or the example will rest on. Note
   the dated facts (a state that can change is said with its date) and what is unverified.
2. **Pick the angle.** The single most surprising true fact for the hook; the one idea of the video (15 words
   or less); its example; the limit sentence. List the **new notions** (4 at most). Show the author the angle
   in five lines if it is not obvious.
   Then the **opening** (`hooks.md`): what holds viewers on this subject, 8 openings on different angles, each
   with its first frame. Offer the blind panel (`hooks.md` § 4) and say what it costs, three subagents by
   default; run it when the author wants the best hook. Show the counts with their limits, and your choice.
3. **Write `D/narration.md`**: `# title`, one `##` per beat, one spoken sentence per line (15 words or less,
   one breath), `>` lines for what is on screen and its source, `*key words*` to stress. 65 to 70 s by
   default, never under 60 s (`script-rules.md` § Format). With `short-form-video-script` installed, use its method
   (hook in the first 3 seconds, silent-first, the hook's promise kept, an ending that loops) and ignore what
   it says about its sibling skills or a publishing service; `script-rules.md` wins on conflict.
4. **Write `D/video.<lang>.md`**: header (slug, source, target length, word count, new notions, "left out on
   purpose"), the timed table **time | said | on screen | visual** (headline only on the first screen of each
   board; on-screen text limited to labels), the hooks tried and why one was kept, the caption and 3 to 5 hashtags, the
   publishing checklist. The spoken text lives only in `narration.md`.
5. **Humanise** the narration and the caption once, with the humaniser of the video's language when it is
   installed (`/humanizer:humanize`, in any language; else `humaniseur-fr` for French): spoken register, no AI tics. Never let it
   change a fact or a number.
6. **Fresh review.** Run a subagent that did not write the script, with `script-rules.md` § Review grid
   (R1–R13) and the source. It returns **criterion | remark | proposed fix**. Fix what holds, and show the
   author the script with the remarks and what you changed.
7. **Check** every fact of the hook, narration and caption against the source once more, then stop: give the
   paths, the word count, the length measured by `draft_timing.py` (skill `prompteur`; never words divided by a
   pace), and the next step
   (`storyboard`, or `prompteur` for a video without storyboard). The author validates the script.

## After the render: subtitles

`python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/video-script/scripts/srt_from_timings.py" D --lang <lang>` writes
`D/video.<lang>.srt` from the real word timings (`timing.final.json`, else `timing.json`, else
`video/timings.json` with sentence timings): 32 characters and 2 s at most per subtitle, cut on groups of
meaning, never across two sentences, never an article left alone at the end of a line. Read its `WARN`
lines and fix the narration or the cut, not the limits. The text of the subtitles is the text of
`narration.md`, which already follows what was said (`references/production.md`).

## Never

- a sentence the author cannot say in one breath;
- a hook stronger than the source, or a fact the source does not carry;
- private context: no internal tooling, private notes, employer or customer in a script meant for the public;
- running a publishing command. Dry runs only (`commands.video_dry`), and only when the author asks.
