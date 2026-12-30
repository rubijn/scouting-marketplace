"""Build the teleprompter page of a video episode (skill `prompteur`).

  python3 -I build_prompteur.py <episode-dir> --init   write prompteur.json from narration.md (tones empty)
  python3 -I build_prompteur.py <episode-dir>          write prompteur.html from prompteur.json
  python3 -I build_prompteur.py <episode-dir> --compare timing.json
                                                       print the gap between the page's words and a recorded voice

narration.md: one `##` per beat, one spoken sentence per line, visual notes on `>` lines (ignored).
prompteur.json: {"title", "rate", "pause", "lines": [{"section", "text", "tone", "emphasis": [..], "cues": [..]}]}.
A cue is {"on": exact substring, "cue": up | down | slow | soft | pause, "s": seconds, for a pause only}, two per
line at most; it applies to whole words. The page highlights the word to speak now: its times come from
draft_timing.py (line_words), here, and the page only plays them.
The spoken text of prompteur.json must match narration.md line for line: the build stops otherwise,
because the recording is aligned on narration.md and the teleprompter must show exactly that text.
"""
import html
import importlib.util
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "assets" / "prompteur.template.html"
SKIP = ("À lire", "Les lignes")
CUES = ("up", "down", "slow", "soft", "pause")
MAX_CUES, SLOW, PAUSE = 2, 1.4, 0.4  # cues per line, stretch of a slow word, default seconds of a pause
NEAR, TARGET = 0.35, 0.9  # --compare: share of the words that must start within NEAR seconds of the voice

_spec = importlib.util.spec_from_file_location("draft_timing", HERE / "draft_timing.py")
draft_timing = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(draft_timing)


def narration_lines(path):
    title, section, out = "", "", []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith(">") or line.startswith(SKIP):
            continue
        if line.startswith("## "):
            section = line[3:].strip()
        elif line.startswith("# "):
            title = line[2:].strip()
        else:
            out.append({"section": section, "text": line})
    return title, out


def fail(msg):
    sys.exit(f"build_prompteur: {msg}")


def spans(text, toks):
    """Where each word stands in the text (a word may hold a space: « laquelle ? »)."""
    out, at = [], 0
    for t in toks:
        m = re.compile(r"\s+".join(map(re.escape, t.split()))).search(text, at)
        out.append(m.span())
        at = m.end()
    return out


def check_cues(line, n):
    cues = line.get("cues") or []
    if len(cues) > MAX_CUES:
        fail(f"line {n}: {len(cues)} cues, {MAX_CUES} at most")
    for c in cues:
        if c.get("cue") not in CUES:
            fail(f"line {n}: unknown cue {c.get('cue')!r}, expected one of {', '.join(CUES)}")
        if not c.get("on") or c["on"] not in line["text"]:
            fail(f"line {n}: cue on {c.get('on')!r}, which is not in the text")
        if "s" in c and (c["cue"] != "pause" or type(c["s"]) not in (int, float) or not 0 < c["s"] <= 5):
            fail(f"line {n}: \"s\" is the length of a pause, in seconds (0 to 5)")
    return cues


def karaoke(line, n=1):
    """(html, words) of a line; words = [[seconds at the reference pace, seconds of silence after], ...]."""
    text = line["text"]
    toks, durs = draft_timing.line_words(text)
    at = spans(text, toks)
    words = [[d, 0] for d in durs]
    marks = [[] for _ in toks]  # classes of each word
    for c in check_cues(line, n):
        a = text.index(c["on"])
        on = [k for k, (s, e) in enumerate(at) if s < a + len(c["on"]) and e > a]
        if not on:
            fail(f"line {n}: cue on {c['on']!r}, which holds no word")
        if c["cue"] == "pause":
            words[on[-1]][1] += c.get("s", PAUSE)
            continue
        for k in on:
            marks[k].append("c-" + c["cue"])
            if c["cue"] == "slow":
                words[k][0] *= SLOW
        if c["cue"] in ("up", "down"):  # one arrow, above the first word
            marks[on[0]].append("first")
    stressed = set()
    for e in line.get("emphasis") or []:
        a = text.index(e)
        stressed.update(range(a, a + len(e)))

    def rich(a, b):  # text[a:b], its stressed characters in <em>
        out, k = "", a
        while k < b:
            j = k
            while j < b and (j in stressed) == (k in stressed):
                j += 1
            part = html.escape(text[k:j], quote=False)
            out += f"<em>{part}</em>" if k in stressed else part
            k = j
        return out

    out, end = "", 0
    for k, (a, b) in enumerate(at):
        gap = rich(end, a)
        both = [c for c in marks[k] if k and c in marks[k - 1] and c in ("c-slow", "c-soft")]
        out += f'<span class="{" ".join(both)}">{gap}</span>' if both else gap  # the underline runs across the space
        word = f'<span class="{" ".join(["w"] + marks[k])}">{rich(a, b)}</span>'
        out += f'<span class="nb">{word}<span class="pz">‖</span></span>' if words[k][1] else word
        end = b
    return out + rich(end, len(text)), [[round(d, 3), p] for d, p in words]


