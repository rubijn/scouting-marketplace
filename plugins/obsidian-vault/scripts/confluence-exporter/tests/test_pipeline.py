"""End-to-end coverage of the offline half of the pipeline: cache → vault.

The fixture mirrors a real DOCS page (`How to Install the Editor (Desktop)`, page id
100200300) — an ordered list of steps, nested bullets carrying code blocks, an inline card,
inline `code` marks and screenshots — so the test exercises the node mix this space
actually contains rather than a synthetic one.

`pull` is not covered here: it is the only part that needs the network, and it is thin
enough that mocking the transport would only test the mock.
"""

from __future__ import annotations

import json

import pytest

from confluence_sync.__main__ import main
from confluence_sync.frontmatter import parse_note

CONFIG = """
space: DOCS
space_id: "100000001"
vault: {vault}
base_url: https://example.atlassian.net/wiki
categories:
  - "[[Project]]"
folders:
  strategy: page-tree
  archive: _archive
  attachments: attachments
note_types:
  - name: runbook
    match:
      title_regex: "^(How ?to|Install|Configure)"
  - name: reference
    fallback: true
tags:
  always: [confluence, confluence/docs]
  from_labels: true
  label_map:
    vpn: network/vpn
  cap: 6
"""


def adf_body() -> dict:
    """An abridged but structurally faithful copy of the real page's ADF."""
    return {
        "type": "doc",
        "version": 1,
        "content": [
            {
                "type": "paragraph",
                "content": [{"type": "text", "text": "This guide explains how to install the Example Editor."}],
            },
            {
                "type": "orderedList",
                "attrs": {"order": 1},
                "content": [
                    {
                        "type": "listItem",
                        "content": [
                            {
                                "type": "paragraph",
                                "content": [
                                    {"type": "text", "text": "Install Example Editor", "marks": [{"type": "strong"}]}
                                ],
                            }
                        ],
                    }
                ],
            },
            {
                "type": "bulletList",
                "content": [
                    {
                        "type": "listItem",
                        "content": [
                            {
                                "type": "paragraph",
                                "content": [
                                    {"type": "text", "text": "Download Example Editor from the link: "},
                                    {
                                        "type": "inlineCard",
                                        "attrs": {"url": "https://example.com/downloads"},
                                    },
                                ],
                            }
                        ],
                    },
                    {
                        "type": "listItem",
                        "content": [
                            {"type": "paragraph", "content": [{"type": "text", "text": "On Ubuntu"}]},
                            {
                                "type": "bulletList",
                                "content": [
                                    {
                                        "type": "listItem",
                                        "content": [
                                            {
                                                "type": "paragraph",
                                                "content": [
                                                    {"type": "text", "text": "Open the "},
                                                    {"type": "text", "text": ".deb", "marks": [{"type": "code"}]},
                                                    {"type": "text", "text": " package and run:"},
                                                ],
                                            },
                                            {
                                                "type": "codeBlock",
                                                "content": [
                                                    {"type": "text", "text": "sudo dpkg -i example_editor.deb"}
                                                ],
                                            },
                                        ],
                                    }
                                ],
                            },
                        ],
                    },
                ],
            },
            {
                "type": "mediaSingle",
                "attrs": {"layout": "center"},
                "content": [
                    {
                        "type": "media",
                        "attrs": {
                            "id": "00000000-0000-4000-8000-000000000001",
                            "type": "file",
                            "alt": "Screenshot.png",
                            "collection": "contentId-100200300",
                        },
                    }
                ],
            },
        ],
    }


def cached_page(page_id: str, title: str, version: int, parent: str | None, body: dict | None) -> dict:
    page: dict = {
        "id": page_id,
        "title": title,
        "status": "current",
        "parentId": parent,
        "version": {"number": version, "createdAt": "2026-05-21T09:14:02.000Z"},
        "_links": {"webui": f"/spaces/DOCS/pages/{page_id}/{title.replace(' ', '+')}"},
    }
    if body is not None:
        # v2 nests the document as a JSON *string*, not an object.
        page["body"] = {"atlas_doc_format": {"value": json.dumps(body), "representation": "atlas_doc_format"}}
    return page


