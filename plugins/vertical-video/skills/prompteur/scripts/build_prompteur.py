"""Build the teleprompter page of a video episode (skill `prompteur`).

  python3 -I build_prompteur.py <episode-dir> --init   write prompteur.json from narration.md (tones empty)
  python3 -I build_prompteur.py <episode-dir>          write prompteur.html from prompteur.json

narration.md: one `##` per beat, one spoken sentence per line, visual notes on `>` lines (ignored).
prompteur.json: {"title", "rate", "pause", "lines": [{"section", "text", "tone", "emphasis": [..]}]}.
The spoken text of prompteur.json must match narration.md line for line: the build stops otherwise,
because the recording is aligned on narration.md and the teleprompter must show exactly that text.
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "assets" / "prompteur.template.html"
SKIP = ("À lire", "Les lignes")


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


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        fail("usage: build_prompteur.py <episode-dir> [--init]")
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
                "lines": [dict(s, tone="", emphasis=[]) for s in spoken]}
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
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/null", blob, 1)
    html = html.replace("<title>Prompteur</title>", f"<title>Prompteur · {data.get('title', '')}</title>", 1)
    out = d / "prompteur.html"
    out.write_text(html, encoding="utf-8")
    print(f"wrote {out} ({len(data['lines'])} lines)")


if __name__ == "__main__":
    main()
