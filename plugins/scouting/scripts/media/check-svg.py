# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow>=11", "imagehash==4.3.2", "playwright==1.62.0"]
# ///
"""Check a diagram SVG against the theme contract of references/media.md before it enters the vault.

    uv run check-svg.py DIAGRAM.svg --out-dir SCRATCH [--record]

Renders the SVG the way Obsidian shows an embed — inside an <img> — on a light and a dark
page, each with color_scheme light and dark: four renders tiled into SCRATCH/sheet.png for
the model to look at. Then opens the SVG as a document in both schemes and measures it:

    ERROR  forbidden content (<script>, on*, <foreignObject>, <image>, external href/url, @import)
    ERROR  over 150 KB, no viewBox, no <text>
    ERROR  no opaque background panel covering the viewBox
    ERROR  text contrast under 4.5:1 against the shape behind it, in either scheme
    ERROR  text under 12 px at a 1200 px viewBox width
    ERROR  overlapping labels, or a label outside the viewBox
    WARN   no system/generic font family; one palette only (no prefers-color-scheme rule)

With --record and a clean result, the file (and its .d2 source when one sits next to it) is
added to the media.json of its folder as kind diagram, license own. Nothing from the check
itself goes into the vault.

Exit codes: 0 clean, 1 problems found, 2 bad input, 4 no browser. Uses the bundled
Playwright Chromium, else the installed Chrome or Edge; never downloads one.
"""

from __future__ import annotations

import argparse
import base64
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from PIL import Image
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

import _media as m

MAX_BYTES = 150 * 1024
MIN_CONTRAST = 4.5
MIN_FONT_AT_1200 = 12.0
PAGE_BG = {"light-page": "#ffffff", "dark-page": "#1e1e1e"}
NAME_RE = re.compile(r"^(?P<slug>[a-z0-9-]+)-diagram-(?P<n>\d{2})\.(?P<loc>[a-z]{2})\.svg$")

# Measures the SVG opened as a document. Returns findings, never content beyond label text.
PROBE = r"""() => {
  const svg = document.documentElement;
  const vb = svg.viewBox && svg.viewBox.baseVal;
  const out = {viewBox: vb ? [vb.x, vb.y, vb.width, vb.height] : null, texts: [], panel: false,
               fonts: [], overlaps: [], outside: []};
  if (!vb || !vb.width) return out;
  // The root's own box is the viewport; the drawing is the viewBox mapped through the CTM.
  const ctm = svg.getScreenCTM();
  const scale = ctm.a;                            // CSS px per user unit
  const root = {left: ctm.e + vb.x * scale, top: ctm.f + vb.y * scale,
                width: vb.width * scale, height: vb.height * scale};
  root.right = root.left + root.width; root.bottom = root.top + root.height;
  const parse = c => { const m = c && c.match(/rgba?\(([^)]+)\)/); if (!m) return null;
    const p = m[1].split(',').map(Number); return {r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1}; };
  const shapes = [...svg.querySelectorAll('rect, circle, ellipse, polygon, path')].filter(el => {
    const cs = getComputedStyle(el); const f = parse(cs.fill);
    return f && f.a > 0.9 && Number(cs.fillOpacity) > 0.9 && Number(cs.opacity) > 0.9 && cs.visibility !== 'hidden';
  });
  for (const el of shapes) {
    const r = el.getBoundingClientRect();
    if (r.width >= root.width * 0.95 && r.height >= root.height * 0.95) { out.panel = true; break; }
  }
  const all = [...svg.querySelectorAll('*')];
  const texts = [...svg.querySelectorAll('text')].filter(t => (t.textContent || '').trim());
  for (const t of texts) {
    const cs = getComputedStyle(t);
    const r = t.getBoundingClientRect();
    if (!r.width || !r.height) continue;
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    const order = all.indexOf(t);
    let bg = null;
    for (const s of shapes) {                      // last opaque shape painted before the text, under its centre
      if (all.indexOf(s) > order) break;
      const b = s.getBoundingClientRect();
      if (cx >= b.left && cx <= b.right && cy >= b.top && cy <= b.bottom) bg = getComputedStyle(s).fill;
    }
    out.texts.push({text: t.textContent.trim().slice(0, 40), fill: cs.fill, bg,
                    size: parseFloat(cs.fontSize) / (scale || 1), box: [r.left, r.top, r.right, r.bottom]});
    out.fonts.push(cs.fontFamily);
    if (r.left < root.left - 1 || r.right > root.right + 1 || r.top < root.top - 1 || r.bottom > root.bottom + 1)
      out.outside.push(t.textContent.trim().slice(0, 40));
  }
  for (let i = 0; i < out.texts.length; i++) for (let j = i + 1; j < out.texts.length; j++) {
    const a = out.texts[i].box, b = out.texts[j].box;
    const w = Math.min(a[2], b[2]) - Math.max(a[0], b[0]), h = Math.min(a[3], b[3]) - Math.max(a[1], b[1]);
    if (w <= 0 || h <= 0) continue;
    const smaller = Math.min((a[2]-a[0]) * (a[3]-a[1]), (b[2]-b[0]) * (b[3]-b[1]));
    if (w * h > 0.2 * smaller) out.overlaps.push(`${out.texts[i].text} / ${out.texts[j].text}`);
  }
  return out;
}"""


