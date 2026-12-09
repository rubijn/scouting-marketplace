# Boards: a screen that builds up

Rules for the composition of a storyboard video. All thresholds are **starting values**: the tooling
**warns**, it never fails on them, until the author has reviewed a pilot episode and fixed them in
`storyboard.json` → `seuils` (and the channel's `style.json` → `schema`). Say so when you show a warning.

## 1. A board that builds up

A **board** (`tableau`) is a central visual that stays on screen over several storyboard screens. Within
a board, each screen **adds, underlines or transforms** one element of the previous one, never replaces
it. Change boards only when the idea changes. At most **4 boards per episode**, hook and end included.
Transition panel, evidence card and headline go **per board**; between two screens of one board, no
transition: only the new element moves (which keeps "a change every 2 to 4 s").

`gen.py` gives each screen its `tableau` in `board.json`; `storyboard.py init` copies it. A screen
without `tableau` is a board of its own.

**Floor per board.** The reading runs on along a board: `r` is carried from screen to screen (each
element read in its order of arrival, shifted by where its screen starts in the board), and only the
**last screen of the board** must reach it; the other screens keep their caption floor. This assumes a
mandatory element stays on the board until the board ends; an element that leaves earlier belongs on its
own board. The hook always stands alone.

## 2. Written text does not repeat the voice

Outside captions, a screen carries **at most 8 readable words**, and they are **labels of the diagram**
(names, numbers, units), not a rewording of the spoken sentence. The two-line headline is set **once per
board** and stays. Without sound, captions and labels carry the idea together.

## 3. The diagram is big

The central visual covers **at least 80 % of the useful width and 35 % of the height** of the frame; no
diagram text is under **32 px** high at 1080 × 1920. 35 % may not fit the safe zones with a headline and
two caption lines: measure it, and fix the value for your channel. Thresholds live in the channel's
`style.json` → `schema` (`largeur_min`, `hauteur_min`, `texte_min_px`, `zone_utile_x`); `video-review`
measures them with `layout.py --diagram-min W,H --small N`.

## 4. Read while the voice speaks

The picture held without voice stays under **10 % of the duration**, and no hold goes more than **1 s
beyond its breath** inside a board (a hold at a board change is allowed). A screen that needs more than its
voice **reveals its elements along the voice**, or keeps its element on screen during the next screen of
the same board, where its reading can go on. The fix is always in the composition, never a faster voice
and never a cut breath.

## Thresholds

`storyboard.json` → `seuils` (defaults in `storyboard.py`, `SEUILS`):

| key | default | warns when |
| --- | --- | --- |
| `tableaux_max` | 4 | more distinct boards (hook and end included) |
| `mots_max` | 8 | a screen's element texts have more readable words (headline counted apart, captions never) |
| `tenue_max_s` | 1.0 | a hold goes more than this beyond its breath inside a board |
| `tenue_part_max` | 0.10 | holds beyond their breaths pass this share of the total |
| `respirations` | `?` 1.0 · `.` 0.6 · `:` `,` 0.35 | scripted breath by final mark |

A warning is a design question, not a number to silence: a long hold inside a board means reveal on the
voice or keep the element on the next screen, not a longer silence.
