"""Shared helpers for the media scripts: caps, conversion, hashing, contact sheet, media.json.

Imported by collect-images.py and video-frames.py, which run under `uv run` with their own
PEP 723 dependencies (Pillow, imagehash). The contract these helpers enforce is
references/media.md; change the numbers there and here together.

Exit codes shared by every media script:
    0 done   1 partial (caps hit, some files dropped)   2 bad input
    3 a required tool is missing   4 no browser available
"""

from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from typing import NoReturn

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageStat

# ── Caps (references/media.md § Caps) ───────────────────────────────────────────
CAP_SOURCE_IMAGES = 4            # fig + shot per note
CAP_FRAMES = 6                   # frame per note
CAP_MEDIA_TOTAL = 8              # fig + shot + frame per note (diagrams not counted)
CAP_RASTER_BYTES = 300 * 1024    # one raster after conversion
CAP_FOLDER_BYTES = 1536 * 1024   # every file in _assets/<collection>/<slug>/
CAP_RUN_BYTES = 25 * 1024 * 1024 # one scouting run, tracked through --run-ledger
CAP_SOURCE_SVG = 200 * 1024      # a source SVG kept as SVG
CAP_SHEET_TILES = 16             # tiles on one contact sheet

LONG_SIDE = {"fig": 1600, "shot": 1600, "frame": 1280}
WEBP_QUALITY = 80

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
COLLECTIONS = ("scouting", "software", "skills")
USER_AGENT = "Mozilla/5.0 (compatible; scouting-media/1.1)"

OK, PARTIAL, BAD_INPUT, TOOL_MISSING, NO_BROWSER = 0, 1, 2, 3, 4


def die(msg: str, code: int = BAD_INPUT) -> NoReturn:
    print(msg, file=sys.stderr)
    raise SystemExit(code)


def today() -> str:
    return dt.date.today().isoformat()


def slugify(name: str) -> str:
    """Lowercase ASCII kebab-case, 40 characters at most."""
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    if len(text) > 40:
        text = text[:40].rsplit("-", 1)[0] if "-" in text[:40] else text[:40]
    return text.strip("-")


def check_out_dir(out: pathlib.Path, slug: str) -> str:
    """Validate _assets/<collection>/<slug>/ and return the vault-relative prefix."""
    if not SLUG_RE.match(slug) or len(slug) > 40:
        die(f"bad slug {slug!r}: lowercase ASCII kebab-case, 40 characters at most")
    if out.name != slug or out.parent.name not in COLLECTIONS or out.parent.parent.name != "_assets":
        die(f"--out must be <vault>/_assets/<{'|'.join(COLLECTIONS)}>/{slug}, got {out}")
    return f"_assets/{out.parent.name}/{slug}"


# ── media.json ─────────────────────────────────────────────────────────────────
def load_manifest(out: pathlib.Path, slug: str) -> dict:
    path = out / "media.json"
    if path.is_file():
        return json.loads(path.read_text())
    return {"slug": slug, "collection": out.parent.name, "note": None, "files": []}


def save_manifest(out: pathlib.Path, manifest: dict) -> None:
    manifest["updated_at"] = today()
    out.mkdir(parents=True, exist_ok=True)
    (out / "media.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")


def next_index(manifest: dict) -> int:
    used = [int(m.group(1)) for f in manifest["files"]
            if (m := re.search(r"-(\d{2})-(?:fig|shot|frame)", f["file"]))]
    return max(used, default=0) + 1


def folder_bytes(out: pathlib.Path) -> int:
    return sum(p.stat().st_size for p in out.glob("*") if p.is_file()) if out.is_dir() else 0


# ── Hashes ─────────────────────────────────────────────────────────────────────
def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def phash(img: Image.Image) -> str:
    import imagehash
    return str(imagehash.phash(img.convert("RGB")))


def phash_distance(a: str, b: str) -> int:
    import imagehash
    return imagehash.hex_to_hash(a) - imagehash.hex_to_hash(b)


