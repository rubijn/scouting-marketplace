"""Compare several renders of one video to choose or tune its animations (skill `motion-takes`).

  python3 -I motion_takes.py find  <a.mp4> <b.mp4> [<c.mp4> ...]    where the renders differ: times, zone, strength
  python3 -I motion_takes.py build <folder>                        the page, from <folder>/motion-takes.json

motion-takes.json (versioned with the video):
  title     optional
  versions  [{"key": "a", "file": ".check/motion/a.mp4", "label": "today"}, ...]   2 or more; `file` is relative to the
            folder; a key is one letter but « t » (the page uses it for « all together »)
  crop      [x, y, width, height] in pixels of the video; optional, the whole frame without it
  moments   [{"name": "...", "start": 10.2, "end": 11.6, "look": "...", "crop": [...]}, ...]
            1 to 4 s around one movement; `look` says what to watch in each version; `crop` is optional
            after the author's answer: "choice" (a key, or "redo") and "note" on each moment

Writes <folder>/.check/motion/index.html, which plays the files where they are. Needs ffmpeg and ffprobe. The videos are only
read, nothing is sent.
"""
import argparse
import hashlib
import json
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
CELL = 20          # find: side of a cell of the comparison grid, in pixels of the video
NOISE = 10         # find: a cell differs above this (0-255); two encodings of one picture stay under it
GAP = 0.3          # find: two differences closer than this are one moment


def probe(video):
    if not video.is_file():
        sys.exit(f"no such file: {video}")
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=codec_name,pix_fmt,width,height,r_frame_rate:format=duration", "-of", "json", str(video)],
                       capture_output=True, text=True)
    if r.returncode or not json.loads(r.stdout).get("streams"):
        sys.exit(f"{video}: not a readable video\n{r.stderr.strip()}")
    data = json.loads(r.stdout)
    s = data["streams"][0]
    a, b = map(int, s["r_frame_rate"].split("/"))
    return {"width": s["width"], "height": s["height"], "fps": a / b, "duration": float(data["format"]["duration"]),
            "playable": s["codec_name"] == "h264" and s.get("pix_fmt") in ("yuv420p", "yuvj420p")}


def same_shape(infos):
    """The renders of one video: same size, same rate, same length to one frame. Else a comparison in place means nothing."""
    names, ref = list(infos), next(iter(infos.values()))
    for n in names[1:]:
        i = infos[n]
        if (i["width"], i["height"]) != (ref["width"], ref["height"]):
            sys.exit(f"{n} is {i['width']}x{i['height']}, {names[0]} is {ref['width']}x{ref['height']}: render them at the same size")
        if abs(i["fps"] - ref["fps"]) > 0.01:
            sys.exit(f"{n} has {i['fps']:g} frames/s, {names[0]} has {ref['fps']:g}: render them at the same rate")
        if abs(i["duration"] - ref["duration"]) > 1.5 / ref["fps"]:
            sys.exit(f"{n} lasts {i['duration']:.2f} s, {names[0]} {ref['duration']:.2f} s: a moment would not be the same one")
    return ref


# ---------------------------------------------------------------- find
def group(active, fps, gap=GAP):
    """Ranges (first frame, last frame) of the frames that differ, the close ones joined."""
    out = []
    for k in active:
        if out and k - out[-1][1] <= gap * fps:
            out[-1][1] = k
        else:
            out.append([k, k])
    return [tuple(r) for r in out]


