from collections import Counter

from confluence_sync.adf import ConversionContext, convert


def doc(*content):
    return {"type": "doc", "version": 1, "content": list(content)}


def para(*content):
    return {"type": "paragraph", "content": list(content)}


def text(value, marks=None):
    node = {"type": "text", "text": value}
    if marks:
        node["marks"] = marks
    return node


def cell(value, kind="tableCell", **attrs):
    return {"type": kind, "attrs": attrs, "content": [para(text(value))]}


def test_headings_shift_down_one_level():
    # The note title owns H1, so a page's own H1 must not collide with it.
    result = convert(doc({"type": "heading", "attrs": {"level": 1}, "content": [text("Overview")]}))
    assert result.markdown == "## Overview"


def test_heading_depth_is_capped_at_h6():
    result = convert(doc({"type": "heading", "attrs": {"level": 6}, "content": [text("Deep")]}))
    assert result.markdown == "###### Deep"


def test_panel_becomes_a_callout():
    result = convert(doc({"type": "panel", "attrs": {"panelType": "warning"}, "content": [para(text("Mind the gap"))]}))
    assert result.markdown == "> [!warning]\n> Mind the gap"


def test_code_block_keeps_its_language():
    result = convert(
        doc({"type": "codeBlock", "attrs": {"language": "bash"}, "content": [text("sudo dpkg -i vpn.deb")]})
    )
    assert result.markdown == "```bash\nsudo dpkg -i vpn.deb\n```"


def test_code_block_with_inner_fence_uses_a_longer_fence():
    result = convert(doc({"type": "codeBlock", "content": [text("```\nnested\n```")]}))
    assert result.markdown.startswith("````")
    assert result.markdown.endswith("````")


def test_marks_nest_with_code_innermost():
    result = convert(doc(para(text("run", [{"type": "code"}, {"type": "strong"}]))))
    # Emphasis inside a code span would render literally, so code wins.
    assert result.markdown == "`run`"


def test_link_mark_renders_as_markdown_link():
    result = convert(doc(para(text("docs", [{"type": "link", "attrs": {"href": "https://example.com"}}]))))
    assert result.markdown == "[docs](https://example.com)"


def test_link_to_a_synced_page_becomes_a_wikilink():
    context = ConversionContext(page_titles={"100200300": "How to Install the Editor"})
    href = "https://example.atlassian.net/wiki/spaces/DOCS/pages/100200300/How+to+Install"
    result = convert(doc(para(text("the install guide", [{"type": "link", "attrs": {"href": href}}]))), context)
    assert result.markdown == "[[How to Install the Editor|the install guide]]"


def test_link_to_an_unsynced_page_stays_an_external_link():
    href = "https://example.atlassian.net/wiki/spaces/OPS/pages/999/Other"
    result = convert(doc(para(text("elsewhere", [{"type": "link", "attrs": {"href": href}}]))))
    assert result.markdown == "[elsewhere](https://example.atlassian.net/wiki/spaces/OPS/pages/999/Other)"


def test_media_resolves_to_a_vault_embed():
    context = ConversionContext(attachments={"abc-123": "attachments/42/diagram.png"})
    result = convert(
        doc({"type": "mediaSingle", "content": [{"type": "media", "attrs": {"id": "abc-123", "type": "file"}}]}),
        context,
    )
    assert result.markdown == "![[attachments/42/diagram.png]]"


def test_missing_attachment_is_reported_not_silently_dropped():
    result = convert(doc({"type": "media", "attrs": {"id": "gone", "type": "file"}}))
    assert "gone" in result.missing_attachments
    assert not result.is_lossless


def test_table_with_header_row():
    result = convert(
        doc(
            {
                "type": "table",
                "content": [
                    {"type": "tableRow", "content": [cell("Device", "tableHeader"), cell("IP", "tableHeader")]},
                    {"type": "tableRow", "content": [cell("server-01"), cell("192.0.2.10")]},
                ],
            }
        )
    )
    assert result.markdown == ("| Device | IP |\n| --- | --- |\n| server-01 | 192.0.2.10 |")


