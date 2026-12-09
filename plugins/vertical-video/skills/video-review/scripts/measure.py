#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# ///
"""Step 3 of video-review: rhythm, sound and subtitle numbers of a rendered video.

    uv run measure.py <video.mp4> --out <work dir> [--words words.json] [--srt video.fr.srt]

Reads <work dir>/cuts.json and layout.json when present (extract.py, layout.py). Writes
measures.json and measures.md (numbers with a ✓ / ⚠ verdict against the channel rules).
Local only: ffmpeg / ffprobe. Standard library only.
"""
import argparse, json, re, statistics, subprocess
from pathlib import Path

# Channel rules (short-form-video-script WATCH; the plugin's references/script-rules.md and channel-style.md)
RULES = {
    "duration": (15, 60),        # s; 15–35 s is the sweet spot, past 60 s flag
    "max_static": 4.0,           # s without any visual change in the graphics
    "hook_change": 3.0,          # s: something must move or change before this
    "lufs": (-16, -12),          # integrated loudness for TikTok / Reels, target -14
    "true_peak": -1.0,           # dBTP
    "wpm": (140, 200),           # French voice-over, short-form
    "pause": 0.7,                # s of silence inside the speech that feels like a hole
    "srt_chars": 32,
    "srt_secs": 2.0,
}


def ff(args):
    return subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *args], capture_output=True, text=True).stderr


def probe(video):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels",
                          "-of", "json", str(video)], capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    v = next((s for s in j["streams"] if s["codec_type"] == "video"), {})
    a = next((s for s in j["streams"] if s["codec_type"] == "audio"), None)
    num, den = map(int, v.get("r_frame_rate", "0/1").split("/"))
    return {"duration": float(j["format"]["duration"]), "width": v.get("width"), "height": v.get("height"),
            "fps": round(num / den, 2) if den else None, "vcodec": v.get("codec_name"),
            "audio": bool(a), "acodec": a and a.get("codec_name"), "sample_rate": a and a.get("sample_rate")}


def intervals(stderr, start_key, end_key):
    starts = [float(x) for x in re.findall(start_key + r":\s*([\d.]+)", stderr)]
    ends = [float(x) for x in re.findall(end_key + r":\s*([\d.]+)", stderr)]
    return [(s, ends[i] if i < len(ends) else None) for i, s in enumerate(starts)]


def freezes(video, crop, dur, d=2.0):
    err = ff(["-i", str(video), "-vf", f"{crop},freezedetect=n=0.003:d={d}", "-an", "-f", "null", "-"])
    return [(round(s, 2), round(e if e is not None else dur, 2)) for s, e in
            intervals(err, "lavfi.freezedetect.freeze_start", "lavfi.freezedetect.freeze_end")]


def loudness(video):
    err = ff(["-i", str(video), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"])
    summ = err[err.rfind("Summary:"):]
    g = lambda pat: (lambda m: float(m.group(1)) if m else None)(re.search(pat, summ))
    return {"lufs": g(r"I:\s*(-?[\d.]+) LUFS"), "lra": g(r"LRA:\s*([\d.]+) LU"), "true_peak": g(r"Peak:\s*(-?[\d.]+) dBFS")}


def silences(video, dur):
    err = ff(["-i", str(video), "-vn", "-af", "silencedetect=n=-35dB:d=0.4", "-f", "null", "-"])
    return [(round(s, 2), round(e if e is not None else dur, 2)) for s, e in
            intervals(err, "silence_start", "silence_end")]


def gray_frame(video, t):
    p = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1",
                        "-vf", "crop=iw:ih-40:0:40,scale=54:96,format=gray", "-f", "rawvideo", "-"], capture_output=True)
    return p.stdout


def load_words(words, srt):
    if words and Path(words).exists():
        w = json.loads(Path(words).read_text())
        if isinstance(w, dict) and "lines" in w:   # timing.json / timing.final.json: [[word, start, end], ...] per line
            w = [{"w": a, "s": b, "e": c} for line in w["lines"] for a, b, c in line["words"]]
        elif isinstance(w, dict):
            w = w.get("words", [])
        return [{"w": x.get("w") or x.get("word", ""), "s": float(x["s"] if "s" in x else x["start"]),
                 "e": float(x["e"] if "e" in x else x["end"])} for x in w]
    return []


