"""Fallback path for pages with no ADF body.

Server-era content migrated into Cloud does not always carry an `atlas_doc_format` body.
For those pages the sync asks for `body-format=view` — HTML with every macro already
rendered by Confluence — and converts that instead.

This is deliberately the second-choice path: `view` HTML has lost the semantics ADF keeps
(a panel is just a `<div class="confluence-information-macro">`), so the conversion is
best-effort and every page that takes this route is named in the render report.
"""

from __future__ import annotations

import re
from collections import Counter

from .adf import ConversionResult

# `view` HTML marks Confluence panels with these classes; map them back to callouts.
_PANEL_CLASSES = {
    "confluence-information-macro-information": "info",
    "confluence-information-macro-note": "note",
    "confluence-information-macro-tip": "tip",
    "confluence-information-macro-warning": "warning",
    "confluence-information-macro-problem": "danger",
}


def convert_view_html(html: str, page_url: str = "") -> ConversionResult:
    """Convert rendered Confluence `view` HTML to Markdown."""
    try:
        from markdownify import MarkdownConverter
    except ImportError as exc:  # pragma: no cover - depends on the optional extra
        raise RuntimeError(
            "This page has no ADF body, so the HTML fallback is needed. Install it with:  uv sync --extra html"
        ) from exc

    class _Converter(MarkdownConverter):
        def convert_div(self, el, text, parent_tags=None):  # noqa: ANN001
            classes = el.get("class") or []
            for cls in classes:
                if cls in _PANEL_CLASSES:
                    body = "\n".join(f"> {line}".rstrip() for line in text.strip().split("\n"))
                    return f"\n> [!{_PANEL_CLASSES[cls]}]\n{body}\n\n"
            return text

    markdown = _Converter(heading_style="ATX", bullets="-", code_language_callback=_code_language).convert(html)
    markdown = re.sub(r"\n{3,}", "\n\n", markdown).strip()

    return ConversionResult(
        markdown=markdown,
        unknown_nodes=Counter({"html-fallback": 1}),
        dynamic_macros=Counter(),
        missing_attachments=[],
    )


def _code_language(el) -> str:  # noqa: ANN001
    """Confluence writes the language onto the `<pre>` as `brush: python; …`."""
    for cls in el.get("class") or []:
        match = re.search(r"brush:\s*([a-z0-9+#]+)", cls, re.IGNORECASE)
        if match:
            return match.group(1)
    return ""