def test_table_without_header_still_renders_as_a_table():
    result = convert(doc({"type": "table", "content": [{"type": "tableRow", "content": [cell("a"), cell("b")]}]}))
    lines = result.markdown.split("\n")
    assert lines[0] == "|   |   |"
    assert lines[1] == "| --- | --- |"
    assert lines[2] == "| a | b |"


def test_colspan_repeats_the_value_across_covered_cells():
    result = convert(
        doc(
            {
                "type": "table",
                "content": [
                    {"type": "tableRow", "content": [cell("Core stack", "tableHeader", colspan=2)]},
                    {"type": "tableRow", "content": [cell("LAG1"), cell("LAG2")]},
                ],
            }
        )
    )
    assert result.markdown.startswith("| Core stack | Core stack |")


def test_rowspan_carries_the_value_into_following_rows():
    result = convert(
        doc(
            {
                "type": "table",
                "content": [
                    {"type": "tableRow", "content": [cell("SW-CORE", rowspan=2), cell("GE1/1")]},
                    {"type": "tableRow", "content": [cell("GE2/1")]},
                ],
            }
        )
    )
    assert "| SW-CORE | GE2/1 |" in result.markdown


def test_pipes_in_cells_are_escaped():
    result = convert(doc({"type": "table", "content": [{"type": "tableRow", "content": [cell("a|b")]}]}))
    assert "a\\|b" in result.markdown


def test_nested_list_indents_under_its_parent():
    result = convert(
        doc(
            {
                "type": "bulletList",
                "content": [
                    {
                        "type": "listItem",
                        "content": [
                            para(text("On macOS")),
                            {
                                "type": "bulletList",
                                "content": [
                                    {"type": "listItem", "content": [para(text("Open the .dmg"))]},
                                ],
                            },
                        ],
                    }
                ],
            }
        )
    )
    assert result.markdown == "- On macOS\n\n  - Open the .dmg"


def test_ordered_list_respects_its_start_attribute():
    result = convert(
        doc(
            {
                "type": "orderedList",
                "attrs": {"order": 3},
                "content": [{"type": "listItem", "content": [para(text("Third"))]}],
            }
        )
    )
    assert result.markdown == "3. Third"


def test_task_items_become_checkboxes():
    result = convert(
        doc(
            {
                "type": "taskList",
                "content": [
                    {"type": "taskItem", "attrs": {"state": "DONE"}, "content": [text("Rotate key")]},
                    {"type": "taskItem", "attrs": {"state": "TODO"}, "content": [text("Document it")]},
                ],
            }
        )
    )
    assert result.markdown == "- [x] Rotate key\n- [ ] Document it"


def test_dynamic_macro_links_out_instead_of_faking_content():
    context = ConversionContext(page_url="https://example.com/page")
    result = convert(
        doc({"type": "extension", "attrs": {"extensionKey": "children"}}),
        context,
    )
    assert "https://example.com/page" in result.markdown
    assert result.dynamic_macros == Counter({"children": 1})
    assert not result.is_lossless


def test_unknown_node_keeps_its_text_and_is_counted():
    result = convert(doc({"type": "someFutureNode", "content": [para(text("still readable"))]}))
    assert "still readable" in result.markdown
    assert result.unknown_nodes["someFutureNode"] == 1


def test_status_lozenge_becomes_inline_code():
    result = convert(doc(para(text("State: "), {"type": "status", "attrs": {"text": "IN PROGRESS"}})))
    assert result.markdown == "State: `IN PROGRESS`"


def test_date_node_renders_as_iso_date():
    result = convert(doc(para({"type": "date", "attrs": {"timestamp": "1753833600000"}})))
    assert result.markdown == "2025-07-30"


def test_expand_becomes_a_details_block():
    result = convert(doc({"type": "expand", "attrs": {"title": "Raw config"}, "content": [para(text("hidden"))]}))
    assert result.markdown.startswith("<details>\n<summary>Raw config</summary>")
    assert "hidden" in result.markdown


def test_clean_document_is_reported_lossless():
    result = convert(doc(para(text("Nothing exotic here."))))
    assert result.is_lossless
