"""Build an offline page where the author goes through a rendered video frame by frame and writes remarks on it (skill `video-notes`).

  python3 -I notes.py <video> [--shots storyboard.json] [--title "…"] [--answers answers.json]

Writes <folder of the video>/.check/notes/<name>-<hash>/: index.html, a copy of the video a browser plays, images/NNNN.jpg (one per
frame, the first is 0). Each version of a video gets its own folder, so notes on an earlier one are never overwritten. Run again on the
same video, it only writes the page again. The video itself is only read. Needs ffmpeg and ffprobe.

--shots    the shots shown under the video, from any of:
             video/board.json   {"screens": [{"id", "start", "head": ["…"]}]}        (this plugin's storyboard episodes)
             a storyboard       {"titre": "…", "plans": [{"id", "titre", "debut"}]}  (seconds)
           Without it, the cuts are detected and the shots numbered.
--answers  what was done with the remarks on the previous version, listed on the page:
             {"film": "previous.mp4", "remarques": [{"image": "142", "texte": "…", "reponse": "…", "voir": 150}]}
"""
import argparse
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
PLAIN = {None, "unknown", "reserved"}
HDR = {"smpte2084", "arib-std-b67"}


def run(*a):
    r = subprocess.run([str(x) for x in a], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"{a[0]} failed:\n{r.stderr.strip()[-1500:]}")
    return r.stdout


def probe(video, *what):
    return json.loads(run("ffprobe", "-v", "error", *what, "-of", "json", video))


def rate(text):
    a, b = map(int, text.split("/"))
    return a / b if b else 0.0


def steady(times, fps):
    """True when frame k is shown at k / fps, to half a frame: only then does a time in the player give the right frame number."""
    return bool(times) and fps > 0 and all(abs(t - k / fps) < 0.5 / fps for k, t in enumerate(sorted(times)))


def copyable(v, times, fps):
    """Can the browser play this stream as it is, and in the same colours as the still frames?"""
    turned = any(s.get("rotation") for s in v.get("side_data_list", []))
    return (v["codec_name"] == "h264" and v.get("pix_fmt") in ("yuv420p", "yuvj420p") and not turned and steady(times, fps)
            and v.get("color_space") in PLAIN | {"bt709"} and v.get("color_transfer") in PLAIN | {"bt709", "iec61966-2-1"})


def make_copy(video, out):
    """The viewing copy: same pictures, constant frame rate, tagged sRGB so that the player and the stills show the same colours."""
    streams = probe(video, "-show_streams")["streams"]
    v = next((s for s in streams if s["codec_type"] == "video" and not s.get("disposition", {}).get("attached_pic")), None)
    if not v:
        sys.exit(f"{video}: no video stream")
    a = next((s for s in streams if s["codec_type"] == "audio"), None)
    packets = probe(video, "-select_streams", str(v["index"]), "-show_entries", "packet=pts_time,flags")["packets"]
    times = [float(p["pts_time"]) for p in packets if "pts_time" in p and "D" not in p.get("flags", "")]
    fps, mean = rate(v["r_frame_rate"]), rate(v["avg_frame_rate"])
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-i", video, "-map", f"0:{v['index']}"]
    if a:
        cmd += ["-map", f"0:{a['index']}", "-c:a", *(["copy"] if a["codec_name"] in ("aac", "mp3") else ["aac", "-b:a", "192k"])]
    if copyable(v, times, fps):
        cmd += ["-c:v", "copy", "-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=13:matrix_coefficients=1"]
    else:
        target = v["r_frame_rate"] if steady(times, fps) else str(min(60, max(1, round(mean or fps))))
        cmd += ["-fps_mode", "cfr", "-r", target, "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2:out_color_matrix=bt709:out_range=tv,format=yuv420p",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
                "-color_primaries", "bt709", "-color_trc", "iec61966-2-1", "-colorspace", "bt709"]
        print(f"viewing copy re-encoded at {target} frames/s: the source ({v['codec_name']}) would not play frame for frame in a browser")
        if v.get("color_transfer") in HDR:
            print("⚠ HDR source: its colours look pale on the page, do not judge them here")
    run(*cmd, "-movflags", "+faststart", out)


