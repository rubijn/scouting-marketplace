"""Build an offline page to watch a video frame by frame and write remarks on its frames.

  python3 -I video_notes.py <video> <output-dir> [--storyboard storyboard.json] [--answers answers.json] [--title T]

The page needs no network and no server. Remarks stay in the browser; the author saves them to a file, opens them
again, or copies them as text: frame number (the first is 0), time, shot, circled areas in % of the frame.

--storyboard  cuts the timeline into shots. Two formats are read: {"plans": [{"id", "titre", "debut"}]} (start in
              seconds) and the one of the storyboard skill, {"ecrans": [{"id", "titre", "duree_s"}]} (durations).
              Without it, the video is one shot.
--answers     what was done about the remarks on the version before: {"film": "...", "remarques": [{"image": "142",
              "texte": "...", "reponse": "...", "voir": 142}]}. The page lists them; « Encore à revoir » reopens one.

A new version of a video goes to a new folder. Run again on the same folder, only the page is rebuilt.
"""
import argparse
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys

TEMPLATE = pathlib.Path(__file__).with_name("video_notes.template.html")
SLOT = "/*DONNEES*/null"
SOURCE = "source.json"  # which file the frames of a folder come from


def digest(path):
    with open(path, "rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest() if hasattr(hashlib, "file_digest") \
            else hashlib.sha256(handle.read()).hexdigest()


def probe(video):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=codec_name,avg_frame_rate,width,height:stream_side_data=rotation", "-of", "json", str(video)],
                         check=True, capture_output=True, text=True).stdout
    streams = json.loads(out).get("streams")
    if not streams:
        sys.exit(f"{video}: no video stream")
    s = streams[0]
    num, den = map(int, s["avg_frame_rate"].split("/"))
    if not num or not den:
        sys.exit(f"{video}: unknown frame rate")
    turned = any(abs(int(d.get("rotation", 0))) % 180 == 90 for d in s.get("side_data_list", []))
    w, h = (s["height"], s["width"]) if turned else (s["width"], s["height"])
    return {"codec": s["codec_name"], "ips": num / den, "largeur": w, "hauteur": h}


def extract(video, out, codec):
    """A copy the browser plays, and one JPEG per frame, with the same colours in both."""
    run = ["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(video)]
    # no re-encoding; tagged sRGB, else a browser shows the video lighter or darker than the still frames
    tag = ["-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=13:matrix_coefficients=1"] if codec == "h264" else []
    subprocess.run([*run, "-c", "copy", "-movflags", "+faststart", *tag, str(out / video.name)], check=True)
    subprocess.run([*run, "-map", "0:v:0", "-fps_mode", "passthrough",
                    # without the matrix change the JPEG turns green
                    "-vf", "scale=in_color_matrix=bt709:out_color_matrix=bt601:out_range=full,format=yuvj420p",
                    "-q:v", "3", "-start_number", "0", str(out / "images" / "%04d.jpg")], check=True)


def shots(board, fps, total):
    """The shots of a storyboard, their start in frames, whatever its format."""
    if board.get("plans"):
        rows = [(p["id"], p.get("titre"), float(p["debut"])) for p in board["plans"]]
    elif board.get("ecrans"):
        rows, at = [], 0.0
        for e in board["ecrans"]:
            rows.append((e["id"], e.get("titre"), at))
            at += float(e.get("duree_s") or 0)
    else:
        sys.exit("storyboard: neither « plans » nor « ecrans » found")
    text = lambda t: " ".join(map(str, t)) if isinstance(t, list) else str(t or "")  # noqa: E731
    found = [{"id": str(i), "titre": text(t), "debut": round(s * fps)} for i, t, s in sorted(rows, key=lambda r: r[2])]
    kept = [p for p in found if p["debut"] < total]  # a shot past the end of the video cannot be shown
    if len(kept) < len(found):
        print(f"warning: {len(found) - len(kept)} shot(s) start after the end of the video: is it the right storyboard?", file=sys.stderr)
    return kept


def build(video, out, board=None, answers=None, title=None):
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"{tool} not found: install ffmpeg")
    if not video.is_file():
        sys.exit(f"{video}: no such file")
    info, source = probe(video), out / SOURCE
    codec, mark = info.pop("codec"), {"film": video.name, "sha256": digest(video)}
    if source.is_file():
        if json.loads(source.read_text(encoding="utf-8")) != mark:
            sys.exit(f"{out} holds another video: a new version goes to a new folder")
    else:
        if out.exists() and any(out.iterdir()):
            sys.exit(f"{out} is not empty: give a new folder")
        (out / "images").mkdir(parents=True)
        extract(video, out, codec)
        source.write_text(json.dumps(mark), encoding="utf-8")  # last: an interrupted extraction is not taken for a whole one
    total = len(list((out / "images").glob("*.jpg")))
    data = {"titre": title or (board or {}).get("titre") or video.stem, "film": video.name, "total": total, **info,
            "plans": shots(board, info["ips"], total) if board else [{"id": "1", "titre": "vidéo entière", "debut": 0}],
            "avant": answers}
    page = TEMPLATE.read_text(encoding="utf-8")
    assert page.count(SLOT) == 1
    index = out / "index.html"
    index.write_text(page.replace(SLOT, json.dumps(data, ensure_ascii=False).replace("</", "<\\/")), encoding="utf-8")
    return index, data


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("video", type=pathlib.Path)
    a.add_argument("out", type=pathlib.Path)
    a.add_argument("--storyboard", type=pathlib.Path)
    a.add_argument("--answers", type=pathlib.Path)
    a.add_argument("--title")
    a = a.parse_args(argv)
    read = lambda p: json.loads(p.read_text(encoding="utf-8")) if p else None  # noqa: E731
    index, data = build(a.video, a.out, read(a.storyboard), read(a.answers), a.title)
    print(f"{index}: {data['total']} frames, {len(data['plans'])} shot(s)")


if __name__ == "__main__":
    main()
