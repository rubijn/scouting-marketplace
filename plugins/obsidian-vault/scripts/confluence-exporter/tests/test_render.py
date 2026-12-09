import pytest

from confluence_sync.config import SpaceConfig, slugify
from confluence_sync.frontmatter import dump_frontmatter, parse_note
from confluence_sync.render import (
    MANAGED_BEGIN,
    MANAGED_END,
    PageRecord,
    archive_note,
    build_note,
    note_relative_path,
    sanitize_filename,
    write_note,
)
from confluence_sync.state import SpaceState

CONFIG_YAML = """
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
  - name: inventory
    match:
      labels: [inventory]
  - name: reference
    fallback: true
tags:
  always: [confluence, confluence/docs]
  from_labels: true
  label_map:
    vpn: network/vpn
  ignore_labels: [draft]
  from_ancestors: true
  cap: 6
frontmatter:
  order: [categories, tags, confluence_id, confluence_url, confluence_space,
          confluence_parent, confluence_version, confluence_updated, note_type]
"""


@pytest.fixture
def config(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    config_file = tmp_path / "DOCS.yaml"
    config_file.write_text(CONFIG_YAML.format(vault=vault))
    return SpaceConfig.load(config_file)


@pytest.fixture
def page():
    return PageRecord(
        id="100200300",
        title="How to Install the Editor (Desktop)",
        version=12,
        parent="100000002",
        url="https://example.atlassian.net/wiki/spaces/DOCS/pages/100200300/How+to+Install",
        updated="2026-05-21",
        author="Alice Martin",
        labels=["vpn", "draft"],
        ancestor_titles=["IT Services"],
    )


# --- filenames and paths -----------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Release Notes : New Layout", "Release Notes - New Layout"),
        ("AWS/S3 backups", "AWS-S3 backups"),
        ("Weird [brackets] and #hash", "Weird -brackets- and -hash"),
        ("Trailing dots...", "Trailing dots"),
        (" Non breaking space", "Non breaking space"),
        ("", "Untitled"),
    ],
)
def test_sanitize_filename(raw, expected):
    assert sanitize_filename(raw) == expected


def test_note_path_mirrors_the_page_tree(config, page):
    assert note_relative_path(config, page) == "IT Services/How to Install the Editor (Desktop).md"


def test_flat_strategy_ignores_ancestors(config, page):
    config.folders.strategy = "flat"
    assert note_relative_path(config, page) == "How to Install the Editor (Desktop).md"


# --- classification and tags -------------------------------------------------------


def test_title_rule_wins_over_the_fallback(config):
    assert config.classify("How to Install the Editor", [], []) == "runbook"


def test_label_rule_classifies_when_the_title_says_nothing(config):
    assert config.classify("Operational Inventory", ["inventory"], []) == "inventory"


def test_unmatched_page_gets_the_fallback_type(config):
    assert config.classify("Some page", [], []) == "reference"


def test_no_fallback_configured_means_the_agent_decides(config):
    config.note_types = [rule for rule in config.note_types if not rule.fallback]
    assert config.classify("Some page", [], []) is None


def test_tags_map_labels_and_drop_ignored_ones(config):
    tags = config.derive_tags(["vpn", "draft"], ["IT Services"], "runbook")
    assert "network/vpn" in tags
    assert "draft" not in tags
    assert "it-services" in tags


def test_pinned_tags_survive_the_cap(config):
    config.tags.cap = 3
    tags = config.derive_tags([f"label{i}" for i in range(20)], ["IT Services"], "runbook")
    assert tags[:3] == ["confluence", "confluence/docs", "type/runbook"]
    assert len(tags) == 3


def test_slugify_keeps_hierarchy_separators():
    assert slugify("Network / VPN & Firewall") == "network/vpn-and-firewall"


def test_slugify_folds_accents_instead_of_dropping_them():
    # On a bilingual instance, a "modèles" branch became the tag `mod-les` when
    # accented characters were stripped rather than folded to ASCII.
    assert slugify("modèles") == "modeles"
    assert slugify("Procédure de réunion") == "procedure-de-reunion"


# --- note assembly -----------------------------------------------------------------


def test_new_note_has_ordered_frontmatter_and_managed_markers(config, page):
    rendered = build_note(page, "Body text.", config)
    meta, body, _ = parse_note(rendered.text)

    assert list(meta)[:3] == ["categories", "tags", "confluence_id"]
    assert meta["confluence_id"] == "100200300"
    assert meta["confluence_version"] == 12
    assert meta["note_type"] == "runbook"
    assert MANAGED_BEGIN in body and MANAGED_END in body
    assert "Body text." in body
    assert "## Source" in body


