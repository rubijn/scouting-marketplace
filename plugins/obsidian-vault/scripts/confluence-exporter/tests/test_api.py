"""Transport-level behaviour: pagination, retries, credential loading.

Everything here runs against an httpx MockTransport — no network, no token.
"""

from __future__ import annotations

import httpx
import pytest

from confluence_sync.api import ConfluenceClient, ConfluenceError, Credentials, body_text

BASE = "https://example.atlassian.net/wiki"


def client_with(handler) -> ConfluenceClient:
    client = ConfluenceClient(BASE, credentials=Credentials(email="a@b.c", token="tok"))
    client._client = httpx.Client(transport=httpx.MockTransport(handler), auth=("a@b.c", "tok"))
    return client


def test_pagination_follows_the_cursor_instead_of_refetching_page_one():
    # The regression this exists for: passing params={} to httpx REPLACES the URL query,
    # which stripped the cursor and made every listing loop forever on spaces over 250
    # pages. a small space never paginated, so it went unnoticed until a large one hung.
    seen_cursors = []

    def handler(request: httpx.Request) -> httpx.Response:
        cursor = request.url.params.get("cursor")
        seen_cursors.append(cursor)
        if cursor is None:
            return httpx.Response(
                200,
                json={"results": [{"id": "1"}], "_links": {"next": "/wiki/api/v2/spaces/9/pages?cursor=AAA"}},
            )
        if cursor == "AAA":
            return httpx.Response(
                200,
                json={"results": [{"id": "2"}], "_links": {"next": "/wiki/api/v2/spaces/9/pages?cursor=BBB"}},
            )
        return httpx.Response(200, json={"results": [{"id": "3"}], "_links": {}})

    with client_with(handler) as client:
        results = list(client.paginate("/api/v2/spaces/9/pages", limit=250))

    assert [row["id"] for row in results] == ["1", "2", "3"]
    assert seen_cursors == [None, "AAA", "BBB"]


def test_pagination_refuses_to_loop_on_a_repeated_cursor():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"results": [{"id": "1"}], "_links": {"next": "/wiki/x?cursor=SAME"}})

    with client_with(handler) as client:
        with pytest.raises(ConfluenceError, match="Pagination stalled"):
            list(client.paginate("/api/v2/x"))


def test_underscored_kwargs_become_hyphenated_query_params():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(request.url.params)
        return httpx.Response(200, json={})

    with client_with(handler) as client:
        client.get("/api/v2/pages/1", body_format="atlas_doc_format", missing=None)

    assert captured == {"body-format": "atlas_doc_format"}


def test_a_429_is_retried_and_then_succeeds(monkeypatch):
    monkeypatch.setattr("confluence_sync.api.time.sleep", lambda _: None)
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, headers={"Retry-After": "0"}, json={})
        return httpx.Response(200, json={"ok": True})

    with client_with(handler) as client:
        assert client.get("/api/v2/spaces")["ok"] is True
    assert calls["n"] == 2


def test_a_404_fails_immediately_without_retrying():
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(404, text="nope")

    with client_with(handler) as client:
        with pytest.raises(ConfluenceError):
            client.get("/api/v2/spaces/missing")
    assert calls["n"] == 1


def test_space_lookup_falls_back_to_case_insensitive_matching():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("keys"):
            return httpx.Response(200, json={"results": []})
        return httpx.Response(200, json={"results": [{"key": "TeamDocs", "name": "Teamdocs", "id": "2228285"}]})

    with client_with(handler) as client:
        assert client.get_space("teamdocs")["key"] == "TeamDocs"


def test_unknown_space_is_an_error_not_an_empty_sync():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"results": []})

    with client_with(handler) as client:
        with pytest.raises(ConfluenceError, match="No space with key"):
            client.get_space("NOPE")


def test_body_text_returns_none_when_the_format_is_absent():
    page = {"body": {"view": {"value": "<p>hi</p>"}}}
    assert body_text(page, "atlas_doc_format") is None
    assert body_text(page, "view") == "<p>hi</p>"


def _no_files(monkeypatch, tmp_path):
    """An empty home and config home: no settings, no secret, no former file."""
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("AI_CONFIG_HOME", str(tmp_path / "ai"))
    monkeypatch.chdir(tmp_path)


def _secret_path(monkeypatch, tmp_path):
    _no_files(monkeypatch, tmp_path)
    path = tmp_path / "ai" / "confluence" / "default.json"
    path.parent.mkdir(parents=True)
    return path


def test_missing_credentials_explain_how_to_create_a_token(monkeypatch, tmp_path):
    monkeypatch.delenv("CONFLUENCE_EMAIL", raising=False)
    monkeypatch.delenv("CONFLUENCE_API_TOKEN", raising=False)
    _no_files(monkeypatch, tmp_path)
    with pytest.raises(ConfluenceError, match="id.atlassian.com"):
        Credentials.load()


def test_credentials_load_from_the_json_file(monkeypatch, tmp_path):
    monkeypatch.delenv("CONFLUENCE_EMAIL", raising=False)
    monkeypatch.delenv("CONFLUENCE_API_TOKEN", raising=False)
    path = _secret_path(monkeypatch, tmp_path)
    path.write_text(
        '{"CONFLUENCE_SITE": "https://example.atlassian.net", "CONFLUENCE_EMAIL": "me@example.com",'
        ' "CONFLUENCE_API_TOKEN": "secret", "CONFLUENCE_CLOUD_ID": "abc"}'
    )
    path.chmod(0o600)

    creds = Credentials.load()
    assert creds.email == "me@example.com"
    assert creds.token == "secret"


