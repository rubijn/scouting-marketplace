# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow>=11", "imagehash==4.3.2"]
# ///
"""Find the frames of a video that are worth a look, and save the ones the model picks.

    uv run video-frames.py candidates (--url URL | --file VIDEO) --work DIR
        [--subs FILE.vtt] [--sections 3:10-5:00,12:00-14:30]
        Downloads a <=720p video-only file with yt-dlp (or takes a local file), gathers
        candidate times from transcript cues, chapter starts and held frames (freezedetect),
        falling back to scene changes, extracts one frame per time, drops near-black and
        blank frames and perceptual duplicates, keeps 24 at most, and writes
        DIR/candidates.json plus DIR/sheet.png, numbered, with timestamps.

    uv run video-frames.py write --work DIR --pick 3,7,12
        --out <vault>/_assets/<collection>/<slug> --slug <slug> [--note PATH] [--run-ledger FILE]
        Converts the picked frames to WebP (long side 1280), named by timestamp, enforces the
        caps of references/media.md and records them in media.json with license unknown.

    uv run video-frames.py cleanup --work DIR
        Deletes the downloaded video. Run it at the end of the run.

Exit codes: 0 done, 1 partial, 2 bad input, 3 tool missing (ffmpeg, ffprobe or yt-dlp).
TikTok is refused: its frames are viewed in Chrome, not saved (references/media.md § Why these choices), and
cookies are never exported.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import _media as m

CUES = [
    "as you can see", "this diagram", "on the screen", "on screen", "this slide", "let me show",
    "i'll show", "here you can see", "demo", "this chart", "this graph", "architecture",
    "comme vous voyez", "comme vous pouvez voir", "ce schéma", "ce schema", "à l'écran",
    "a l'ecran", "je vous montre", "cette slide", "cette diapo", "démo",
]
PRIORITY = {"cue": 0, "chapter": 1, "freeze": 2, "scene": 3}
MAX_CANDIDATES = 24
MIN_GAP = 1.0
PHASH_DUPLICATE = 6
LONG_VIDEO = 20 * 60


def need(tool: str) -> str:
    path = shutil.which(tool)
    if not path:
        hint = "brew install yt-dlp" if tool == "yt-dlp" else "brew install ffmpeg"
        m.die(f"{tool} is not installed ({hint}); no frames for this note", m.TOOL_MISSING)
    return path


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=False, capture_output=True, text=True, **kw)


def hms(text: str) -> float:
    parts = [float(p) for p in text.replace(",", ".").split(":")]
    total = 0.0
    for p in parts:
        total = total * 60 + p
    return total


def parse_sections(raw: str | None) -> list[tuple[float, float]]:
    if not raw:
        return []
    out = []
    for part in raw.split(","):
        a, _, b = part.strip().partition("-")
        if not a or not b:
            m.die(f"bad --sections item {part!r}: expected start-end, e.g. 3:10-5:00")
        out.append((hms(a), hms(b)))
    return out


def parse_vtt(path: pathlib.Path) -> list[tuple[float, str]]:
    """(start, text) per cue, with the rolling duplicates of auto-captions collapsed."""
    cues, last = [], ""
    blocks = re.split(r"\n\s*\n", path.read_text(errors="replace"))
    for block in blocks:
        mt = re.search(r"(\d+:\d{2}:\d{2}[.,]\d{3}|\d{2}:\d{2}[.,]\d{3})\s*-->", block)
        if not mt:
            continue
        text = " ".join(line for line in block.splitlines()[1:] if "-->" not in line)
        text = re.sub(r"<[^>]+>", "", text)
        text = re.sub(r"\s+", " ", text).strip()
        if not text or text == last:
            continue
        if last and text.startswith(last):
            text = text[len(last):].strip() or text
        cues.append((hms(mt.group(1)), text))
        last = text
    return cues


def fetch(url: str, work: pathlib.Path, sections: list[tuple[float, float]], want_subs: bool):
    ytdlp = need("yt-dlp")
    info_run = run([ytdlp, "--dump-single-json", "--no-playlist", "--no-warnings", url], timeout=120)
    if info_run.returncode != 0:
        m.die(f"yt-dlp could not read {url}: {info_run.stderr.strip().splitlines()[-1:]}", m.PARTIAL)
    info = json.loads(info_run.stdout)
    vid = info.get("id", "video")
    subs = None
    if want_subs:
        run([ytdlp, "--skip-download", "--write-subs", "--write-auto-subs", "--sub-langs", "en.*,fr.*",
             "--sub-format", "vtt", "--no-playlist", "--no-warnings", "-o", str(work / "%(id)s"), url], timeout=120)
        found = sorted(work.glob(f"{vid}*.vtt"), key=lambda p: ("orig" in p.name, len(p.name)))
        subs = found[0] if found else None
    fmt = "bv*[height<=720]/b[height<=720]/wv*/w"
    cmd = [ytdlp, "-f", fmt, "--no-playlist", "--no-warnings", "--no-part"]
    if sections:
        for a, b in sections:
            cmd += ["--download-sections", f"*{a:.0f}-{b:.0f}"]
        cmd += ["-o", str(work / "video" / "%(id)s-%(section_start)s.%(ext)s")]
    else:
        cmd += ["-o", str(work / "video" / "%(id)s-0.%(ext)s")]
    got = run(cmd + [url], timeout=1800)
    if got.returncode != 0:
        m.die(f"yt-dlp download failed: {got.stderr.strip().splitlines()[-1:]}", m.PARTIAL)
    return info, subs


def video_files(work: pathlib.Path) -> list[tuple[float, pathlib.Path]]:
    """(offset, file) — a section's file name ends with its start time in seconds."""
    files = []
    for p in sorted((work / "video").glob("*")):
        mt = re.search(r"-([\d.]+)$", p.stem)
        files.append((float(mt.group(1)) if mt else 0.0, p))
    return sorted(files)


