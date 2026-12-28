#!/usr/bin/env python3
"""Blind material for a simulated panel, and the count of its answers. Python stdlib only, no network.

    panel.py prepare RUN FILE... [--segments 3] [--first FILE]
    panel.py prepare RUN --lines TEXTS.txt [--segments 3]
    panel.py count RUN CODES.csv

prepare  copies the items as Q1, Q2… into RUN/1, RUN/2… (one folder per segment), each segment in its own
         order, and writes the key in RUN.key.json, beside RUN: whoever reads a folder cannot find it there.
count    reads segment,person,item,question,code (item being Q1, Q2…, or - for "none of them") and prints the
         counts by real item.
Exit codes: 0 done, 1 error.
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

COLUMNS = ("segment", "person", "item", "question", "code")
NONE = "-"   # the person chose no item


class Stop(Exception):
    pass


def key_path(run: Path) -> Path:
    return run.with_name(run.name + ".key.json")


def orders(names: list[str], segments: int, first: str | None) -> list[list[str]]:
    """One order per segment. Up to as many segments as items, no item is twice at the same place."""
    head = [first] if first else []
    rest = [n for n in names if n != first]
    out = []
    for i in range(segments):
        turn = i % len(rest) if rest else 0
        out.append(head + rest[turn:] + rest[:turn])
    return out


def prepare(args: argparse.Namespace) -> None:
    run = args.run.resolve()
    if args.lines and (args.files or args.first):
        raise Stop("give files, or --lines, not both; --first goes with files")
    if args.lines:
        texts = [t.strip() for t in args.lines.read_text(encoding="utf-8").splitlines() if t.strip()]
        items = {t: t for t in texts}
        if len(items) != len(texts):
            raise Stop("the same text is there twice")
    else:
        for path in [*args.files, *([args.first] if args.first else [])]:
            if not path.is_file():
                raise Stop(f"no file {path}")
        items = {str(path): path for path in args.files}
        if len({p.resolve() for p in args.files}) != len(args.files):
            raise Stop("the same file is there twice")
        if len({p.suffix.lower() for p in args.files}) > 1:
            raise Stop("items of different kinds: the extension would tell them apart, convert them first")
        if args.first and str(args.first) not in items:
            raise Stop("--first must be one of the files")
    if not items:
        raise Stop("nothing to show")
    if args.segments < 1:
        raise Stop("one segment at least")
    if key_path(run).exists() or (run.exists() and any(run.iterdir())):
        raise Stop(f"{run} already holds a panel: take another folder")

    key = {}
    for number, order in enumerate(orders(list(items), args.segments, str(args.first) if args.first else None), 1):
        folder = run / str(number)
        folder.mkdir(parents=True)
        key[str(number)] = {}
        for place, name in enumerate(order, 1):
            item = items[name]
            if isinstance(item, Path):
                shutil.copyfile(item, folder / f"Q{place}{item.suffix.lower()}")   # not its dates
            else:
                (folder / f"Q{place}.txt").write_text(item + "\n", encoding="utf-8")
            key[str(number)][f"Q{place}"] = str(item.absolute()) if isinstance(item, Path) else item
    key_path(run).write_text(json.dumps(key, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for number in key:
        print(run / number)
    if 1 < len(items) < args.segments:
        print("note: more segments than items, some share the same order")
    print(f"key: {key_path(run)} (never give it to the panel)")


def count(args: argparse.Namespace) -> None:
    try:
        key = json.loads(key_path(args.run.resolve()).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise Stop(f"no key beside {args.run}: prepare the panel first") from None
    with args.codes.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != COLUMNS:
            raise Stop(f"the first line must be {','.join(COLUMNS)}")
        rows = list(reader)
    names = {name for order in key.values() for name in order.values()}
    short = {n: Path(n).name for n in names}   # a path is long to read, unless two files have the same name
    if len(set(short.values())) < len(names) or not all(Path(n).is_absolute() for n in names):   # texts stay whole
        short = {n: n for n in names}
    short[NONE] = "(none)"
    seen, people = set(), defaultdict(set)
    totals: dict[str, dict[str, dict[str, Counter]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(Counter)))
    for line, row in enumerate(rows, 2):
        values = [(row[c] or "").strip() for c in COLUMNS]
        if None in row or not all(values):
            raise Stop(f"line {line}: five values, none empty")
        segment, person, item, question, code = values
        if segment not in key or (item != NONE and item not in key[segment]):
            raise Stop(f"line {line}: no {item} in segment {segment}")
        if (segment, person, item, question) in seen:
            raise Stop(f"line {line}: {person} answered {question} twice on {item}")
        seen.add((segment, person, item, question))
        people[segment].add(person)
        totals[question][key[segment].get(item, NONE)][code][segment] += 1

    segments = list(key)
    print("People: " + ", ".join(f"segment {s}: {len(people[s])}" for s in segments))
    for question, by_item in totals.items():
        print(f"\n## {question}\n\n| Item | Answer | " + " | ".join(f"Segment {s}" for s in segments) + " | Total |")
        print("| --- | --- |" + " --- |" * (len(segments) + 1))
        for item in [*dict.fromkeys(name for order in key.values() for name in order.values()), NONE]:
            for code, per in sorted(by_item.get(item, {}).items(), key=lambda kv: (-sum(kv[1].values()), kv[0])):
                cells = " | ".join(str(per[s]) for s in segments)
                print(f"| {short[item].replace('|', '/')} | {code.replace('|', '/')} | {cells} | {sum(per.values())} |")
        # one answer per item, or one choice per person: the fullest answer says which was asked
        given = Counter((s, person) for s, person, _, q in seen if q == question)
        short_of = [f"{person} (segment {s}, {given[s, person]} of {max(given.values())})"
                    for s in segments for person in sorted(people[s])
                    if given[s, person] < max(given.values()) and (s, person, NONE, question) not in seen]
        if short_of:
            print(f"\nIncomplete: {', '.join(short_of)}")
    print("\nOne model plays everybody: a count shows that a reading is possible, not how often it happens.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare", help="copy the items under neutral names, one folder per segment")
    p.add_argument("run", type=Path)
    p.add_argument("files", type=Path, nargs="*")
    p.add_argument("--lines", type=Path, help="a text file, one item per line")
    p.add_argument("--segments", type=int, default=3)
    p.add_argument("--first", type=Path, help="the item every segment sees first")
    p.set_defaults(func=prepare)
    c = sub.add_parser("count", help="count the coded answers, with the real names")
    c.add_argument("run", type=Path)
    c.add_argument("codes", type=Path)
    c.set_defaults(func=count)
    args = parser.parse_args(argv)
    try:
        args.func(args)
    except (Stop, OSError, UnicodeDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
