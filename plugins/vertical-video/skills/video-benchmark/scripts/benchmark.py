#!/usr/bin/env python3
"""Compare the videos of public accounts with each other: which openings go with more views.

    benchmark.py accounts RUN ACCOUNT_URL... [--from FILE] [--last 40]
    benchmark.py sample   RUN [--most 5 --least 5 | --all --max 40] [--before YYYYMMDD] [--seed 1]
    benchmark.py fetch    RUN
    benchmark.py curves   RUN
    benchmark.py compare  RUN READING.json [READING.json ...]

RUN is the run folder. `accounts` lists the last videos of each account with their public
counters and writes accounts.md. `sample` picks the videos to read and gives each a blind
code; key.json holds what a reader must not see. `fetch` downloads them, cuts one strip of
frames per video (0, 0.5, 1, 1.5, 2, 3 s) and measures motion, cuts and sound. `curves` reads
YouTube's "most replayed" graph where it exists. `compare` sets the traits the blind readers
noted against the rank of each video inside its own account, and writes compare.md.
Needs yt-dlp and ffmpeg on the PATH. Everything a run downloads stays in RUN.
"""
from __future__ import annotations

import argparse
import datetime
import json
import random
import re
import shutil
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

FIELDS = "%(view_count)s\t%(channel_follower_count)s\t%(duration)s\t%(upload_date)s\t%(id)s\t%(webpage_url)s\t%(title)s"
FRAMES = (0, 0.5, 1, 1.5, 2, 3)
VERY_VIEWED = 5  # times the account's median


def need(*tools: str) -> None:
    missing = [t for t in tools if not shutil.which(t)]
    if missing:
        sys.exit(f"missing on the PATH: {', '.join(missing)}")


def read(path: Path):
    if not path.exists():
        sys.exit(f"{path} is missing: run the step before.")
    return json.loads(path.read_text(encoding="utf-8"))


def write(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def slug(url: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "", [p for p in url.rstrip("/").split("/") if p not in ("shorts", "videos")][-1].lstrip("@")) or "account"


def listing_url(url: str, tab: str) -> str:
    """A bare YouTube channel address lists its Shorts (or --tab videos); anything else is left alone."""
    url = url.strip().rstrip("/")
    if re.search(r"youtube\.com/(@|channel/|c/)[^/]+$", url):
        return f"{url}/{tab}"
    return url


def parse_listing(text: str, account: str) -> list[dict]:
    rows = []
    for line in text.splitlines():
        p = line.rstrip("\n").split("\t")
        if len(p) != 7 or not p[0].isdigit():
            continue
        number = lambda x: float(x) if re.fullmatch(r"\d+(\.\d+)?", x) else None
        rows.append(dict(account=account, views=int(p[0]), followers=number(p[1]), duration=number(p[2]), date=p[3] if p[3].isdigit() else "",
                         id=p[4], url=p[5], title=p[6]))
    return rows


def account_stats(rows: list[dict]) -> dict:
    views = [r["views"] for r in rows]
    median = statistics.median(views)
    durations = [r["duration"] for r in rows if r["duration"]]
    dates = sorted(r["date"] for r in rows if r["date"])
    return dict(n=len(rows), followers=next((r["followers"] for r in rows if r["followers"] is not None), None), median=median, best=max(views),
                very_viewed=sum(v >= VERY_VIEWED * max(median, 1) for v in views), duration=statistics.median(durations) if durations else None,
                first=dates[0] if dates else "", last=dates[-1] if dates else "")


def ranks(rows: list[dict]) -> None:
    """rank: 0 for the least seen video of its account, 100 for the most seen."""
    by_account: dict[str, list[dict]] = {}
    for r in rows:
        by_account.setdefault(r["account"], []).append(r)
    for group in by_account.values():
        group.sort(key=lambda r: r["views"])
        for i, r in enumerate(group):
            r["rank"] = round(100 * i / (len(group) - 1)) if len(group) > 1 else 50


def pick_sample(rows: list[dict], most: int, least: int, take_all: bool, cap: int, before: str, seed: int) -> dict[str, dict]:
    """Blind codes for the chosen videos. A video younger than `before` is left out: its counters still move."""
    rng = random.Random(seed)
    old = [r for r in rows if not r["date"] or r["date"] <= before]
    ranks(old)
    chosen = []
    for account in sorted({r["account"] for r in old}):
        group = sorted((r for r in old if r["account"] == account), key=lambda r: -r["views"])
        if take_all:
            picked = group if len(group) <= cap else rng.sample(group, cap)
            for r in picked:
                r["group"] = "all"
        else:
            top, bottom = group[:most], [r for r in group[most:]][-least:] if least else []
            for r in top:
                r["group"] = "most"
            for r in bottom:
                r["group"] = "least"
            picked = top + bottom
        chosen += picked
    rng.shuffle(chosen)
    return {f"V{i:03d}": r for i, r in enumerate(chosen, 1)}


def run(cmd: list[str], timeout: int) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 1, "", "timeout")


