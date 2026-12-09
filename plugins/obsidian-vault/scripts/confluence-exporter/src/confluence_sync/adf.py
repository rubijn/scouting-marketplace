"""Atlassian Document Format (ADF) → Obsidian Markdown.

ADF is a typed JSON tree, which is why it is preferred over Confluence storage XHTML:
every node says what it is instead of hiding behind an `<ac:structured-macro>` tag.

Two rules hold the conversion honest:

* **Nothing is dropped silently.** A node type with no handler still emits whatever text
  it contains and is counted in `unknown_nodes`, so the render report can name the pages
  that lost fidelity instead of leaving a plausible-looking hole.
* **No macro is faked.** Macros with no Markdown equivalent (`children`, `include`, Jira
  issue tables) render as a labelled link back to the live page. A rendered-looking table
  of stale data is worse than an honest pointer.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

PAGE_ID_IN_URL = re.compile(r"/pages/(\d+)")
_URL_NEEDS_BRACKETS = re.compile(r"[()\s]")

# ADF panel types → Obsidian callout types.
PANEL_CALLOUTS = {
    "info": "info",
    "note": "note",
    "tip": "tip",
    "success": "success",
    "warning": "warning",
    "error": "danger",
    "custom": "note",
}

# Macros that genuinely have no static Markdown form: they are queries evaluated by the
# server at view time. Rendering them as content would fabricate data.
DYNAMIC_MACROS = {
    "children",
    "include",
    "excerpt-include",
    "jira",
    "jiraissues",
    "detailssummary",
    "contentbylabel",
    "pagetree",
    "recently-updated",
    "livesearch",
    "blog-posts",
}


@dataclass
class ConversionContext:
    """Everything the converter needs from outside the ADF tree itself."""

    page_url: str = ""
    # fileId → path to embed, e.g. "attachments/100200300/diagram.png"
    attachments: dict[str, str] = field(default_factory=dict)
    # Confluence page id → note title, for pages inside the synced space
    page_titles: dict[str, str] = field(default_factory=dict)


@dataclass
class ConversionResult:
    markdown: str
    unknown_nodes: Counter = field(default_factory=Counter)
    dynamic_macros: Counter = field(default_factory=Counter)
    missing_attachments: list[str] = field(default_factory=list)

    @property
    def is_lossless(self) -> bool:
        return not (self.unknown_nodes or self.dynamic_macros or self.missing_attachments)


def md_url(url: str) -> str:
    """Wrap a URL in angle brackets when bare parentheses would truncate the link.

    Confluence builds page URLs from titles, so `.../How+to+Install+(Desktop)` is
    routine — and the `)` inside it closes the Markdown link early, silently.
    """
    if _URL_NEEDS_BRACKETS.search(url):
        return f"<{url}>"
    return url


def convert(doc: dict[str, Any], context: ConversionContext | None = None) -> ConversionResult:
    """Convert an ADF document node into Markdown."""
    converter = _Converter(context or ConversionContext())
    body = converter.blocks(doc.get("content", []))
    return ConversionResult(
        markdown=_collapse_blank_lines(body).strip(),
        unknown_nodes=converter.unknown,
        dynamic_macros=converter.dynamic,
        missing_attachments=converter.missing_attachments,
    )


class _Converter:
    def __init__(self, context: ConversionContext) -> None:
        self.ctx = context
        self.unknown: Counter = Counter()
        self.dynamic: Counter = Counter()
        self.missing_attachments: list[str] = []

    # --- block level ---------------------------------------------------------------

    def blocks(self, nodes: list[dict[str, Any]]) -> str:
        return "\n\n".join(part for part in (self.block(node) for node in nodes) if part)

    def block(self, node: dict[str, Any]) -> str:
        node_type = node.get("type", "")
        handler = getattr(self, f"_block_{node_type.replace('-', '_')}", None)
        if handler is not None:
            return handler(node)

        # Containers with no Markdown identity of their own: flatten and move on. These
        # are layout, not content, so they are not counted as losses.
        if node_type in ("layoutSection", "layoutColumn", "multiBodiedExtension", "doc"):
            return self.blocks(node.get("content", []))

        self.unknown[node_type or "<untyped>"] += 1
        inner = self.blocks(node.get("content", []))
        return inner or self.inline(node.get("content", []))

    def _block_paragraph(self, node: dict[str, Any]) -> str:
        return self.inline(node.get("content", []))

    def _block_heading(self, node: dict[str, Any]) -> str:
        # Page titles own H1 in the vault, so page-body headings start one level down.
        level = min(int(node.get("attrs", {}).get("level", 1)) + 1, 6)
        text = self.inline(node.get("content", []))
        return f"{'#' * level} {text}" if text else ""

    def _block_codeBlock(self, node: dict[str, Any]) -> str:  # noqa: N802 - ADF node name
        language = node.get("attrs", {}).get("language") or ""
        code = "".join(child.get("text", "") for child in node.get("content", []))
        fence = "````" if "```" in code else "```"
        return f"{fence}{language}\n{code}\n{fence}"

    def _block_blockquote(self, node: dict[str, Any]) -> str:
        return _prefix_lines(self.blocks(node.get("content", [])), "> ")

    def _block_panel(self, node: dict[str, Any]) -> str:
        panel_type = node.get("attrs", {}).get("panelType", "info")
        callout = PANEL_CALLOUTS.get(panel_type, "note")
        return _prefix_lines(f"[!{callout}]\n{self.blocks(node.get('content', []))}", "> ")

    def _block_rule(self, node: dict[str, Any]) -> str:
        return "---"

    def _block_bulletList(self, node: dict[str, Any]) -> str:  # noqa: N802
        return self._list(node, ordered=False)

    def _block_orderedList(self, node: dict[str, Any]) -> str:  # noqa: N802
        return self._list(node, ordered=True)

    def _list(self, node: dict[str, Any], ordered: bool) -> str:
        start = int(node.get("attrs", {}).get("order", 1)) if ordered else 1
        lines: list[str] = []
        for index, item in enumerate(node.get("content", [])):
            marker = f"{start + index}." if ordered else "-"
            body = self.blocks(item.get("content", []))
            lines.append(_indent_list_item(body, marker))
        return "\n".join(lines)

    def _block_taskList(self, node: dict[str, Any]) -> str:  # noqa: N802
        lines = []
        for item in node.get("content", []):
            if item.get("type") == "taskItem":
                box = "x" if item.get("attrs", {}).get("state") == "DONE" else " "
                lines.append(f"- [{box}] {self.inline(item.get('content', []))}")
            else:
                lines.append(self.block(item))
        return "\n".join(lines)

    def _block_decisionList(self, node: dict[str, Any]) -> str:  # noqa: N802
        return "\n".join(f"- **Decision** — {self.inline(item.get('content', []))}" for item in node.get("content", []))

    def _block_expand(self, node: dict[str, Any]) -> str:
        title = node.get("attrs", {}).get("title") or "Details"
        return f"<details>\n<summary>{title}</summary>\n\n{self.blocks(node.get('content', []))}\n\n</details>"

    _block_nestedExpand = _block_expand  # noqa: N815

    def _block_mediaSingle(self, node: dict[str, Any]) -> str:  # noqa: N802
        return "\n".join(filter(None, (self.block(child) for child in node.get("content", []))))

    _block_mediaGroup = _block_mediaSingle  # noqa: N815
    _block_mediaInline = _block_mediaSingle  # noqa: N815

    def _block_media(self, node: dict[str, Any]) -> str:
        attrs = node.get("attrs", {})
        file_id = attrs.get("id") or ""
        target = self.ctx.attachments.get(file_id)
        if target:
            return f"![[{target}]]"
        if attrs.get("type") == "external" and attrs.get("url"):
            return f"![]({md_url(attrs['url'])})"
        label = attrs.get("alt") or file_id or "unknown"
        self.missing_attachments.append(label)
        return (
            f"> [!missing] Attachment `{label}` was not downloaded — see [the live page]({md_url(self.ctx.page_url)})"
        )

    def _block_table(self, node: dict[str, Any]) -> str:
        grid, has_header = self._table_grid(node)
        if not grid:
            return ""
        width = max(len(row) for row in grid)
        rows = [row + [""] * (width - len(row)) for row in grid]

        if has_header:
            header, body = rows[0], rows[1:]
        else:
            # GFM has no headerless table. An empty header row is the least-wrong option:
            # it renders as a table rather than as a wall of pipes.
            header, body = [""] * width, rows

        lines = [_table_row(header), "|" + "|".join([" --- "] * width) + "|"]
        lines.extend(_table_row(row) for row in body)
        return "\n".join(lines)

    def _table_grid(self, node: dict[str, Any]) -> tuple[list[list[str]], bool]:
        """Flatten an ADF table, expanding spans.

        GFM cannot express colspan or rowspan, so a spanned value is repeated into every
        cell it covers. Repetition keeps the table sortable and greppable; blanks would
        silently lose which row a value belonged to.
        """
        grid: dict[tuple[int, int], str] = {}
        occupied: set[tuple[int, int]] = set()
        rows = [row for row in node.get("content", []) if row.get("type") == "tableRow"]

        for r, row in enumerate(rows):
            column = 0
            for cell in row.get("content", []):
                while (r, column) in occupied:
                    column += 1
                attrs = cell.get("attrs", {})
                colspan = max(int(attrs.get("colspan", 1) or 1), 1)
                rowspan = max(int(attrs.get("rowspan", 1) or 1), 1)
                text = _cell_text(self.blocks(cell.get("content", [])))
                for dr in range(rowspan):
                    for dc in range(colspan):
                        occupied.add((r + dr, column + dc))
                        grid[(r + dr, column + dc)] = text
                column += colspan

        if not grid:
            return [], False

        height = max(r for r, _ in grid) + 1
        width = max(c for _, c in grid) + 1
        table = [[grid.get((r, c), "") for c in range(width)] for r in range(height)]

        first_row = rows[0].get("content", []) if rows else []
        has_header = bool(first_row) and all(cell.get("type") == "tableHeader" for cell in first_row)
        return table, has_header

    def _block_extension(self, node: dict[str, Any]) -> str:
        return self._extension(node)

    _block_bodiedExtension = _block_extension  # noqa: N815
    _block_inlineExtension = _block_extension  # noqa: N815

    def _extension(self, node: dict[str, Any]) -> str:
        attrs = node.get("attrs", {})
        key = (attrs.get("extensionKey") or "unknown").lower()
        body = self.blocks(node.get("content", []))
        if key in DYNAMIC_MACROS:
            self.dynamic[key] += 1
            return (
                f"> [!abstract] `{key}` macro\n"
                f"> This content is generated live by Confluence and has no static form. "
                f"See [the source page]({md_url(self.ctx.page_url)})."
            )
        if body:
            return body
        self.unknown[f"extension:{key}"] += 1
        return f"> [!note] Unconverted `{key}` macro — see [the source page]({md_url(self.ctx.page_url)})."

    def _block_blockCard(self, node: dict[str, Any]) -> str:  # noqa: N802
        return self._card(node.get("attrs", {}))

    _block_embedCard = _block_blockCard  # noqa: N815

    # --- inline level --------------------------------------------------------------

    def inline(self, nodes: list[dict[str, Any]]) -> str:
        return "".join(self._inline_node(node) for node in nodes)

    def _inline_node(self, node: dict[str, Any]) -> str:
        node_type = node.get("type", "")

        if node_type == "text":
            return self._apply_marks(node.get("text", ""), node.get("marks", []))
        if node_type == "hardBreak":
            return "\n"
        if node_type == "mention":
            return (node.get("attrs", {}).get("text") or "").lstrip("@") or "someone"
        if node_type == "emoji":
            attrs = node.get("attrs", {})
            return attrs.get("text") or attrs.get("shortName") or ""
        if node_type == "date":
            return _format_timestamp(node.get("attrs", {}).get("timestamp"))
        if node_type == "status":
            text = node.get("attrs", {}).get("text", "")
            return f"`{text}`" if text else ""
        if node_type in ("inlineCard", "blockCard", "embedCard"):
            return self._card(node.get("attrs", {}))
        if node_type == "placeholder":
            return ""
        if node_type == "inlineExtension":
            return self._extension(node)
        if node_type == "hardbreak":
            return "\n"

        # An unhandled inline node still carries text worth keeping.
        self.unknown[node_type or "<untyped>"] += 1
        return self.inline(node.get("content", []))

    def _card(self, attrs: dict[str, Any]) -> str:
        url = attrs.get("url") or (attrs.get("data") or {}).get("url") or ""
        if not url:
            return ""
        return self._link("", url)

    def _link(self, text: str, href: str) -> str:
        """Internal page links become wikilinks so the vault graph actually connects."""
        match = PAGE_ID_IN_URL.search(href)
        if match:
            title = self.ctx.page_titles.get(match.group(1))
            if title:
                return f"[[{title}]]" if not text or text == href else f"[[{title}|{text}]]"
        return f"[{text or href}]({md_url(href)})"

    def _apply_marks(self, text: str, marks: list[dict[str, Any]]) -> str:
        if not text:
            return ""
        names = {mark.get("type") for mark in marks}

        # Innermost first: code swallows any emphasis inside it.
        if "code" in names:
            fence = "`" if "`" not in text else "``"
            text = f"{fence}{text}{fence}"
        else:
            if "strong" in names:
                text = f"**{text}**"
            if "em" in names:
                text = f"*{text}*"
            if "strike" in names:
                text = f"~~{text}~~"
            if "underline" in names:
                text = f"<u>{text}</u>"
            for mark in marks:
                if mark.get("type") == "subsup":
                    tag = "sup" if mark.get("attrs", {}).get("type") == "sup" else "sub"
                    text = f"<{tag}>{text}</{tag}>"

        for mark in marks:
            if mark.get("type") == "link":
                href = mark.get("attrs", {}).get("href", "")
                if href:
                    text = self._link(text, href)
        return text


# --- helpers -----------------------------------------------------------------------


def _prefix_lines(text: str, prefix: str) -> str:
    return "\n".join(f"{prefix}{line}".rstrip() for line in text.split("\n"))


def _indent_list_item(body: str, marker: str) -> str:
    """Continuation lines of a list item align under its text, not its marker."""
    pad = " " * (len(marker) + 1)
    lines = body.split("\n")
    head = f"{marker} {lines[0]}" if lines else marker
    tail = [f"{pad}{line}".rstrip() for line in lines[1:]]
    return "\n".join([head, *tail])


def _cell_text(text: str) -> str:
    """Table cells are single-line in GFM: pipes escaped, breaks become <br>."""
    collapsed = re.sub(r"\n{2,}", "<br><br>", text.strip())
    return collapsed.replace("|", "\\|").replace("\n", "<br>")


def _table_row(cells: list[str]) -> str:
    return "| " + " | ".join(cell or " " for cell in cells) + " |"


def _format_timestamp(timestamp: Any) -> str:
    try:
        return datetime.fromtimestamp(int(timestamp) / 1000, tz=UTC).strftime("%Y-%m-%d")
    except (TypeError, ValueError):
        return ""


def _collapse_blank_lines(text: str) -> str:
    return re.sub(r"\n{3,}", "\n\n", text)