def test_categories_wikilink_is_quoted_so_yaml_keeps_it_a_string(config, page):
    rendered = build_note(page, "Body.", config)
    assert 'categories:\n  - "[[Project]]"' in rendered.text
    assert parse_note(rendered.text)[0]["categories"] == ["[[Project]]"]


def test_empty_body_is_stated_rather_than_left_blank(config, page):
    rendered = build_note(page, "   ", config)
    assert "no body content" in rendered.text


def test_prose_above_and_below_the_markers_survives_a_re_render(config, page):
    first = build_note(page, "Version one.", config)
    edited = first.text.replace(
        MANAGED_BEGIN,
        "> [!abstract] Purpose\n> The editor install runbook.\n\n" + MANAGED_BEGIN,
    ).replace(MANAGED_END, MANAGED_END + "\n\n## Notes\n\nMine, not yours.")

    page.version = 13
    second = build_note(page, "Version two.", config, existing_text=edited)

    assert "The editor install runbook." in second.text
    assert "Mine, not yours." in second.text
    assert "Version two." in second.text
    assert "Version one." not in second.text
    assert second.preserved_prose


def test_body_of_a_markerless_note_is_kept_below_the_new_block(config, page):
    legacy = "---\ntags:\n  - hand-written\n---\n\nSomething a human wrote years ago.\n"
    rendered = build_note(page, "Generated.", config, existing_text=legacy)

    assert "Something a human wrote years ago." in rendered.text
    assert rendered.text.index(MANAGED_END) < rendered.text.index("Something a human wrote")


def test_hand_added_tags_and_keys_are_carried_through(config, page):
    existing = build_note(page, "Body.", config).text.replace("  - confluence\n", "  - confluence\n  - my-own-tag\n")
    existing = existing.replace("note_type: runbook", "note_type: runbook\nowner: alice")

    rendered = build_note(page, "Body.", config, existing_text=existing)
    meta, _, _ = parse_note(rendered.text)
    assert "my-own-tag" in meta["tags"]
    assert meta["owner"] == "alice"


def test_render_is_idempotent(config, page):
    first = build_note(page, "Stable body.", config)
    second = build_note(page, "Stable body.", config, existing_text=first.text)
    assert first.text == second.text
    assert first.body_sha256 == second.body_sha256


def test_body_hash_changes_when_the_page_changes(config, page):
    assert build_note(page, "One.", config).body_sha256 != build_note(page, "Two.", config).body_sha256


# --- writing, moving, archiving ----------------------------------------------------


def test_rename_moves_the_note_instead_of_duplicating_it(config, page):
    first = build_note(page, "Body.", config)
    old_path = write_note(config.vault, first)

    page.title = "How to Install the Editor"
    second = build_note(page, "Body.", config)
    new_path = write_note(config.vault, second, previous_path=old_path)

    assert not (config.vault / old_path).exists()
    assert (config.vault / new_path).exists()
    assert len(list(config.vault.rglob("*.md"))) == 1


def test_reparenting_moves_the_note_and_prunes_the_empty_folder(config, page):
    first = build_note(page, "Body.", config)
    old_path = write_note(config.vault, first)
    assert (config.vault / "IT Services").is_dir()

    page.ancestor_titles = ["Network"]
    second = build_note(page, "Body.", config)
    write_note(config.vault, second, previous_path=old_path)

    assert not (config.vault / "IT Services").exists()
    assert (config.vault / "Network" / "How to Install the Editor (Desktop).md").exists()


def test_archiving_moves_the_note_and_tags_it(config, page):
    path = write_note(config.vault, build_note(page, "Body.", config))
    destination = archive_note(config.vault, config, path)

    assert destination.startswith("_archive/")
    assert not (config.vault / path).exists()
    meta, _, _ = parse_note((config.vault / destination).read_text())
    assert "confluence/archived" in meta["tags"]


# --- state -------------------------------------------------------------------------


def listing_entry(page_id, version, title="T", parent=None):
    return {"id": page_id, "title": title, "version": {"number": version}, "parentId": parent}


