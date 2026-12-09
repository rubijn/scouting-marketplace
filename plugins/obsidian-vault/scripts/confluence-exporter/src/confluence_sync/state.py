"""Sync state: `state/<SPACE>.json`.

State is deliberately duplicated. The JSON index makes a run fast — one light listing
call, compare version numbers, fetch only what moved. But the *durable* record is the
frontmatter of each note (`confluence_id`, `confluence_version`), so a lost or corrupted
index is rebuilt by walking the vault instead of re-downloading the whole space.

JSON rather than SQLite: a few hundred pages per space does not need a query planner, and
the vault it describes is reviewed through `git diff` — an opaque binary alongside it
would be the one file nobody can check.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .frontmatter import parse_note

STATE_VERSION = 1


@dataclass
class PageState:
    title: str
    version: int
    parent: str | None
    path: str
    note_type: str | None = None
    labels: list[str] = field(default_factory=list)
    body_sha256: str = ""
    attachments: list[str] = field(default_factory=list)
    last_rendered: str = ""


@dataclass
class Delta:
    new: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    deleted: list[str] = field(default_factory=list)

    @property
    def to_fetch(self) -> list[str]:
        return [*self.new, *self.changed]

    def summary(self) -> str:
        return (
            f"{len(self.new)} new, {len(self.changed)} changed, "
            f"{len(self.unchanged)} unchanged, {len(self.deleted)} gone"
        )


@dataclass
class SpaceState:
    space: str
    space_id: str
    last_sync: str = ""
    pages: dict[str, PageState] = field(default_factory=dict)
    archived: dict[str, dict[str, Any]] = field(default_factory=dict)
    # page id → what the converter could not represent, so the report can name names
    unconvertible: dict[str, dict[str, Any]] = field(default_factory=dict)

    # --- persistence ---------------------------------------------------------------

    @staticmethod
    def load(path: Path, space: str, space_id: str) -> SpaceState:
        if not path.exists():
            return SpaceState(space=space, space_id=space_id)
        raw = json.loads(path.read_text(encoding="utf-8"))
        return SpaceState(
            space=raw.get("space", space),
            space_id=str(raw.get("space_id", space_id)),
            last_sync=raw.get("last_sync", ""),
            pages={page_id: PageState(**values) for page_id, values in (raw.get("pages") or {}).items()},
            archived=raw.get("archived") or {},
            unconvertible=raw.get("unconvertible") or {},
        )

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "state_version": STATE_VERSION,
            "space": self.space,
            "space_id": self.space_id,
            "last_sync": self.last_sync or now_iso(),
            "pages": {page_id: asdict(page) for page_id, page in sorted(self.pages.items())},
            "archived": self.archived,
            "unconvertible": self.unconvertible,
        }
        # Write through a temp file: a run interrupted mid-write must not leave a state
        # file that disagrees with the vault.
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(path)

    # --- delta ---------------------------------------------------------------------

    def diff(self, listing: list[dict[str, Any]]) -> Delta:
        """Compare a light page listing against what was last rendered.

        The version number is the change key: it is exact, whereas the `lastmodified`
        field CQL exposes is only day-granular.
        """
        delta = Delta()
        seen: set[str] = set()

        for page in listing:
            page_id = str(page["id"])
            seen.add(page_id)
            remote_version = int((page.get("version") or {}).get("number", 0))
            known = self.pages.get(page_id)
            if known is None:
                delta.new.append(page_id)
            elif known.version != remote_version:
                delta.changed.append(page_id)
            else:
                delta.unchanged.append(page_id)

        delta.deleted = [page_id for page_id in self.pages if page_id not in seen]
        return delta

    def rebuild_from_vault(self, vault: Path) -> int:
        """Reconstruct the index from note frontmatter. Returns how many notes were found."""
        found = 0
        for note in sorted(vault.rglob("*.md")):
            meta, _, _ = parse_note(note.read_text(encoding="utf-8"))
            page_id = meta.get("confluence_id")
            if not page_id:
                continue
            page_id = str(page_id)
            found += 1
            existing = self.pages.get(page_id)
            self.pages[page_id] = PageState(
                title=str(meta.get("title") or note.stem),
                version=int(meta.get("confluence_version") or 0),
                parent=(str(meta["confluence_parent"]) if meta.get("confluence_parent") else None),
                path=str(note.relative_to(vault)),
                note_type=meta.get("note_type"),
                labels=existing.labels if existing else [],
                body_sha256=existing.body_sha256 if existing else "",
                attachments=existing.attachments if existing else [],
                last_rendered=existing.last_rendered if existing else "",
            )
        return found


def now_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
