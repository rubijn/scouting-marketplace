# Media in notes: source images, video frames, SVG diagrams

**One contract for every picture a skill in this plugin puts in a note.** `daily-scouting`
follows all of it; `skill-note` and `software-note` follow the *source images* part when
they run alone. No `SKILL.md` restates these rules — change them here, and change the
numbers in `scripts/media/_media.py` with them. The reasoning behind the main choices is in
§ Why these choices at the end.

Media are an addition. **A note never fails because of media**: when anything below is
missing or refuses, write the text note as before and say what is missing (§ Fallbacks).

## When

| Note | Images | Frames | Drawn SVG |
| --- | --- | --- | --- |
| Lecture or repo note from `daily-scouting` | yes | yes, for a video | when § Diagrams says so |
| A note `daily-scouting` dispatched to a sibling | yes, added after it returns | no — a video that presents a tool goes in a note of its own | yes |
| `skill-note` / `software-note` run alone | yes | no | no |
| Any note with `sensitivity: restricted` (`vault-layout.md`) | **no** | **no** | yes |

A restricted note's sources are private; copying their pictures spreads them into a second
place. **New notes only**: an existing note gets media only when the user asks for it, note
by note or by folder.

## Where files go

```
$VAULT/_assets/<collection>/<slug>/
  <slug>-01-fig.webp
  <slug>-02-shot.webp
  <slug>-03-frame-04m12s.webp
  <slug>-diagram-01.en.svg   <slug>-diagram-01.fr.svg   <slug>-diagram-01.en.d2
  media.json
```

- **`<collection>`** — `scouting` for `daily-scouting`'s own notes, `software` for
  `software-note`, `skills` for `skill-note`. A dispatched note goes under its writer's
  collection.
- **`<slug>`** — from the **canonical** note's filename, never a translation's:
  `uv run "${CLAUDE_PLUGIN_ROOT}/scripts/media/collect-images.py" slug "<Name>"`. Lowercase
  ASCII kebab-case, 40 characters at most, so a note and anything later published from it
  (an article, a web page) can share a slug.
- **One folder per note, outside the locale folders.** The `en` and `fr` notes embed the
  same files; nothing is copied per locale. The note folders keep only Markdown, so no Base
  sees a media file.
- **Kinds**: `fig` (a figure, chart or diagram from the source), `shot` (a UI screenshot
  from the source), `frame-<mm>m<ss>s` (a video frame), `diagram` (drawn by the skill —
  per locale, because its labels are prose). Source images and frames are never per locale.
