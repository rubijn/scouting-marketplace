"""Per-space configuration: `config/<SPACE>.yaml`.

This file is the seam between the deterministic pipeline and the agent. The agent writes
it once, after profiling the space, and the user reviews it before a single note is
written. Everything the sync does afterwards — which template a page gets, which tags it
carries, where it lands — is a lookup in here, not a judgement call at render time.

Classification is rules-first on purpose: a page that matches a rule costs no tokens and
gives the same answer on every run. `classify()` returning None is the explicit signal
that a page needs the agent.
"""

from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


def _read_env_file(path: Path, key: str) -> str | None:
    """Read one KEY=value from a .env without sourcing it — these files hold secrets."""
    try:
        text = path.expanduser().read_text(encoding="utf-8")
    except OSError:
        return None
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith(f"{key}="):
            continue
        value = stripped[len(key) + 1 :].strip().strip("\"'")
        if value:
            return value
    return None


def vault_root(env: Mapping[str, str] | None = None, cwd: Path | None = None) -> Path | None:
    """The directory holding every vault, or None when nothing is configured.

    The same ladder the plugin's `scripts/resolve-vault.sh` walks, and
    `test_vault_resolution.py` asserts the two agree — the shell copy is what skills and
    agents call, this one is what the CLI calls, and they must not drift.
    """
    root = lookup_setting("OBSIDIAN_VAULT_ROOT", env, cwd)
    if root:
        return Path(root).expanduser()
    vault = lookup_setting("OBSIDIAN_VAULT_PATH", env, cwd)
    # OBSIDIAN_VAULT_PATH names the vault itself, so its parent is the root.
    return Path(vault).expanduser().parent if vault else None


def primary_vault(env: Mapping[str, str] | None = None, cwd: Path | None = None) -> Path | None:
    """The primary vault: OBSIDIAN_VAULT_PATH, else OBSIDIAN_VAULT_ROOT/OBSIDIAN_VAULT_NAME.

    Mirrors `resolve-vault.sh` called with no argument. None when neither form is set.
    """
    vault = lookup_setting("OBSIDIAN_VAULT_PATH", env, cwd)
    if vault:
        return Path(vault).expanduser()
    root = vault_root(env, cwd)
    name = lookup_setting("OBSIDIAN_VAULT_NAME", env, cwd)
    return root / name if root and name else None


MARKETPLACE = "scouting"
PLUGIN = "obsidian-vault"
FORMER_ENV_FILE = Path("~/.config/scouting-marketplace/.env")  # read for one release


def config_home(env: Mapping[str, str] | None = None) -> Path:
    """`~/.config/ai`, or AI_CONFIG_HOME (tests, containers). See references/config.md."""
    environ = os.environ if env is None else env
    return Path(environ.get("AI_CONFIG_HOME") or "~/.config/ai").expanduser()


def settings_files(env: Mapping[str, str] | None = None) -> list[Path]:
    """The user settings files, highest precedence first: plugin level, then marketplace level."""
    home = config_home(env) / MARKETPLACE
    return [home / PLUGIN / "config.json", home / "config.json"]


