#!/usr/bin/env python3
"""Read, check and change the todo notes of a vault for a review.

    todo_review.py inventory --vault VAULT --run RUN
    todo_review.py check     --vault VAULT --run RUN [--max-high 10]
    todo_review.py apply     --vault VAULT --run RUN [--max-high 10] [--date YYYY-MM-DD]
    todo_review.py undo      --vault VAULT --record .scouting/todo-review/YYYY-MM-DD.json

RUN is the run folder, outside the vault. `inventory` writes inventory.md (for the model) and
inventory.json (one fingerprint per note). The model writes plan.json and one draft per group
in RUN. `check` lists what is wrong in the plan and writes nothing. `apply` checks again, then
changes the notes and leaves a record in the vault; `undo` reads that record back.

A note is never deleted or renamed, and `rating` is never changed. `undo` removes only a group
note that `apply` created and nobody has edited since.
Exit codes: 0 done, 1 the plan is refused or part of an undo was skipped, 2 bad usage.
Standard library only.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

OPEN = ("todo", "doing")
CLOSED = ("done", "dropped")
PRIORITIES = ("high", "medium", "low")
ACTIONS = ("test", "build", "research", "write", "integrate")
GROUP_TAG = "todo/group"
MAX_MEMBERS = 6
RECORDS = ".scouting/todo-review"
LINK = re.compile(r"\[\[([^\]|#]+)")


class Refused(Exception):
    pass


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class Note:
    """One todo note: its text, and line-based access to its top-level properties."""

    def __init__(self, name: str, text: str, path: Path | None = None):
        self.name, self.text, self.path = nfc(name), text, path
        m = re.match(r"---\n(.*?\n)---(\n|$)", text, re.S)
        if not m:
            raise Refused(f"{name}: no frontmatter")
        self.head, self.body = m.group(1).splitlines(), text[m.end(1):]

    def line(self, key: str) -> str | None:
        return next((l for l in self.head if l.startswith(f"{key}:")), None)

    def get(self, key: str) -> str:
        value = (self.line(key) or ":").split(":", 1)[1].strip()
        if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        return value

    def link(self, key: str) -> str:
        m = LINK.search(self.get(key))
        return nfc(m.group(1).strip()) if m else ""

    @property
    def tags(self) -> list[str]:
        inline = self.get("tags")
        if inline:
            return [t.strip().strip("\"'") for t in inline.strip("[]").split(",") if t.strip()]
        out, inside = [], False
        for l in self.head:
            if l.startswith("tags:"):
                inside = True
            elif inside and re.match(r"\s*- ", l):
                out.append(l.split("- ", 1)[1].strip().strip("\"'"))
            elif inside:
                break
        return out

    @property
    def is_open(self) -> bool:
        return self.get("status") in OPEN

    @property
    def is_group(self) -> bool:
        return GROUP_TAG in self.tags

    @property
    def action(self) -> str:
        return next((a for a in ACTIONS if f"todo/{a}" in self.tags), "")

    def put(self, key: str, line: str | None) -> None:
        """Replace, add or (None) remove the line of a property."""
        at = next((i for i, l in enumerate(self.head) if l.startswith(f"{key}:")), None)
        if at is not None:
            self.head[at:at + 1] = [] if line is None else [line]
        elif line is not None:
            before = next((i for i, l in enumerate(self.head) if l.startswith("priority:")), len(self.head))
            self.head.insert(before, line)

    def log(self, line: str) -> None:
        """Add a line at the end of the Log section, created when missing."""
        m = re.search(r"^## Log[ \t]*$", self.body, re.M)
        if not m:
            self.body = f"{self.body.rstrip()}\n\n## Log\n\n{line}\n"
            return
        following = re.search(r"^## ", self.body[m.end():], re.M)
        end = m.end() + following.start() if following else len(self.body)
        section, rest = self.body[m.end():end].strip("\n"), self.body[end:]
        self.body = f"{self.body[:m.end()]}\n\n{section + chr(10) if section else ''}{line}\n{chr(10) + rest if rest else ''}"

    def unlog(self, line: str) -> bool:
        if f"\n{line}\n" not in self.body:
            return False
        self.body = self.body.replace(f"\n{line}\n", "\n", 1)
        return True

    def render(self) -> str:
        return "---\n" + "\n".join(self.head) + "\n" + self.body


def load(vault: Path) -> dict[str, Note]:
    folder = vault / "todo"
    if not folder.is_dir():
        raise Refused(f"no todo/ folder in {vault}")
    notes = {}
    for path in sorted(folder.glob("*.md")):
        try:
            note = Note(path.stem, path.read_text(encoding="utf-8"), path)
        except Refused as error:
            print(f"skipped, {error}", file=sys.stderr)
            continue
        if "todo" in note.tags:
            notes[note.name] = note
    return notes


def records(vault: Path) -> list[tuple[str, dict]]:
    return [(p.name, json.loads(p.read_text(encoding="utf-8")))
            for p in sorted((vault / RECORDS).glob("*.json"))]


def visible(notes: dict[str, Note]) -> list[Note]:
    """What the Open view shows: open, not in a group, not a piece of writing."""
    return [n for n in notes.values() if n.is_open and not n.link("group") and n.action != "write"]


# --- inventory ---------------------------------------------------------------------------

def inventory(vault: Path, run: Path, today: datetime.date) -> str:
    notes = load(vault)
    past = records(vault)
    last = max((r["date"] for _, r in past if not r.get("undone")), default="")
    todos = [n for n in notes.values() if n.is_open]
    fresh = sum(n.get("created_at") > last for n in todos) if last else len(todos)
    high = sum(n.get("priority") == "high" for n in visible(notes))
    out = ["# Open todos", "",
           f"open {len(todos)} · shown in Open {len(visible(notes))} · high {high} · "
           f"last review {last or 'never'} · created since {fresh}", ""]

    def describe(n: Note) -> str:
        try:
            age = f"{(today - datetime.date.fromisoformat(n.get('created_at'))).days}d"
        except ValueError:
            age = "?"
        facts = [n.get("priority") or "no priority", age]
        if n.get("rating") not in ("", "3"):  # 3 is the default: it says nothing
            facts.append(f"rating {n.get('rating')}")
        if n.get("status") == "doing":
            facts.append("DOING")
        if n.get("lab"):
            facts.append(f"lab {n.get('lab')}")
        if n.link("source") and not n.name.startswith(n.link("source")):
            facts.append(f"source {n.link('source')}")
        subjects = [t for t in n.tags if t != "todo" and not t.startswith(("todo/", "locale/"))]
        return (f"- **{n.name}** ({' · '.join(facts)}; {' '.join(subjects) or 'no subject tag'})\n"
                f"  {n.get('summary') or n.get('action') or 'no summary: open the note'}")

    groups = [n for n in todos if n.is_group]
    if groups:
        out += ["## Groups already open", ""]
        for g in groups:
            members = [n.name for n in todos if n.link("group") == g.name]
            out += [describe(g), f"  members: {'; '.join(members) or 'none'}"]
        out.append("")
    ended = [n for n in todos if n.link("group") in notes and not notes[n.link("group")].is_open]
    if ended:
        out += ["## Open members of a closed group", ""]
        out += [f"- **{n.name}** → {n.link('group')} ({notes[n.link('group')].get('status')})" for n in ended] + [""]
    lost = [n for n in todos if n.link("group") and n.link("group") not in notes]
    if lost:
        out += ["## Members of a group that does not exist", ""]
        out += [f"- **{n.name}** → {n.link('group')}" for n in lost] + [""]
    for action in (*ACTIONS, ""):
        rows = [n for n in todos if n.action == action and not n.is_group and not n.link("group")]
        if rows:
            out += [f"## {action or 'no action tag'} ({len(rows)})", ""] + [describe(n) for n in rows] + [""]
    refusals = [(r["date"], x) for _, r in past for x in r.get("refused", [])]
    if refusals:
        out += ["## Already refused by the user", ""]
        out += [f"- {date} · {x['kind']} · {'; '.join(x['names'])} — {x.get('reason', '')}" for date, x in refusals] + [""]

    run.mkdir(parents=True, exist_ok=True)
    (run / "inventory.md").write_text("\n".join(out), encoding="utf-8")
    (run / "inventory.json").write_text(json.dumps(
        {"date": today.isoformat(), "notes": {n.name: digest(n.text) for n in notes.values()}},
        ensure_ascii=False, indent=1), encoding="utf-8")
    return out[2]


# --- plan --------------------------------------------------------------------------------

def read_plan(run: Path) -> tuple[dict, dict[str, str]]:
    try:
        plan = json.loads((run / "plan.json").read_text(encoding="utf-8"))
        seen = json.loads((run / "inventory.json").read_text(encoding="utf-8"))["notes"]
    except (OSError, ValueError) as error:
        raise Refused(f"cannot read the run folder: {error}")
    unknown = set(plan) - {"groups", "duplicates", "priorities", "close", "refused"}
    if unknown:
        raise Refused(f"plan.json: unknown keys {', '.join(sorted(unknown))}")
    for key in ("groups", "duplicates", "priorities", "close", "refused"):
        plan.setdefault(key, [])
    needed = {"groups": ("name", "draft", "members"), "duplicates": ("name", "keep", "reason"),
              "priorities": ("name", "to", "reason"), "close": ("name", "status", "reason"),
              "refused": ("kind", "names")}
    for key, fields in needed.items():
        for item in plan[key]:
            missing = [f for f in fields if not item.get(f)]
            if missing:
                raise Refused(f"plan.json: {key}: {item.get('name', item)}: missing {', '.join(missing)}")
            for f in ("name", "keep"):
                if f in item:
                    item[f] = nfc(item[f])
            for f in ("members", "names"):
                if f in item:
                    item[f] = [nfc(n) for n in item[f]]
    return plan, seen


def build(vault: Path, run: Path, max_high: int, date: str):
    """Check the plan against the vault and work out every change, in memory."""
    plan, seen = read_plan(run)
    notes, errors, warnings = load(vault), [], []
    high_before = sum(n.get("priority") == "high" for n in visible(notes))
    fate: dict[str, str] = {}     # todo -> what the plan does with it
    changes, logs, created, updated = [], [], [], []

    def known(name: str, what: str) -> Note | None:
        note = notes.get(name)
        if note is None:
            errors.append(f"{what}: no todo named '{name}'")
        elif seen.get(name) != digest(note.text) and name not in touched:
            errors.append(f"{what}: '{name}' changed since the inventory; run it again")
        elif not note.is_open:
            errors.append(f"{what}: '{name}' is already {note.get('status') or 'without status'}")
        else:
            return note
        return None

    def claim(name: str, what: str) -> None:
        if name in fate:
            errors.append(f"'{name}' is used twice: {fate[name]}, {what}")
        fate[name] = what

    touched: set[str] = set()

    def change(note: Note, key: str, value: str) -> None:
        before, after = note.line(key), f"{key}: {value}"
        if before != after:
            note.put(key, after)
            touched.add(note.name)
            changes.append({"name": note.name, "key": key, "before": before, "after": after})

    def log(note: Note, text: str) -> None:
        line = f"- {date} — {' '.join(text.split())}"
        note.log(line)
        touched.add(note.name)
        logs.append({"name": note.name, "line": line})

    drafts = []
    for g in plan["groups"]:
        what = f"group '{g['name']}'"
        if re.search(r'[/\\:*?"<>|#^\[\]]', g["name"]):
            errors.append(f"{what}: a file name cannot hold / \\ : * ? \" < > | # ^ [ ]")
            continue
        try:
            draft = Note(g["name"], (run / g["draft"]).read_text(encoding="utf-8"))
        except (OSError, Refused) as error:
            errors.append(f"{what}: cannot read the draft: {error}")
            continue
        existing = notes.get(g["name"])
        if existing:
            if not existing.is_group:
                errors.append(f"{what}: a todo with this name exists and is not a group")
                continue
            if not known(g["name"], what):
                continue
        found = [known(m, what) for m in g["members"]]
        for m in g["members"]:
            claim(m, f"member of '{g['name']}'")
        members = [m for m in found if m]
        already = [n for n in notes.values() if existing and n.is_open and n.link("group") == g["name"]]
        everyone = {n.name: n for n in (*already, *members)}
        if len(everyone) > MAX_MEMBERS:
            errors.append(f"{what}: {len(everyone)} todos, {MAX_MEMBERS} at most; split the question")
        for m in members:
            if m.is_group:
                errors.append(f"{what}: '{m.name}' is itself a group")
            if m.link("group") and m.link("group") != g["name"]:
                errors.append(f"{what}: '{m.name}' already belongs to '{m.link('group')}'")
            if m.get("status") == "doing" or m.get("lab"):
                if not (draft.get("status") == "doing" and draft.get("lab") == m.get("lab")):
                    errors.append(f"{what}: '{m.name}' is under way; the group takes its lab and status "
                                  "doing, or names it without making it a member")
        linked = {nfc(x.strip()) for x in LINK.findall(draft.body)}
        for name in everyone:
            if name not in linked:
                errors.append(f"{what}: the draft does not link [[{name}]]")
        if not draft.is_group or "todo" not in draft.tags:
            errors.append(f"{what}: the draft needs the tags todo and {GROUP_TAG}")
        if sum(f"todo/{a}" in draft.tags for a in ACTIONS) != 1:
            errors.append(f"{what}: the draft needs exactly one action tag")
        if draft.get("status") not in OPEN or draft.get("priority") not in PRIORITIES:
            errors.append(f"{what}: the draft needs an open status and a priority")
        if draft.link("group"):
            errors.append(f"{what}: a group cannot belong to a group")
        if not draft.get("summary"):
            errors.append(f"{what}: the draft has no summary")
        if existing:
            for key in ("rating", "created_at"):
                if draft.get(key) != existing.get(key):
                    errors.append(f"{what}: the draft changes {key} of the existing note")
        elif members:
            oldest = min(m.get("created_at") for m in members)
            best = max((m.get("rating") or "3") for m in members)
            if draft.get("created_at") != oldest:
                errors.append(f"{what}: created_at must be the oldest member's, {oldest}")
            if draft.get("rating") != best:
                errors.append(f"{what}: rating must be the highest of its members, {best}")
        drafts.append((g, draft, existing, members))

    for d in plan["duplicates"]:
        what = f"duplicate '{d['name']}'"
        note, kept = known(d["name"], what), known(d["keep"], what)
        claim(d["name"], f"duplicate of '{d['keep']}'")
        if note and (note.get("status") == "doing" or note.get("lab")):
            errors.append(f"{what}: it is under way; keep this one and close the other")
        if note and kept and note.is_group:
            errors.append(f"{what}: it is a group; move its members first")
    for c in plan["close"]:
        what = f"close '{c['name']}'"
        note = known(c["name"], what)
        claim(c["name"], f"closed as {c['status']}")
        if c["status"] not in CLOSED:
            errors.append(f"{what}: status must be done or dropped")
        if note and note.get("status") == "doing" and c["status"] == "dropped":
            errors.append(f"{what}: it is under way; only the user drops it")
    for d in plan["duplicates"]:
        if fate.get(d["keep"], "").startswith(("duplicate", "closed")):
            errors.append(f"duplicate '{d['name']}': '{d['keep']}' is closed by the same plan")
    ranked = set()
    for p in plan["priorities"]:
        known(p["name"], f"priority '{p['name']}'")
        if p["to"] not in PRIORITIES:
            errors.append(f"priority '{p['name']}': {p['to']} is not one of {', '.join(PRIORITIES)}")
        if p["name"] in ranked or fate.get(p["name"], "").startswith(("duplicate", "closed")):
            errors.append(f"priority '{p['name']}': ranked twice, or closed by the same plan")
        if any(p["name"] == g["name"] for g in plan["groups"]):
            errors.append(f"priority '{p['name']}': set it in the draft of the group")
        ranked.add(p["name"])
    refusals = {(x["kind"], frozenset(nfc(n) for n in x["names"])): r["date"]
                for _, r in records(vault) for x in r.get("refused", [])}
    offers = [("group", g["members"], g["name"]) for g in plan["groups"]]
    offers += [("duplicate", [d["name"], d["keep"]], d["name"]) for d in plan["duplicates"]]
    offers += [("priority", [p["name"]], p["name"]) for p in plan["priorities"]]
    offers += [("close", [c["name"]], c["name"]) for c in plan["close"]]
    for kind, names, label in offers:
        if (kind, frozenset(names)) in refusals:
            warnings.append(f"{kind} '{label}' was refused on {refusals[kind, frozenset(names)]}")
    if errors:
        return plan, notes, errors, warnings, None

    for g, draft, existing, members in drafts:
        for m in members:
            change(m, "group", f'"[[{g["name"]}]]"')
        if existing:
            updated.append({"name": existing.name, "before": existing.text})
            draft.path = existing.path
        else:
            created.append({"name": draft.name})
            draft.path = vault / "todo" / f"{draft.name}.md"
        notes[draft.name] = draft
        touched.add(draft.name)
    for d in plan["duplicates"]:
        note, kept = notes[d["name"]], notes[d["keep"]]
        change(note, "status", "dropped")
        change(note, "done_at", date)
        change(note, "group", f'"[[{d["keep"]}]]"')
        log(note, d["reason"])
        log(kept, d.get("keep_reason") or f"[[{d['name']}]] = [[{d['keep']}]]")
    for c in plan["close"]:
        change(notes[c["name"]], "status", c["status"])
        change(notes[c["name"]], "done_at", date)
        log(notes[c["name"]], c["reason"])
    for p in plan["priorities"]:
        change(notes[p["name"]], "priority", p["to"])
    high = sum(n.get("priority") == "high" for n in visible(notes))
    if high > max_high:
        message = f"{high} todos would be high, {max_high} at most"
        (errors if high > high_before else warnings).append(message)
    result = {"touched": touched, "changes": changes, "logs": logs, "created": created, "updated": updated}
    return plan, notes, errors, warnings, result


def apply(vault: Path, run: Path, max_high: int, date: str) -> int:
    before = len(visible(load(vault)))
    plan, notes, errors, warnings, result = build(vault, run, max_high, date)
    if show(errors, warnings):
        return 1
    texts = {name: notes[name].render() for name in sorted(result["touched"])}
    for entry in (*result["created"], *result["updated"]):
        entry["after_sha256"] = digest(texts[entry["name"]])
    record = {"date": date, "refused": plan["refused"],
              "plan": {k: plan[k] for k in ("groups", "duplicates", "priorities", "close")},
              **{k: result[k] for k in ("changes", "logs", "created", "updated")}}
    folder = vault / RECORDS
    folder.mkdir(parents=True, exist_ok=True)
    path, n = folder / f"{date}.json", 2
    while path.exists():
        path, n = folder / f"{date}-{n}.json", n + 1
    # The record goes first: a run cut short can still be undone.
    path.write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for name, text in texts.items():
        notes[name].path.write_text(text, encoding="utf-8")
    print(f"applied: {len(texts)} notes written, {len(result['created'])} groups created")
    print(f"Open view: {before} -> {len(visible(load(vault)))}")
    print(f"record: {path.relative_to(vault)}")
    return 0


def undo(vault: Path, path: Path) -> int:
    path = path if path.is_absolute() else vault / path
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise Refused(f"cannot read the record: {error}")
    if record.get("undone"):
        print("already undone")
        return 0
    notes, skipped = load(vault), []
    for entry in record["updated"]:
        note = notes.get(entry["name"])
        if note and digest(note.text) == entry["after_sha256"]:
            notes[entry["name"]] = Note(note.name, entry["before"], note.path)
        else:
            skipped.append(f"{entry['name']}: edited since, left as it is")
    for x in reversed(record["logs"]):
        if any(x["name"] == e["name"] for e in (*record["created"], *record["updated"])):
            continue  # the whole note is restored or removed
        if x["name"] not in notes or not notes[x["name"]].unlog(x["line"]):
            skipped.append(f"{x['name']}: log line not found")
    for x in reversed(record["changes"]):
        if any(x["name"] == e["name"] for e in (*record["created"], *record["updated"])):
            continue
        note = notes.get(x["name"])
        if note and note.line(x["key"]) == x["after"]:
            note.put(x["key"], x["before"])
        else:
            skipped.append(f"{x['name']}: {x['key']} changed since, left as it is")
    for note in notes.values():
        if note.render() != note.path.read_text(encoding="utf-8"):
            note.path.write_text(note.render(), encoding="utf-8")
    for entry in record["created"]:
        note = notes.get(entry["name"])
        if note and digest(note.text) == entry["after_sha256"]:
            note.path.unlink()
        elif note:
            skipped.append(f"{entry['name']}: group edited since, kept")
    record["undone"] = datetime.date.today().isoformat()
    path.write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("\n".join(["undone"] + [f"skipped: {s}" for s in skipped]))
    return 1 if skipped else 0


def show(errors: list[str], warnings: list[str]) -> int:
    for w in warnings:
        print(f"warning: {w}")
    for e in errors:
        print(f"error: {e}")
    return len(errors)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    for name in ("inventory", "check", "apply", "undo"):
        p = sub.add_parser(name)
        p.add_argument("--vault", type=Path, required=True)
        if name == "undo":
            p.add_argument("--record", type=Path, required=True)
            continue
        p.add_argument("--run", type=Path, required=True)
        p.add_argument("--date", type=datetime.date.fromisoformat, default=datetime.date.today())
        if name != "inventory":
            p.add_argument("--max-high", type=int, default=10)
    a = ap.parse_args(argv)
    try:
        if a.command == "inventory":
            print(inventory(a.vault, a.run, a.date))
            print(f"read {a.run / 'inventory.md'}")
            return 0
        if a.command == "check":
            *_, errors, warnings, result = build(a.vault, a.run, a.max_high, a.date.isoformat())
            if show(errors, warnings):
                return 1
            print(f"the plan holds: {len(result['touched'])} notes would be written")
            return 0
        if a.command == "apply":
            return apply(a.vault, a.run, a.max_high, a.date.isoformat())
        return undo(a.vault, a.record)
    except Refused as error:
        print(f"error: {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
