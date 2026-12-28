#!/usr/bin/env python3
"""The audience figures of the videos of one channel, read-only.

    stats.py                read, write today's record, print it against the record before it
    stats.py --dry-run      read and print, write nothing
    stats.py --quick        skip what YouTube only gives one video at a time (retention, traffic)
    stats.py --json         print the record instead of the tables
    stats.py --root DIR     the repository of the channel (default: the current directory or a parent)

Settings: the `channel` section of .scouting/site.json (references/channel-settings.md): `accounts`,
`published` (the videos to follow) and `stats` (the folder of the records, one <YYYY-MM-DD>.json a day).

Each network is read on its own. One that fails is recorded as missing with its reason, never as zero:
    tiktok      Zernio: retention and sources of views too
    instagram   Meta's API, or Zernio: skip rate too
    youtube     YouTube Data and Analytics APIs: relative retention and sources of views too. Analytics
                lags by 2 to 3 days: its figures cover fewer views than the counters

Today's record may hold other keys, written by the project (a site, a newsletter): they are kept.
Exit codes: 0 done, 1 settings to fix, 2 at least one network could not be read.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import re
import statistics
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import channel as ch  # noqa: E402

RETENTION_AT = (1, 2, 3, 5, 10, 20, 30)  # seconds, TikTok
WINDOW = 365  # days
ZERNIO = "https://api.zernio.com/v2"
GRAPH = "https://graph.facebook.com/v27.0"
YOUTUBE = "https://www.googleapis.com/youtube/v3"
ANALYTICS = "https://youtubeanalytics.googleapis.com/v2/reports"


# --- figures ----------------------------------------------------------------------------------

def is_number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def tidy(x):
    """120.0 is written 120."""
    return int(x) if isinstance(x, float) and x.is_integer() else x


def rounded(x, digits: int = 1):
    """Rounded half up; None stays None."""
    return tidy(math.floor(x * 10 ** digits + 0.5) / 10 ** digits) if is_number(x) else None


def median(values):
    values = [x for x in values if is_number(x)]
    return tidy(statistics.median(values)) if values else None


def total(values):
    """The sum of the figures given; None when there is none, never a made-up zero."""
    values = [x for x in values if is_number(x)]
    return tidy(sum(values)) if values else None


def retention_at(curve, second: int):
    """Share of the audience still there at one second; a straight line between two points."""
    points = sorted((float(s), v) for s, v in (curve or {}).items() if is_number(v))
    before = [p for p in points if p[0] <= second]
    after = [p for p in points if p[0] >= second]
    if not before or not after:
        return None
    (s0, v0), (s1, v1) = before[-1], after[0]
    return v0 if s0 == s1 else v0 + (v1 - v0) * (second - s0) / (s1 - s0)


def choose(rows: list[dict], wanted: str | None, network: str) -> dict:
    """The account of the channel among those a connection reaches."""
    if wanted:
        rows = [r for r in rows if (r.get("username") or "").lower() == wanted.lower()]
        if not rows:
            raise ch.Unavailable(f"the connection does not reach the {network} account {wanted}")
    if not rows:
        raise ch.Unavailable(f"the connection reaches no {network} account")
    if len(rows) > 1:
        names = ", ".join(str(r.get("username")) for r in rows)
        raise ch.Unavailable(f"the connection reaches several {network} accounts ({names}): "
                             f"name one in channel.handles.{network}")
    return rows[0]


# --- readers: each returns {account, source, followers, found, unmatched, more} ------------------

class Reading:
    """What a reader needs: its keys, the videos to follow, the period."""

    def __init__(self, keys, slugs: dict[str, str], handle: str | None, today: dt.date, quick: bool):
        self.keys, self.slugs, self.handle, self.quick = keys, slugs, handle, quick
        self.start, self.end = str(today - dt.timedelta(days=WINDOW)), str(today)


def zernio_rows(key: str, path: str, **params) -> list[dict]:
    rows, cursor = [], None
    while True:
        page = ch.call(f"Zernio {path}", ZERNIO + path, token=key,
                       params={**params, "limit": 100, **({"cursor": cursor} if cursor else {})})
        rows += page.get("data") or []
        paging = page.get("pagination") or {}
        cursor = paging.get("nextCursor") if paging.get("hasMore") else None
        if not cursor:
            return rows


def zernio(r: Reading, network: str) -> dict:
    key = r.keys["ZERNIO_API_KEY"]
    account = choose([a for a in zernio_rows(key, "/accounts") if a.get("platform") == network], r.handle, network)
    followers = next(((x.get("metrics") or {}).get("followers")
                      for x in zernio_rows(key, "/metrics/accounts", metrics="followers", granularity="total")
                      if x.get("accountId") == account["id"]), None)
    extra = {"include": "impressionSources,retentionCurve"} if network == "tiktok" else {}
    rows = zernio_rows(key, "/metrics/posts", accountId=account["id"], sort="published-desc",
                       fromDate=r.start, toDate=r.end, **extra)
    found, unmatched = {}, []
    for row in rows:
        address = ch.bare(row.get("platformPostUrl"))
        slug = (r.slugs.get(ch.post_id(row.get("platformPostUrl")) or row.get("platformPostId"))
                or r.slugs.get(row.get("postId")))
        if not slug:
            unmatched.append(address)
            continue
        m, watch = row.get("metrics") or {}, (row.get("metrics") or {}).get("averageWatchTime")
        found[slug] = {
            "url": address, "published": (row.get("publishedAt") or "")[:10] or None, "synced": row.get("lastSyncedAt"),
            **{k: m.get(k) for k in ("views", "likes", "comments", "shares", "saves")},
            "avg_watch_s": rounded(watch / 1000) if is_number(watch) else None,
        }
        if network == "tiktok":
            parts = row.get("breakdowns") or {}
            sources = parts.get("impressionSources") or {}
            found[slug] |= {
                "completion": m.get("completionRate"), "for_you": sources.get("forYou"),
                "from_followers": sources.get("follow"),
                "retention": {f"{t}s": rounded(retention_at(parts.get("retentionCurve"), t), 3) for t in RETENTION_AT},
            }
        else:
            found[slug] |= {"reach": m.get("reach"), "skip_rate": rounded(m.get("skipRate"))}
    stats = list(found.values())
    more = {
        "retention_median": {f"{t}s": median(s["retention"][f"{t}s"] for s in stats) for t in RETENTION_AT},
        "for_you_median": median(s["for_you"] for s in stats),
    } if network == "tiktok" else {"skip_rate_median": median(s["skip_rate"] for s in stats)}
    return {"account": account.get("username"), "source": "zernio", "followers": followers,
            "found": found, "unmatched": unmatched, "more": more}


def meta_instagram(r: Reading, network: str) -> dict:
    token = r.keys["META_ACCESS_TOKEN"]

    def graph(path: str, **params) -> dict:
        return ch.call(f"Instagram {path}", f"{GRAPH}/{path}", token=token, params=params)

    account = choose(graph("me/assigned_instagram_accounts", fields="id,username").get("data") or [], r.handle, network)
    me = graph(account["id"], fields="id,username,followers_count")
    posts, after = [], None
    while True:
        page = graph(f"{me['id']}/media", fields="id,permalink,timestamp,media_product_type", limit=100,
                     **({"after": after} if after else {}))
        posts += page.get("data") or []
        # by cursor: the ready-made « next » address may carry the token
        paging = page.get("paging") or {}
        after = (paging.get("cursors") or {}).get("after") if paging.get("next") else None
        if not after:
            break
    reels = [p for p in posts if p.get("media_product_type") == "REELS"]
    ours = [(r.slugs[ch.post_id(p["permalink"])], p) for p in reels if ch.post_id(p["permalink"]) in r.slugs]
    unmatched = [ch.bare(p["permalink"]) for p in reels if ch.post_id(p["permalink"]) not in r.slugs]

    def figures(item):
        slug, p = item
        data = graph(f"{p['id']}/insights", metric="views,reach,likes,comments,shares,saved,"
                                                   "ig_reels_avg_watch_time,reels_skip_rate").get("data") or []
        m = {}
        for x in data:
            first = (x.get("values") or [{}])[0].get("value")
            m[x["name"]] = first if first is not None else (x.get("total_value") or {}).get("value")
        watch = m.get("ig_reels_avg_watch_time")
        return slug, {
            "url": ch.bare(p["permalink"]), "published": (p.get("timestamp") or "")[:10] or None,
            **{k: m.get(k) for k in ("views", "likes", "comments", "shares")}, "saves": m.get("saved"),
            "avg_watch_s": rounded(watch / 1000) if is_number(watch) else None,
            "reach": m.get("reach"), "skip_rate": rounded(m.get("reels_skip_rate")),
        }

    with ThreadPoolExecutor(6) as pool:
        found = dict(pool.map(figures, ours))
    return {"account": me.get("username"), "source": "instagram api", "followers": me.get("followers_count"),
            "found": found, "unmatched": unmatched,
            "more": {"skip_rate_median": median(s["skip_rate"] for s in found.values())}}


def youtube(r: Reading, network: str) -> dict:
    answer = ch.call("YouTube access", "https://oauth2.googleapis.com/token", form={
        "client_id": r.keys["YOUTUBE_CLIENT_ID"], "client_secret": r.keys["YOUTUBE_CLIENT_SECRET"],
        "refresh_token": r.keys["YOUTUBE_REFRESH_TOKEN"], "grant_type": "refresh_token"})
    token = answer.get("access_token")
    if not token:
        raise ch.Unavailable("YouTube access: Google gave no token")

    def data(resource: str, **params) -> list[dict]:
        return ch.call(f"YouTube {resource}", f"{YOUTUBE}/{resource}", token=token, params=params).get("items") or []

    def report(**params) -> list[dict]:
        answer = ch.call("YouTube report", ANALYTICS, token=token,
                         params={"ids": "channel==MINE", "startDate": r.start, "endDate": r.end, **params})
        names = [h["name"] for h in answer.get("columnHeaders") or []]
        return [dict(zip(names, row)) for row in answer.get("rows") or []]

    def traffic(**params) -> dict:
        return {x["insightTrafficSourceType"]: x["views"]
                for x in report(dimensions="insightTrafficSourceType", metrics="views", sort="-views", **params)}

    mine = data("channels", part="snippet,statistics", mine="true")
    if not mine:
        raise ch.Unavailable("no YouTube channel on this account")
    mine = mine[0]
    ids, found, waiting = list(r.slugs), {}, []
    # the counters are up to date, the reports are not: views, likes and comments come from the counters
    for i in range(0, len(ids), 50):
        for v in data("videos", part="snippet,statistics,status", id=",".join(ids[i:i + 50])):
            if v["snippet"].get("channelId") != mine["id"]:
                continue
            if (v.get("status") or {}).get("privacyStatus") == "private":
                waiting.append(r.slugs[v["id"]])  # scheduled, or withdrawn: no audience to count
                continue
            n = {k: int(x) for k, x in (v.get("statistics") or {}).items() if str(x).isdigit()}
            found[v["id"]] = {
                "url": f"https://www.youtube.com/watch?v={v['id']}",
                "published": (v["snippet"].get("publishedAt") or "")[:10] or None,
                "views": n.get("viewCount"), "likes": n.get("likeCount"), "comments": n.get("commentCount"),
                "shares": None, "avg_watch_s": None,
            }
    ids = list(found)
    for i in range(0, len(ids), 100):
        for x in report(dimensions="video", filters=f"video=={','.join(ids[i:i + 100])}", sort="-views", maxResults=200,
                        metrics="views,engagedViews,averageViewDuration,averageViewPercentage,shares,subscribersGained"):
            if x["video"] in found:
                found[x["video"]] |= {
                    "shares": x["shares"], "avg_watch_s": tidy(x["averageViewDuration"]),
                    "avg_watch_pct": rounded(x["averageViewPercentage"]), "followers_gained": x["subscribersGained"],
                    "reported_views": x["views"],
                    "engaged_share": rounded(x["engagedViews"] / x["views"], 3) if x["views"] else None,
                }

    def one_by_one(video: str) -> None:
        only = f"video=={video}"
        found[video]["traffic"] = traffic(filters=only)
        # against YouTube videos of the same length, 0 to 1 (0.5 = their median)
        curve = {round(p["elapsedVideoTimeRatio"], 4): p["relativeRetentionPerformance"] for p in
                 report(dimensions="elapsedVideoTimeRatio", metrics="relativeRetentionPerformance", filters=only)}
        found[video]["relative_retention"] = {"start": rounded(curve.get(0.1), 2), "end": rounded(curve.get(1.0), 2)}

    if not r.quick:
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(one_by_one, ids))
    stats = list(found.values())
    more = {"traffic": traffic(), "engaged_share_median": median(s.get("engaged_share") for s in stats)}
    if not r.quick:
        starts = [s["relative_retention"]["start"] for s in stats]
        more |= {"relative_retention_start_median": median(starts),
                 "relative_retention_end_median": median(s["relative_retention"]["end"] for s in stats),
                 "retention_curves": sum(map(is_number, starts))}
    if waiting:
        more["not_public"] = waiting
    subscribers = str(mine["statistics"].get("subscriberCount") or "")
    return {"account": mine["snippet"]["title"], "source": "youtube api",
            "followers": int(subscribers) if subscribers.isdigit() else None,
            "found": {r.slugs[v]: s for v, s in found.items()},
            "unmatched": [],  # a YouTube channel often holds older, unrelated videos
            "more": more}


READERS = {("tiktok", "zernio"): zernio, ("instagram", "zernio"): zernio,
           ("instagram", "meta"): meta_instagram, ("youtube", "youtube"): youtube}


# --- the record -------------------------------------------------------------------------------

def read_network(channel: ch.Channel, network: str, published: dict, today: dt.date, quick: bool) -> dict:
    connection = channel.connection(network, "stats")
    if connection is None:
        raise ch.Unavailable(f"channel.accounts.{network} names no connection for `stats`")
    service, profile = connection
    reader = READERS.get((network, service))
    if reader is None:
        known = ", ".join(s for n, s in READERS if n == network)
        raise ch.Unavailable(f"{network} cannot be read through {service} (possible: {known})")
    slugs = {ch.post_id(a) or ch.tool_post_id(a): slug for slug, a in published[network].items()}
    slugs.pop(None, None)
    if network == "youtube":
        slugs = {i: s for i, s in slugs.items() if len(i) == 11}  # an id of the publishing tool is not a video
    return reader(Reading(ch.keys(service, profile), slugs, channel.handle(network), today, quick), network)


def read_videos(channel: ch.Channel, today: dt.date, quick: bool) -> dict:
    published = channel.published()
    networks, videos, missing, unmatched = {}, {}, {}, []

    def attempt(network):
        try:
            return network, read_network(channel, network, published, today, quick), None
        except ch.Unavailable as exc:
            return network, None, str(exc)[:300]

    with ThreadPoolExecutor(len(channel.networks)) as pool:
        answers = list(pool.map(attempt, channel.networks))
    for network, got, reason in answers:
        if got is None:
            missing[network] = reason
            print(f"stats: {network} unavailable: {reason}", file=sys.stderr)
            continue
        found, stats = got["found"], list(got["found"].values())
        views = [s["views"] for s in stats if is_number(s["views"])]
        networks[network] = {
            "account": got["account"], "source": got["source"], "followers": got["followers"], "videos": len(stats),
            "views": total(views), "views_median": median(views),
            "views_min": min(views, default=None), "views_max": max(views, default=None),
            **{k: total(s[k] for s in stats) for k in ("likes", "comments", "shares")},
            "avg_watch_s_median": median(s["avg_watch_s"] for s in stats), **got["more"],
        }
        for slug, s in found.items():
            videos.setdefault(slug, {})[network] = s
        unmatched += got["unmatched"]
    if not networks:
        return {"status": "unavailable", "reason": "; ".join(f"{n}: {m}" for n, m in missing.items())}
    return {"status": "ok", "networks": networks, "missing_networks": list(missing), "missing_reasons": missing,
            "videos": videos, "posts_not_in_video_published": unmatched}


def record_before(folder: Path, today: dt.date) -> tuple[str, dict] | None:
    """The newest record before today."""
    dates = sorted(p.stem for p in folder.glob("*.json")
                   if re.fullmatch(r"\d{4}-\d{2}-\d{2}", p.stem) and p.stem < str(today))
    return (dates[-1], json.loads((folder / f"{dates[-1]}.json").read_text(encoding="utf-8"))) if dates else None


def write_record(folder: Path, today: dt.date, record: dict) -> Path:
    """Today's record; the keys another tool wrote in it stay."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{today}.json"
    before = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    draft = path.with_suffix(".json.tmp")
    draft.write_text(json.dumps({**before, **record}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(draft, path)
    return path


# --- print ------------------------------------------------------------------------------------

def num(x) -> str:
    return str(x) if is_number(x) else "–"


def pct(x) -> str:
    return f"{rounded(x * 100, 0)} %" if is_number(x) else "–"


def versus(now, last: dict | None, *path: str) -> str:
    """A figure and its change since the last record: « 232 (+12) »."""
    old = last
    for key in path:
        old = old.get(key) if isinstance(old, dict) else None
    if not is_number(now) or not is_number(old) or old == now:
        return num(now)
    change = rounded(now - old, 2)
    return f"{now} ({'+' if change > 0 else ''}{change})"


def table(head: list[str], rows: list[list[str]]) -> str:
    widths = [max(len(r[i]) for r in [head, *rows]) for i in range(len(head))]
    def line(r): return "  ".join(c.rjust(w) if i else c.ljust(w) for i, (c, w) in enumerate(zip(r, widths))).rstrip()
    return "\n".join([line(head), "  ".join("-" * w for w in widths), *map(line, rows)])


TRAFFIC = {"SHORTS": "Shorts feed", "YT_SEARCH": "YouTube search", "YT_CHANNEL": "channel page",
           "YT_OTHER_PAGE": "other YouTube pages", "SUBSCRIBER": "subscriptions", "EXT_URL": "other sites",
           "NO_LINK_OTHER": "unknown"}


def show(v: dict, last: dict | None, columns: list[str], published_file: str) -> str:
    if v["status"] != "ok":
        return f"Videos: unavailable ({v['reason']})"
    n, out = v["networks"], []

    def row(label, cell):
        return [label, *(cell(n[k], k) if k in n else "no access" for k in columns)]

    def compared(label, key):
        return row(label, lambda x, k: versus(x[key], last, "videos", "networks", k, key))

    out.append(table(["Videos", *columns], [
        row("videos", lambda x, k: num(x["videos"])), compared("followers", "followers"), compared("views, total", "views"),
        compared("views per video, median", "views_median"),
        row("views per video, min to max", lambda x, k: f"{num(x['views_min'])} to {num(x['views_max'])}"),
        compared("likes", "likes"), compared("comments", "comments"), compared("shares", "shares"),
        row("average watch time, median (s)", lambda x, k: num(x["avg_watch_s_median"]))]))
    out.append("")
    if t := n.get("tiktok"):
        out.append(f"TikTok, still watching (median of {t['videos']} videos): "
                   + " · ".join(f"{s} s {pct(t['retention_median'][f'{s}s'])}" for s in RETENTION_AT))
        out.append(f"TikTok, views from the For You page (median): {pct(t['for_you_median'])}")
    if i := n.get("instagram"):
        out.append(f"Instagram, skip rate (median): {num(i['skip_rate_median'])} %")
    if y := n.get("youtube"):
        if "retention_curves" in y:
            out.append(f"YouTube, relative retention (median of {y['retention_curves']} curves; 0.5 = YouTube's median): "
                       f"start {num(y['relative_retention_start_median'])}, end {num(y['relative_retention_end_median'])}")
        if views := total(y["traffic"].values()):
            out.append(f"YouTube, where the views of the channel come from ({WINDOW} days): " + " · ".join(
                f"{TRAFFIC.get(k, k)} {pct(x / views)}" for k, x in list(y["traffic"].items())[:5]))
        out.append(f"YouTube, engaged views (median share): {pct(y['engaged_share_median'])}")
        if y.get("not_public"):
            out.append(f"YouTube, not public (scheduled or withdrawn), not counted: {', '.join(y['not_public'])}")
    out += [f"Not read: {k} ({reason})" for k, reason in v["missing_reasons"].items()]
    if others := v["posts_not_in_video_published"]:
        out.append(f"Posts of the accounts that {published_file} does not list: {len(others)}")
        out += [f"  {address}" for address in others[:10]]

    def first_day(item):
        return min((s["published"] for s in item[1].values() if s["published"]), default=""), item[0]

    rows = []
    for slug, x in sorted(v["videos"].items(), key=first_day):
        t, i = x.get("tiktok") or {}, x.get("instagram") or {}
        rows.append([slug[:34], first_day((slug, x))[0][5:],
                     *(versus((x.get(k) or {}).get("views"), last, "videos", "videos", slug, k, "views") for k in columns),
                     *([pct((t.get("retention") or {}).get(f"{s}s")) for s in (2, 3, 5)] + [num(t.get("avg_watch_s"))]
                       if "tiktok" in columns else []),
                     *([f"{i['skip_rate']} %" if is_number(i.get("skip_rate")) else "–"] if "instagram" in columns else [])])
    head = ["Video", "Published", *columns, *(["TT 2 s", "TT 3 s", "TT 5 s", "TT watch"] if "tiktok" in columns else []),
            *(["IG skip"] if "instagram" in columns else [])]
    if rows:
        out += ["", table(head, rows)]
    return "\n".join(out)


def main(argv: list[str] | None = None, now: dt.datetime | None = None) -> int:
    p = argparse.ArgumentParser(description="The audience figures of the videos of one channel, read-only.")
    p.add_argument("--dry-run", action="store_true", help="read and print, write nothing")
    p.add_argument("--quick", action="store_true", help="skip what YouTube only gives one video at a time")
    p.add_argument("--json", action="store_true", help="print the record instead of the tables")
    p.add_argument("--root", type=Path, help="the repository of the channel")
    args = p.parse_args(argv)
    now = now or dt.datetime.now(dt.timezone.utc)
    today = now.date()
    try:
        channel = ch.load(args.root)
        folder = channel.path("stats")
        before = record_before(folder, today)
        videos = read_videos(channel, today, args.quick)
    except ch.Stop as exc:
        print(f"stats: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"stats: a record of {channel.data['stats']} is not JSON: {exc}", file=sys.stderr)
        return 1
    record = {"taken_at": now.isoformat(timespec="milliseconds").replace("+00:00", "Z"), "videos": videos}
    if args.json:
        print(json.dumps(record, ensure_ascii=False, indent=2))
    else:
        date, last = before or (None, None)
        print(f"{channel.name}: {today}, {f'against {date}' if date else 'first record'}"
              f"{' (dry run)' if args.dry_run else ''}\n")
        print(show(videos, last, channel.networks, channel.data["published"]))
    out = sys.stderr if args.json else sys.stdout
    if videos["status"] != "ok":
        print("\nstats: no network could be read, nothing written", file=sys.stderr)
        return 2
    if args.dry_run:
        print("\nstats: dry run, nothing written", file=out)
    else:
        path = write_record(folder, today, record)
        print(f"\nstats: written to {path.relative_to(channel.root.resolve())}", file=out)
    return 2 if videos["missing_networks"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
