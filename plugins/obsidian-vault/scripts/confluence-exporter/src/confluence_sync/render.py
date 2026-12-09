"""Note assembly: page + converted body + config → a file in the vault.

The managed-marker contract is inherited from `repo-to-obsidian`: everything between the
markers is regenerated on every run, everything outside them belongs to whoever wrote it
and survives untouched. That is what makes a note worth hand-annotating — the purpose
callout a human (or the agent) adds above the block is still there after the next sync.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .adf import md_url
from .config import SpaceConfig
from .frontmatter import dump_frontmatter, parse_note

MANAGED_BEGIN = "<!-- confluence-to-obsidian:begin -->"
MANAGED_END = "<!-- confluence-to-obsidian:end -->"

# Obsidian cannot store these in a filename, and `#^[]|` additionally break wikilinks.
_ILLEGAL_IN_FILENAME = re.compile(r'[/\\:*?"<>|#^\[\]]')
MAX_FILENAME = 180


@dataclass
class PageRecord:
    """Everything the renderer needs about one page, assembled by the CLI."""

    id: str
    title: str
    version: int
    parent: str | None
    url: str
    updated: str = ""
    author: str = ""
    labels: list[str] = field(default_factory=list)
    ancestor_titles: list[str] = field(default_factory=list)
    note_type: str | None = None
    has_children: bool = False
    attachments: list[str] = field(default_factory=list)


@dataclass
class RenderedNote:
    relative_path: str
    text: str
    tags: list[str]
    note_type: str | None
    body_sha256: str
    preserved_prose: bool


def sanitize_filename(name: str) -> str:
    # Confluence titles are full of non-breaking spaces: identical on screen, but they
    # break every wikilink a human types by hand.
    name = name.replace("\u00a0", " ")
    cleaned = _ILLEGAL_IN_FILENAME.sub("-", name)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    cleaned = re.sub(r"-{2,}", "-", cleaned)
    if len(cleaned) > MAX_FILENAME:
        cleaned = cleaned[:MAX_FILENAME].rstrip(" .-")
    return cleaned or "Untitled"


def note_relative_path(config: SpaceConfig, page: PageRecord) -> str:
    """Where the note lives, as a vault-relative path.

    `page-tree` mirrors the Confluence hierarchy, which for a documentation space is the
    structure people already navigate — unlike repos, where the vault's own layout wins.
    """
    parts: list[str] = []
    if config.folders.root:
        parts.append(config.folders.root)
    if config.folders.strategy == "page-tree":
        parts.extend(sanitize_filename(title) for title in page.ancestor_titles)
    parts.append(f"{sanitize_filename(page.title)}.md")
    return "/".join(parts)


def attachment_dir(config: SpaceConfig, page_id: str) -> str:
    return f"{config.folders.attachments}/{page_id}"


def build_note(
    page: PageRecord,
    body_markdown: str,
    config: SpaceConfig,
    existing_text: str | None = None,
) -> RenderedNote:
    note_type = page.note_type or config.classify(page.title, page.labels, page.ancestor_titles, page.has_children)
    tags = config.derive_tags(page.labels, page.ancestor_titles, note_type, page.title)

    managed = _managed_block(page, body_markdown)
    before, after, preserved = _surrounding_prose(existing_text)

    meta = _frontmatter(page, config, tags, note_type, existing_text)
    parts = [dump_frontmatter(meta, config.frontmatter_order)]
    if before:
        parts.append(f"\n{before}\n")
    parts.append(f"\n{managed}\n")
    if after:
        parts.append(f"\n{after}\n")

    text = re.sub(r"\n{3,}", "\n\n", "".join(parts)).rstrip() + "\n"
    return RenderedNote(
        relative_path=note_relative_path(config, page),
        text=text,
        tags=tags,
        note_type=note_type,
        body_sha256=hashlib.sha256(managed.encode("utf-8")).hexdigest(),
        preserved_prose=preserved,
    )


def _frontmatter(
    page: PageRecord,
    config: SpaceConfig,
    tags: list[str],
    note_type: str | None,
    existing_text: str | None,
) -> dict[str, Any]:
    """Managed keys are overwritten; any key a human added is carried through."""
    meta: dict[str, Any] = {}
    if existing_text:
        meta.update(parse_note(existing_text)[0])

    if config.categories:
        meta["categories"] = config.categories
    meta["tags"] = _merge_tags(meta.get("tags"), tags)
    meta["confluence_id"] = page.id
    meta["confluence_url"] = page.url
    meta["confluence_space"] = config.space
    meta["confluence_version"] = page.version
    if page.parent:
        meta["confluence_parent"] = page.parent
    else:
        meta.pop("confluence_parent", None)
    if page.updated:
        meta["confluence_updated"] = page.updated
    if page.author:
        meta["confluence_author"] = page.author
    if note_type:
        meta["note_type"] = note_type
    return meta


def _merge_tags(existing: Any, derived: list[str]) -> list[str]:
    """Derived tags first, then any tag a human added by hand — never dropped."""
    hand_written = [tag for tag in _as_list(existing) if tag not in derived]
    return [*derived, *hand_written]


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value.strip() else []
    return [str(item) for item in value if str(item).strip()]


def _managed_block(page: PageRecord, body_markdown: str) -> str:
    source = f"[{page.title}]({md_url(page.url)}) — v{page.version}"
    if page.updated:
        source += f", updated {page.updated}"
    body = body_markdown.strip() or "_This page has no body content in Confluence._"
    return f"{MANAGED_BEGIN}\n{body}\n\n## Source\n\n{source}\n{MANAGED_END}"


def _surrounding_prose(existing_text: str | None) -> tuple[str, str, bool]:
    """Recover the human-owned text around the managed block.

    A note that predates the markers (hand-created, or written by an older run) keeps all
    of its body *below* the regenerated block rather than being overwritten.
    """
    if not existing_text:
        return "", "", False

    _, body, _ = parse_note(existing_text)
    begin = body.find(MANAGED_BEGIN)
    end = body.find(MANAGED_END)

    if begin == -1 or end == -1 or end < begin:
        remainder = body.strip()
        return "", remainder, bool(remainder)

    before = body[:begin].strip()
    after = body[end + len(MANAGED_END) :].strip()
    return before, after, bool(before or after)


def write_note(vault: Path, rendered: RenderedNote, previous_path: str | None = None) -> str:
    """Write the note, moving it first if the page was renamed or re-parented.

    Moving rather than rewriting is what stops a renamed page from appearing twice in the
    vault — and it keeps the move visible as a rename in `git diff`.
    """
    destination = vault / rendered.relative_path
    destination.parent.mkdir(parents=True, exist_ok=True)

    if previous_path and previous_path != rendered.relative_path:
        source = vault / previous_path
        if source.exists() and not destination.exists():
            source.rename(destination)
            _prune_empty_parents(vault, source.parent)

    destination.write_text(rendered.text, encoding="utf-8")
    return rendered.relative_path


def archive_note(vault: Path, config: SpaceConfig, relative_path: str) -> str | None:
    """A page that vanished from Confluence is moved aside, never deleted.

    Deleting would make the sync destructive on a bad listing — a permissions change that
    hides pages would otherwise wipe them from the vault.
    """
    source = vault / relative_path
    if not source.exists():
        return None
    destination = vault / config.folders.archive / relative_path
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        destination.unlink()
    source.rename(destination)
    _prune_empty_parents(vault, source.parent)

    text = destination.read_text(encoding="utf-8")
    meta, body, _ = parse_note(text)
    meta["tags"] = [*_as_list(meta.get("tags")), "confluence/archived"]
    destination.write_text(dump_frontmatter(meta, config.frontmatter_order) + body, encoding="utf-8")
    return str(destination.relative_to(vault))


def _prune_empty_parents(vault: Path, directory: Path) -> None:
    while directory != vault and directory.is_relative_to(vault):
        try:
            next(directory.iterdir())
            return
        except StopIteration:
            directory.rmdir()
            directory = directory.parent
        except FileNotFoundError:
            return