def test_environment_overrides_the_json_file(monkeypatch, tmp_path):
    monkeypatch.setenv("CONFLUENCE_EMAIL", "env@example.com")
    monkeypatch.delenv("CONFLUENCE_API_TOKEN", raising=False)
    path = _secret_path(monkeypatch, tmp_path)
    path.write_text('{"CONFLUENCE_EMAIL": "file@example.com", "CONFLUENCE_API_TOKEN": "secret"}')
    path.chmod(0o600)

    creds = Credentials.load()
    assert creds.email == "env@example.com"
    assert creds.token == "secret"


def test_malformed_json_names_the_file_without_echoing_it(monkeypatch, tmp_path):
    monkeypatch.delenv("CONFLUENCE_EMAIL", raising=False)
    monkeypatch.delenv("CONFLUENCE_API_TOKEN", raising=False)
    path = _secret_path(monkeypatch, tmp_path)
    path.write_text('{"CONFLUENCE_API_TOKEN": "secret",}')
    path.chmod(0o600)

    with pytest.raises(ConfluenceError, match="not valid JSON") as excinfo:
        Credentials.load()
    assert "secret" not in str(excinfo.value)


def test_base_url_has_no_builtin_default(monkeypatch, tmp_path):
    """A sync must never reach an instance nobody named."""
    from confluence_sync.__main__ import main

    monkeypatch.delenv("CONFLUENCE_BASE_URL", raising=False)
    _no_files(monkeypatch, tmp_path)
    assert main(["--project-dir", str(tmp_path), "status", "DOCS"]) == 2


def test_base_url_comes_from_the_space_config_then_the_environment(monkeypatch, tmp_path):
    import argparse

    from confluence_sync.__main__ import resolve_base_url

    _no_files(monkeypatch, tmp_path)
    monkeypatch.setenv("CONFLUENCE_BASE_URL", "https://env.example.atlassian.net/wiki/")
    args = argparse.Namespace(base_url=None, project_dir=tmp_path, space="DOCS")
    assert resolve_base_url(args) == "https://env.example.atlassian.net/wiki"

    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "DOCS.yaml").write_text("base_url: https://cfg.example.atlassian.net/wiki\n")
    assert resolve_base_url(args) == "https://cfg.example.atlassian.net/wiki"

    args.base_url = "https://flag.example.atlassian.net/wiki"
    assert resolve_base_url(args) == "https://flag.example.atlassian.net/wiki"


def test_base_url_falls_back_to_the_settings_file(monkeypatch, tmp_path):
    from confluence_sync.api import default_base_url

    monkeypatch.delenv("CONFLUENCE_BASE_URL", raising=False)
    _no_files(monkeypatch, tmp_path)
    path = tmp_path / "ai" / "scouting" / "obsidian-vault" / "config.json"
    path.parent.mkdir(parents=True)
    path.write_text('{"CONFLUENCE_BASE_URL": "https://file.example.atlassian.net/wiki"}')
    assert default_base_url() == "https://file.example.atlassian.net/wiki"


def test_secret_file_readable_by_others_is_refused(monkeypatch, tmp_path):
    monkeypatch.delenv("CONFLUENCE_EMAIL", raising=False)
    monkeypatch.delenv("CONFLUENCE_API_TOKEN", raising=False)
    path = _secret_path(monkeypatch, tmp_path)
    path.write_text('{"CONFLUENCE_EMAIL": "me@example.com", "CONFLUENCE_API_TOKEN": "t0k-value"}')
    path.chmod(0o644)
    with pytest.raises(ConfluenceError, match="chmod 600") as excinfo:
        Credentials.load()
    assert "t0k-value" not in str(excinfo.value)


def test_former_files_are_read_for_one_release(monkeypatch, tmp_path, capsys):
    from confluence_sync.api import default_base_url

    for key in ("CONFLUENCE_EMAIL", "CONFLUENCE_API_TOKEN", "CONFLUENCE_BASE_URL"):
        monkeypatch.delenv(key, raising=False)
    _no_files(monkeypatch, tmp_path)
    former = tmp_path / "home" / ".config" / "scouting-marketplace" / "confluence.json"
    former.parent.mkdir(parents=True)
    former.write_text(
        '{"CONFLUENCE_EMAIL": "me@example.com", "CONFLUENCE_API_TOKEN": "t0k-value",'
        ' "CONFLUENCE_BASE_URL": "https://old.example.atlassian.net/wiki"}'
    )
    former.chmod(0o600)
    assert Credentials.load().email == "me@example.com"
    assert default_base_url() == "https://old.example.atlassian.net/wiki"
    err = capsys.readouterr().err
    assert "deprecated" in err and "t0k-value" not in err


def test_the_profile_setting_names_the_secret_file(monkeypatch, tmp_path):
    for key in ("CONFLUENCE_EMAIL", "CONFLUENCE_API_TOKEN"):
        monkeypatch.delenv(key, raising=False)
    _no_files(monkeypatch, tmp_path)
    monkeypatch.setenv("CONFLUENCE_PROFILE", "documentation")
    path = tmp_path / "ai" / "confluence" / "documentation.json"
    path.parent.mkdir(parents=True)
    path.write_text('{"CONFLUENCE_EMAIL": "doc@example.com", "CONFLUENCE_API_TOKEN": "t0k-value"}')
    path.chmod(0o600)
    assert Credentials.load().email == "doc@example.com"

    monkeypatch.setenv("CONFLUENCE_PROFILE", "../escape")
    with pytest.raises(ConfluenceError, match="not a valid profile name"):
        Credentials.load()
