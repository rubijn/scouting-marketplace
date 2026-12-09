#!/usr/bin/env python3
"""Pull new links from the Raindrop "daily" collection into today's daily note.

For each bookmark not yet in the inventory, it appends one block to the
`# Scouting` section of daily/<YYYY>/<MM>/<YYYY-MM-DD>.md, the day it was saved in Raindrop (in the configured timezone, the machine's own by default), in the format daily-scouting reads:

    ## <title> (Daily + WL)
    * <url>
    Raindrop : <type> · <domain> · tags : #a #b
    > <excerpt>
    <note>

It reads Raindrop metadata (title, type, domain, tags, excerpt, note). It never
fetches the link, with one exception: for a TikTok link it reads the video page's
metadata JSON (author, caption, canonical URL), 2 s apart, because Raindrop's
TikTok titles are all "Regarde la vidéo en entier…". Python stdlib only.

Credentials: ~/.config/scouting-marketplace/raindrop.json ({"token": "...", "collection": "daily"}),
else RAINDROP_TOKEN / RAINDROP_COLLECTION / RAINDROP_TIMEZONE in the environment,
~/.config/scouting-marketplace/.env or the vault's .env.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

API = "https://api.raindrop.io/rest/v1"
CONFIG_DIR = Path.home() / ".config" / "scouting-marketplace"
CONFIG = CONFIG_DIR / "raindrop.json"
DEFAULT_TZ = ""  # empty: the machine's local timezone
DAILY_TAGS = {"daily"}
WEEKLY_TAGS = {"weekly", "wl"}
SECTION_RE = re.compile(r"^#\s+(Scouting|Scooting)\b", re.IGNORECASE)


def find_vault(start: Path) -> Path:
    """The nearest folder that is an Obsidian vault (holds .obsidian/) and has daily/."""
    for p in [start, *start.parents]:
        if (p / "daily").is_dir() and (p / ".obsidian").is_dir():
            return p
    sys.exit(f"vault not found from {start}; pass --vault")


def read_env(path: Path) -> dict[str, str]:
    env: dict[str, str] = {}
    if not path.is_file():
        return env
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip().removeprefix("export ").strip()] = v.strip().strip("'\"")
    return env


def load_credentials(vault: Path) -> tuple[str, str, str]:
    """(token, collection, timezone)."""
    if CONFIG.is_file():
        cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
        token = cfg.get("token") or cfg.get("access_token")
        if token:
            return token, cfg.get("collection", "daily"), cfg.get("timezone", DEFAULT_TZ)
    env = {**read_env(vault / ".env"), **read_env(CONFIG_DIR / ".env")}
    env.update({k: v for k, v in os.environ.items() if k.startswith("RAINDROP_")})
    token = env.get("RAINDROP_TOKEN")
    if not token:
        sys.exit(f"no Raindrop token: create {CONFIG} with {{\"token\": \"...\"}} "
                 f"or set RAINDROP_TOKEN in {CONFIG_DIR / '.env'}")
    return token, env.get("RAINDROP_COLLECTION", "daily"), env.get("RAINDROP_TIMEZONE", DEFAULT_TZ)


def api_get(token: str, path: str, params: dict | None = None) -> dict:
    url = f"{API}{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}",
                                               "User-Agent": "scouting-raindrop-daily"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"Raindrop API {e.code} on {path}: {e.read()[:200].decode(errors='replace')}")


def find_collection(token: str, name: str) -> int:
    if name.isdigit():
        return int(name)
    wanted = name.strip("/").lower()
    cols = api_get(token, "/collections").get("items", []) + \
        api_get(token, "/collections/childrens").get("items", [])
    for c in cols:
        if c.get("title", "").strip().lower() == wanted:
            return c["_id"]
    titles = ", ".join(sorted(c.get("title", "") for c in cols))
    sys.exit(f"Raindrop collection '{name}' not found. Collections: {titles}")


def fetch_raindrops(token: str, collection_id: int) -> list[dict]:
    items, page = [], 0
    while True:
        data = api_get(token, f"/raindrops/{collection_id}",
                       {"perpage": 50, "page": page, "sort": "created"})
        batch = data.get("items", [])
        items.extend(batch)
        if len(batch) < 50:
            return items
        page += 1


BROWSER_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
TIKTOK_DATA_RE = re.compile(
    r'<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>', re.S)
TIKTOK_PAUSE = 2.0
_last_tiktok = 0.0


def is_tiktok(url: str) -> bool:
    host = urllib.parse.urlparse(url).netloc.lower()
    return host == "tiktok.com" or host.endswith(".tiktok.com")


def tiktok_meta(url: str) -> dict | None:
    """Author and caption of a TikTok video, from its public page. None on failure.

    Reads only the page's metadata JSON (no video). One request per link,
    spaced by TIKTOK_PAUSE seconds.
    """
    global _last_tiktok
    wait = TIKTOK_PAUSE - (time.monotonic() - _last_tiktok)
    if wait > 0:
        time.sleep(wait)
    _last_tiktok = time.monotonic()
    req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA,
                                               "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:  # follows the vm.tiktok.com redirect
            final = r.geturl()
            html = r.read().decode("utf-8", errors="replace")
        m = TIKTOK_DATA_RE.search(html)
        detail = json.loads(m.group(1))["__DEFAULT_SCOPE__"]["webapp.video-detail"]
        item = detail["itemInfo"]["itemStruct"]
    except Exception as e:  # network, layout change, private or deleted video
        print(f"  tiktok: no metadata for {url} ({type(e).__name__})", file=sys.stderr)
        return None
    author = item.get("author", {})
    handle = author.get("uniqueId") or ""
    canonical = (f"https://www.tiktok.com/@{handle}/video/{item['id']}"
                 if handle and item.get("id") else final.split("?")[0])
    return {"author": author.get("nickname") or handle, "handle": handle,
            "desc": (item.get("desc") or "").strip(), "canonical": canonical}


def clean_title(title: str) -> str:
    # Raindrop's TikTok title: "Regarde la vidéo en entier maintenant ! TikTok · <author>"
    return re.sub(r"^.*?\bTikTok\s*·\s*", "TikTok · ", title) if "TikTok ·" in title else title


def short(text: str, n: int = 80) -> str:
    text = one_line(re.sub(r"(?:\s*#\S+)+\s*$", "", text))  # drop trailing hashtags
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + "…"


def load_inventory(path: Path) -> dict:
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"version": 1, "items": {}}


def save_inventory(path: Path, inv: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(inv, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def one_line(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def render(rd: dict, tt: dict | None = None) -> tuple[str, dict]:
    """tt: TikTok metadata from tiktok_meta(), or None."""
    tags = [t.strip() for t in rd.get("tags", []) if t.strip()]
    low = {t.lower() for t in tags}
    is_daily, is_weekly = bool(low & DAILY_TAGS), bool(low & WEEKLY_TAGS)
    other = [t for t in tags if t.lower() not in DAILY_TAGS | WEEKLY_TAGS]

    marker = " + ".join(m for m, on in (("Daily", is_daily), ("WL", is_weekly)) if on)
    if tt:
        title = f"TikTok · {tt['author']}" + (f" — {short(tt['desc'])}" if tt["desc"] else "")
    else:
        title = clean_title(one_line(rd.get("title"))) or rd.get("domain") or rd["link"]
    title = title.replace("[[", "[").replace("]]", "]")
    lines = [f"## {title}" + (f" ({marker})" if marker else ""), f"* {rd['link']}"]

    meta = [rd.get("type") or "link", rd.get("domain") or urllib.parse.urlparse(rd["link"]).netloc]
    if tt:
        meta.append(tt["canonical"])
    if other:
        meta.append("tags : " + " ".join("#" + re.sub(r"\s+", "-", t) for t in other))
    lines.append("Raindrop : " + " · ".join(meta))
    if excerpt := one_line(tt["desc"] if tt else rd.get("excerpt")):
        lines.append(f"> {excerpt}")
    note = (rd.get("note") or "").strip()
    if note:
        lines.extend(l.rstrip() for l in note.splitlines() if l.strip())

    record = {
        "url": rd["link"], "title": title, "type": rd.get("type"), "domain": rd.get("domain"),
        "tags": tags, "daily": is_daily, "weekly": is_weekly,
        "created": rd.get("created"),
    }
    if tt:
        record.update(canonical=tt["canonical"], author=tt["handle"] or tt["author"])
    return "\n".join(lines), record


def insert_blocks(note_path: Path, blocks: list[str]) -> None:
    text = note_path.read_text(encoding="utf-8") if note_path.is_file() else ""
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines) if SECTION_RE.match(l)), None)
    addition = "\n\n".join(blocks)
    if start is None:
        new = "# Scouting\n\n" + addition + "\n" + ("\n" + text if text else "")
    else:
        end = next((i for i in range(start + 1, len(lines))
                    if re.match(r"^#\s", lines[i])), len(lines))
        while end > start + 1 and not lines[end - 1].strip():
            end -= 1
        head, tail = lines[:end], lines[end:]
        while tail and not tail[0].strip():
            tail.pop(0)
        new = "\n".join(head) + "\n\n" + addition + "\n" + ("\n" + "\n".join(tail) + "\n" if tail else "")
    note_path.parent.mkdir(parents=True, exist_ok=True)
    note_path.write_text(new, encoding="utf-8")


def daily_rel(day: str) -> str:
    """Vault-relative path of the daily note of `day` (YYYY-MM-DD): daily/YYYY/MM/YYYY-MM-DD.md."""
    return f"daily/{day[:4]}/{day[5:7]}/{day}.md"


def local_day(created: str | None, tz: dt.tzinfo) -> str:
    """Raindrop's `created` (UTC ISO) as a YYYY-MM-DD in `tz`; today in `tz` if missing."""
    if not created:
        return dt.datetime.now(tz).date().isoformat()
    ts = dt.datetime.fromisoformat(created.replace("Z", "+00:00"))
    return ts.astimezone(tz).date().isoformat()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--vault", type=Path, help="vault root (default: found from cwd)")
    ap.add_argument("--date", help="write every link to this daily note (YYYY-MM-DD) "
                                   "instead of the note of the day it was saved in Raindrop")
    ap.add_argument("--dry-run", action="store_true", help="print the blocks, write nothing")
    ap.add_argument("--mark-seen", action="store_true",
                    help="record every current bookmark as seen without writing the note (first run)")
    ap.add_argument("--no-tiktok", action="store_true",
                    help="do not read TikTok pages; use the Raindrop title only")
    args = ap.parse_args()

    vault = (args.vault or find_vault(Path.cwd())).resolve()
    inv_path = vault / ".scouting" / "raindrop" / "inventory.json"

    token, collection, tzname = load_credentials(vault)
    tz = ZoneInfo(tzname) if tzname else dt.datetime.now().astimezone().tzinfo
    tzname = tzname or "local time"
    cid = find_collection(token, collection)
    raindrops = fetch_raindrops(token, cid)
    inv = load_inventory(inv_path)
    seen_ids = set(inv["items"])
    seen_urls = {u for v in inv["items"].values() for u in (v["url"], v.get("canonical")) if u}

    new = [rd for rd in sorted(raindrops, key=lambda r: r.get("created", ""))
           if str(rd["_id"]) not in seen_ids and rd["link"] not in seen_urls]
    print(f"collection '{collection}' ({cid}): {len(raindrops)} bookmarks, {len(new)} new, days in {tzname}")

    notes: dict[str, str] = {}             # day -> current note text
    blocks: dict[str, list[str]] = {}      # day -> blocks to append
    records = {}
    for rd in new:
        day = args.date or local_day(rd.get("created"), tz)
        if day not in notes:
            path = vault / daily_rel(day)
            notes[day] = path.read_text(encoding="utf-8") if path.is_file() else ""
        tt = None
        if is_tiktok(rd["link"]) and not args.mark_seen and not args.no_tiktok:
            tt = tiktok_meta(rd["link"])
        block, rec = render(rd, tt)
        if tt and tt["canonical"] in seen_urls:
            print(f"  skip {rd['link']}: same video as {tt['canonical']}")
        elif not args.mark_seen and rd["link"] not in notes[day] and \
                not (tt and tt["canonical"] in notes[day]):
            blocks.setdefault(day, []).append(block)
        rec["seen"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        rec["daily_note"] = None if args.mark_seen else daily_rel(day)
        records[str(rd["_id"])] = rec
        if tt:
            seen_urls.add(tt["canonical"])

    if args.dry_run:
        for day, bl in sorted(blocks.items()):
            print(f"\n===== {daily_rel(day)} ({len(bl)})\n" + "\n\n".join(bl))
        if not blocks:
            print("(nothing to write)")
        return
    for day, bl in sorted(blocks.items()):
        insert_blocks(vault / daily_rel(day), bl)
        print(f"wrote {len(bl)} entries to {daily_rel(day)}")
    if records:
        inv["items"].update(records)
        save_inventory(inv_path, inv)
        print(f"inventory: {len(inv['items'])} links in {inv_path.relative_to(vault)}")


if __name__ == "__main__":
    main()