def make_frames(copy, folder):
    folder.mkdir()
    # full-range bt601 is what a JPEG is read as; without the conversion the stills turn green
    run("ffmpeg", "-v", "error", "-nostdin", "-i", copy, "-map", "0:v", "-fps_mode", "passthrough",
        "-vf", "scale=in_color_matrix=bt709:out_color_matrix=bt601:out_range=full,format=yuvj420p", "-q:v", "3", "-start_number", "0", folder / "%04d.jpg")


def read_shots(data, fps):
    """[{id, titre, debut (frame)}] from a storyboard; the first one is stretched to frame 0."""
    if "screens" in data:
        rows = [(s["id"], " ".join(s.get("head") or []), s["start"]) for s in data["screens"]]
    elif "plans" in data:
        rows = [(p["id"], p.get("titre", ""), p["debut"]) for p in data["plans"]]
    else:
        sys.exit('--shots: neither "screens" (video/board.json) nor "plans" in this file')
    if not rows:
        sys.exit("--shots: no shot in this file")
    shots = [{"id": str(i), "titre": t, "debut": round(s * fps)} for i, t, s in sorted(rows, key=lambda r: r[2])]
    shots[0]["debut"] = 0
    return shots


def cut_shots(cuts, fps, total):
    starts = [0] + [k for k in sorted({round(t * fps) for t in cuts}) if 0 < k < total]
    return [{"id": str(i), "titre": "", "debut": k} for i, k in enumerate(starts, 1)]


def find_cuts(copy, threshold=8.0):   # as video-review: the 40 px progress bar at the top is not a cut
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(copy), "-an", "-vf", f"crop=iw:ih-40:0:40,scdet=threshold={threshold}", "-f", "null", "-"],
                       capture_output=True, text=True)
    return [float(m) for m in re.findall(r"lavfi\.scd\.time:\s*([\d.]+)", r.stderr)]


def page(data):
    return (HERE / "notes.template.html").read_text(encoding="utf-8").replace("/*DATA*/null", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))


def build(video, shots=None, title=None, answers=None):
    with open(video, "rb") as f:
        key = hashlib.file_digest(f, "sha256").hexdigest()[:8] if hasattr(hashlib, "file_digest") else hashlib.sha256(f.read()).hexdigest()[:8]
    out = video.parent / ".check" / "notes" / f"{video.stem}-{key}"
    given = json.loads(shots.read_text(encoding="utf-8")) if shots else None
    before = json.loads(answers.read_text(encoding="utf-8")) if answers else None
    if not out.exists():                         # built aside, then renamed: an interrupted run never looks finished
        part = out.with_name(out.name + ".part")
        if part.exists():
            shutil.rmtree(part)
        part.mkdir(parents=True)
        make_copy(video, part / "video.mp4")
        make_frames(part / "video.mp4", part / "images")
        part.rename(out)
    copy, images = out / "video.mp4", sorted((out / "images").glob("*.jpg"))
    fps = rate(probe(copy, "-select_streams", "v", "-show_entries", "stream=r_frame_rate")["streams"][0]["r_frame_rate"])
    size = probe(images[0], "-show_entries", "stream=width,height")["streams"][0]
    plans = read_shots(given, fps) if given else cut_shots(find_cuts(copy), fps, len(images))
    if plans[-1]["debut"] >= len(images):
        sys.exit(f"--shots: shot {plans[-1]['id']} starts after the end of the video ({len(images) / fps:.2f} s); is it the storyboard of this version?")
    data = {"titre": title or (given or {}).get("titre") or video.stem, "film": video.name, "cle": key, "ips": fps, "total": len(images),
            "largeur": size["width"], "hauteur": size["height"], "plans": plans, "avant": before}
    (out / "index.html").write_text(page(data), encoding="utf-8")
    weight = sum(f.stat().st_size for f in images) / 1e6
    print(f"{out / 'index.html'}\n{len(images)} frames at {fps:g}/s, {len(plans)} shots ({'storyboard' if given else 'detected cuts'}), {weight:.0f} MB of stills")
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("video", type=pathlib.Path)
    p.add_argument("--shots", type=pathlib.Path)
    p.add_argument("--title")
    p.add_argument("--answers", type=pathlib.Path)
    a = p.parse_args()
    for f in (a.video, a.shots, a.answers):
        if f and not f.is_file():
            sys.exit(f"no such file: {f}")
    build(a.video.resolve(), a.shots, a.title, a.answers)


if __name__ == "__main__":
    main()