def measure(video: Path) -> dict:
    """Motion in the first second, the cuts before 3 s and the sound level of the first second."""
    err = run(["ffmpeg", "-nostdin", "-t", "3", "-i", str(video), "-vf",
               "fps=10,scale=90:-2,format=gray,tblend=all_mode=difference,signalstats,metadata=print:key=lavfi.signalstats.YAVG", "-an", "-f", "null", "-"], 120).stderr
    diffs = [float(x) for x in re.findall(r"YAVG=([\d.]+)", err)]
    cuts = run(["ffmpeg", "-nostdin", "-t", "3", "-i", str(video), "-vf", "select='gt(scene,0.3)',showinfo", "-an", "-f", "null", "-"], 120).stderr
    sound = run(["ffmpeg", "-nostdin", "-t", "1", "-i", str(video), "-af", "volumedetect", "-vn", "-f", "null", "-"], 120).stderr
    level = re.findall(r"mean_volume: (-?[\d.]+)", sound)
    return dict(motion_1s=round(sum(diffs[:10]) / max(len(diffs[:10]), 1), 2), first_motion=next((round((i + 1) / 10, 1) for i, x in enumerate(diffs) if x > 0.4), None),
                cuts_3s=[round(float(x), 2) for x in re.findall(r"pts_time:([\d.]+)", cuts)], volume_1s=float(level[0]) if level else None)


def strip(video: Path, out: Path) -> bool:
    """One row of frames at FRAMES, each 216 px wide, the same height for every video."""
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y"]
    for t in FRAMES:
        cmd += ["-ss", str(t), "-i", str(video)]
    scale = "scale=216:384:force_original_aspect_ratio=decrease,pad=220:388:2:2:white,setsar=1"
    graph = ";".join(f"[{i}:v]{scale}[f{i}]" for i in range(len(FRAMES))) + ";" + "".join(f"[f{i}]" for i in range(len(FRAMES))) + f"hstack=inputs={len(FRAMES)}"
    run(cmd + ["-filter_complex", graph, "-frames:v", "1", str(out)], 120)
    return out.exists()


def hold(points: list[list[float]], t: float) -> int | None:
    """Attention at t seconds, as a percentage of the highest of the first four points of the graph."""
    if not points:
        return None
    top = max(p[1] for p in points[:4])
    return round(100 * min(points, key=lambda p: abs(p[0] - t))[1] / top) if top else None


def agreed(readings: list[dict], trait: str) -> tuple[dict[str, int], float | None]:
    """Codes on which every reader gave the same value for the trait, and the share of agreement."""
    codes = set.intersection(*(set(r) for r in readings))
    both = [c for c in codes if all(trait in r[c] for r in readings)]
    same = {c: int(readings[0][c][trait]) for c in both if len({int(r[c][trait]) for r in readings}) == 1}
    return same, (len(same) / len(both) if both and len(readings) > 1 else None)


def effect(values: dict[str, int], outcome: dict[str, float], account: dict[str, str]) -> tuple[float | None, list[str]]:
    """Mean outcome with the trait minus without it, inside each account, weighted across accounts.

    An account counts only with two videos or more on each side. Returns the difference and the accounts used.
    """
    num = den = 0.0
    used = []
    for name in sorted(set(account.values())):
        yes = [outcome[c] for c in values if account[c] == name and values[c] and c in outcome]
        no = [outcome[c] for c in values if account[c] == name and not values[c] and c in outcome]
        if len(yes) >= 2 and len(no) >= 2:
            w = len(yes) * len(no) / (len(yes) + len(no))
            num += w * (statistics.mean(yes) - statistics.mean(no))
            den += w
            used.append(name)
    return (num / den if den else None), used