def test_diff_splits_new_changed_unchanged_and_gone(tmp_path):
    state = SpaceState(space="DOCS", space_id="1")
    state_file = tmp_path / "DOCS.json"
    from confluence_sync.state import PageState

    state.pages["1"] = PageState(title="Kept", version=3, parent=None, path="Kept.md")
    state.pages["2"] = PageState(title="Bumped", version=1, parent=None, path="Bumped.md")
    state.pages["3"] = PageState(title="Gone", version=1, parent=None, path="Gone.md")
    state.save(state_file)

    reloaded = SpaceState.load(state_file, "DOCS", "1")
    delta = reloaded.diff([listing_entry("1", 3), listing_entry("2", 2), listing_entry("4", 1)])

    assert delta.new == ["4"]
    assert delta.changed == ["2"]
    assert delta.unchanged == ["1"]
    assert delta.deleted == ["3"]
    assert delta.to_fetch == ["4", "2"]


def test_state_survives_a_save_load_round_trip(tmp_path):
    from confluence_sync.state import PageState

    state = SpaceState(space="DOCS", space_id="100000001")
    state.pages["9"] = PageState(
        title="Page", version=4, parent="1", path="a/Page.md", note_type="runbook", labels=["vpn"]
    )
    state_file = tmp_path / "DOCS.json"
    state.save(state_file)

    reloaded = SpaceState.load(state_file, "DOCS", "100000001")
    assert reloaded.pages["9"].labels == ["vpn"]
    assert reloaded.pages["9"].note_type == "runbook"


def test_state_rebuilds_from_note_frontmatter(config, page):
    write_note(config.vault, build_note(page, "Body.", config))

    state = SpaceState(space="DOCS", space_id="100000001")
    found = state.rebuild_from_vault(config.vault)

    assert found == 1
    assert state.pages["100200300"].version == 12
    assert state.pages["100200300"].path.endswith("How to Install the Editor (Desktop).md")


# --- frontmatter -------------------------------------------------------------------


def test_dump_orders_known_keys_first_then_the_rest_alphabetically():
    text = dump_frontmatter({"zeta": 1, "tags": ["a"], "alpha": 2}, ["tags"])
    assert text.splitlines()[1] == "tags:"
    assert text.splitlines()[-2] == "zeta: 1"


def test_dump_quotes_only_what_yaml_would_misread():
    text = dump_frontmatter(
        {"url": "https://example.com/a:b", "link": "[[Project]]", "plain": "runbook", "empty": None},
        [],
    )
    assert "url: https://example.com/a:b" in text
    assert 'link: "[[Project]]"' in text
    assert "plain: runbook" in text
    assert "empty:" in text


def test_broken_frontmatter_does_not_lose_the_body():
    meta, body, _ = parse_note("---\nthis: is: not: yaml\n---\n\nBody survives.\n")
    assert meta == {}
    assert "Body survives." in body


def test_example_config_matches_the_loader(monkeypatch, tmp_path):
    # The documented schema must stay loadable, or the agent copies a shape that fails.
    # The vault is pinned here so the test never depends on the machine's own settings.
    from pathlib import Path

    monkeypatch.setenv("OBSIDIAN_VAULT_ROOT", str(tmp_path / "vaults"))
    config = SpaceConfig.load(Path(__file__).parent.parent / "config" / "EXAMPLE.yaml")
    assert [rule.name for rule in config.note_types][-1] == "reference"
    assert config.classify("How to reset LDAP", [], []) == "runbook"
    assert config.classify("Anything else", [], []) == "reference"
    assert config.classify("Server Inventory", [], []) == "inventory"
    assert config.derive_tags(["vpn", "draft"], ["Architecture"], "runbook")[:3] == [
        "confluence",
        "confluence/docs",
        "type/runbook",
    ]


def test_branch_title_with_slashes_stays_one_tag_level(config):
    config.tags.ancestor_prefix = "docs/"
    tags = config.derive_tags([], ["Tools / APIs / Services"], "reference")
    assert "docs/tools-apis-services" in tags


def test_hub_rule_matches_pages_with_children_only(config):
    from confluence_sync.config import NoteTypeRule

    config.note_types = [NoteTypeRule(name="hub", has_children=True), NoteTypeRule(name="leaf", fallback=True)]
    assert config.classify("Cloud & Servers", [], [], has_children=True) == "hub"
    assert config.classify("Cloud & Servers", [], [], has_children=False) == "leaf"


def test_title_keywords_add_subject_tags(config):
    config.tags.title_keywords = {r"\bGitlab\b": "tool/gitlab"}
    assert "tool/gitlab" in config.derive_tags([], [], "reference", "Gitlab monthly upgrade")
    assert "tool/gitlab" not in config.derive_tags([], [], "reference", "Something else")