def rgb(css: str | None) -> tuple[float, float, float] | None:
    mt = re.search(r"rgba?\(([^)]+)\)", css or "")
    if not mt:
        return None
    r, g, b = (float(x) for x in mt.group(1).split(",")[:3])
    return r, g, b


def luminance(c: tuple[float, float, float]) -> float:
    def ch(v: float) -> float:
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = c
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def launch(pw):
    for label, kwargs in (("bundled chromium", {}), ("Google Chrome", {"channel": "chrome"}),
                          ("Microsoft Edge", {"channel": "msedge"})):
        try:
            return pw.chromium.launch(**kwargs), label
        except PlaywrightError:
            continue
    return None, None


def record(svg: pathlib.Path, report: dict) -> str | None:
    """Add the diagram (and its .d2 source) to the folder's media.json, kind diagram, license own."""
    mt = NAME_RE.match(svg.name)
    if not mt or mt.group("slug") != svg.parent.name:
        return "not recorded: name must be <slug>-diagram-NN.<locale>.svg inside _assets/<collection>/<slug>/"
    out, slug = svg.parent, svg.parent.name
    m.check_out_dir(out, slug)
    manifest = m.load_manifest(out, slug)
    diagrams = {f["file"] for f in manifest["files"] if f["kind"] == "diagram"}
    same_locale = [f for f in diagrams if f.endswith(f".{mt.group('loc')}.svg") and f != svg.name]
    if same_locale:
        return f"not recorded: cap of 1 diagram per locale, {same_locale[0]} already there"
    files = [svg] + [p for p in [svg.with_name(f"{slug}-diagram-{mt.group('n')}.{mt.group('loc')}.d2")] if p.is_file()]
    for p in files:
        data = p.read_bytes()
        manifest["files"] = [f for f in manifest["files"] if f["file"] != p.name]
        manifest["files"].append({
            "file": p.name, "kind": "diagram", "source_url": None, "page_url": None, "timestamp": None,
            "author": None, "license": "own", "license_basis": None, "retrieved_at": m.today(),
            "bytes": len(data), "width": report["viewBox"][2] if p.suffix == ".svg" else None,
            "height": report["viewBox"][3] if p.suffix == ".svg" else None, "sha256": m.sha256(data),
            "phash": None, "alt": None})
    m.save_manifest(out, manifest)
    return "recorded in media.json: " + ", ".join(p.name for p in files)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("svg", type=pathlib.Path)
    parser.add_argument("--out-dir", type=pathlib.Path, required=True, help="scratch directory for the renders")
    parser.add_argument("--record", action="store_true", help="on a clean result, add it to media.json")
    args = parser.parse_args()
    if not args.svg.is_file() or args.svg.suffix.lower() != ".svg":
        m.die(f"no such SVG: {args.svg}")
    text = args.svg.read_text(errors="replace")
    size = args.svg.stat().st_size
    errors, warns = [], []
    for problem in m.svg_problems(text):
        errors.append(f"forbidden content: {problem}")
    if size > MAX_BYTES:
        errors.append(f"{size // 1024} KB, over {MAX_BYTES // 1024} KB")
    if "prefers-color-scheme" not in text:
        warns.append("one palette only: no @media (prefers-color-scheme: dark) rule")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    report: dict = {"file": str(args.svg.resolve()), "bytes": size, "schemes": {}}
    with sync_playwright() as pw:
        browser, label = launch(pw)
        if browser is None:
            print("No Chromium available: neither the Playwright browser nor Google Chrome / Edge.\n"
                  "Keep mermaid and draw no SVG; an unchecked SVG is not written.", file=sys.stderr)
            return m.NO_BROWSER
        report["browser"] = label
        uri = args.svg.resolve().as_uri()
        # An <img> on a set_content page cannot read file://; a data URI is how Obsidian's
        # renderer sees it anyway — an isolated image, no access to the host page.
        data_uri = "data:image/svg+xml;base64," + base64.b64encode(args.svg.read_bytes()).decode()
        shots = []
        for page_name, bg in PAGE_BG.items():
            for scheme in ("light", "dark"):
                ctx = browser.new_context(color_scheme=scheme, viewport={"width": 1280, "height": 900})
                page = ctx.new_page()
                page.set_content(f"<html><body style='margin:24px;background:{bg}'>"
                                 f"<img id=d src='{data_uri}' style='width:1200px;height:auto;display:block'>"
                                 "</body></html>")
                page.wait_for_function("document.getElementById('d').complete", timeout=10000)
                ok = page.evaluate("document.getElementById('d').naturalWidth > 0")
                if not ok:
                    errors.append(f"[{page_name}/{scheme}] the SVG does not render as an image")
                shot = args.out_dir / f"{page_name}-{scheme}.png"
                page.locator("#d").screenshot(path=str(shot))
                shots.append((len(shots) + 1, Image.open(shot), f"{page_name} / scheme {scheme}"))
                ctx.close()

            # one measurement pass per scheme is enough; do it once, on the first page colour
            if page_name != "light-page":
                continue
            for scheme in ("light", "dark"):
                ctx = browser.new_context(color_scheme=scheme, viewport={"width": 1280, "height": 900})
                page = ctx.new_page()
                page.goto(uri)
                probe = page.evaluate(PROBE)
                ctx.close()
                report["schemes"][scheme] = probe
                report["viewBox"] = probe["viewBox"]
                tag = f"[{scheme}]"
                if not probe["viewBox"]:
                    errors.append("no viewBox on the root <svg>")
                    break
                if not probe["texts"]:
                    errors.append("no <text>: labels drawn as paths cannot be searched or checked")
                if not probe["panel"]:
                    errors.append(f"{tag} no opaque background panel covering the viewBox")
                factor = 1200 / probe["viewBox"][2]
                for t in probe["texts"]:
                    fg, bgc = rgb(t["fill"]), rgb(t["bg"])
                    if fg and bgc and (ratio := contrast(fg, bgc)) < MIN_CONTRAST:
                        errors.append(f"{tag} contrast {ratio:.1f}:1 on {t['text']!r}")
                    elif fg and not bgc:
                        errors.append(f"{tag} {t['text']!r} sits on no opaque shape")
                    if t["size"] * factor < MIN_FONT_AT_1200 - 0.01:
                        errors.append(f"{tag} {t['text']!r} is {t['size'] * factor:.1f} px at 1200 px width")
                for pair in probe["overlaps"][:10]:
                    errors.append(f"{tag} overlapping labels: {pair}")
                for label_text in probe["outside"][:10]:
                    errors.append(f"{tag} label outside the viewBox: {label_text!r}")
                if not any(re.search(r"system-ui|sans-serif|serif|monospace|-apple-system", f or "")
                           for f in probe["fonts"]):
                    warns.append(f"{tag} no generic font family in the stack")
        browser.close()

    m.contact_sheet(shots, args.out_dir / "sheet.png")
    errors = list(dict.fromkeys(errors))
    warns = list(dict.fromkeys(warns))
    report.update(errors=errors, warnings=warns)
    (args.out_dir / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(f"browser: {report['browser']}; {size // 1024} KB")
    for e in errors[:40]:
        print(f"ERROR {e}")
    for w in warns:
        print(f"WARN  {w}")
    print(f"sheet: {(args.out_dir / 'sheet.png').resolve()}")
    if errors:
        print("RESULT: problems found")
        return m.PARTIAL
    if args.record:
        print(record(args.svg, report))
    print("RESULT: " + ("warnings" if warns else "clean"))
    return m.OK


if __name__ == "__main__":
    raise SystemExit(main())
