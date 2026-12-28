---
name: video-notes
description: >-
  Give the author an offline page to watch a video frame by frame, stop on a frame, circle what is wrong, write
  a remark and copy all of them back with their frame numbers; then take the remarks one by one, and show on the
  next version what was done about each. Works on any video file, vertical or not, with or without a storyboard.
  Use it whenever a rendered video is shown to its author, and when they want to comment, annotate or correct a
  video: "let me review the video", "a player where I can leave remarks", "I have remarks on the film",
  « page de relecture », « lecteur vidéo avec remarques », « je veux annoter la vidéo », « relire le film image
  par image », or when they paste remarks this page copied. The remarks are the author's; for a critical review
  made by the agent, use `video-review`. It never edits the video, never publishes.
argument-hint: "[video file] [storyboard.json]"
---

# Video notes

"At the moment where it turns, it is odd" costs a round trip. A frame number, a shot and a circled area do not.

`N="${CLAUDE_PLUGIN_ROOT}/skills/video-notes/scripts/video_notes.py"`. It needs ffmpeg. The page is in French,
like the plugin's other pages.

## Steps

1. **Build.** `python3 -I "$N" <video> <folder> [--storyboard <storyboard.json>] [--title "…"]`. The folder is new
   for every version of the video: `D/.check/notes-<version>/` in an episode folder
   (`${CLAUDE_PLUGIN_ROOT}/references/episode-folder.md`), else next to the video. It holds one JPEG per frame, so
   it never goes into git. With a storyboard, the timeline shows the shots; both formats named at the top of the
   script are read.
2. **Show.** Open `index.html` headless once (no script error, the first frame visible), then for the author
   (`open <folder>/index.html` on macOS), and give the path. Say in one sentence how it works: stop on a frame,
   drag to circle, write, « Copier mes remarques », paste. **Then stop and wait.**
3. **Take the remarks one by one.** Each line gives the frame, the time, the shot and the circled area in % of
   the frame. Look at that frame in `images/` before answering. Every remark gets an answer: done, or why not.
   Several remarks with one cause are fixed at the cause.
4. **Next version.** Write `answers.json` (`{"film": "<former file>", "remarques": [{"image", "texte", "reponse",
   "voir"}]}`; `voir` = the frame of the new version where the answer is seen) and build the page of the new
   version with `--answers`. The author sees each remark beside its answer and can reopen it.

A new version of a video takes a new file name: a player keeps the former picture of a rewritten file.

## Limits

Remarks live in the browser that wrote them: « Enregistrer » writes them to a file, « Ouvrir » reads it back on
another computer. A codec the browser cannot play (HEVC outside Safari, ProRes) still shows its frames, not its
playback: give an H.264 copy.