def duration(ffprobe: str, path: pathlib.Path) -> float:
    out = run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)])
    try:
        return float(out.stdout.strip())
    except ValueError:
        return 0.0


def held_frames(ffmpeg: str, path: pathlib.Path) -> list[float]:
    out = run([ffmpeg, "-hide_banner", "-nostats", "-i", str(path), "-map", "0:v:0",
               "-vf", "freezedetect=n=-50dB:d=3", "-f", "null", "-"], timeout=1800)
    starts = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", out.stderr)]
    return [s + 1.0 for s in starts]


def scene_changes(ffmpeg: str, path: pathlib.Path) -> list[float]:
    out = run([ffmpeg, "-hide_banner", "-nostats", "-i", str(path), "-map", "0:v:0",
               "-vf", "select='gt(scene,0.3)',showinfo", "-f", "null", "-"], timeout=1800)
    times, last = [], -10.0
    for t in (float(x) for x in re.findall(r"pts_time:([\d.]+)", out.stderr)):
        if t - last >= MIN_GAP:
            times.append(t + 0.5)  # just after the cut, once the new picture settled
            last = t
    return times


def cmd_candidates(args) -> int:
    ffmpeg, ffprobe = need("ffmpeg"), need("ffprobe")
    work: pathlib.Path = args.work
    (work / "frames").mkdir(parents=True, exist_ok=True)
    sections = parse_sections(args.sections)
    info, subs, page_url = {}, args.subs, args.url
    if args.url:
        if re.search(r"(^|\.)tiktok\.com/", args.url):
            m.die("TikTok frames are viewed in Chrome, not saved (references/media.md); no download", m.BAD_INPUT)
        info, fetched_subs = fetch(args.url, work, sections, want_subs=subs is None)
        subs = subs or fetched_subs
    else:
        if not args.file.is_file():
            m.die(f"no such file: {args.file}")
        (work / "video").mkdir(exist_ok=True)
        link = work / "video" / f"local-0{args.file.suffix}"
        if not link.exists():
            link.symlink_to(args.file.resolve())
        page_url = args.page_url
    files = video_files(work)
    if not files:
        m.die("no video file to read", m.PARTIAL)

    cues = parse_vtt(subs) if subs and subs.is_file() else []
    spans = [(off, off + duration(ffprobe, f), f) for off, f in files]
    total = info.get("duration") or max(end for _, end, _ in spans)

    times: list[tuple[float, str]] = []
    for start, text in cues:
        low = text.lower()
        if any(c in low for c in CUES):
            times.append((start + 2.0, "cue"))
    for ch in info.get("chapters") or []:
        times.append((float(ch["start_time"]) + 2.0, "chapter"))
    held = []
    for off, _, f in spans:
        held += [off + t for t in held_frames(ffmpeg, f)]
    times += [(t, "freeze") for t in held]
    if len(held) < 4:
        for off, _, f in spans:
            times += [(off + t, "scene") for t in scene_changes(ffmpeg, f)]

    # Keep only times inside a downloaded span; the higher-priority source wins a near-tie.
    times = [(t, s) for t, s in times if any(a <= t < b - 0.2 for a, b, _ in spans)]
    times.sort(key=lambda x: (PRIORITY[x[1]], x[0]))
    chosen: list[tuple[float, str]] = []
    for t, s in times:
        if all(abs(t - u) >= MIN_GAP for u, _ in chosen):
            chosen.append((t, s))
    chosen.sort()

    kept, dropped = [], []
    for t, source in chosen:
        off, _, f = next(x for x in spans if x[0] <= t < x[1])
        png = work / "frames" / f"t{t:08.2f}.png"
        run([ffmpeg, "-hide_banner", "-loglevel", "error", "-ss", f"{t - off:.2f}", "-i", str(f),
             "-frames:v", "1", "-y", str(png)])
        if not png.is_file():
            dropped.append((t, "extraction failed"))
            continue
        img = m.open_first_frame(png.read_bytes())
        flat, why = m.is_flat(img)
        if flat:
            dropped.append((t, why))
            continue
        ph = m.phash(img)
        dup = next((k for k in kept if m.phash_distance(ph, k["phash"]) <= PHASH_DUPLICATE), None)
        if dup:
            if PRIORITY[source] < PRIORITY[dup["source"]]:
                dup["source"] = source  # the transcript or a chapter points at this picture
            dropped.append((t, f"same picture as {dup['time']}"))
            continue
        line = next((text for start, text in reversed(cues) if start <= t), "")
        kept.append({"timestamp": round(t, 2), "time": mmss_colon(t), "source": source,
                     "transcript": line[:200], "path": str(png.resolve()), "phash": ph,
                     "sha256": m.sha256(png.read_bytes()), "width": img.width, "height": img.height,
                     "format": "raster", "page_url": page_url,
                     "source_url": f"{page_url}{'&' if '?' in (page_url or '') else '?'}t={int(t)}" if page_url else None})

    if len(kept) > MAX_CANDIDATES:  # keep every cue/chapter, then spread the rest evenly
        firm = [k for k in kept if k["source"] in ("cue", "chapter")][:MAX_CANDIDATES]
        rest = [k for k in kept if k not in firm]
        room = MAX_CANDIDATES - len(firm)
        step = len(rest) / room if room else 0
        spread = [rest[int(i * step)] for i in range(room)] if room else []
        kept = sorted(firm + spread, key=lambda k: k["timestamp"])
    for i, k in enumerate(kept, 1):
        k["number"] = i

    sheet = work / "sheet.png"
    sheet_items = kept[: m.CAP_SHEET_TILES * 2]
    tiles = [(k["number"], m.open_first_frame(pathlib.Path(k["path"]).read_bytes()),
              f"{k['time']} {k['source']}") for k in sheet_items]
    if tiles:
        # 24 candidates can exceed one 16-tile sheet; split so each image stays legible.
        m.contact_sheet(tiles[:m.CAP_SHEET_TILES], sheet)
        if len(tiles) > m.CAP_SHEET_TILES:
            m.contact_sheet(tiles[m.CAP_SHEET_TILES:], work / "sheet-2.png")
    (work / "candidates.json").write_text(json.dumps(
        {"page_url": page_url, "title": info.get("title"), "duration": total,
         "transcript": bool(cues), "candidates": kept,
         "dropped": [{"time": mmss_colon(t), "reason": r} for t, r in dropped]},
        indent=2, ensure_ascii=False) + "\n")

    print(f"video {mmss_colon(total)}; transcript {'yes' if cues else 'no'}; "
          f"{len(kept)} candidate(s), {len(dropped)} dropped")
    for k in kept:
        print(f"  #{k['number']:<2} {k['time']:>6} {k['source']:7} {k['transcript'][:110]}")
    for t, r in dropped[:20]:
        print(f"  dropped {mmss_colon(t)} — {r}")
    if tiles:
        print(f"sheet: {sheet.resolve()}")
        if len(tiles) > m.CAP_SHEET_TILES:
            print(f"sheet: {(work / 'sheet-2.png').resolve()}")
    else:
        print("sheet: none (no candidate left)")
    return m.OK