def _read_json_file(path: Path, key: str) -> str | None:
    """One key of a settings file; None when the file or the key is absent."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    value = data.get(key) if isinstance(data, dict) else None
    return str(value) if value else None


def lookup_setting(key: str, env: Mapping[str, str] | None, cwd: Path | None) -> str | None:
    """One key, through the ladder: environment, ./.env, then the user settings files.

    The same ladder as `scripts/resolve-vault.sh`. The former dotenv is read only when no
    settings file exists yet, with a deprecation line.
    """
    environ = os.environ if env is None else env
    if environ.get(key):
        return environ[key]
    base = Path.cwd() if cwd is None else cwd
    value = _read_env_file(base / ".env", key)
    if value:
        return value
    files = settings_files(environ)
    for path in files:
        value = _read_json_file(path, key)
        if value:
            return value
    if not any(path.exists() for path in files):
        value = _read_env_file(FORMER_ENV_FILE, key)
        if value:
            print(f"deprecated: {FORMER_ENV_FILE}, move {key} to {files[-1]}", file=sys.stderr)
            return value
    return None


def resolve_vault(space: str, raw_value: Any, config_path: Path) -> Path:
    """Turn a config's `vault:` key into an absolute path.

    An absolute value always wins, so every config written before the root existed keeps
    working. A bare name resolves under the root, and no key at all means the
    conventional `confluence-<SPACE>` — which is what makes a config portable.
    """
    if raw_value:
        candidate = Path(str(raw_value)).expanduser()
        if candidate.is_absolute():
            return candidate
        relative = candidate
    else:
        relative = Path(f"confluence-{space}")

    root = vault_root()
    if root is None:
        raise ValueError(
            f"{config_path}: cannot resolve vault '{relative}' — no vault configured.\n"
            "Set OBSIDIAN_VAULT_PATH or OBSIDIAN_VAULT_ROOT in the environment or in "
            "~/.config/ai/scouting/config.json, "
            "or give `vault:` an absolute path. See references/vault-resolution.md."
        )
    return root / relative


DEFAULT_FRONTMATTER_ORDER = [
    "categories",
    "tags",
    "confluence_id",
    "confluence_url",
    "confluence_space",
    "confluence_parent",
    "confluence_version",
    "confluence_updated",
    "confluence_author",
    "note_type",
]


@dataclass
class NoteTypeRule:
    name: str
    title_regex: str | None = None
    labels: list[str] = field(default_factory=list)
    ancestor_titles: list[str] = field(default_factory=list)
    # True matches only pages that have children, False only leaves. None ignores it.
    # Hub pages — a branch root whose job is to list what is under it — are a universal
    # Confluence shape and are invisible to any title pattern.
    has_children: bool | None = None
    fallback: bool = False

    def matches(self, title: str, labels: list[str], ancestor_titles: list[str], has_children: bool) -> bool:
        # has_children is a filter, not an alternative: a rule that names it must satisfy
        # it before any other condition is considered.
        if self.has_children is not None and self.has_children != has_children:
            return False
        if self.title_regex and re.search(self.title_regex, title, re.IGNORECASE):
            return True
        if self.labels and set(self.labels) & set(labels):
            return True
        if self.ancestor_titles and set(self.ancestor_titles) & set(ancestor_titles):
            return True
        # A rule whose only condition is has_children matches on that alone.
        return self.has_children is not None and not (self.title_regex or self.labels or self.ancestor_titles)


@dataclass
class TagConfig:
    always: list[str] = field(default_factory=list)
    from_labels: bool = True
    label_map: dict[str, str] = field(default_factory=dict)
    ignore_labels: list[str] = field(default_factory=list)
    from_ancestors: bool = True
    ancestor_prefix: str = ""
    # regex → tag, matched against the page title. The fallback taxonomy for spaces whose
    # authors never labelled anything, where the subject is only ever in the title.
    title_keywords: dict[str, str] = field(default_factory=dict)
    include_note_type: bool = True
    cap: int = 6


@dataclass
class FolderConfig:
    strategy: str = "page-tree"
    root: str = ""
    archive: str = "_archive"
    attachments: str = "attachments"


@dataclass
class SpaceConfig:
    space: str
    space_id: str
    vault: Path
    base_url: str
    categories: list[str] = field(default_factory=list)
    folders: FolderConfig = field(default_factory=FolderConfig)
    note_types: list[NoteTypeRule] = field(default_factory=list)
    tags: TagConfig = field(default_factory=TagConfig)
    frontmatter_order: list[str] = field(default_factory=lambda: list(DEFAULT_FRONTMATTER_ORDER))

    @staticmethod
    def load(path: Path) -> SpaceConfig:
        raw: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        missing = [key for key in ("space", "space_id") if not raw.get(key)]
        if missing:
            raise ValueError(f"{path} is missing required key(s): {', '.join(missing)}")

        folders_raw = raw.get("folders") or {}
        tags_raw = raw.get("tags") or {}

        return SpaceConfig(
            space=str(raw["space"]),
            space_id=str(raw["space_id"]),
            vault=resolve_vault(str(raw["space"]), raw.get("vault"), path),
            base_url=str(raw.get("base_url", "")).rstrip("/"),
            categories=list(raw.get("categories") or []),
            folders=FolderConfig(
                strategy=folders_raw.get("strategy", "page-tree"),
                root=folders_raw.get("root", ""),
                archive=folders_raw.get("archive", "_archive"),
                attachments=folders_raw.get("attachments", "attachments"),
            ),
            note_types=[_rule(item) for item in (raw.get("note_types") or [])],
            tags=TagConfig(
                always=list(tags_raw.get("always") or []),
                from_labels=bool(tags_raw.get("from_labels", True)),
                label_map=dict(tags_raw.get("label_map") or {}),
                ignore_labels=list(tags_raw.get("ignore_labels") or []),
                from_ancestors=bool(tags_raw.get("from_ancestors", True)),
                ancestor_prefix=str(tags_raw.get("ancestor_prefix", "")),
                title_keywords=dict(tags_raw.get("title_keywords") or {}),
                include_note_type=bool(tags_raw.get("include_note_type", True)),
                cap=int(tags_raw.get("cap", 6)),
            ),
            frontmatter_order=list(raw.get("frontmatter", {}).get("order") or DEFAULT_FRONTMATTER_ORDER),
        )

    # --- derived decisions ---------------------------------------------------------

    def classify(
        self, title: str, labels: list[str], ancestor_titles: list[str], has_children: bool = False
    ) -> str | None:
        """Return the note type, or None when no rule fires and the agent must decide."""
        for rule in self.note_types:
            if rule.fallback:
                continue
            if rule.matches(title, labels, ancestor_titles, has_children):
                return rule.name
        fallback = next((rule.name for rule in self.note_types if rule.fallback), None)
        return fallback

    def derive_tags(
        self,
        labels: list[str],
        ancestor_titles: list[str],
        note_type: str | None,
        title: str = "",
    ) -> list[str]:
        """Tags in priority order, deduped, then capped.

        `always` and the `type/*` tag are never the ones dropped by the cap: they are what
        vault queries actually filter on.
        """
        pinned = list(self.tags.always)
        if self.tags.include_note_type and note_type:
            pinned.append(f"type/{slugify(note_type)}")

        optional: list[str] = []
        if self.tags.from_ancestors and ancestor_titles:
            # A branch title containing "/" ("Tools / APIs / Services") must not invent
            # hierarchy levels — the prefix is the only nesting a branch tag gets.
            branch = slugify(ancestor_titles[0]).replace("/", "-")
            if branch:
                optional.append(f"{self.tags.ancestor_prefix}{branch}" if self.tags.ancestor_prefix else branch)
        for pattern, tag in self.tags.title_keywords.items():
            if title and re.search(pattern, title, re.IGNORECASE):
                optional.append(tag)
        if self.tags.from_labels:
            for label in labels:
                if label in self.tags.ignore_labels:
                    continue
                optional.append(self.tags.label_map.get(label, slugify(label)))

        room = max(self.tags.cap - len(_dedupe(pinned)), 0)
        return _dedupe([*pinned, *_dedupe(optional)[:room]])


def _rule(item: dict[str, Any]) -> NoteTypeRule:
    match = item.get("match") or {}
    return NoteTypeRule(
        name=str(item["name"]),
        title_regex=match.get("title_regex"),
        labels=list(match.get("labels") or []),
        ancestor_titles=list(match.get("ancestor_titles") or []),
        has_children=match.get("has_children"),
        fallback=bool(item.get("fallback", False)),
    )


def _dedupe(values: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for value in values:
        if value and value not in seen:
            seen.add(value)
            out.append(value)
    return out


def slugify(value: str) -> str:
    """Vault tag style: lowercase, hyphenated, `/` kept as the hierarchy separator.

    Accents are folded to ASCII rather than stripped: a bilingual instance is common,
    and dropping the character outright turned "modèles" into the tag `mod-les`.
    """
    value = value.strip().lower().replace("&", " and ")
    value = unicodedata.normalize("NFKD", value)
    value = "".join(char for char in value if not unicodedata.combining(char))
    value = re.sub(r"[^a-z0-9/]+", "-", value)
    value = re.sub(r"-{2,}", "-", value)
    # A separator that had spaces around it ("Network / VPN") must not keep the hyphens
    # they turned into, or the tag gains empty hierarchy levels.
    value = re.sub(r"-*/-*", "/", value)
    return value.strip("-/")
