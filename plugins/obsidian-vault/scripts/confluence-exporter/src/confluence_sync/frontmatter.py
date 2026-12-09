"""Reading and writing Obsidian note frontmatter.

`yaml.safe_dump` is not used for writing because key order and quoting style are part of
the vault's conventions, not incidental formatting: the reference vault keeps template keys in
template order and writes tags bare and unquoted. Re-emitting a note with a different
quoting style would show up as a diff on every sync.
"""

from __future__ import annotations

import re
from typing import Any

import yaml

FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?", re.DOTALL)

# Values that would change meaning, or become a different YAML type, if left bare.
# The `\A\d+\Z` case matters most: Confluence page ids are opaque strings that happen to
# be all digits, and an unquoted one comes back as an int — which JavaScript would start
# rounding once ids grow past 2^53.
_NEEDS_QUOTES = re.compile(
    r"""\A\s|\s\Z|\A[\[\]{}>|*&!%@`?#-]|:\s|\s#|\A\d+\Z|\A(true|false|null|yes|no|on|off)\Z""",
    re.I,
)


def parse_note(text: str) -> tuple[dict[str, Any], str, str]:
    """Split a note into (frontmatter dict, body, raw frontmatter block)."""
    match = FRONTMATTER_RE.match(text)
    if not match:
        return {}, text, ""
    raw = match.group(1)
    try:
        meta = yaml.safe_load(raw) or {}
    except yaml.YAMLError:
        # A note with hand-broken YAML is still a note; keep the body rather than crash
        # the whole run over one file.
        meta = {}
    if not isinstance(meta, dict):
        meta = {}
    return meta, text[match.end() :], raw


def dump_frontmatter(meta: dict[str, Any], order: list[str]) -> str:
    """Serialise frontmatter with `order` first, then any remaining keys alphabetically."""
    keys = [key for key in order if key in meta]
    keys += sorted(key for key in meta if key not in order)

    lines = ["---"]
    for key in keys:
        value = meta[key]
        if value is None or value == "" or value == []:
            lines.append(f"{key}:")
        elif isinstance(value, list):
            lines.append(f"{key}:")
            lines.extend(f"  - {_scalar(item)}" for item in value)
        elif isinstance(value, bool):
            lines.append(f"{key}: {'true' if value else 'false'}")
        elif isinstance(value, int | float):
            lines.append(f"{key}: {value}")
        else:
            lines.append(f"{key}: {_scalar(value)}")
    lines.append("---")
    return "\n".join(lines) + "\n"


def _scalar(value: Any) -> str:
    text = str(value)
    if not text:
        return '""'
    if _NEEDS_QUOTES.search(text):
        escaped = text.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return text
