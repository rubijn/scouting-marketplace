#!/usr/bin/env python3
"""List the vault notes the `article` skill can publish, for interactive picking.

A candidate is an original note (no `translation_of`) that may be published and is not published
yet. "May be published": `sensitivity: public` on the note and on each translation. A note with no
`sensitivity` property is a candidate too, flagged "sensitivity not set": the owner confirms it
before anything is written. "Published": named by a `note:` item of the site's list file, or by the
`based_on:` of an article of the site.

The vault comes from the plugin's resolver (scripts/resolve-vault.sh), or --vault. The site comes
from `.scouting/site.json` in the current directory or a parent. When the vault has a generated
index (`_index/catalog.jsonl`, one JSON object per note with path, name, locale, translation_of,
sensitivity, summary, updated), it is used; otherwise the notes' frontmatter is read directly.

Usage (from the site's repository):
  pick-note.py browse [<folder>]   subfolders (with candidate counts) and notes of <folder>
  pick-note.py recent [<n>]        the n most recently updated candidates (default 10)
  pick-note.py search <words...>   candidates whose name, path or summary contain every word
  pick-note.py resolve <input>     turn a name, [[wikilink]], vault-relative or absolute path into a note
Options: --all (also list notes that cannot be picked, with the reason), --vault <path>.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[3]
SKIP_DIRS = {"daily", "todo", "Clippings", "archive"}  # never article sources; "_*" and ".*" are skipped too


def die(msg: str, code: int = 1):
    print(msg, file=sys.stderr)
    raise SystemExit(code)


def take_option(args: list[str], name: str) -> str | None:
    if name in args:
        i = args.index(name)
        if i + 1 >= len(args):
            die(f"{name} needs a value")
        value = args[i + 1]
        del args[i : i + 2]
        return value
    return None


ARGS = sys.argv[1:]
SHOW_ALL = "--all" in ARGS
ARGS = [a for a in ARGS if a != "--all"]
VAULT_ARG = take_option(ARGS, "--vault")


def vault_path() -> Path:
    if VAULT_ARG:
        v = Path(VAULT_ARG).expanduser()
    else:
        resolver = PLUGIN_ROOT / "scripts" / "resolve-vault.sh"
        run = subprocess.run(["bash", str(resolver)], capture_output=True, text=True)
        if run.returncode == 2:
            die("No vault configured: ask the user where it lives (see references/vault-resolution.md).", 2)
        if run.returncode != 0:
            die(f"Vault not found: {run.stdout.strip() or run.stderr.strip()}", 3)
        v = Path(run.stdout.strip())
    if not v.is_dir():
        die(f"Vault does not exist: {v}", 3)
    return v


def site_config() -> tuple[Path, dict]:
    here = Path.cwd().resolve()
    for d in (here, *here.parents):
        f = d / ".scouting" / "site.json"
        if f.is_file():
            return d, json.loads(f.read_text())
    die("No .scouting/site.json in this directory or a parent: run from the site's repository.")


FM_KEYS = ("sensitivity", "translation_of", "locale", "summary", "updated")


def read_frontmatter(path: Path) -> dict:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    if not text.startswith("---"):
        return {}
    block = text[3:].split("\n---", 1)[0]
    out = {}
    for line in block.splitlines():
        m = re.match(r"^([A-Za-z_]+):\s*(.*?)\s*$", line)
        if m and m.group(1) in FM_KEYS:
            out[m.group(1)] = m.group(2).strip().strip("'\"")
    return out


def scan_vault(v: Path) -> list[dict]:
    rows = []
    for root, dirs, files in os.walk(v):
        dirs[:] = [d for d in dirs if not d.startswith((".", "_")) and d not in SKIP_DIRS]
        for f in files:
            if not f.endswith(".md"):
                continue
            p = Path(root) / f
            fm = read_frontmatter(p)
            tr = re.sub(r"^\[\[|\]\]$", "", fm.get("translation_of", "")).split("|")[0]
            updated = fm.get("updated") or dt.date.fromtimestamp(p.stat().st_mtime).isoformat()
            rows.append({
                "path": str(p.relative_to(v)),
                "name": p.stem,
                "locale": fm.get("locale", ""),
                "translation_of": tr,
                "sensitivity": fm.get("sensitivity") or None,
                "summary": fm.get("summary", ""),
                "updated": str(updated)[:10],
            })
    return rows


V = vault_path()
SITE_ROOT, SITE = site_config()
INDEX = V / "_index" / "catalog.jsonl"
if INDEX.is_file():
    ROWS = [json.loads(l) for l in INDEX.read_text().splitlines() if l.strip()]
else:
    ROWS = scan_vault(V)
BY_NAME = {r["name"]: r for r in ROWS}
TRANSLATIONS: dict[str, list] = {}
for r in ROWS:
    if r.get("translation_of"):
        TRANSLATIONS.setdefault(r["translation_of"], []).append(r)

PUBLISHED: set[str] = set()
articles = SITE.get("articles", {})
list_file = SITE_ROOT / articles["list"] if articles.get("list") else None
if list_file and list_file.is_file():
    for m in re.finditer(r"^\s*-?\s*note:\s*(.+?)\s*$", list_file.read_text(), re.M):
        if not m.group(0).lstrip().startswith("#"):
            PUBLISHED.add(m.group(1).strip().strip("'\""))
articles_dir = SITE_ROOT / articles["dir"] if articles.get("dir") else None
if articles_dir and articles_dir.is_dir():
    for f in articles_dir.rglob("*.md"):
        m = re.search(r"^based_on:\s*(.+?)\s*$", f.read_text(errors="replace"), re.M)
        if m:
            PUBLISHED.add(m.group(1).strip().strip("'\""))


def reason(r) -> str:
    """Why a note cannot be picked; empty when it is a candidate."""
    if r.get("translation_of"):
        return f"translation of «{r['translation_of']}»"
    if r.get("sensitivity") not in (None, "", "public"):
        return str(r["sensitivity"])
    bad = [t.get("locale") or t["name"] for t in TRANSLATIONS.get(r["name"], [])
           if t.get("sensitivity") not in (None, "", "public")]
    if bad:
        return f"translation not public ({', '.join(bad)})"
    if r["name"] in PUBLISHED:
        return "already published"
    return ""


def warning(r) -> str:
    unset = not r.get("sensitivity") or any(not t.get("sensitivity") for t in TRANSLATIONS.get(r["name"], []))
    return "sensitivity not set: confirm with the owner" if unset else ""


def visible(r) -> bool:
    return SHOW_ALL or not reason(r)


def line(i, r) -> str:
    langs = "/".join(sorted({x for x in (r.get("locale"), *(t.get("locale") for t in TRANSLATIONS.get(r["name"], []))) if x}))
    summary = (r.get("summary") or "").replace("\n", " ")
    summary = summary[:110] + "…" if len(summary) > 110 else summary
    why, warn = reason(r), warning(r)
    flag = f"  [not pickable: {why}]" if why else (f"  [{warn}]" if warn else "")
    meta = ", ".join(x for x in (r.get("updated", ""), langs) if x)
    return f"  [{i}] {r['name']}  ({meta}){flag}\n       {r['path']}" + (f"\n       {summary}" if summary else "")


def browse(folder: str):
    folder = folder.strip("/")
    prefix = folder + "/" if folder else ""
    notes, subs = [], Counter()
    for r in ROWS:
        if not r["path"].startswith(prefix) or not visible(r):
            continue
        rest = r["path"][len(prefix):]
        if "/" in rest:
            subs[rest.split("/", 1)[0]] += 1
        else:
            notes.append(r)
    if not notes and not subs:
        die(f"No candidate under '{folder or '/'}'.")
    parent = folder.rsplit("/", 1)[0] if "/" in folder else "(vault root)"
    print(f"Folder: {folder or '(vault root)'}" + (f"   parent: {parent}" if folder else ""))
    i = 0
    if subs:
        print("Subfolders (candidates):")
        for name, n in sorted(subs.items()):
            i += 1
            print(f"  [{i}] {prefix}{name}/  ({n})")
    if notes:
        print("Notes:")
        for r in sorted(notes, key=lambda r: r.get("updated", ""), reverse=True):
            i += 1
            print(line(i, r))


def listing(rows, title):
    if not rows:
        die(f"{title}: nothing found.")
    print(f"{title}:")
    for i, r in enumerate(rows, 1):
        print(line(i, r))


def resolve(text: str):
    text = text.strip().strip("'\"")
    if text.startswith("[[") and text.endswith("]]"):
        text = text[2:-2].split("|")[0]
    p = Path(text).expanduser()
    if p.is_absolute():
        try:
            text = str(p.resolve().relative_to(V.resolve()))
        except ValueError:
            die(f"Outside the vault: {p}. Only vault notes can be published.")
    text = text.strip("/")
    if text and (V / text).is_dir():
        browse(text)
        return
    rel = text if text.endswith(".md") else text + ".md"
    hit = next((r for r in ROWS if r["path"] in (text, rel)), None)
    hit = hit or BY_NAME.get(text) or BY_NAME.get(Path(text).stem)
    if not hit:
        low = text.lower()
        close = [r for r in ROWS if low in r["name"].lower() or low in r["path"].lower()]
        if close:
            listing(close[:15], f"No exact match for '{text}', closest notes")
            raise SystemExit(1)
        hint = " Rebuild the vault index first." if INDEX.is_file() else ""
        die(f"Not found in the vault: '{text}'.{hint}")
    original = BY_NAME.get(hit["translation_of"], hit) if hit.get("translation_of") else hit
    if original is not hit:
        print(f"'{hit['name']}' is a translation; working from its original.")
    print(line(1, original))
    why = reason(original)
    print(f"NOT PICKABLE: {why}" if why else "OK: candidate")


def main():
    if not ARGS:
        die(__doc__)
    cmd, rest = ARGS[0], ARGS[1:]
    if cmd == "browse":
        browse(rest[0] if rest else "")
    elif cmd == "recent":
        n = int(rest[0]) if rest else 10
        rows = sorted((r for r in ROWS if visible(r)), key=lambda r: r.get("updated", ""), reverse=True)
        listing(rows[:n], f"{n} most recent candidates")
    elif cmd == "search":
        words = [w.lower() for w in rest]
        rows = [r for r in ROWS if visible(r)
                and all(w in f"{r['name']} {r['path']} {r.get('summary', '')}".lower() for w in words)]
        listing(sorted(rows, key=lambda r: r.get("updated", ""), reverse=True)[:20], f"Search '{' '.join(rest)}'")
    elif cmd == "resolve":
        resolve(" ".join(rest))
    else:
        die(__doc__)


if __name__ == "__main__":
    main()