def zone(cells, cols, width, height):
    """Box [x, y, w, h] in pixels around the grid cells given by index."""
    xs, ys = [c % cols for c in cells], [c // cols for c in cells]
    x, y = min(xs) * CELL, min(ys) * CELL
    return [x, y, min(width, (max(xs) + 1) * CELL) - x, min(height, (max(ys) + 1) * CELL) - y]


def differences(a, b, info):
    cols, rows = -(-info["width"] // CELL), -(-info["height"] // CELL)
    graph = f"[0:v]format=gbrp[a];[1:v]format=gbrp[b];[a][b]blend=all_mode=difference,scale={cols}:{rows}:flags=area,format=rgb24"
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-nostdin", "-i", str(a), "-i", str(b), "-filter_complex", graph, "-f", "rawvideo", "-"],
                         stdout=subprocess.PIPE)
    size, frames, k = cols * rows * 3, {}, 0
    while len(f := p.stdout.read(size)) == size:
        if max(f) > NOISE:
            frames[k] = {i // 3 for i, v in enumerate(f) if v > NOISE}, sum(f) / size
        k += 1
    p.stdout.close()
    if p.wait():
        sys.exit("ffmpeg could not compare the two files")
    found = []
    for first, last in group(sorted(frames), info["fps"]):
        inside = [frames[k] for k in range(first, last + 1) if k in frames]
        found.append({"start": first / info["fps"], "end": (last + 1) / info["fps"], "strength": max(s for _, s in inside),
                      "zone": zone(set().union(*(c for c, _ in inside)), cols, info["width"], info["height"])})
    return found


def find(videos):
    infos = {str(v): probe(v) for v in videos}
    info = same_shape(infos)
    for other in videos[1:]:
        found = differences(videos[0], other, info)
        print(f"{videos[0].name} / {other.name}: {len(found)} stretch(es) differ" + (", strength from 0 to 255" if found else ", to the noise of the encoding"))
        for d in found:
            print(f"  {d['start']:7.2f} - {d['end']:6.2f} s   strength {d['strength']:6.2f}   zone {d['zone']}")


# ---------------------------------------------------------------- build
def check(cfg, info):
    keys = [v["key"] for v in cfg.get("versions", [])]
    if len(keys) < 2 or len(set(keys)) != len(keys) or any(len(k) != 1 or not "a" <= k <= "z" or k == "t" for k in keys):
        sys.exit(f"versions: 2 or more, each key one letter from a to z but t, used once (got {keys})")
    if not cfg.get("moments"):
        sys.exit("moments: none; `find` lists where the renders differ")
    for m in cfg["moments"]:
        if not 0 <= m["start"] < m["end"] <= info["duration"] + 0.05:
            sys.exit(f"moment « {m['name']} »: {m['start']} - {m['end']} s is not inside the video ({info['duration']:.2f} s)")
        if m.get("choice") not in (None, "redo", *keys):
            sys.exit(f"moment « {m['name']} »: choice {m['choice']!r} is not one of {keys + ['redo']}")
    for c in [cfg.get("crop"), *(m.get("crop") for m in cfg["moments"])]:
        if c and (len(c) != 4 or min(c) < 0 or min(c[2:]) < 1 or c[0] + c[2] > info["width"] or c[1] + c[3] > info["height"]):
            sys.exit(f"crop {c}: [x, y, width, height] inside {info['width']}x{info['height']}")


def build(folder):
    src = folder / "motion-takes.json"
    if not src.is_file():
        sys.exit(f"missing: {src}\n\n{__doc__}")
    cfg = json.loads(src.read_text(encoding="utf-8"))
    files = {v["key"]: (folder / v["file"]).resolve() for v in cfg.get("versions", [])}
    if not files:
        sys.exit("versions: 2 or more")
    infos = {str(f): probe(f) for f in files.values()}
    info = same_shape(infos)
    check(cfg, info)
    for f, i in infos.items():
        if not i["playable"]:
            print(f"⚠ {f}: not H.264 4:2:0, a browser may not play it")
    out = folder / ".check" / "motion"
    out.mkdir(parents=True, exist_ok=True)
    stamp = json.dumps([[v["key"], files[v["key"]].name, files[v["key"]].stat().st_size] for v in cfg["versions"]])
    data = {"title": cfg.get("title") or folder.name, "id": hashlib.sha256((str(folder) + stamp).encode()).hexdigest()[:12],
            "width": info["width"], "height": info["height"], "fps": info["fps"], "duration": info["duration"],
            "crop": cfg.get("crop") or [0, 0, info["width"], info["height"]], "moments": cfg["moments"],
            "versions": [{"key": v["key"], "label": v.get("label", ""), "src": pathlib.PurePath(os.path.relpath(files[v["key"]], out)).as_posix()}
                         for v in cfg["versions"]]}
    page = (HERE / "motion_takes.template.html").read_text(encoding="utf-8")
    (out / "index.html").write_text(page.replace("/*DATA*/null", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")), encoding="utf-8")
    print(f"{out / 'index.html'}\n{len(files)} versions, {len(cfg['moments'])} moments")
    return out / "index.html"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("find").add_argument("videos", type=pathlib.Path, nargs="+")
    s.add_parser("build").add_argument("folder", type=pathlib.Path)
    a = p.parse_args()
    if a.cmd == "build":
        build(a.folder.resolve())
    elif len(a.videos) < 2:
        sys.exit("find: 2 renders or more, the first is the reference")
    else:
        find(a.videos)


if __name__ == "__main__":
    main()
