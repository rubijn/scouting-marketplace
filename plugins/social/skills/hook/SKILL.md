---
name: hook
description: >-
  Find the opening of one piece of content: the first seconds of a video, with or without a voice, the first line
  of a post, a cover, a title. Proposes several openings that work in different ways, says what each rests on in the
  content and what to watch after publishing. Use it whenever the user looks for a hook or says that people leave at
  the start: "find a hook", "how should this video open", "first three seconds", "a title for this", « trouve une
  accroche », « comment ouvrir la vidéo », « les gens partent au début », « une accroche pour ce post ». Not for the full
  script of a narrated explainer (video-script of vertical-video, which has its own hook step), nor for studying other
  accounts (video-benchmark).
argument-hint: "[content or folder] [platform]"
---

# Hook

An opening makes someone want the next second, and the content pays for it. It is taken from the content, never
stuck on top of it.

Read `${CLAUDE_PLUGIN_ROOT}/references/rules.md`, the voice sheet, and the content itself in full: script, storyboard,
synopsis or film. For a text, `${CLAUDE_PLUGIN_ROOT}/references/platform-limits.md` says where it may be cut.

Nothing made yet, only a subject: say so, work from the facts the owner gives or that you check, with their source, and
call the openings a first draft.

## Steps

1. **The place.** What is seen before anyone chooses to stay: the first frame and first two seconds of a video; the
   first line of a text before it is cut; a cover at the size of a thumb.
2. **The raw material.** List what the content really holds: the most surprising thing, what is at stake, the most
   exact detail, the moment people will recognise, the picture that raises a question. Nothing worth it: say that the
   content is the problem, not its opening, and stop there. An opening already chosen goes in the list with the others: say
   what changing it would cost (a line to rewrite, or a film to make again).
3. **Write at least five openings that work in different ways**, not five wordings of one. Leave out the ways the content
   does not hold: news or an explanation rarely has a character or an action under way.

   | It works by | Fails when |
   | --- | --- |
   | an open question: something is seen, its cause is not | the answer is empty, or comes at once |
   | a contradiction: the opposite of what one expects | it is said to shock, and is not true |
   | a stake: something is about to break, be lost, be found out | the stake is inflated |
   | an exact detail, odd enough to ask why | the number needs an explanation |
   | recognition: a moment the viewer has lived | it is about everybody |
   | the middle of the action: no setup | one needs the setup to understand |
   | a mistake, seen before the character sees it | nothing comes of it |
   | a gap between two states | too good to be believed |

4. **Write them for the place:**
   - **a video**: what is on screen at frame one and moving, what is heard, what is written. Three layers that add up
     and never repeat each other. It must hold with the sound off;
   - **a video without a voice**: the picture alone carries it. Describe the frame, the movement and the instant of the
     first event; written text only if the picture is not understood without it;
   - **a text**: the first line, whole before the cut, with no greeting and no description of the image.
5. **Drop** the ones that promise what the content does not show, that need the title or the caption to be
   understood, that break the voice when there are words, or that give away what makes one stay. News is the exception: its
   first line may well be the answer. Give no score: a mark given by a model does not tell a good
   opening from a bad one.
6. **Propose three**, each with the way it works, what it rests on in the content, and its risk. Recommend one. The
   others are worth keeping: write them where the project keeps its hooks, else leave them in your answer.
7. **Not sure which?** Offer `panel`: it throws out the openings people do not understand. It does not predict views.

## After publishing

For a video, the real answer is the retention curve: the share still there at 2 or 3 seconds, against the account's own videos of
the same kind, at the same age. Say which figure to read and when. One thing changed per video, or nothing is learned.
With `channel` installed, `/channel:stats` reads it. A
text or a cover has no such curve: compare what the platform does give, the opening rate or the replies, with the same care.
