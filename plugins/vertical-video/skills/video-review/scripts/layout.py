#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow>=10"]
# ///
"""Step 2 of video-review: measure the layout of every frame from the OCR of extract.py.

    uv run layout.py <work dir> [--srt video.fr.srt] [--safe 250,400,150] [--small 24]
                     [--useful 120,780] [--diagram-min 0.80,0.35]

Reads <work dir>/ocr.jsonl and frames/. Writes:
  layout.json     per frame: caption block (lines, top, bottom, gap to the graphic above), flags
  layout.md       the summary the agent reads: caption anchoring, collisions, safe zones, small or
                  low-contrast text, text near the edges
  texts.md        every distinct on-screen text with first/last time, for the spelling pass
  annotated/      flagged frames with boxes drawn (green caption, blue text, red flag, red zones)

Caption lines are found by matching the OCR against the SRT (the caption shows a few words of the
active cue). Without an SRT, a centred line in the lower 60 % of the frame counts as a caption.

Diagram box (references/boards.md § 3): on every settled frame, the bounding box of the drawn pixels between the
headline (large text in the upper part) and the caption block, channel layer and captions masked. Reported in px,
in % of the useful width (--useful x0,x1: the safe zone of the channel, 120..780 px) and of the frame height.
It is flagged `diagram-small` only with --diagram-min W,H (starting values 0.80,0.35, kept in the channel's
style.json → schema; 35 % may not fit the safe zones with a headline and two caption lines). --small is the
smallest OCR text height: default 24 px; a storyboard video with boards asks 32 px (style.json texte_min_px).
"""
import argparse, json, re, statistics, unicodedata
from collections import defaultdict
from pathlib import Path
from PIL import Image, ImageDraw

COLLIDE_PX = 16      # caption closer than this to the graphic above = collision
FLOAT_PX = 160       # caption farther than this from the graphic above = floating
SMALL_PX = 24        # OCR box height under this = too small on a phone (--small; boards.md § 3 says 32 for board videos)
HEAD_PX = 56         # an OCR line at least this tall in the upper 45 % = the headline, above the diagram
EDGE_PX = 20
TRANSITION_S = 0.6  # after a cut, elements are still entering: no caption-gap or contrast verdict


def norm(s):
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^A-Z0-9]+", " ", s.upper()).strip()


