# Channel style

The channel style is the project's own: `.scouting/site.json` → `videos.style` is the path of its
`style.json`, whose folder usually also holds `style.css`, the channel overlay and the fonts. This plugin does not ship one: it reads a few keys
and checks a few rules that hold whatever the look.

## Constants a style should fix

Decide them once; they do not change from one video to the next.

| Element | Decide |
| --- | --- |
| Background, ink, accent, a second accent (one "pending / unverified" element per beat at most), muted, card | colours with a contrast of 4.5:1 or more for text |
| Headlines | two lines, the second in the accent carries the claim |
| Card text | a monospace for labels and figures |
| Channel layer (every frame) | progress bar, brand mark, topic label, level or series number |
| Evidence card | one per board: a real screenshot in a browser frame, a label and monospace rows, or a computed chart |
| Source chip | « Source · name » under the card whenever a sourced claim is on screen |
| Transition | one panel between two boards, never between two screens of one board |
| Highlight | a rounded frame drawn over the part being said, **measured on the rendered text** |
| Captions | word by word, about 3 words, the spoken word in the accent; each group stays at least 0.5 s + 0.3 s per word |
| End | the call to the full article, then a loop to the first frame |
| Fonts | embedded with their licence (for example OFL), so a render is identical on any machine |

Every value shown on screen is **computed or taken from the source**, never drawn by eye.

## Motion

One curve for everything is what makes a video look generated. Give each **role** its curve, in the code the episodes
share, so that nobody has to think of it. Starting values, to tune with the skill `motion-takes`:

| Role | Curve |
| --- | --- |
| An element arrives | fast start, long tail (`expo.out`, about 0.5 s) |
| An element leaves | accelerates, shorter than the arrival (`power2.in`, about 0.2 s) |
| An element moves | eases both ways (`power3.inOut`) |
| A figure or a sign pops in | spring, damping ratio about 0.7 |
| An object one turns or pushes | spring, damping ratio about 0.6 |
| A bar or a gauge that carries a value | `expo.out`, or a spring of damping ratio 1 |
| Progress bar, constant speed | linear |

- **A value never passes its target**: a bar that bounces to 74 % while the voice says 70 % shows a wrong figure.
- **Opacity and colour never bounce**, only position, scale and rotation.
- **A text that has landed is still**: it is being read.
- **A spring is a formula of the time**, never a step-by-step simulation: the renderer draws frames in any order, and two
  renders must give the same picture. Two tweens of one property never overlap, for the same reason.

## Captions and title frame

- The caption block is **anchored by its top**, at a fixed gap **under the lowest element of the
  diagram** (card or source chip), computed per scene; it grows downwards. A block anchored by its bottom
  climbs onto the card when it has 3 lines and floats far below it when it has 1.
- **2 lines at most.** A group that would take 3 lines is split (preferably) or set at a smaller size the
  style fixes; never an overlap, and the bottom stays above the unsafe bottom band.
- Line count is **measured on the rendered text**, fonts loaded, not estimated from characters; the
  composition fails when a group passes 2 lines.
- The highlight frame is measured on the rendered word or group, with the same margin on both sides.

## `style.json` keys read by the tooling

```json
{
  "caption": {"words": 3, "upper": true},
  "schema": {"largeur_min": 0.80, "hauteur_min": 0.35, "texte_min_px": 32, "zone_utile_x": [120, 780]}
}
```

`video-review` passes `schema` to `layout.py` (`--diagram-min largeur_min,hauteur_min --small
texte_min_px --useful zone_utile_x`). Without a `schema`, it uses its defaults (24 px smallest text, no
diagram size check).

## HyperFrames, safely

Videos are rendered with HyperFrames (skills `hyperframes`, `hyperframes-cli`, `hyperframes-registry` of
`heygen-com/hyperframes`, Apache-2.0). Its defaults talk to a vendor's services; use it this way:

- run the CLI only at a **pinned version** (through the skill's launcher with `--cli-version`, or
  `npx hyperframes@<version>`), never a floating latest, never a global install;
- **telemetry disabled** (`telemetry disable`, `HYPERFRAMES_NO_TELEMETRY=1`); never send usage notes or
  feedback;
- **local render only**: no `share`, `publish`, `cloud` or serverless render, no vendor account or voice,
  no paid feature;
- no command that sends frames to a third-party API (for example an automatic locate on a cloud model);
- a registry block is read before it is used, like any third-party code.
