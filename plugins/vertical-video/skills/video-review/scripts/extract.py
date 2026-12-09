#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow>=10"]
# ///
"""Step 1 of video-review: frames, contact sheets and on-screen text (OCR) of a rendered video.

    uv run extract.py <video.mp4> --out <work dir> [--step 0.5] [--sheet-step 1.0]

Writes in <work dir>:
  frames/t_000.50.jpg ...   full-size frames every --step seconds (and 0.15 s after each cut)
  sheets/sheet_00.jpg ...   contact sheets, 4 x 3 frames every --sheet-step seconds, timestamped
  ocr.jsonl                 one line per frame: Apple Vision lines with pixel boxes (scripts/ocr.swift)
  cuts.json                 scene-change times found by ffmpeg scdet
Local only: ffmpeg, swiftc (Xcode Command Line Tools) and Pillow. Nothing leaves the machine.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw)


def duration(video):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)]).stdout
    return float(out.strip())


def scene_cuts(video, threshold=8.0):
    # crop the 40 px progress bar at the top: it moves on every frame and is not a cut
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-vf",
                        f"crop=iw:ih-40:0:40,scdet=threshold={threshold}", "-an", "-f", "null", "-"],
                       capture_output=True, text=True)
    cuts = []
    for m in re.finditer(r"lavfi\.scd\.score:\s*([\d.]+),\s*lavfi\.scd\.time:\s*([\d.]+)", p.stderr):
        cuts.append({"t": round(float(m.group(2)), 3), "score": round(float(m.group(1)), 1)})
    return cuts


def grab(video, t, dest):
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.3f}", "-i", str(video),
         "-frames:v", "1", "-q:v", "2", str(dest)])


def font(size):
    for f in ["/System/Library/Fonts/Menlo.ttc", "/System/Library/Fonts/SFNSMono.ttf",
              "/Library/Fonts/Arial.ttf"]:
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def sheets(frames, out_dir, cols=4, rows=3, thumb_w=270):
    out_dir.mkdir(parents=True, exist_ok=True)
    f = font(22)
    per = cols * rows
    paths = []
    for i in range(0, len(frames), per):
        chunk = frames[i:i + per]
        first = Image.open(chunk[0][1])
        th = int(first.height * thumb_w / first.width)
        sheet = Image.new("RGB", (cols * (thumb_w + 8) + 8, rows * (th + 38) + 8), (40, 40, 40))
        d = ImageDraw.Draw(sheet)
        for k, (t, p) in enumerate(chunk):
            im = Image.open(p).convert("RGB").resize((thumb_w, th))
            x = 8 + (k % cols) * (thumb_w + 8)
            y = 8 + (k // cols) * (th + 38)
            sheet.paste(im, (x, y + 30))
            d.text((x + 4, y + 2), f"{t:6.2f}s", fill=(255, 220, 120), font=f)
        dest = out_dir / f"sheet_{i // per:02d}.jpg"
        sheet.save(dest, quality=88)
        paths.append(str(dest))
    return paths


def ocr_binary():
    src = HERE / "ocr.swift"
    digest = hashlib.sha256(src.read_bytes()).hexdigest()[:12]
    cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "video-review"
    exe = cache / f"ocr-{digest}"
    if not exe.exists():
        if not shutil.which("swiftc"):
            sys.exit("swiftc not found: install the Xcode Command Line Tools (xcode-select --install)")
        cache.mkdir(parents=True, exist_ok=True)
        run(["swiftc", "-O", str(src), "-o", str(exe)])
    return exe


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out", required=True)
    ap.add_argument("--step", type=float, default=0.5)
    ap.add_argument("--sheet-step", type=float, default=1.0)
    a = ap.parse_args()
    video, out = Path(a.video), Path(a.out)
    fdir = out / "frames"
    if fdir.exists():
        shutil.rmtree(fdir)
    fdir.mkdir(parents=True)

    dur = duration(video)
    cuts = scene_cuts(video)
    (out / "cuts.json").write_text(json.dumps({"duration": dur, "cuts": cuts}, indent=1))

    times = {round(i * a.step, 2) for i in range(int(dur / a.step) + 1) if i * a.step < dur - 0.05}
    times |= {round(c["t"] + 0.15, 2) for c in cuts if c["t"] + 0.15 < dur - 0.05}
    times.add(round(max(dur - 0.1, 0), 2))
    frames = []
    for t in sorted(times):
        p = fdir / f"t_{t:07.2f}.jpg"
        grab(video, t, p)
        frames.append((t, p))

    step_ratio = max(1, round(a.sheet_step / a.step))
    grid = [(t, p) for t, p in frames if abs(t / a.step - round(t / a.step)) < 1e-6][::step_ratio]
    sheet_paths = sheets(grid, out / "sheets")

    exe = ocr_binary()
    with open(out / "ocr.jsonl", "w") as fh:
        paths = [str(p) for _, p in frames]
        for i in range(0, len(paths), 40):
            fh.write(run([str(exe), *paths[i:i + 40]]).stdout)

    print(f"duration {dur:.2f}s · {len(cuts)} cut(s) · {len(frames)} frames · {len(sheet_paths)} sheet(s)")
    print(f"sheets: {out / 'sheets'}")
    print(f"ocr:    {out / 'ocr.jsonl'}")


if __name__ == "__main__":
    main()