def parse_srt(path):
    cues = []
    if not path or not Path(path).exists():
        return cues
    for block in re.split(r"\n\s*\n", Path(path).read_text(encoding="utf-8").strip()):
        lines = block.strip().splitlines()
        m = next((re.match(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)", l) for l in lines if "-->" in l), None)
        if not m:
            continue
        g = list(map(int, m.groups()))
        s = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
        e = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        text = " ".join(l for l in lines if "-->" not in l and not l.strip().isdigit())
        cues.append({"s": s, "e": e, "text": text})
    return cues


def cue_window(cues, t):
    """Normalised text of the cues around t (the caption can lag or lead the cue a little)."""
    near = [c["text"] for c in cues if c["s"] - 0.6 <= t <= c["e"] + 0.6]
    return norm(" ".join(near))


def frame_time(path):
    return float(re.search(r"t_(\d+\.\d+)", path).group(1))


def rel_lum(rgb):
    def ch(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(img, box):
    x, y, w, h = box
    crop = img.crop((max(0, x), max(0, y), min(img.width, x + w), min(img.height, y + h))).resize((max(1, w // 2), max(1, h // 2)))
    data = crop.get_flattened_data() if hasattr(crop, "get_flattened_data") else crop.getdata()
    lums = sorted(rel_lum(p) for p in data)
    if len(lums) < 4:
        return None
    lo, hi = lums[len(lums) // 10], lums[-max(1, len(lums) // 50)]
    return (hi + 0.05) / (lo + 0.05)


def content_mask(img, exclude):
    """Rows x cols booleans (at half resolution) of pixels that are drawn content, not background.
    Background = a dark, low-saturation grid (dark channel styles): low luminance and low saturation."""
    small = img.convert("RGB").resize((img.width // 2, img.height // 2))
    W, H = small.size
    px = small.load()
    mask = [[False] * W for _ in range(H)]
    for yy in range(H):
        for xx in range(W):
            r, g, b = px[xx, yy]
            mx, mn = max(r, g, b), min(r, g, b)
            if mx > 85 or (mx > 50 and mx - mn > 40):
                mask[yy][xx] = True
    for (x, y, w, h) in exclude:
        for yy in range(max(0, y // 2), min(H, (y + h) // 2 + 1)):
            row = mask[yy]
            for xx in range(max(0, x // 2), min(W, (x + w) // 2 + 1)):
                row[xx] = False
    return mask


def gap_above(mask, block, top_limit=40):
    """Pixels between the top of the caption block and the lowest content above it, within the
    caption's horizontal span widened by 60 px. None when nothing is above."""
    x0 = max(0, (block["x"] - 60) // 2)
    x1 = min(len(mask[0]), (block["x"] + block["w"] + 60) // 2)
    for yy in range(block["top"] // 2 - 1, top_limit // 2, -1):
        if sum(mask[yy][x0:x1]) >= 3:
            return block["top"] - yy * 2
    return None


def diagram_box(mask, top, bottom, min_px=3):
    """Bounding box (full-resolution px) of the drawn content between rows top and bottom, or None. A row or a
    column counts when it has at least min_px content pixels (half resolution), so stray dots do not widen it."""
    y0, y1 = max(0, top // 2), min(len(mask), bottom // 2)
    if y1 - y0 < 4:
        return None
    rows = [yy for yy in range(y0, y1) if sum(mask[yy]) >= min_px]
    if not rows:
        return None
    cols = [0] * len(mask[0])
    for yy in rows:
        for xx, v in enumerate(mask[yy]):
            cols[xx] += v
    xs = [xx for xx, n in enumerate(cols) if n >= min_px]
    if not xs:
        return None
    return {"x": xs[0] * 2, "y": rows[0] * 2, "w": (xs[-1] - xs[0] + 1) * 2, "h": (rows[-1] - rows[0] + 1) * 2}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("work")
    ap.add_argument("--srt")
    ap.add_argument("--safe", default="250,400,150", help="top,bottom,right unsafe bands in px")
    ap.add_argument("--small", type=int, default=SMALL_PX, help="smallest OCR text height in px (board videos: 32)")
    ap.add_argument("--useful", default="120,780", help="x0,x1 of the useful (safe) width, for the diagram box")
    ap.add_argument("--diagram-min", help="W,H: flag a diagram under these shares of the useful width and the height")
    a = ap.parse_args()
    work = Path(a.work)
    st, sb, sr = map(int, a.safe.split(","))
    small_px = a.small
    ux0, ux1 = map(int, a.useful.split(","))
    dmin = tuple(map(float, a.diagram_min.split(","))) if a.diagram_min else None
    cues = parse_srt(a.srt)
    frames = [json.loads(l) for l in (work / "ocr.jsonl").read_text().splitlines() if l.strip()]
    if not frames:
        raise SystemExit("ocr.jsonl is empty: run extract.py first")
    W, H = frames[0]["width"], frames[0]["height"]
    cuts_file = work / "cuts.json"
    cuts = [c["t"] for c in json.loads(cuts_file.read_text())["cuts"]] if cuts_file.exists() else []
    in_transition = lambda t: any(c - 0.05 <= t <= c + TRANSITION_S for c in cuts)

    # text present on most frames = the channel layer (wordmark, topic, level): exempt from size rules
    seen = defaultdict(int)
    for f in frames:
        for l in f["lines"]:
            seen[norm(l["text"])] += 1
    persistent = {k for k, n in seen.items() if n >= 0.6 * len(frames)}

    texts = {}
    results = []
    best_contrast, contrast_where = {}, {}
    ann_dir = work / "annotated"
    ann_dir.mkdir(exist_ok=True)
    for old in ann_dir.glob("*.jpg"):
        old.unlink()

    for f in frames:
        t = frame_time(f["file"])
        window = cue_window(cues, t)
        caps, others, flags = [], [], []
        for l in f["lines"]:
            n = norm(l["text"])
            if not n:
                continue
            cx, cy = l["x"] + l["w"] / 2, l["y"] + l["h"] / 2
            centred = abs(cx - W / 2) < 0.14 * W and cy > 0.4 * H
            is_cap = centred and ((window and n in window) or (not cues and l["h"] >= 40))
            (caps if is_cap else others).append(l)
            k = n if not is_cap else None
            if k and k not in persistent:
                e = texts.setdefault(k, {"text": l["text"], "first": t, "last": t, "conf": l["conf"], "h": l["h"]})
                e["last"] = t
                e["conf"] = min(e["conf"], l["conf"])
            # rules on every line
            if l["y"] < st and n not in persistent:
                flags.append(("safe-top", l["text"]))
            if l["y"] + l["h"] > H - sb:
                flags.append(("safe-bottom", l["text"]))
            if l["x"] + l["w"] > W - sr:
                flags.append(("safe-right", l["text"]))
            if l["x"] < EDGE_PX or l["x"] + l["w"] > W - EDGE_PX:
                flags.append(("edge", l["text"]))
            if l["h"] < small_px and n not in persistent:
                flags.append(("small", f'{l["text"]} ({l["h"]} px)'))
            if l["conf"] < 0.5:
                flags.append(("ocr-unsure", f'{l["text"]} (conf {l["conf"]:.2f}): read this frame by eye'))

        if len(caps) > 1:
            caps.sort(key=lambda l: l["y"], reverse=True)
            block_lines = [caps[0]]
            for l in caps[1:]:
                upper = block_lines[-1]
                if upper["y"] - (l["y"] + l["h"]) < 0.8 * upper["h"]:
                    block_lines.append(l)
                else:
                    others.append(l)
            caps = block_lines

        trans = in_transition(t)
        img = Image.open(f["file"]).convert("RGB")
        if not trans:
            for l in caps + others:
                n = norm(l["text"])
                c = contrast(img, (l["x"], l["y"], l["w"], l["h"]))
                if c is not None and n not in persistent:
                    best_contrast[n] = max(best_contrast.get(n, 0), c)
                    contrast_where.setdefault(n, (t, l["text"]))

        block = None
        if caps:
            caps.sort(key=lambda l: l["y"])
            block = {"lines": len(caps), "top": min(l["y"] for l in caps), "bottom": max(l["y"] + l["h"] for l in caps),
                     "x": min(l["x"] for l in caps), "w": max(l["x"] + l["w"] for l in caps) - min(l["x"] for l in caps),
                     "text": " / ".join(l["text"] for l in caps)}
            block["center"] = (block["top"] + block["bottom"]) / 2
            pad = [(l["x"] - 8, l["y"] - 8, l["w"] + 16, l["h"] + 16) for l in caps]
            mask = content_mask(img, pad + [(0, 0, W, 40)])
            block["gap"] = None if trans else gap_above(mask, block)

        diagram = None
        if not trans:   # the central diagram: drawn pixels between the headline and the caption block
            if not caps:
                mask = content_mask(img, [(0, 0, W, 40)])
            for l in f["lines"]:   # the channel layer is not the diagram
                if norm(l["text"]) in persistent:
                    for yy in range(max(0, (l["y"] - 8) // 2), min(len(mask), (l["y"] + l["h"] + 8) // 2 + 1)):
                        row = mask[yy]
                        for xx in range(max(0, (l["x"] - 8) // 2), min(len(row), (l["x"] + l["w"] + 8) // 2 + 1)):
                            row[xx] = False
            heads = [l for l in others if l["h"] >= HEAD_PX and l["y"] < 0.45 * H and norm(l["text"]) not in persistent]
            top = max([st] + [l["y"] + l["h"] + 8 for l in heads])
            bottom = (block["top"] - 8) if block else H - sb
            diagram = diagram_box(mask, top, bottom)
            if diagram:
                diagram["w_useful"] = round(diagram["w"] / (ux1 - ux0), 3)
                diagram["h_frame"] = round(diagram["h"] / H, 3)
                if dmin and (diagram["w_useful"] < dmin[0] or diagram["h_frame"] < dmin[1]):
                    flags.append(("diagram-small", f'{diagram["w"]}×{diagram["h"]} px = {100 * diagram["w_useful"]:.0f} % of '
                                                   f'the useful width, {100 * diagram["h_frame"]:.0f} % of the height '
                                                   f'(min {100 * dmin[0]:.0f} %, {100 * dmin[1]:.0f} %)'))

        res = {"t": t, "file": f["file"], "caption": block, "diagram": diagram, "flags": flags, "transition": trans}
        results.append(res)

        g = block["gap"] if block else None
        if flags or (g is not None and (g <= COLLIDE_PX or g >= FLOAT_PX)):
            d = ImageDraw.Draw(img, "RGBA")
            d.rectangle((0, 0, W, st), fill=(255, 0, 0, 40))
            d.rectangle((0, H - sb, W, H), fill=(255, 0, 0, 40))
            d.rectangle((W - sr, 0, W, H), fill=(255, 0, 0, 40))
            for l in others:
                d.rectangle((l["x"], l["y"], l["x"] + l["w"], l["y"] + l["h"]), outline=(80, 160, 255, 255), width=3)
            for l in caps:
                d.rectangle((l["x"], l["y"], l["x"] + l["w"], l["y"] + l["h"]), outline=(60, 220, 90, 255), width=4)
            if diagram:
                d.rectangle((diagram["x"], diagram["y"], diagram["x"] + diagram["w"], diagram["y"] + diagram["h"]),
                            outline=(230, 80, 230, 255), width=3)
            if block and block.get("gap") is not None:
                y0 = block["top"] - block["gap"]
                d.line((block["x"] - 40, y0, block["x"] + block["w"] + 40, y0), fill=(255, 60, 60, 255), width=4)
            img.save(ann_dir / Path(f["file"]).name, quality=85)

    (work / "layout.json").write_text(json.dumps(results, indent=1, ensure_ascii=False))

    # --- summary
    out = [f"# Layout · {len(results)} frames · {W}×{H}", "",
           f"Unsafe bands: top {st} px, bottom {sb} px, right {sr} px. Collision ≤ {COLLIDE_PX} px, floating ≥ {FLOAT_PX} px. "
           f"Small text < {small_px} px.", ""]
    capf = [r for r in results if r["caption"]]
    if capf:
        out += ["## Caption block", "", "| lines | frames | top (min–max) | centre (min–max) | bottom (min–max) | gap to graphic (min–max) |", "|---|---|---|---|---|---|"]
        by_n = defaultdict(list)
        for r in capf:
            by_n[r["caption"]["lines"]].append(r["caption"])
        for n in sorted(by_n):
            cs = by_n[n]
            gaps = [c["gap"] for c in cs if c["gap"] is not None]
            rng = lambda k: f'{min(c[k] for c in cs):.0f}–{max(c[k] for c in cs):.0f}'
            out.append(f'| {n} | {len(cs)} | {rng("top")} | {rng("center")} | {rng("bottom")} | '
                       + (f"{min(gaps)}–{max(gaps)}" if gaps else "–") + " |")
        # which edge stays put across line counts = the anchor the template uses
        if len(by_n) > 1:
            med = {k: {n: statistics.median(c[k] for c in cs) for n, cs in by_n.items()} for k in ("top", "center", "bottom")}
            spread = {k: max(v.values()) - min(v.values()) for k, v in med.items()}
            anchor = min(spread, key=spread.get)
            out += ["", f"Median position by line count moves by: top {spread['top']:.0f} px, centre {spread['center']:.0f} px, "
                        f"bottom {spread['bottom']:.0f} px → the caption is anchored on its **{anchor}**."]
            if anchor != "top":
                out.append("A caption under a graphic should be anchored on its top (fixed gap under the graphic), "
                           "so extra lines grow downward instead of climbing onto the graphic.")
        out.append("")

    counts = defaultdict(lambda: defaultdict(list))
    for r in results:
        for kind, msg in r["flags"]:
            counts[kind][msg].append(r["t"])
    # caption gap: one verdict per caption text, on the median of its settled frames
    per_cap = defaultdict(list)
    for r in capf:
        if r["caption"]["gap"] is not None:
            per_cap[(r["caption"]["text"], r["caption"]["lines"])].append((r["t"], r["caption"]["gap"]))
    for (text, n), items in per_cap.items():
        gm = statistics.median(g for _, g in items)
        msg = f"{n} line(s), median {gm:.0f} px under the graphic: {text}"
        if gm <= COLLIDE_PX:
            counts["caption-collision"][msg] = [t for t, _ in items]
        elif gm >= FLOAT_PX:
            counts["caption-floating"][msg] = [t for t, _ in items]
    for n, c in best_contrast.items():
        if c < 3.0:
            t, raw = contrast_where[n]
            counts["contrast"][f"{raw} (best {c:.1f}:1 over its frames)"] = [t]

    diags = [r["diagram"] for r in results if r.get("diagram")]
    if diags:
        med = lambda k: statistics.median(d[k] for d in diags)
        out += ["## Diagram box (boards.md § 3)", "",
                f"Drawn content between the headline and the caption, on {len(diags)} settled frames: median "
                f'{med("w"):.0f} × {med("h"):.0f} px = {100 * med("w_useful"):.0f} % of the useful width ({ux0}–{ux1} px), '
                f'{100 * med("h_frame"):.0f} % of the height, {100 * med("w") * med("h") / (W * H):.1f} % of the frame; '
                f'smallest {min(d["w"] for d in diags)} × {min(d["h"] for d in diags)} px. '
                + ("Flagged under " + " × ".join(f"{100 * v:.0f} %" for v in dmin) + "." if dmin else
                   "Not flagged (pass --diagram-min 0.80,0.35 for the board starting values)."), ""]
    out += ["## Flags", "", "Times are frame times in seconds; open frames/t_<time>.jpg or annotated/ to look.", ""]
    if not counts:
        out.append("None.")
    for kind in sorted(counts):
        msgs = counts[kind]
        out.append(f"### {kind} · {len(msgs)} item(s)")
        for msg, ts in sorted(msgs.items(), key=lambda kv: kv[1][0]):
            when = f"{ts[0]:.2f}s" if len(ts) == 1 else f"{ts[0]:.2f}–{ts[-1]:.2f}s ({len(ts)} frames)"
            out.append(f"- {when} · {msg}")
        out.append("")
    out.append(f"Annotated frames: {ann_dir}")
    (work / "layout.md").write_text("\n".join(out) + "\n")

    tl = ["# On-screen text (captions excluded) · for the spelling pass", "",
          "OCR runs without language correction, but it drops or changes accents: check every accent on the frame itself.", "",
          "| first | last | min conf | height | text |", "|---|---|---|---|---|"]
    for e in sorted(texts.values(), key=lambda e: e["first"]):
        tl.append(f'| {e["first"]:.2f} | {e["last"]:.2f} | {e["conf"]:.2f} | {e["h"]} | {e["text"].replace("|", "¦")} |')
    (work / "texts.md").write_text("\n".join(tl) + "\n")
    print((work / "layout.md").read_text())


if __name__ == "__main__":
    main()
