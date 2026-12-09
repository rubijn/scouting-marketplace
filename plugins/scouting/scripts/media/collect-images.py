# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow>=11", "imagehash==4.3.2", "playwright==1.62.0"]
# ///
"""Pick the images worth keeping from a page the skill already read, and save them.

Two steps, so the model chooses between them with one look at one image:

    uv run collect-images.py candidates --markdown page.md --page-url URL --work DIR
        [--base-url URL]
        Parses ![alt](src) and <img src> from defuddle Markdown or a raw README, drops
        badges, logos, avatars, icons and decoration by rule, downloads the rest, drops
        what is too small, too thin or a duplicate, and writes DIR/candidates.json plus
        DIR/sheet.png — a numbered contact sheet of at most 16 tiles.

    uv run collect-images.py write --work DIR --pick 2:fig,5:shot
        --out <vault>/_assets/<collection>/<slug> --slug <slug>
        [--note PATH] [--author NAME] [--license SPDX --license-basis repo|page]
        [--run-ledger FILE]
        Converts the picked candidates to WebP, enforces the caps of references/media.md,
        writes them next to media.json and prints the embed line for each.

    uv run collect-images.py slug "Note Name"
        Prints the slug for a note name (lowercase ASCII kebab-case, 40 chars at most).

Exit codes: 0 done, 1 partial (some files dropped by a cap), 2 bad input.
Source SVGs are previewed through a local Chrome when one is available; nothing is ever
downloaded except the images themselves.
"""

from __future__ import annotations

import argparse
import html
import json
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from PIL import Image

import _media as m

MD_IMAGE = re.compile(r"!\[([^\]]*)\]\(\s*<?([^)\s>]+)>?(?:\s+[\"'][^\"']*[\"'])?\s*\)")
MD_REF_IMAGE = re.compile(r"!\[([^\]]*)\]\[([^\]]+)\]")
MD_REF_DEF = re.compile(r"^\s*\[([^\]]+)\]:\s*<?(\S+?)>?(?:\s+.*)?$", re.MULTILINE)
HTML_IMG = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
HTML_ATTR = re.compile(r"""\b(src|alt|data-src|data-canonical-src)\s*=\s*(["'])(.*?)\2""", re.IGNORECASE | re.DOTALL)

DECORATION = re.compile(
    r"badge|shields\.io|badgen\.net|/actions/workflows/|avatar|gravatar|"
    r"avatars\.githubusercontent\.com|logo|favicon|emoji|sponsor|\bicons?\b|[-_/]icons?[-_./]",
    re.IGNORECASE)
MIN_SIDE, MIN_RASTER_BYTES, MIN_SVG_BYTES, MAX_ASPECT = 320, 8 * 1024, 2 * 1024, 5.0
MAX_DOWNLOAD = 20 * 1024 * 1024
PHASH_DUPLICATE = 5


def find_images(markdown: str) -> list[dict]:
    """Every image reference, in document order, with its alt and the text around it."""
    refs = {k.lower(): v for k, v in MD_REF_DEF.findall(markdown)}
    found = []
    lines = markdown.splitlines()
    for lineno, line in enumerate(lines):
        hits = [(mt.start(), mt.group(1), mt.group(2)) for mt in MD_IMAGE.finditer(line)]
        hits += [(mt.start(), mt.group(1), refs.get(mt.group(2).lower(), ""))
                 for mt in MD_REF_IMAGE.finditer(line)]
        for tag in HTML_IMG.finditer(line):
            attrs = {k.lower(): v for k, _, v in HTML_ATTR.findall(tag.group(0))}
            src = attrs.get("data-canonical-src") or attrs.get("src") or attrs.get("data-src") or ""
            hits.append((tag.start(), html.unescape(attrs.get("alt", "")), html.unescape(src)))
        for _, alt, src in sorted(hits):
            if src:
                found.append({"alt": alt.strip(), "src": src.strip(), "context": context(lines, lineno)})
    return found


def context(lines: list[str], lineno: int) -> str:
    """The sentence around an image: its own line without markup, else the nearest text line."""
    def clean(text: str) -> str:
        text = HTML_IMG.sub("", MD_IMAGE.sub("", text))
        text = re.sub(r"<[^>]+>|\[([^\]]*)\]\([^)]*\)", r"\1", text)
        return re.sub(r"\s+", " ", text).strip(" #*-|>")
    own = clean(lines[lineno])
    if len(own) > 20:
        return own[:200]
    for offset in (-1, 1, -2, 2, -3):
        j = lineno + offset
        if 0 <= j < len(lines) and len(clean(lines[j])) > 20:
            return clean(lines[j])[:200]
    return own[:200]