def chance(values: dict[str, int], outcome: dict[str, float], account: dict[str, str], observed: float, rounds: int = 2000, seed: int = 1) -> float:
    """Share of shuffles (the trait reshuffled inside each account) that give a difference at least as large."""
    rng = random.Random(seed)
    by_account: dict[str, list[str]] = {}
    for c in values:
        by_account.setdefault(account[c], []).append(c)
    hits = 0
    for _ in range(rounds):
        shuffled = {}
        for codes in by_account.values():
            v = [values[c] for c in codes]
            rng.shuffle(v)
            shuffled.update(zip(codes, v))
        got, _ = effect(shuffled, outcome, account)
        hits += got is not None and abs(got) >= abs(observed)
    return hits / rounds


def short(x) -> str:
    if x is None:
        return "?"
    return f"{x / 1e6:.1f}M" if x >= 1e6 else f"{x / 1e3:.0f}k" if x >= 1e3 else str(int(x))


def cmd_accounts(a) -> None:
    need("yt-dlp")
    urls = list(a.urls)
    if a.source:
        urls += [l.strip() for l in a.source.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    if not urls:
        sys.exit("no account given")
    (a.run / "accounts").mkdir(parents=True, exist_ok=True)

    def one(url: str) -> list[dict]:
        name = slug(url)
        got = run(["yt-dlp", "--skip-download", "--ignore-errors", "--no-warnings", "--playlist-end", str(a.last), "--print", FIELDS, listing_url(url, a.tab)], 60 + 6 * a.last)
        (a.run / "accounts" / f"{name}.tsv").write_text(got.stdout, encoding="utf-8")
        rows = parse_listing(got.stdout, name)
        if not rows:
            print(f"{name}: nothing listed ({(got.stderr or 'no counters').strip()[-120:]})", file=sys.stderr)
        return rows

    with ThreadPoolExecutor(4) as pool:
        videos = [r for rows in pool.map(one, urls) for r in rows]
    write(a.run / "videos.json", videos)
    out = ["# Accounts", "", f"Last {a.last} videos of each account at most, public counters read on {datetime.date.today()}. Very viewed: {VERY_VIEWED} times the account's median or more.", "",
           "| Account | Followers | Videos | Median views | Best | Best / median | Very viewed | Median length | From | To |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for name in sorted({r["account"] for r in videos}):
        s = account_stats([r for r in videos if r["account"] == name])
        out.append(f"| {name} | {short(s['followers'])} | {s['n']} | {short(s['median'])} | {short(s['best'])} | {s['best'] / max(s['median'], 1):.0f} | {s['very_viewed']} | "
                   f"{str(round(s['duration'])) + ' s' if s['duration'] else '?'} | {s['first']} | {s['last']} |")
    (a.run / "accounts.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out[4:]))


def cmd_sample(a) -> None:
    before = a.before or (datetime.date.today() - datetime.timedelta(days=3)).strftime("%Y%m%d")
    key = pick_sample(read(a.run / "videos.json"), a.most, a.least, a.all, a.max, before, a.seed)
    write(a.run / "key.json", key)
    per: dict[str, int] = {}
    for v in key.values():
        per[v["account"]] = per.get(v["account"], 0) + 1
    print(f"{len(key)} videos sampled, published up to {before}:", per, "| key.json holds the counters: readers get the strips only.")


def cmd_fetch(a) -> None:
    need("yt-dlp", "ffmpeg")
    key = read(a.run / "key.json")
    for d in ("videos", "strips"):
        (a.run / d).mkdir(exist_ok=True)

    def one(item) -> tuple[str, dict | None]:
        code, v = item
        video = a.run / "videos" / f"{v['id']}.mp4"
        if not video.exists():
            run(["yt-dlp", "-q", "--no-warnings", "-f", "bv*[height<=720][ext=mp4]+ba[ext=m4a]/b[height<=720]/b", "--merge-output-format", "mp4", "-o", str(video), v["url"]], 180)
        if not video.exists() or not strip(video, a.run / "strips" / f"{code}.jpg"):
            return code, None
        return code, measure(video)

    with ThreadPoolExecutor(6) as pool:
        got = dict(pool.map(one, key.items()))
    write(a.run / "measures.json", {c: m for c, m in got.items() if m})
    failed = sorted(c for c, m in got.items() if not m)
    print(f"{len(got) - len(failed)} strips in {a.run / 'strips'}; failed: {failed or 'none'}")


def cmd_curves(a) -> None:
    need("yt-dlp")
    key = read(a.run / "key.json")

    def one(item):
        code, v = item
        if "youtu" not in v["url"]:
            return code, None
        got = run(["yt-dlp", "--skip-download", "--no-warnings", "--print", "%(heatmap)j", "https://www.youtube.com/watch?v=" + v["id"]], 90).stdout.strip()
        try:
            points = json.loads(got)
        except ValueError:
            return code, None
        if not isinstance(points, list) or not points:
            return code, None
        pts = [[round((p["start_time"] + p["end_time"]) / 2, 2), round(p["value"], 3)] for p in points]
        return code, dict(points=pts, hold_1s=hold(pts, 1), hold_2s=hold(pts, 2), hold_3s=hold(pts, 3))

    with ThreadPoolExecutor(8) as pool:
        curves = {c: v for c, v in pool.map(one, key.items()) if v}
    write(a.run / "curves.json", curves)
    print(f"{len(curves)} of {len(key)} videos have a most-replayed graph (YouTube shows it only on videos seen enough).")


def cmd_compare(a) -> None:
    key = read(a.run / "key.json")
    readings = [json.loads(p.read_text(encoding="utf-8")) for p in a.readings]
    account = {c: v["account"] for c, v in key.items()}
    outcomes = {"rank in its account (0-100)": {c: v["rank"] for c, v in key.items()}}
    curves = json.loads((a.run / "curves.json").read_text(encoding="utf-8")) if (a.run / "curves.json").exists() else {}
    if len(curves) >= 8:
        outcomes["attention held at 3 s (%)"] = {c: v["hold_3s"] for c, v in curves.items() if v["hold_3s"] is not None}
    measures = json.loads((a.run / "measures.json").read_text(encoding="utf-8")) if (a.run / "measures.json").exists() else {}
    if measures:  # two measured traits join the readers' ones, read the same way
        readings = [dict(r) for r in readings]
        for c, m in measures.items():
            for r in readings:
                if c in r:
                    r[c] = {**r[c], "cut_before_3s": int(bool(m["cuts_3s"])), "moves_before_half_second": int(m["first_motion"] is not None and m["first_motion"] <= 0.5)}
    traits = sorted({t for r in readings for v in r.values() for t, x in v.items() if t != "note" and x in (0, 1, True, False)})
    out = ["# Traits of the opening against results", "",
           f"{len(key)} videos, {len(set(account.values()))} accounts, {len(readings)} blind reading(s). A difference is computed inside each account, then averaged; "
           "p is the share of random reshuffles that do as well. One low p among many traits is expected by chance.", ""]
    for name, outcome in outcomes.items():
        out += [f"## {name}", "", "| Trait | With | Without | Difference | p | Accounts counted | Readers agree |", "| --- | --- | --- | --- | --- | --- | --- |"]
        for t in traits:
            values, share = agreed(readings, t)
            values = {c: v for c, v in values.items() if c in outcome and c in account}
            diff, used = effect(values, outcome, account)
            line = f"| {t} | {sum(values.values())} | {len(values) - sum(values.values())} | "
            line += "too few | - | 0 |" if diff is None else f"{diff:+.0f} | {chance(values, outcome, account, diff):.2f} | {len(used)} |"
            out.append(line + f" {'-' if share is None else f'{100 * share:.0f} %'} |")
        out.append("")
    (a.run / "compare.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark of public video accounts: openings against results.")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("accounts"); p.add_argument("run", type=Path); p.add_argument("urls", nargs="*"); p.add_argument("--from", dest="source", type=Path)
    p.add_argument("--last", type=int, default=40); p.add_argument("--tab", choices=("shorts", "videos"), default="shorts"); p.set_defaults(fn=cmd_accounts)
    p = sub.add_parser("sample"); p.add_argument("run", type=Path); p.add_argument("--most", type=int, default=5); p.add_argument("--least", type=int, default=5)
    p.add_argument("--all", action="store_true"); p.add_argument("--max", type=int, default=40); p.add_argument("--before"); p.add_argument("--seed", type=int, default=1); p.set_defaults(fn=cmd_sample)
    for name, fn in (("fetch", cmd_fetch), ("curves", cmd_curves)):
        p = sub.add_parser(name); p.add_argument("run", type=Path); p.set_defaults(fn=fn)
    p = sub.add_parser("compare"); p.add_argument("run", type=Path); p.add_argument("readings", nargs="+", type=Path); p.set_defaults(fn=cmd_compare)
    args = parser.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