@pytest.fixture
def project(tmp_path):
    """A project dir with a config and a warm cache, but no state yet."""
    vault = tmp_path / "vault"
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "DOCS.yaml").write_text(CONFIG.format(vault=vault))

    cache = tmp_path / ".cache" / "DOCS"
    (cache / "pages").mkdir(parents=True)

    parent = cached_page("100000002", "IT Services", 3, "100000001", None)
    child = cached_page("100200300", "How to Install the Editor (Desktop)", 12, "100000002", adf_body())

    (cache / "listing.json").write_text(
        json.dumps(
            {
                "space": "DOCS",
                "space_id": "100000001",
                "homepage_id": "100000001",
                "base_url": "https://example.atlassian.net/wiki",
                "pages": [parent, child],
            }
        )
    )

    attachment_dir = cache / "attachments" / "100200300"
    attachment_dir.mkdir(parents=True)
    (attachment_dir / "Screenshot.png").write_bytes(b"\x89PNG fake")

    (cache / "pages" / "100200300.json").write_text(
        json.dumps(
            {
                "page": child,
                "body_format": "atlas_doc_format",
                "labels": ["vpn", "network"],
                "author": "Alice Martin",
                "attachments": [
                    {
                        "fileId": "00000000-0000-4000-8000-000000000001",
                        "filename": "Screenshot.png",
                        "mediaType": "image/png",
                    }
                ],
            }
        )
    )
    return tmp_path, vault, cache


def render(project_dir, *extra) -> int:
    return main(["--project-dir", str(project_dir), "render", "DOCS", *extra])


def note_text(vault):
    return (vault / "IT Services" / "How to Install the Editor (Desktop).md").read_text()


def test_first_render_writes_the_note_where_the_page_tree_says(project, capsys):
    project_dir, vault, _ = project
    assert render(project_dir) == 0
    assert "1 created" in capsys.readouterr().out
    assert (vault / "IT Services" / "How to Install the Editor (Desktop).md").exists()


def test_rendered_body_carries_the_page_content(project):
    project_dir, vault, _ = project
    render(project_dir)
    text = note_text(vault)

    assert "1. **Install Example Editor**" in text
    # The fence is indented because it belongs to a nested list item — that indentation
    # is what keeps it inside the step rather than ending the list.
    assert "    ```\n    sudo dpkg -i example_editor.deb\n    ```" in text
    assert "`.deb`" in text
    assert "[https://example.com/downloads]" in text
    assert "![[attachments/100200300/Screenshot.png]]" in text
    assert "## Source" in text


def test_a_url_containing_parentheses_is_not_truncated(project):
    # Confluence builds page URLs from titles, so "(Desktop)" ends up in the link.
    project_dir, vault, _ = project
    render(project_dir)
    text = note_text(vault)
    assert "](<https://example.atlassian.net/wiki/spaces/DOCS/pages/100200300/" in text
    assert "(Desktop)>)" in text


def test_frontmatter_matches_the_configured_contract(project):
    project_dir, vault, _ = project
    render(project_dir)
    meta, _, _ = parse_note(note_text(vault))

    assert meta["categories"] == ["[[Project]]"]
    assert meta["confluence_id"] == "100200300"  # a string, not an int
    assert meta["confluence_version"] == 12
    assert meta["confluence_space"] == "DOCS"
    assert meta["confluence_parent"] == "100000002"
    # Left unquoted so Obsidian reads it as a real date property, matching how
    # the reference vault already writes `last_activity`.
    assert str(meta["confluence_updated"]) == "2026-05-21"
    assert meta["note_type"] == "runbook"
    assert meta["tags"][:3] == ["confluence", "confluence/docs", "type/runbook"]
    assert "network/vpn" in meta["tags"]


def test_attachments_are_copied_into_the_vault(project):
    project_dir, vault, _ = project
    render(project_dir)
    assert (vault / "attachments" / "100200300" / "Screenshot.png").exists()


def test_state_file_records_what_was_rendered(project):
    project_dir, vault, _ = project
    render(project_dir)
    state = json.loads((project_dir / "state" / "DOCS.json").read_text())

    page = state["pages"]["100200300"]
    assert page["version"] == 12
    assert page["path"] == "IT Services/How to Install the Editor (Desktop).md"
    assert page["note_type"] == "runbook"
    assert page["body_sha256"]
    # Nothing in this page is unconvertible, so nothing should be flagged.
    assert state["unconvertible"] == {}


def test_second_render_is_a_no_op(project, capsys):
    project_dir, vault, _ = project
    render(project_dir)
    before = note_text(vault)
    capsys.readouterr()

    render(project_dir)
    assert "0 created, 0 updated, 1 unchanged" in capsys.readouterr().out
    assert note_text(vault) == before