# ── Rasters ────────────────────────────────────────────────────────────────────
def open_first_frame(data: bytes) -> Image.Image:
    img = Image.open(io.BytesIO(data))
    img.seek(0)  # animated GIF / WebP / APNG: keep the first frame
    img = ImageOps.exif_transpose(img)
    if img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGBA" if "transparency" in img.info or img.mode in ("LA", "P") else "RGB")
    return img


def is_flat(img: Image.Image) -> tuple[bool, str]:
    """Near-black, or no edges at all (blank, fade, heavy blur). Used on video frames."""
    grey = img.convert("L")
    grey.thumbnail((320, 320))
    if ImageStat.Stat(grey).mean[0] < 16:
        return True, "near-black"
    edges = ImageStat.Stat(grey.filter(ImageFilter.FIND_EDGES))
    if edges.stddev[0] < 3:
        return True, "blank or blurred"
    return False, ""


def _encode_webp(img: Image.Image, quality: int) -> bytes:
    buf = io.BytesIO()
    try:
        img.save(buf, "WEBP", quality=quality, method=6)
        return buf.getvalue()
    except (OSError, KeyError, ValueError):
        return _encode_cwebp(img, quality)


def _encode_cwebp(img: Image.Image, quality: int) -> bytes:
    if not shutil.which("cwebp"):
        raise OSError("no WebP encoder: Pillow failed and cwebp is not on PATH")
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = pathlib.Path(tmp, "in.png"), pathlib.Path(tmp, "out.webp")
        img.save(src, "PNG")
        subprocess.run(["cwebp", "-quiet", "-q", str(quality), str(src), "-o", str(dst)], check=True)
        return dst.read_bytes()


def _encode_fallback(img: Image.Image) -> tuple[bytes, str]:
    buf = io.BytesIO()
    if img.mode == "RGBA":
        img.save(buf, "PNG", optimize=True)
        return buf.getvalue(), "png"
    img.convert("RGB").save(buf, "JPEG", quality=82, optimize=True, progressive=True)
    return buf.getvalue(), "jpg"


def convert_raster(img: Image.Image, kind: str) -> tuple[bytes, str] | None:
    """WebP q80 at the kind's long side; shrink until it fits CAP_RASTER_BYTES, else None."""
    long_side = LONG_SIDE[kind]
    work = img.copy()
    work.thumbnail((long_side, long_side), Image.LANCZOS)
    for quality, scale in ((WEBP_QUALITY, 1.0), (70, 1.0), (60, 0.85), (55, 0.7), (50, 0.55)):
        step = work if scale == 1.0 else work.resize(
            (max(1, int(work.width * scale)), max(1, int(work.height * scale))), Image.LANCZOS)
        try:
            data, ext = _encode_webp(step, quality), "webp"
        except (OSError, subprocess.CalledProcessError):
            data, ext = _encode_fallback(step)
        if len(data) <= CAP_RASTER_BYTES:
            return data, ext
    return None


# ── SVG safety (source SVGs kept as SVG, and drawn diagrams) ─────────────────────
SVG_FORBIDDEN = [
    (re.compile(r"<script", re.IGNORECASE), "<script>"),
    (re.compile(r"\son[a-z]+\s*=", re.IGNORECASE), "on* event attribute"),
    (re.compile(r"<foreignObject", re.IGNORECASE), "<foreignObject>"),
    (re.compile(r"""(?:xlink:)?href\s*=\s*["']\s*(?:https?:|//|javascript:)""", re.IGNORECASE), "external href"),
    (re.compile(r"""url\(\s*["']?\s*(?:https?:|//)""", re.IGNORECASE), "external url()"),
    (re.compile(r"@import", re.IGNORECASE), "@import"),
    (re.compile(r"<image\b", re.IGNORECASE), "<image> element"),
]


