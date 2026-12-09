"""Lay the recorded voice on the validated storyboard (skill `prompteur`, « Fit the voice »).

  python3 -I fit_voice.py <episode-dir> [--max-hold [S]] [--voice voix.fr.wav]

Input: the prepared voice, voix.<lang>.wav (voix.fr.wav by default, --voice to name another file) and
timing.json (the recording cut, its silences shortened, every word aligned on narration.md; see the plugin's
references/episode-folder.md), and storyboard.json validated by the author.
Output: timing.final.json and voix.final.wav, which the episode's gen.py prefers for the final pass.

Each screen's sentences keep their recorded pace and gaps; the screen starts 0.12 s before its first word and
lasts max(voice, validated viewing time, reading floor): the missing time becomes silence after its last
sentence while the picture holds. The voice is never sped up, slowed down or cut. The rule and layout() belong
to the `storyboard` skill (skills/storyboard/scripts/storyboard.py); run its `check` after gen.py.

Holds. A hold is the silence after a screen's last word; its scripted breath
(`respiration_s` of the screen: `respiration` in prompteur.json, or the storyboard's breath by final mark) is
wanted, not a hold. The script prints every hold that goes more than `tenue_max_s` (storyboard.json → seuils,
default 1.0 s) beyond its breath without a board change. With --max-hold it refuses them instead (exit 1, nothing
written): --max-hold alone takes `tenue_max_s`, --max-hold 1.2 a value. Without the option the output files are
the same as before (MAX_HOLD = None: no cap). The fix of a refused hold is in the composition (reveal on the
voice, keep the element on the next screen of the board), never a cut of the voice.
"""
import importlib.util
import json
import pathlib
import subprocess
import sys

MAX_HOLD = None   # default: report the holds, never refuse


def main():
    args = sys.argv[1:]
    cap = MAX_HOLD
    voice = "voix.fr.wav"
    if "--voice" in args:
        i = args.index("--voice")
        if i + 1 >= len(args):
            sys.exit("--voice needs a file name")
        voice = args[i + 1]
        del args[i:i + 2]
    if "--max-hold" in args:
        i = args.index("--max-hold")
        nxt = args[i + 1] if i + 1 < len(args) else None
        cap = "seuils"
        if nxt is not None and not nxt.startswith("-") and nxt.replace(".", "", 1).isdigit():
            cap = float(nxt)
            del args[i + 1]
        del args[i]
    if len(args) != 1:
        sys.exit("usage: fit_voice.py <episode-dir> [--max-hold [S]] [--voice voix.fr.wav]")
    d = pathlib.Path(args[0]).resolve()
    spec = importlib.util.spec_from_file_location(
        "storyboard", pathlib.Path(__file__).resolve().parents[2] / "storyboard/scripts/storyboard.py")
    sbm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sbm)
    sb = json.loads((d / "storyboard.json").read_text(encoding="utf-8"))
    if not sbm.validated(sb):
        sys.exit("storyboard.json is not validated (or changed since): the author validates it before the voice is laid on it")
    timing = json.loads((d / "timing.json").read_text(encoding="utf-8"))
    lines, total, segs = sbm.layout(timing["lines"], sb)
    limit = sbm.seuils_of(sb)["tenue_max_s"] if cap in (None, "seuils") else cap
    long_holds = [h for h in sbm.holds_of(lines, total, sb) if not h["changement"] and h["au_dela"] > limit]
    for h in long_holds:
        print(f'{"refused" if cap is not None else "warning"}: {h["id"]} holds {h["tenue"]} s, {h["au_dela"]} s beyond its '
              f'breath ({h["respiration"]} s) without a board change (> {limit} s)')
    if cap is not None and long_holds:
        sys.exit("reveal the screen's elements on the voice, or keep them on the next screen of the board (gen.py), "
                 "then storyboard.py init and fit_voice.py again")
    src = d / voice
    # each screen's span of the recording, delayed to its new start, mixed on silence of the new length
    parts, labels = [], []
    for k, (a, b, at) in enumerate(segs):
        parts.append(f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,adelay={int(at * 1000)}:all=1[s{k}]")
        labels.append(f"[s{k}]")
    graph = ";".join(parts) + f";{''.join(labels)}amix=inputs={len(segs)}:normalize=0:dropout_transition=0," \
        f"apad=whole_dur={total:.3f},atrim=0:{total:.3f}[out]"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-filter_complex", graph, "-map", "[out]",
                    "-c:a", "pcm_s16le", str(d / "voix.final.wav")], check=True)
    out = {"fitted": True, "total": total, "storyboard_sha256": sb["validation"]["sha256"], "lines": lines}
    (d / "timing.final.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    held = sum(max(0.0, sc["duree_s"] - sc["voix_s"]) for sc in sb["ecrans"])
    print(f"{len(segs)} screens, total {total}s (voice {timing['total']}s, about {held:.1f}s of hold) "
          f"-> voix.final.wav, timing.final.json; now gen.py, storyboard.py init, fit_voice.py, gen.py, storyboard.py check")


if __name__ == "__main__":
    main()
