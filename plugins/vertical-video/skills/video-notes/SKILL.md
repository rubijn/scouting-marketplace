---
name: video-notes
description: >-
  Give the author an offline page to go through a rendered video frame by frame and write their own remarks
  on it: stop on a frame, circle what is wrong on the picture, type the remark, save it to a file or copy
  everything with the frame number, the time and the shot; then answer each remark and show the next version
  with what was done. Use it every time a rendered video is handed to the author for approval, when they want
  to comment, annotate or correct a video ("I have remarks on the video", "I need a simple editor to note what
  is wrong", « j'ai des remarques sur le film », « je veux annoter la vidéo », « noter mes remarques image par
  image »), or when they paste the remarks the page copied or point to a saved remarques-….json. Works on any
  video file, with or without a storyboard. For a critique made by Claude, use video-review instead. It never
  changes the video and never publishes.
argument-hint: "[episode folder | slug | path to a video]"
---

# Video notes

`video-review` is Claude's critique; this page is for the **author's** remarks. « Vers 5 secondes, le bras est
bizarre » costs a round of questions; « image 142, zone x 30 à 45 %, y 50 à 62 % » does not.

- `N="${CLAUDE_PLUGIN_ROOT}/skills/video-notes/scripts/notes.py"`. Needs ffmpeg and ffprobe, no network, no server.
- The video: a path, or in an episode folder `D` (`${CLAUDE_PLUGIN_ROOT}/references/episode-folder.md`) the
  newest `D/*.<lang>.mp4`, else the newest `D/*.mp4`.

The page is in French, like the plugin's other pages.

## Steps

1. **Build.** `python3 -I "$N" <video> [--shots <file>] [--title "…"]`. It writes
   `<folder of the video>/.check/notes/<name>-<hash>/index.html`: one folder per version of the video, never
   overwritten. `--shots` names the shots on the page: `D/video/board.json` of a storyboard episode, or any
   JSON with `{"titre": "…", "plans": [{"id": "1", "titre": "…", "debut": 0}]}` (start in seconds). Without
   it the cuts are detected and the shots only numbered. Every frame is written as a picture: at 1080 × 1920
   count about 200 to 400 KB each, so for more than two or three minutes propose an excerpt first.
2. **Show.** Open it (`open <index.html>` on macOS), give the full path, and say in two lines how it works:
   stop on a frame, circle or click what is wrong, write; « Enregistrer » keeps the remarks in a file, « Copier
   mes remarques » puts them in the clipboard, to paste here. Then **wait**.
3. **Read the remarks.** Pasted text, or the saved `remarques-<video>.json` (`notes`: `debut` and `fin` are
   frames, `marques` are points `x, y` or zones `x, y, l, h` in % of the picture). Frame 0 is the first, and
   frame N is `images/N.jpg` on four digits (`0142.jpg`), in the page's folder. For **each** remark look at that frame, at the
   marked place, and at a few frames before and after when it is about a movement. Do not answer from memory.
4. **Answer.** List every remark, in order: what you see there, and the change you propose in the sources, or
   why not. A remark that can be read two ways is a question. General remarks (rhythm, sound, story) count too.
   Change the sources only when the author has asked for the fixes; the video file itself is never edited.
5. **Next version.** Render it under a new file name, then build its page with `--answers <file>`: the page
   then lists each earlier remark with its answer, « Voir l'image » and « Encore à revoir ».

   ```json
   {"film": "previous.mp4", "remarques": [
     {"image": "142", "texte": "the author's words, unchanged", "reponse": "what was done, or why not", "voir": 150}]}
   ```

   `voir` is a frame of the **new** version, where the change can be judged: check it on `images/`, since a new
   edit shifts the numbers. Leave no remark out, not even one that was refused.

## What to know

- The remarks live in that browser until they are saved or copied: a private window or another browser does not
  have them. « Ouvrir » takes a saved file back, also on the page of another version.
- The page plays `video.mp4`, a copy. A source a browser cannot play frame for frame (HEVC, ProRes, variable
  frame rate, rotated phone video) is re-encoded for the page, at a constant rate; the script says so. The frame
  numbers are then those of the copy: use the time to find the place in the source.
- An HDR source looks pale on the page: colours are not judged there.
- `.check/` never goes into git. Do not delete an earlier page: it is the history of the remarks.