def mmss_colon(seconds: float) -> str:
    s = round(seconds)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("candidates")
    src = c.add_mutually_exclusive_group(required=True)
    src.add_argument("--url")
    src.add_argument("--file", type=pathlib.Path)
    c.add_argument("--page-url", help="with --file: the video's page, for captions and media.json")
    c.add_argument("--work", type=pathlib.Path, required=True)
    c.add_argument("--subs", type=pathlib.Path, help="a .vtt transcript already fetched")
    c.add_argument("--sections", help="only these ranges, e.g. 3:10-5:00,12:00-14:30 (videos over 20 min)")
    w = sub.add_parser("write")
    w.add_argument("--work", type=pathlib.Path, required=True)
    w.add_argument("--pick", required=True, help="e.g. 3,7,12")
    w.add_argument("--out", type=pathlib.Path, required=True)
    w.add_argument("--slug", required=True)
    w.add_argument("--note")
    w.add_argument("--author")
    w.add_argument("--run-ledger", type=pathlib.Path)
    k = sub.add_parser("cleanup")
    k.add_argument("--work", type=pathlib.Path, required=True)
    args = parser.parse_args()

    if args.cmd == "candidates":
        return cmd_candidates(args)
    if args.cmd == "cleanup":
        shutil.rmtree(args.work / "video", ignore_errors=True)
        print(f"removed {args.work / 'video'}")
        return m.OK
    candidates = args.work / "candidates.json"
    if not candidates.is_file():
        m.die(f"no {candidates}: run the candidates step first")
    picks = m.parse_pick(args.pick, "frame")
    if any(kind != "frame" for _, kind in picks):
        m.die("video frames are always kind frame: pass plain numbers, e.g. --pick 3,7,12")
    return m.write_picks(candidates_path=candidates, picks=picks, out=args.out,
                         slug=args.slug, note=args.note, author=args.author, license_="unknown",
                         license_basis=None, ledger=args.run_ledger)


if __name__ == "__main__":
    raise SystemExit(main())