def load_srt(srt):
    cues = []
    if not srt or not Path(srt).exists():
        return cues
    for block in re.split(r"\n\s*\n", Path(srt).read_text(encoding="utf-8").strip()):
        lines = block.strip().splitlines()
        tl = next((l for l in lines if "-->" in l), None)
        if not tl:
            continue
        def sec(x):
            h, m, rest = x.strip().replace(",", ".").split(":")
            return int(h) * 3600 + int(m) * 60 + float(rest)
        s, e = map(sec, tl.split("-->"))
        text = [l for l in lines if "-->" not in l and not l.strip().isdigit()]
        cues.append({"s": s, "e": e, "lines": text})
    return cues


def ok(cond):
    return "✓" if cond else "⚠"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out", required=True)
    ap.add_argument("--words")
    ap.add_argument("--srt")
    a = ap.parse_args()
    video, work = Path(a.video), Path(a.out)
    work.mkdir(parents=True, exist_ok=True)
    info = probe(video)
    dur = info["duration"]
    m = {"probe": info}
    md = [f"# Measures · {video.name}", "",
          "| check | value | rule | |", "|---|---|---|---|"]
    row = lambda name, val, rule, good: md.append(f"| {name} | {val} | {rule} | {ok(good)} |")

    row("format", f'{info["width"]}×{info["height"]} · {info["fps"]} fps · {info["vcodec"]}/{info["acodec"]}',
        "1080×1920, 30 fps, h264/aac", (info["width"], info["height"]) == (1080, 1920))
    lo, hi = RULES["duration"]
    row("duration", f"{dur:.1f} s", f"{lo}–{hi} s (sweet spot 15–35 s)", lo <= dur <= hi)

    # cuts and shots
    cuts_f = work / "cuts.json"
    raw = json.loads(cuts_f.read_text())["cuts"] if cuts_f.exists() else []
    cuts = []
    for c in raw:
        if not cuts or c["t"] - cuts[-1] > 0.4:
            cuts.append(c["t"])
    bounds = [0.0, *cuts, dur]
    shots = [round(b - a_, 2) for a_, b in zip(bounds, bounds[1:])]
    m["cuts"], m["shots"] = cuts, shots
    row("scene changes", f"{len(cuts)} · {len(cuts) / dur * 60:.0f}/min", "one beat = one picture change", len(cuts) > 0)
    row("shot length", f"median {statistics.median(shots):.1f} s · longest {max(shots):.1f} s at {bounds[shots.index(max(shots))]:.1f} s",
        "a scene carries one beat; > 8 s needs motion inside", max(shots) <= 8)

    # static stretches: whole picture (minus the progress bar) and graphics only (above the captions)
    crop_all = "crop=iw:ih-40:0:40"
    fr_all = freezes(video, crop_all, dur)
    lay = work / "layout.json"
    cap_top = None
    if lay.exists():
        tops = [r["caption"]["top"] for r in json.loads(lay.read_text()) if r.get("caption")]
        cap_top = int(statistics.median(tops)) - 20 if tops else None
    fr_gfx = freezes(video, f"crop=iw:{cap_top - 40}:0:40", dur) if cap_top and cap_top > 200 else []
    m["static_all"], m["static_graphics"] = fr_all, fr_gfx
    longest = max([e - s for s, e in fr_all], default=0)
    row("still picture", ", ".join(f"{s:.1f}–{e:.1f} s" for s, e in fr_all) or "none ≥ 2 s",
        f"≤ {RULES['max_static']:.0f} s with nothing moving", longest <= RULES["max_static"])
    if cap_top:
        lg = max([e - s for s, e in fr_gfx], default=0)
        row("still graphics (captions masked)", ", ".join(f"{s:.1f}–{e:.1f} s" for s, e in fr_gfx) or "none ≥ 2 s",
            f"picture changes every 2–4 s, captions do not count", lg <= RULES["max_static"])
    first_change = min([cuts[0] if cuts else dur] + [e for s, e in fr_all if s <= 0.05] or [dur])
    opening_still = next((e for s, e in fr_all if s <= 0.05), 0.0)
    row("opening", f"still for {opening_still:.1f} s · first scene change at {cuts[0] if cuts else dur:.1f} s",
        f"something moves before {RULES['hook_change']:.0f} s", opening_still < RULES["hook_change"])

    blk = intervals(ff(["-i", str(video), "-vf", "blackdetect=d=0.08:pic_th=0.98", "-an", "-f", "null", "-"]),
                    "black_start", "black_end")
    m["black"] = blk
    row("black frames", ", ".join(f"{s:.2f}–{e:.2f} s" for s, e in blk) or "none", "none", not blk)

    # loop: how close the last frame is to the first
    f0, f1 = gray_frame(video, 0.0), gray_frame(video, max(dur - 0.05, 0))
    if f0 and f1 and len(f0) == len(f1):
        diff = sum(abs(x - y) for x, y in zip(f0, f1)) / len(f0)
        m["loop_diff"] = round(diff, 1)
        row("loop (last vs first frame)", f"mean difference {diff:.1f}/255", "< 12 for a seamless loop", diff < 12)

    # sound
    if info["audio"]:
        L = loudness(video)
        m["loudness"] = L
        lo, hi = RULES["lufs"]
        row("loudness", f'{L["lufs"]} LUFS · LRA {L["lra"]} LU', f"{lo} to {hi} LUFS (target -14)",
            L["lufs"] is not None and lo <= L["lufs"] <= hi)
        row("true peak", f'{L["true_peak"]} dBTP', f"≤ {RULES['true_peak']} dBTP",
            L["true_peak"] is not None and L["true_peak"] <= RULES["true_peak"])
        sil = silences(video, dur)
        m["silences"] = sil
        lead = next((e for s, e in sil if s <= 0.05), 0.0)
        holes = [(s, e) for s, e in sil if s > 0.05 and e < dur - 0.3 and e - s >= RULES["pause"]]
        row("voice starts at", f"{lead:.2f} s", "< 0.3 s: no silent intro", lead < 0.3)
        row("silent holes", ", ".join(f"{s:.1f}–{e:.1f} s" for s, e in holes) or "none",
            f"no pause ≥ {RULES['pause']} s inside the speech", not holes)
    else:
        row("audio", "no audio stream", "voice-over expected", False)

    # speech rate from the word timings
    words = load_words(a.words, a.srt)
    if words:
        speech = words[-1]["e"] - words[0]["s"]
        wpm = len(words) / speech * 60 if speech else 0
        lo, hi = RULES["wpm"]
        in3 = sum(1 for w in words if w["s"] < 3.0)
        gaps = [(words[i]["e"], words[i + 1]["s"]) for i in range(len(words) - 1) if words[i + 1]["s"] - words[i]["e"] >= RULES["pause"]]
        m["speech"] = {"words": len(words), "wpm": round(wpm), "words_first_3s": in3, "gaps": gaps}
        row("speech rate", f"{len(words)} words · {wpm:.0f} words/min", f"{lo}–{hi} words/min", lo <= wpm <= hi)
        row("words in the first 3 s", str(in3), "the hook is said in full before 3 s", in3 >= 5)
        row("gaps between words", ", ".join(f"{s:.1f}–{e:.1f} s" for s, e in gaps) or "none",
            f"< {RULES['pause']} s", not gaps)

    cues = load_srt(a.srt)
    if cues:
        long_l = [(c["s"], l) for c in cues for l in c["lines"] if len(l) > RULES["srt_chars"]]
        long_t = [(c["s"], c["e"] - c["s"]) for c in cues if c["e"] - c["s"] > RULES["srt_secs"] + 0.05]
        overlap = [cues[i]["s"] for i in range(len(cues) - 1) if cues[i]["e"] > cues[i + 1]["s"] + 0.01]
        m["srt"] = {"cues": len(cues), "long_lines": long_l, "long_cues": long_t, "overlaps": overlap}
        row("SRT line length", f"{len(long_l)} line(s) over {RULES['srt_chars']} chars", f"≤ {RULES['srt_chars']} chars", not long_l)
        row("SRT cue length", ", ".join(f"{s:.1f} s ({d:.1f} s)" for s, d in long_t) or "all ≤ 2 s",
            f"≤ {RULES['srt_secs']:.0f} s a cue", not long_t)
        row("SRT overlaps", ", ".join(f"{s:.1f} s" for s in overlap) or "none", "none", not overlap)
        if words:
            end_gap = abs(cues[-1]["e"] - words[-1]["e"])
            row("SRT vs voice (end)", f"{end_gap:.2f} s apart", "< 0.3 s", end_gap < 0.3)

    (work / "measures.json").write_text(json.dumps(m, indent=1, ensure_ascii=False))
    (work / "measures.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
