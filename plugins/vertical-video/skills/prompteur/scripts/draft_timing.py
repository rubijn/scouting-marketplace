"""Estimated word timings for a silent draft video, before the voice is recorded (skill `prompteur`).

  python3 -I draft_timing.py <episode-dir>

Writes <episode-dir>/timing.draft.json, same shape as the timing.json that prep_voice.py writes from the
recording ({"total", "lines": [{"text", "words": [[word, start, end], ...]}]}) plus "draft": true, so the
episode's gen.py builds the same composition, without a voice. Words are cut exactly as prep_voice.py
does (« » ? : stick to their word), so the scene and caption code does not change when the real
timing.json replaces this one.

Durations were fitted on two recordings of a French voice (voice cut by prep_voice.py, gaps shortened to
0.35 s); the syllable count below is French. For another language or voice, refit the constants: a line lasts 0.35 s + 0.13 s per syllable + 0.3 s per pause
mark inside it (, : ; ? ! …), mean error about 0.3 s per line; then 0.35 s between lines, plus the line's
`hold` from prompteur.json (capped at 0.7 s), and 0.6 s after the last line for the loop. A line's scripted breath
(`respiration` in prompteur.json, or the storyboard's breath by final mark when storyboard.json has `seuils`)
replaces the 0.35 s when longer. On the two reference recordings the estimated total was 0.1 to 0.3 s short and no
line started more than 1.5 s off.
Inside a line, each word gets a share proportional to its syllables.

With a storyboard (D/storyboard.json, skill `storyboard`), the estimated voice is then laid on the screens:
each screen starts its first line 0.12 s after its cut and lasts max(voice, viewing time, reading floor), the
extra time being a silent hold after its last line. The reading time is a floor the voice never shortens. That
rule and its layout() live in skills/storyboard/scripts/storyboard.py; this script only estimates the voice.
"""
import importlib.util
import json
import pathlib
import re
import sys
import unicodedata

LEAD, PER_SYL, PER_MARK, GAP, TAIL, START = 0.35, 0.13, 0.3, 0.35, 0.6, 0.1
VOWELS = re.compile(r"[aeiouyàâäéèêëîïôöûùüœæ]+")


def key(w):  # as in prep_voice.py
    w = unicodedata.normalize("NFKD", w.lower())
    return "".join(c for c in w if c.isalnum())


def narration_lines(d):  # as prep_voice.py align()
    return [l.strip() for l in (d / "narration.md").read_text(encoding="utf-8").splitlines()
            if l.strip() and not l.startswith(("#", ">", "À lire", "Les lignes"))]


def tokens(line):  # as prep_voice.py align(): spaced French punctuation sticks to its word
    toks, pending = [], ""
    for w in line.split():
        if not key(w):
            if w in ("«", "“"):
                pending += w + " "
            elif toks:
                toks[-1] += " " + w
            continue
        toks.append(pending + w)
        pending = ""
    return toks


def syllables(w):
    w = w.lower().replace("'", " ").replace("’", " ")
    if re.fullmatch(r"000[.,:;?!…]*", w):
        return 1  # the thousands group of « 15 000 » is read « mille », not three digits
    n = len(VOWELS.findall(w))
    if re.search(r"[^aeiouy\W]es?\b", w) and n > 1 and not re.search(r"(é|è)es?\b", w):
        n -= 1  # mute final e: « excuse » is 2 syllables, not 3
    return max(1, n) + 2 * len(re.findall(r"\d", w))  # a digit is read as a word


def line_words(line):
    """The words of a line and the seconds each one takes; also the clock of the teleprompter page."""
    toks = tokens(line)
    syl = [syllables(w) for w in toks]
    marks = len(re.findall(r"[?!,:;…]", line.rstrip(".?!…: »")))
    dur = LEAD + PER_SYL * sum(syl) + PER_MARK * marks
    return toks, [dur * n / sum(syl) for n in syl]


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: draft_timing.py <episode-dir>")
    d = pathlib.Path(sys.argv[1]).resolve()
    holds = {}
    pj = d / "prompteur.json"
    if pj.exists():
        holds = {l["text"]: l.get("hold", 0) for l in json.loads(pj.read_text(encoding="utf-8"))["lines"]}
    spec = importlib.util.spec_from_file_location(
        "storyboard", pathlib.Path(__file__).resolve().parents[2] / "storyboard/scripts/storyboard.py")
    sb_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sb_mod)
    sb_file = d / "storyboard.json"
    sb = json.loads(sb_file.read_text(encoding="utf-8")) if sb_file.exists() else None
    if not (d / "narration.md").is_file():
        raise SystemExit(f"no narration.md in {d}: write the spoken text first, one line per sentence (video-script)")
    texts = narration_lines(d)
    breath = dict(zip(texts, sb_mod.breaths(d, texts, sb)))
    t, out = START, []
    for line in texts:
        words, s = [], t
        for w, dur in zip(*line_words(line)):
            e = s + dur
            words.append([w, round(s, 3), round(e, 3)])
            s = e
        out.append({"text": line, "words": words})
        gap = max(GAP, breath[line] or 0.0)
        t = s + gap + min(0.7, holds.get(line, 0))
    total = round(t - gap + TAIL, 3)
    if sb is not None:
        out, total, _ = sb_mod.layout(out, sb)
        print("laid on storyboard.json (viewing times and reading floors kept)")
    (d / "timing.draft.json").write_text(json.dumps({"draft": True, "total": total, "lines": out},
                                                    ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} lines, {sum(len(l['words']) for l in out)} words, total {total}s (estimated) -> timing.draft.json")


if __name__ == "__main__":
    main()