def resolve(src: str, base: str) -> str | None:
    if src.startswith("data:"):
        return None
    url = urllib.parse.urljoin(base, src)
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ("http", "https"):
        return None
    # github.com/<o>/<r>/blob/<ref>/<path> renders an HTML page; the file is on raw.
    gh = re.match(r"^https://github\.com/([^/]+)/([^/]+)/(?:blob|raw)/(.+)$", url)
    if gh:
        return f"https://raw.githubusercontent.com/{gh.group(1)}/{gh.group(2)}/{gh.group(3)}"
    return url


def download(url: str) -> tuple[bytes, str] | str:
    req = urllib.request.Request(url, headers={"User-Agent": m.USER_AGENT, "Accept": "image/*,*/*;q=0.5"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            ctype = resp.headers.get("Content-Type", "").split(";")[0].strip().lower()
            data = resp.read(MAX_DOWNLOAD + 1)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return f"download failed ({getattr(exc, 'code', None) or exc.__class__.__name__})"
    if len(data) > MAX_DOWNLOAD:
        return "over 20 MB"
    return data, ctype


def looks_svg(data: bytes, ctype: str, url: str) -> bool:
    head = data[:512].lstrip().lower()
    return "svg" in ctype or url.lower().split("?")[0].endswith(".svg") or head.startswith(b"<svg") or (
        head.startswith(b"<?xml") and b"<svg" in data[:2048].lower())


def launch_browser():
    """Bundled Chromium, then Chrome, then Edge. Never downloads."""
    try:
        from playwright.sync_api import Error as PlaywrightError
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None, None
    pw = sync_playwright().start()
    for kwargs in ({}, {"channel": "chrome"}, {"channel": "msedge"}):
        try:
            return pw, pw.chromium.launch(**kwargs)
        except PlaywrightError:
            continue
    pw.stop()
    return None, None


def rasterize_svgs(items: list[dict]) -> None:
    """Preview PNGs for source SVGs, for the contact sheet and the perceptual hash."""
    svgs = [c for c in items if c["format"] == "svg"]
    if not svgs:
        return
    pw, browser = launch_browser()
    if browser is None:
        for c in svgs:
            c["note"] = "SVG, no browser for a preview: judge it by alt and context"
        return
    try:
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        for c in svgs:
            page.goto(pathlib.Path(c["path"]).resolve().as_uri())
            preview = pathlib.Path(c["path"]).with_suffix(".preview.png")
            page.locator("svg").first.screenshot(path=str(preview), timeout=5000)
            c["preview"] = str(preview)
    except Exception as exc:  # noqa: BLE001 — a preview is a convenience, never a failure
        for c in svgs:
            c.setdefault("note", f"SVG preview failed ({exc.__class__.__name__})")
    finally:
        browser.close()
        pw.stop()


def cmd_candidates(args) -> int:
    markdown = args.markdown.read_text(errors="replace")
    base = args.base_url or args.page_url
    work: pathlib.Path = args.work
    (work / "raw").mkdir(parents=True, exist_ok=True)
    kept, rejected = [], []
    seen_urls: set[str] = set()

    for ref in find_images(markdown):
        url = resolve(ref["src"], base)
        why = None
        if url is None:
            why = "inline data URI or unsupported scheme"
        elif url in seen_urls:
            why = "same URL already listed"
        elif DECORATION.search(url) or DECORATION.search(ref["alt"]):
            why = "decoration (badge, logo, avatar, icon, sponsor)"
        if why:
            rejected.append({"src": ref["src"], "reason": why})
            continue
        seen_urls.add(url)
        got = download(url)
        if isinstance(got, str):
            rejected.append({"src": url, "reason": got})
            continue
        data, ctype = got
        item = {"source_url": url, "page_url": args.page_url, "alt": ref["alt"],
                "context": ref["context"], "sha256": m.sha256(data), "bytes": len(data)}
        if looks_svg(data, ctype, url):
            text = data.decode("utf-8", errors="replace")
            dims = m.svg_dimensions(text)
            problems = m.svg_problems(text)
            if problems:
                why = "unsafe SVG: " + ", ".join(problems)
            elif len(data) > m.CAP_SOURCE_SVG:
                why = f"SVG over {m.CAP_SOURCE_SVG // 1024} KB"
            elif len(data) < MIN_SVG_BYTES:
                why = "SVG under 2 KB (icon-sized)"
            elif dims and min(dims) < MIN_SIDE and max(dims) < 2 * MIN_SIDE:
                why = f"SVG {dims[0]:.0f}x{dims[1]:.0f}, too small"
            elif dims and max(dims) / max(min(dims), 1) > MAX_ASPECT:
                why = "aspect over 5:1 (banner or divider)"
            item.update(format="svg", width=dims[0] if dims else None, height=dims[1] if dims else None)
        else:
            try:
                img = m.open_first_frame(data)
            except Exception:  # noqa: BLE001 — not an image Pillow can read
                rejected.append({"src": url, "reason": f"not a readable image ({ctype or 'no type'})"})
                continue
            item.update(format="raster", width=img.width, height=img.height, phash=m.phash(img))
            if len(data) < MIN_RASTER_BYTES:
                why = "under 8 KB"
            elif min(img.size) < MIN_SIDE:
                why = f"{img.width}x{img.height}, under {MIN_SIDE} px on a side"
            elif max(img.size) / min(img.size) > MAX_ASPECT:
                why = "aspect over 5:1 (banner or divider)"
        if why:
            rejected.append({"src": url, "reason": why})
            continue
        dup = next((k for k in kept if k["sha256"] == item["sha256"] or (
            item.get("phash") and k.get("phash") and m.phash_distance(item["phash"], k["phash"]) <= PHASH_DUPLICATE)), None)
        if dup:
            rejected.append({"src": url, "reason": f"duplicate of #{dup['number']}"})
            continue
        item["number"] = len(kept) + 1
        ext = "svg" if item["format"] == "svg" else "img"
        item["path"] = str((work / "raw" / f"{item['number']:02d}.{ext}").resolve())
        pathlib.Path(item["path"]).write_bytes(data)
        kept.append(item)

    overflow = kept[m.CAP_SHEET_TILES:]
    kept = kept[:m.CAP_SHEET_TILES]
    for item in overflow:
        rejected.append({"src": item["source_url"], "reason": f"past the {m.CAP_SHEET_TILES}-tile sheet"})
    rasterize_svgs(kept)
    for item in kept:
        if item["format"] == "svg" and item.get("preview"):
            with Image.open(item["preview"]) as prev:
                item["phash"] = m.phash(prev)

    tiles = []
    for item in kept:
        img = None
        src = item.get("preview") or (item["path"] if item["format"] == "raster" else None)
        if src:
            img = m.open_first_frame(pathlib.Path(src).read_bytes())
        size = f"{item['width']:.0f}x{item['height']:.0f}" if item.get("width") else "?"
        tiles.append((item["number"], img, f"{item['format']} {size}"))
    sheet = work / "sheet.png"
    if tiles:
        m.contact_sheet(tiles, sheet)
    (work / "candidates.json").write_text(json.dumps(
        {"page_url": args.page_url, "candidates": kept, "rejected": rejected}, indent=2, ensure_ascii=False) + "\n")

    print(f"{len(kept)} candidate(s), {len(rejected)} rejected by rule")
    for item in kept:
        print(f"  #{item['number']}  {item['format']:6} alt={item['alt'][:60]!r}")
        print(f"       context: {item['context'][:140]}")
        if item.get("note"):
            print(f"       note: {item['note']}")
    for r in rejected:
        print(f"  rejected {r['src'][:90]} — {r['reason']}")
    print(f"sheet: {sheet.resolve()}" if tiles else "sheet: none (no candidate left)")
    return m.OK


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("candidates")
    c.add_argument("--markdown", type=pathlib.Path, required=True, help="defuddle output or a raw README")
    c.add_argument("--page-url", required=True, help="where the images were found (goes into media.json)")
    c.add_argument("--base-url", help="base for relative src (default: --page-url)")
    c.add_argument("--work", type=pathlib.Path, required=True, help="scratch directory for this note")
    w = sub.add_parser("write")
    w.add_argument("--work", type=pathlib.Path, required=True)
    w.add_argument("--pick", required=True, help="e.g. 2:fig,5:shot")
    w.add_argument("--out", type=pathlib.Path, required=True, help="<vault>/_assets/<collection>/<slug>")
    w.add_argument("--slug", required=True)
    w.add_argument("--note", help="vault-relative path of the canonical note")
    w.add_argument("--author")
    w.add_argument("--license", default="unknown", help="SPDX id, only with a basis; else unknown")
    w.add_argument("--license-basis", choices=["repo", "page"])
    w.add_argument("--run-ledger", type=pathlib.Path, help="scratch JSON that totals bytes across the run")
    s = sub.add_parser("slug")
    s.add_argument("name")
    args = parser.parse_args()

    if args.cmd == "slug":
        print(m.slugify(args.name))
        return m.OK
    if args.cmd == "candidates":
        if not args.markdown.is_file():
            m.die(f"no such file: {args.markdown}")
        return cmd_candidates(args)
    if args.license != "unknown" and not args.license_basis:
        m.die("--license needs --license-basis repo|page; without a basis the licence is unknown")
    candidates = args.work / "candidates.json"
    if not candidates.is_file():
        m.die(f"no {candidates}: run the candidates step first")
    return m.write_picks(candidates_path=candidates, picks=m.parse_pick(args.pick, None), out=args.out,
                         slug=args.slug, note=args.note, author=args.author, license_=args.license,
                         license_basis=args.license_basis, ledger=args.run_ledger)


if __name__ == "__main__":
    raise SystemExit(main())