def test_a_new_version_updates_the_note_and_keeps_hand_written_prose(project, capsys):
    project_dir, vault, cache = project
    render(project_dir)

    path = vault / "IT Services" / "How to Install the Editor (Desktop).md"
    path.write_text(path.read_text() + "\n## Notes\n\nAsk Alice before changing the port.\n")

    payload = json.loads((cache / "pages" / "100200300.json").read_text())
    payload["page"]["version"]["number"] = 13
    body = adf_body()
    body["content"][0]["content"][0]["text"] = "Revised guidance."
    payload["page"]["body"]["atlas_doc_format"]["value"] = json.dumps(body)
    (cache / "pages" / "100200300.json").write_text(json.dumps(payload))

    capsys.readouterr()
    render(project_dir)

    assert "0 created, 1 updated" in capsys.readouterr().out
    text = path.read_text()
    assert "Revised guidance." in text
    assert "Ask Alice before changing the port." in text
    assert parse_note(text)[0]["confluence_version"] == 13


def test_a_renamed_page_moves_rather_than_duplicating(project, capsys):
    project_dir, vault, cache = project
    render(project_dir)

    payload = json.loads((cache / "pages" / "100200300.json").read_text())
    payload["page"]["title"] = "Installing the Editor"
    payload["page"]["version"]["number"] = 14
    (cache / "pages" / "100200300.json").write_text(json.dumps(payload))

    listing = json.loads((cache / "listing.json").read_text())
    listing["pages"][1]["title"] = "Installing the Editor"
    (cache / "listing.json").write_text(json.dumps(listing))

    capsys.readouterr()
    render(project_dir)

    assert "moved" in capsys.readouterr().out
    assert (vault / "IT Services" / "Installing the Editor.md").exists()
    assert len(list(vault.rglob("*.md"))) == 2  # the note plus Sync Log.md


def test_a_page_gone_from_confluence_is_archived_not_deleted(project, capsys):
    project_dir, vault, cache = project
    render(project_dir)

    listing = json.loads((cache / "listing.json").read_text())
    listing["pages"] = [listing["pages"][0]]
    (cache / "listing.json").write_text(json.dumps(listing))

    capsys.readouterr()
    render(project_dir)

    assert "archived" in capsys.readouterr().out
    assert (vault / "_archive" / "IT Services" / "How to Install the Editor (Desktop).md").exists()
    state = json.loads((project_dir / "state" / "DOCS.json").read_text())
    assert "100200300" in state["archived"]
    assert "100200300" not in state["pages"]


def test_missing_attachment_is_recorded_in_the_state_file(project):
    project_dir, vault, cache = project
    payload = json.loads((cache / "pages" / "100200300.json").read_text())
    payload["attachments"] = []
    (cache / "pages" / "100200300.json").write_text(json.dumps(payload))

    render(project_dir)

    state = json.loads((project_dir / "state" / "DOCS.json").read_text())
    assert "100200300" in state["unconvertible"]
    assert state["unconvertible"]["100200300"]["missing_attachments"]


def test_state_rebuild_recovers_from_a_lost_index(project, capsys):
    project_dir, vault, _ = project
    render(project_dir)
    (project_dir / "state" / "DOCS.json").unlink()

    capsys.readouterr()
    render(project_dir, "--rebuild-state")

    # The index came back from frontmatter, so the page is recognised as unchanged
    # instead of being re-created.
    assert "0 created, 0 updated, 1 unchanged" in capsys.readouterr().out


def test_sync_log_is_appended_to_the_vault(project):
    project_dir, vault, _ = project
    render(project_dir)
    render(project_dir)
    log = (vault / "Sync Log.md").read_text()
    assert log.count("## 20") == 2


def test_render_without_a_config_explains_what_to_do_first(tmp_path):
    with pytest.raises(SystemExit) as error:
        main(["--project-dir", str(tmp_path), "render", "DOCS"])
    assert "profile DOCS" in str(error.value)


def test_node_histogram_ignores_macro_attrs():
    """`attrs` is arbitrary macro payload, not ADF nodes.

    A TeamDocs page carries an extension whose `attrs.type` is a whole dict, which made
    the Counter raise `unhashable type: 'dict'` and aborted the profile run. Descending
    into attrs also counted things that were never nodes.
    """
    from collections import Counter

    from confluence_sync.__main__ import _count_nodes

    doc = {
        "type": "doc",
        "content": [
            {
                "type": "extension",
                "attrs": {"type": {"nested": "not a node type"}, "extensionKey": "x"},
            },
            {"type": "paragraph", "content": [{"type": "text", "text": "hi"}]},
        ],
    }
    counter: Counter = Counter()
    _count_nodes(doc, counter)

    assert counter == {"doc": 1, "extension": 1, "paragraph": 1, "text": 1}