def svg_problems(text: str) -> list[str]:
    return [label for pattern, label in SVG_FORBIDDEN if pattern.search(text)]


def svg_dimensions(text: str) -> tuple[float, float] | None:
    m = re.search(r"viewBox\s*=\s*[\"']\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)", text)
    if m:
        return float(m.group(1)), float(m.group(2))
    w = re.search(r"<svg[^>]*\swidth\s*=\s*[\"']([\d.]+)", text)
    h = re.search(r"<svg[^>]*\sheight\s*=\s*[\"']([\d.]+)", text)
    return (float(w.group(1)), float(h.group(1))) if w and h else None


# ── Run ledger ──────────────────────────────────────────────────────────────────
def ledger_read(path: pathlib.Path | None) -> int:
    if path and path.is_file():
        return int(json.loads(path.read_text()).get("bytes", 0))
    return 0


def ledger_add(path: pathlib.Path | None, added: int) -> None:
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"bytes": ledger_read(path) + added}) + "\n")


# ── Contact sheet ───────────────────────────────────────────────────────────────
def contact_sheet(tiles: list[tuple[int, Image.Image | None, str]], dest: pathlib.Path) -> None:
    """Numbered grid, 4 columns. Each tile: (number, image or None for a placeholder, label)."""
    tw, th, pad, label_h, cols = 360, 240, 12, 26, 4
    rows = max(1, -(-len(tiles) // cols))
    sheet = Image.new("RGB", (cols * (tw + pad) + pad, rows * (th + label_h + pad) + pad), "#202124")
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.load_default(size=16)
        big = ImageFont.load_default(size=26)
    except TypeError:  # Pillow < 10.1
        font = big = ImageFont.load_default()
    for i, (number, img, label) in enumerate(tiles):
        x = pad + (i % cols) * (tw + pad)
        y = pad + (i // cols) * (th + label_h + pad)
        draw.rectangle([x, y, x + tw, y + th], fill="#3c4043")
        if img is not None:
            thumb = img.convert("RGBA")
            thumb.thumbnail((tw, th))
            backdrop = Image.new("RGBA", thumb.size, "#ffffff")  # transparent PNGs stay visible
            backdrop.alpha_composite(thumb)
            sheet.paste(backdrop.convert("RGB"), (x + (tw - thumb.width) // 2, y + (th - thumb.height) // 2))
        else:
            draw.text((x + 12, y + th // 2 - 10), "no preview", fill="#e8eaed", font=font)
        draw.rectangle([x, y, x + 44, y + 34], fill="#d93025")
        draw.text((x + 6, y + 2), str(number), fill="#ffffff", font=big)
        draw.text((x + 2, y + th + 4), label[:44], fill="#e8eaed", font=font)
    dest.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(dest, "PNG")


# ── The shared `write` step ────────────────────────────────────────────────────
def parse_pick(raw: str, default_kind: str | None) -> list[tuple[int, str]]:
    picks = []
    for part in filter(None, (p.strip() for p in raw.split(","))):
        number, _, kind = part.partition(":")
        kind = kind or default_kind or ""
        if not number.isdigit() or kind not in ("fig", "shot", "frame"):
            die(f"bad --pick item {part!r}: expected N or N:fig|shot")
        picks.append((int(number), kind))
    return picks


def mmss(seconds: float) -> str:
    s = round(seconds)
    return f"{s // 60:02d}m{s % 60:02d}s"


def write_picks(*, candidates_path: pathlib.Path, picks: list[tuple[int, str]], out: pathlib.Path,
                slug: str, note: str | None, author: str | None, license_: str, license_basis: str,
                ledger: pathlib.Path | None) -> int:
    prefix = check_out_dir(out, slug)
    doc = json.loads(candidates_path.read_text())
    by_number = {c["number"]: c for c in doc["candidates"]}
    manifest = load_manifest(out, slug)
    if note:
        manifest["note"] = note
    saved_hashes = {f.get("sha256") for f in manifest["files"]}
    counts = {"fig": 0, "shot": 0, "frame": 0}
    for f in manifest["files"]:
        if f["kind"] in counts:
            counts[f["kind"]] += 1
    index = next_index(manifest)
    written, dropped = [], []
    out.mkdir(parents=True, exist_ok=True)

    for number, kind in picks:
        cand = by_number.get(number)
        if cand is None:
            dropped.append(f"#{number}: no such candidate")
            continue
        if cand["sha256"] in saved_hashes:
            dropped.append(f"#{number}: already in media.json")
            continue
        sources = counts["fig"] + counts["shot"]
        total = sources + counts["frame"]
        if kind in ("fig", "shot") and sources >= CAP_SOURCE_IMAGES:
            dropped.append(f"#{number}: cap of {CAP_SOURCE_IMAGES} source images reached")
            continue
        if kind == "frame" and counts["frame"] >= CAP_FRAMES:
            dropped.append(f"#{number}: cap of {CAP_FRAMES} frames reached")
            continue
        if total >= CAP_MEDIA_TOTAL:
            dropped.append(f"#{number}: cap of {CAP_MEDIA_TOTAL} media files reached")
            continue

        raw_path = pathlib.Path(cand["path"])
        width, height = cand.get("width"), cand.get("height")
        if cand.get("format") == "svg":
            data, ext = raw_path.read_bytes(), "svg"
        else:
            img = open_first_frame(raw_path.read_bytes())
            result = convert_raster(img, kind)
            if result is None:
                dropped.append(f"#{number}: over {CAP_RASTER_BYTES // 1024} KB even after shrinking")
                continue
            data, ext = result
            with Image.open(io.BytesIO(data)) as done:
                width, height = done.size

        if folder_bytes(out) + len(data) > CAP_FOLDER_BYTES:
            dropped.append(f"#{number}: folder would pass {CAP_FOLDER_BYTES // 1024} KB")
            continue
        if ledger_read(ledger) + len(data) > CAP_RUN_BYTES:
            dropped.append(f"#{number}: run budget of {CAP_RUN_BYTES // (1024 * 1024)} MB spent")
            continue

        label = f"frame-{mmss(cand['timestamp'])}" if kind == "frame" else kind
        name = f"{slug}-{index:02d}-{label}.{ext}"
        (out / name).write_bytes(data)
        ledger_add(ledger, len(data))
        index += 1
        counts[kind] += 1
        saved_hashes.add(cand["sha256"])
        frame = kind == "frame"
        entry = {
            "file": name,
            "kind": kind,
            "source_url": cand.get("source_url"),
            "page_url": cand.get("page_url"),
            "timestamp": cand.get("timestamp") if frame else None,
            "author": author,
            "license": "unknown" if frame else license_,
            "license_basis": None if frame or license_ == "unknown" else license_basis,
            "retrieved_at": today(),
            "bytes": len(data),
            "width": width,
            "height": height,
            "sha256": cand["sha256"],
            "phash": cand.get("phash"),
            "alt": cand.get("alt"),
        }
        manifest["files"].append(entry)
        written.append(entry)

    save_manifest(out, manifest)
    for entry in written:
        print(f"wrote {prefix}/{entry['file']}  ({entry['bytes'] // 1024} KB)")
        print(f"  embed: ![[{prefix}/{entry['file']}|720]]")
    for line in dropped:
        print(f"dropped {line}")
    print(f"folder: {folder_bytes(out) // 1024} KB of {CAP_FOLDER_BYTES // 1024} KB; "
          f"run: {ledger_read(ledger) // 1024} KB of {CAP_RUN_BYTES // 1024} KB" if ledger else
          f"folder: {folder_bytes(out) // 1024} KB of {CAP_FOLDER_BYTES // 1024} KB")
    print("RESULT: " + ("partial" if dropped else "done"))
    return PARTIAL if dropped else OK
