---
name: motion-takes
description: >-
  Let the author compare several renders of the same video to choose or tune its animations: finds the moments
  where the renders differ, then opens an offline page that shows one moment at a time, zoomed, in a loop and in
  slow motion, where a key switches from one version to the other at the same place of the screen; the author
  picks a version per moment, writes a remark and copies the choices. Use it whenever two or more versions of a
  movement, an easing, a speed or a transition have to be judged, instead of sending the videos or putting them
  side by side: "compare the animations", "which easing is better", "tune the animations", "this move is too
  stiff", « compare les animations », « règle les animations », « ce mouvement est trop sec », « quelle version
  de l'animation », or when the author pastes the choices the page copied. For remarks on a single render use
  video-notes; for a critique made by Claude use video-review. It never changes a video and never publishes.
argument-hint: "[episode folder | slug | renders to compare]"
---

# Motion takes

What `voice-takes` is to the voice, for movement. Two versions of an animation differ for half a second, in a small
part of the picture: side by side, the author has to watch every screen at once and sees nothing. Shown in a loop,
enlarged, in the same place, the difference is obvious.

- `M="${CLAUDE_PLUGIN_ROOT}/skills/motion-takes/scripts/motion_takes.py"`. Needs ffmpeg and ffprobe, no network, no server.
- `D` = the episode folder (`${CLAUDE_PLUGIN_ROOT}/references/episode-folder.md`). Without one, any folder holding the
  renders.

The page is in French, like the plugin's other pages.

## Steps

1. **Render the versions.** Two to four, of the same video: same size, same rate, same duration, same voice. Only the
   movement changes, and each version has one idea that can be said in a few words (« without springs »). Render them as
   the project does, into `D/.check/motion/`, never over the published file or the master. The current version is always
   one of them.
2. **Find the moments.** `python3 -I "$M" find <current.mp4> <other.mp4> …` lists every stretch where a render
   differs from the first: time, strength, zone of the picture. Keep 5 to 7, the ones that show each kind of
   movement, not the strongest: a strong difference is often a mere fade. Say how many you left out.
3. **Look.** For each moment kept, extract a few frames of every version (`ffmpeg -ss … -vf fps=15,tile=8x1`) and read
   them. A defect seen there (a text over another, an element left behind) is fixed in the sources before the author
   sees the page.
4. **Write `D/motion-takes.json`.** The keys are described at the top of the script. Per moment: 1 to 4 s, from just
   before the movement to just after it is settled; `look`, one sentence in the author's language that says what each
   version does, without saying which is better; `crop` around the diagram, with the same proportions from one moment to
   the next when possible.
5. **Build and show.** `python3 -I "$M" build D` writes `D/.check/motion/index.html`. Open it (`open <path>` on macOS)
   and give the path. In the reply: the one moment where the difference shows most, to start with, and how to switch
   (the letter of a version). Say that you have seen still frames, not the movement: **the author judges**. If two
   versions look the same to you, say it.
6. **Ask for the verdict at normal speed.** Slow motion shows what changes; normal speed says whether the public will
   see it. A difference seen only in slow motion is a result: make it stronger and render again, or drop it.
7. **Choices.** The author clicks « Copier mes choix » and pastes, or simply answers. Write each `choice` (and `note`) in
   `D/motion-takes.json`. A remark is a request: answer each one. Different versions may win at different moments: build
   that mix in the sources, render it, and show it as a new version.
8. **Make it last.** Apply the choice in the sources. A choice meant for every video goes into the channel's motion table
   (`${CLAUDE_PLUGIN_ROOT}/references/channel-style.md`, « Motion »), after the author says so. Videos already published
   are not rendered again for it.

## What to know

- The page plays the files where they are: a render deleted, moved or replaced changes the page. Build again after a new
  render.
- The author's choices live in that browser until they are copied; they are kept when the page is built again with the
  same renders and the same number of moments.
- Sound is off: this page judges the picture. The timing on the voice is checked on the video itself.
- Versioned: `motion-takes.json`. Not versioned: the renders and `.check/`.
