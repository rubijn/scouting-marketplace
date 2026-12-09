#!/usr/bin/env python3
"""Write video.<lang>.srt from the real timings of a generated video (skill `video-script`).

    python3 -I srt_from_timings.py <episode-dir> [--lang fr]

Reads, in this order, the first file that exists in <episode-dir>:
  timing.final.json, timing.json   word timings {"lines": [{"text", "words": [[word, start, end], ...]}]}
                                   (the voice laid on the storyboard, or the prepared voice)
  video/timings.json               sentence timings {"scenes": [{"duration", "sentences": [{"text",
                                   "start", "duration"}]}]}: word times are shared out by letter count
                                   inside each sentence (about 0.2 s off)
and writes <episode-dir>/video.<lang>.srt: one line per subtitle, at most 32 characters and 2 s, cut
on the words of each sentence (never across two sentences), an article or a preposition never left
alone at the end of a line. Stdlib only.
"""

from __future__ import annotations

import json
import pathlib
import re
import sys

MAX_CHARS, MAX_DUR = 32, 2.0
WEAK = {"le", "la", "les", "l'", "un", "une", "des", "de", "du", "d'", "à", "au", "aux", "en", "et", "ou",
        "sur", "sous", "par", "pour", "avec", "dans", "que", "qui", "ce", "c'est", "ne", "n'", "se", "son",
        "sa", "ses", "leur", "il", "elle", "on", "y", "a", "the", "of", "to"}


def word_times(sentence: dict, base: float) -> list[tuple[str, float, float]]:
    words = sentence["text"].split()
    weights = [len(re.sub(r"\W", "", w)) + 2 + (3 if w[-1] in ",;:" else 5 if w[-1] in ".!?" else 0) for w in words]
    t, total, out = base + sentence["start"], sum(weights), []
    for word, weight in zip(words, weights):
        d = sentence["duration"] * weight / total
        out.append((word, t, t + d))
        t += d
    return out


def lines(words: list[tuple[str, float, float]]) -> list[list[tuple[str, float, float]]]:
    out, cur = [], []
    for w in words:
        text = " ".join(x[0] for x in cur + [w])
        if cur and (len(text) > MAX_CHARS or w[2] - cur[0][1] > MAX_DUR):
            # do not end a line on a weak word: carry it to the next line
            carry = []
            while len(cur) > 1 and cur[-1][0].lower() in WEAK:
                carry.insert(0, cur.pop())
            out.append(cur)
            cur = carry
        cur.append(w)
        if w[0][-1] in ",;:" and len(" ".join(x[0] for x in cur)) >= 12:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def stamp(t: float) -> str:
    ms = round(t * 1000)
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def main() -> int:
    args = sys.argv[1:]
    lang = "fr"
    if "--lang" in args:
        i = args.index("--lang")
        if i + 1 >= len(args):
            print(__doc__, file=sys.stderr)
            return 2
        lang = args[i + 1]
        del args[i:i + 2]
    if len(args) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    folder = pathlib.Path(args[0])
    entries, offset = [], 0.0
    word_file = next((folder / n for n in ("timing.final.json", "timing.json") if (folder / n).exists()), None)
    if word_file:
        timing = json.loads(word_file.read_text(encoding="utf-8"))
        for line in timing["lines"]:
            entries += lines([(w, float(s), float(e)) for w, s, e in line["words"]])
        offset = float(timing.get("total") or (entries[-1][-1][2] if entries else 0.0))
    else:
        timings = json.loads((folder / "video" / "timings.json").read_text(encoding="utf-8"))
        for scene in timings["scenes"]:
            for sentence in scene["sentences"]:
                entries += lines(word_times(sentence, offset))
            offset += scene["duration"]
    blocks = []
    for n, line in enumerate(entries, 1):
        text = " ".join(w[0] for w in line)
        start, end = line[0][1], min(line[-1][2], line[0][1] + MAX_DUR)
        if len(text) > MAX_CHARS:
            print(f"WARN subtitle {n} has {len(text)} characters: {text}", file=sys.stderr)
        blocks.append(f"{n}\n{stamp(start)} --> {stamp(end)}\n{text}\n")
    target = folder / f"video.{lang}.srt"
    target.write_text("\n".join(blocks), encoding="utf-8")
    print(f"{target}: {len(blocks)} subtitles, {offset:.2f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