- Never write to `daily/_resources/` (the user's own drop zone) and never set
  `attachmentFolderPath`; both belong to the user.

## Embeds and captions

```markdown
![[_assets/scouting/d2/d2-02-fig.svg|720]]
*Figure 1 — The D2 render of a network diagram: users, cell tower, data processor. Source: [d2lang/d2 README](https://github.com/d2lang/d2), retrieved 2026-11-23.*

![[_assets/scouting/some-talk/some-talk-03-frame-04m12s.webp|720]]
*Frame at 4:12 — The slide listing the four pipeline stages. Source: [Some Talk](https://www.youtube.com/watch?v=abc&t=252).*
```

- The full vault path and `|720` on every embed. The slug prefix keeps the filename unique
  vault-wide, which is how Obsidian resolves an embed.
- **A caption line under every embed**: what it shows, then the source and the retrieval
  date (frames: the timestamped URL). **The caption describes only what the picture shows**,
  and the picture must support a sentence of the note — place it in the section that makes
  that claim. A picture that supports nothing is not kept.
- In a translation, the embed is identical and the caption is translated; URLs are not.
  A drawn diagram is embedded per locale: `.en.svg` in the `en` note, `.fr.svg` in the
  `fr` note.
- The `> [!info] Source` callout of a lecture note gains one line saying what was copied:
  `Media: 3 figures from the README, 4 frames from the video (4:12, 7:30, 11:05, 15:40).`

## Source images

Work in a scratch directory per note (`$WORK`) and keep one run ledger (`$LEDGER`) for the
whole run, both in the session scratchpad — never in the vault.

1. **Candidates.** Feed the Markdown the skill already read: `defuddle` output for a page,
   the raw README for a GitHub repo, which keeps the figures `defuddle` sometimes loses (one
   unauthenticated API call; pass `--base-url https://raw.githubusercontent.com/<o>/<r>/HEAD/`
   so relative paths resolve):

   ```bash
   curl -sfH "Accept: application/vnd.github.raw" "https://api.github.com/repos/<o>/<r>/readme" > "$WORK/page.md"
   ```

   ```bash
   M="${CLAUDE_PLUGIN_ROOT}/scripts/media"
   uv run "$M/collect-images.py" candidates --markdown page.md --page-url "<url>" \
     [--base-url "<raw base>"] --work "$WORK"
   ```

   The script drops by rule, with no model: badge, shields.io, workflow badges, avatar,
   gravatar, logo, icon, favicon, emoji, sponsor in the URL or alt; rasters under 320 px on
   a side or under 8 KB; SVGs under 2 KB or icon-sized; anything wider or taller than 5:1;
   exact and perceptual duplicates; unsafe SVGs (§ Diagrams forbids the same things) and
   source SVGs over 200 KB. It prints each candidate's alt and the sentence around it, and
   writes `$WORK/sheet.png`, a numbered contact sheet of 16 tiles at most.

2. **Pick — read the sheet, one image.** Keep an image only if **it shows something the
   note states**: an architecture or flow diagram, a chart or table of results, the UI the
   note describes. Drop hero art, banners, stock photos and team pictures even when they are
   large. `fig` for a figure, `shot` for a UI screenshot.

3. **Write.**

   ```bash
   uv run "$M/collect-images.py" write --work "$WORK" --pick 2:fig,5:shot \
     --out "$VAULT/_assets/<collection>/<slug>" --slug <slug> --note "<canonical path>" \
     --author "<owner>" [--license <SPDX> --license-basis repo|page] --run-ledger "$LEDGER"
   ```

   Pass a licence **only with a basis**: `repo` when the image is a file in the repo tree
   whose licence the probe read, `page` when the page states a licence for its images.
   Otherwise leave it out and the file is `unknown`. The script converts to WebP q80 (long
   side 1600 px), keeps a safe source SVG as SVG, enforces the caps, writes `media.json` and
   prints the embed line for each file. Exit `1` means a cap dropped something — say so in
   the report.

A figure the note needs that is not an `<img>` (a canvas chart) may be taken as a
screenshot of that page region through Chrome, **one per note at most**, saved as `shot`.

## Video frames

The transcript steps the skill already runs come first; frames are an addition. Only
YouTube and other sites `yt-dlp` reads — **never TikTok** (§ Fallbacks).

```bash
uv run "$M/video-frames.py" candidates --url "<video url>" --work "$WORK" \
  [--subs "$WORK/<id>.en.vtt"] [--sections 3:10-5:00,12:00-14:30]
```

- It downloads a ≤720p video-only file to `$WORK`, never into the vault. For a video **over
  20 minutes**, pass `--sections` built from the chapters or transcript ranges the note
  actually covers, so only those parts download.
- Candidates come from transcript cues ("as you can see", "this diagram", "this slide",
  "let me show", "demo", "ce schéma", "à l'écran", "je vous montre"…) at cue + 2 s, chapter
  starts, and frames held 3 s or more (`freezedetect` — usually a slide), falling back to
  scene changes. Near-black, blank and duplicate frames are dropped; 24 at most remain, on
  `sheet.png` (and `sheet-2.png` past 16), each with its timestamp and transcript line.
- **Pick**: keep a frame that shows a slide, a diagram, code or a demo state the note
  describes. Drop talking heads, title cards, transitions.

```bash
uv run "$M/video-frames.py" write --work "$WORK" --pick 3,7,12 \
  --out "$VAULT/_assets/scouting/<slug>" --slug <slug> --note "<canonical path>" --run-ledger "$LEDGER"
uv run "$M/video-frames.py" cleanup --work "$WORK"        # always, even after a failure
```

Frames are WebP at 1280 px, named by timestamp, and always `license: unknown`.

**With frames, the rule for videos is: describe only what the transcript says or a saved
frame shows.** Never what the title suggests.

## Diagrams

**Mermaid stays the default** — it is text, it is translated with the note, and Obsidian
renders it. Draw an SVG **instead of** the mermaid block only when one of these holds:

1. the mechanism is spatial — nested zones, a layered stack with side channels, a physical
   layout — and a flowchart can only show it by distorting it;
2. mermaid was tried and fails: crossed edges, more than about 15 nodes, more than 2 levels
   of subgraphs;
3. the block's directive asks for a polished or visual diagram.

`## How it works` keeps a prose description of the mechanism either way, so the note can
still be searched. One drawn diagram per note and locale.

**How to draw it.** With `d2` installed, write `<slug>-diagram-01.<locale>.d2` next to where
the SVG goes and render it with both palettes:

```bash
d2 --theme 0 --dark-theme 200 --pad 24 <slug>-diagram-01.en.d2 <slug>-diagram-01.en.svg
```

Without `d2`, write the SVG by hand to the same contract.

**Theme contract.** Obsidian shows an embedded SVG as an image: the vault theme's CSS does
not reach it, and the vault theme may be light or dark. So the file must stay readable
whatever colour scheme it is shown in:

- an **opaque rounded background panel** covering the whole viewBox, drawn first;
- `@media (prefers-color-scheme: dark)` swapping the palette (D2's `--dark-theme` writes it);
- text contrast **4.5:1 or more** against the shape behind it, in both schemes; colour is
  never the only carrier of meaning;
- labels as `<text>` in a system font stack (`system-ui, -apple-system, 'Segoe UI',
  sans-serif`), **12 px or more at a 1200 px viewBox width**;
- no `<script>`, `on*` attribute, `<foreignObject>`, `<image>`, external `href` or `url()`,
  `@import`; **150 KB at most**.

**Check before it counts.** An SVG that has not passed this is not written to the vault:

```bash
uv run "$M/check-svg.py" "$VAULT/_assets/<collection>/<slug>/<slug>-diagram-01.en.svg" \
  --out-dir "$WORK/svg-check" --record
```

It renders the SVG as an `<img>` on a light and a dark page, in both schemes (four renders on
one `sheet.png`), and measures contrast, font size, overlapping labels, labels outside the
viewBox, the panel and the forbidden content. **Look at the sheet** and fix what it shows,
**two rounds at most**. Still failing after two: delete the SVG (and its `.d2`), keep
mermaid, and say so in the report. On a clean result `--record` adds the file and its `.d2`
to `media.json` as `license: own`.

## `media.json`

Written by the scripts, one per folder. Each file has `file`, `kind`, `source_url` (the
image), `page_url` (where it was found), `timestamp` (frames), `author`, `license`,
`license_basis`, `retrieved_at`, `bytes`, `width`, `height`, `sha256`, `phash`, `alt`.

- `license` is an SPDX id only with `license_basis: repo` or `page`; else `unknown`. Video
  frames are always `unknown`; drawn diagrams are `own`.
- **Anything published outside the vault may reuse only `own` files and files under a
  permissive SPDX licence** (MIT, Apache-2.0, BSD-*, CC0-1.0, CC-BY-4.0, attribution kept).
  `unknown` never leaves the vault, even when the note is public. Whoever publishes from a
  note checks `media.json` first.

## Caps

Enforced by the scripts, which refuse to write past them:

| Item | Cap |
| --- | --- |
| Source images (`fig` + `shot`) per note | 4 |
| Video frames per note | 6 |
| Media files per note, drawn diagrams not counted | 8 |
| One raster, after conversion | 300 KB |
| The note's folder, every file | 1.5 MB |
| Drawn diagrams | 1 per locale (`.svg`, plus `.d2` when D2 drew it) |
| One run | 25 MB, through `--run-ledger`; past it, no more media this run, and the report says so |

Media stay in plain git — no LFS, no `.gitignore` entry. Revisit when `_assets/` passes
300 MB.

## Fallbacks

| Situation | Do |
| --- | --- |
| No network, or the image host refuses | No media; *Heads up: media skipped (<reason>)* |
| `uv` not installed | No media at all — every script runs through `uv` |
| `yt-dlp` not installed (exit `3`) | No frames; text steps as before. The report says `brew install yt-dlp` **once per run** |
| `ffmpeg` not installed (exit `3`) | No frames; same line, `brew install ffmpeg` |
| TikTok | The text (caption, transcript) comes from `yt-dlp --skip-download`, paced, as `daily-scouting` §5.1 describes; no video file is downloaded. Frames are **viewed in Chrome, not saved**, only when a directive needs them: the model may describe what it saw, the source callout says `frames viewed in Chrome, not saved`, nothing is written. Never `--cookies-from-browser`: it reads every Chrome cookie |
| No transcript | Frames come only from held frames and scene changes; the callout says `no transcript; frames chosen from the picture alone` |
| `d2` not installed | A hand-written SVG under the same contract |
| No browser for the SVG check (exit `4`) | Keep mermaid; draw no SVG. An unchecked SVG is not written |
| Pillow cannot write WebP | The script falls back to `cwebp`, then to JPEG/PNG at the same size cap |
| Re-run on a note with a `media.json` | Nothing is fetched again. Only what is missing is back-filled, like a missing translation |

## Review and report

The reviewer of a note with media also checks that **every embed resolves** to a file in
`_assets/`, **every caption names its source**, and **every picture supports a sentence**
of the note — and that the translation embeds the same files.

Report one `Media:` line per note (`2 fig, 3 frames, 1 diagram — 0.6 MB`) and a `Media
skipped:` line with the reason when something was dropped or not attempted; a run with
media gives its total in MB in the report header.

## Why these choices

- **Media never block a note.** Pictures are an addition to a text note that already stands on
  its own, so every failure falls back to the text note and says what was skipped.
- **One folder per note, outside the locale folders.** The `en` and `fr` notes embed the same
  files; nothing is copied per language, and no Base ever lists a media file.
- **A model picks, rules filter.** The scripts drop badges, logos, tiny and duplicate images by
  rule, then the model picks from one contact sheet. A picture is kept only when it supports a
  sentence of the note.
- **TikTok frames are viewed, never saved.** Each frame is another request to a site that blocks
  bursts, and a saved frame of someone else's video is a copy nobody licensed.
- **Hard caps, enforced by the scripts.** A vault in plain git stays small only if the limits
  are not left to judgement.
- **Licence is recorded, never guessed.** `unknown` is the default; an SPDX id needs a basis
  (`repo` or `page`).