def starts(words, rate=4.5, hold=0):
    """Start of each word, counted from the first one; the same sum as clock() in the page."""
    total, t, out = sum(d for d, _ in words), 0, []
    for d, p in words:
        out.append(t)
        t += d * 4.5 / rate + hold * d / total + p
    return out


def compare(data, timing):
    """Print the gap of each word with a recorded voice; the first word of a line, 0 by construction, is not counted."""
    if [l["text"] for l in timing["lines"]] != [l["text"] for l in data["lines"]]:
        fail("--compare: the recorded lines are not those of prompteur.json")
    gaps = []
    for n, (line, rec) in enumerate(zip(data["lines"], timing["lines"]), 1):
        est = starts(karaoke(line, n)[1], data.get("rate") or 4.5, line.get("hold") or 0)
        real = [w[1] - rec["words"][0][1] for w in rec["words"]]
        if len(est) != len(real):
            fail(f"--compare: line {n} has {len(est)} words here, {len(real)} in the recording")
        g = [(e - r, w[0]) for e, r, w in zip(est, real, rec["words"])][1:]
        gaps += [abs(x) for x, _ in g]
        if g:
            x, w = max(g, key=lambda v: abs(v[0]))
            print(f"{n:3}  {x:+.2f} s at « {w} »  {line['text']}")
    if not gaps:
        fail("--compare: no line of two words or more")
    near = sum(g <= NEAR for g in gaps) / len(gaps)
    print(f"{near:.0%} of {len(gaps)} words within {NEAR} s (first word of each line not counted), "
          f"target {TARGET:.0%}: {'met' if near >= TARGET else 'NOT met'}; + = the page is late")


def main():
    argv, timing = sys.argv[1:], None
    if "--compare" in argv:
        k = argv.index("--compare")
        timing = argv[k + 1] if k + 1 < len(argv) else fail("--compare needs a timing.json")
        del argv[k:k + 2]
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 1:
        fail("usage: build_prompteur.py <episode-dir> [--init | --compare timing.json]")
    d = pathlib.Path(args[0])
    narr = d / "narration.md"
    if not narr.exists():
        fail(f"{narr} missing")
    title, spoken = narration_lines(narr)
    data_path = d / "prompteur.json"

    if "--init" in sys.argv:
        if data_path.exists():
            fail(f"{data_path} exists: edit it, or delete it first")
        data = {"title": title, "rate": 4.5, "pause": 1.2,
                "lines": [dict(s, tone="", emphasis=[], cues=[]) for s in spoken]}
        data_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {data_path} ({len(spoken)} lines): add a tone and the words to stress, then rebuild")
        return

    if not data_path.exists():
        fail(f"{data_path} missing: run with --init first")
    data = json.loads(data_path.read_text(encoding="utf-8"))
    got = [l["text"] for l in data["lines"]]
    want = [s["text"] for s in spoken]
    if got != want:
        for k, (a, b) in enumerate(zip(got + [""] * len(want), want + [""] * len(got))):
            if a != b:
                fail(f"line {k + 1} differs from narration.md:\n  prompteur.json: {a!r}\n  narration.md:   {b!r}")
    for k, l in enumerate(data["lines"]):
        for e in l.get("emphasis", []):
            if e not in l["text"]:
                fail(f"line {k + 1}: emphasis {e!r} is not in the text")
    if timing:
        path = next((p for p in (pathlib.Path(timing), d / timing) if p.is_file()), None)
        return compare(data, json.loads(path.read_text(encoding="utf-8")) if path else fail(f"{timing} missing"))
    for k, l in enumerate(data["lines"]):
        l["html"], l["words"] = karaoke(l, k + 1)
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    page = TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/null", blob, 1)
    page = page.replace("<title>Prompteur</title>",
                        f"<title>Prompteur · {html.escape(data.get('title', ''))}</title>", 1)
    out = d / "prompteur.html"
    out.write_text(page, encoding="utf-8")
    print(f"wrote {out} ({len(data['lines'])} lines)")


if __name__ == "__main__":
    main()
