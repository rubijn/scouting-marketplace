"""Confluence Cloud REST v2 client.

Only the read endpoints the sync needs. Two things drive the shape of this module:

* **Listings must stay light.** `GET /spaces/{id}/pages` only returns page bodies when
  `body-format` is passed, so it is deliberately never passed there — the listing is the
  delta check (id + version number + parentId) and runs over every page on every sync.
  Bodies are fetched one at a time, and only for pages whose version actually moved.
* **Labels and attachments are the reason this exists at all.** The Atlassian MCP server
  exposes neither, and images in its output are unusable `blob:` URLs.
"""

from __future__ import annotations

import json
import os
import re
import stat
import sys
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx

from .config import config_home, lookup_setting, settings_files
from .log import get_logger, trace

logger = get_logger(__name__)

FORMER_CREDENTIALS_PATH = Path("~/.config/scouting-marketplace/confluence.json")  # one release


PROFILE_SHAPE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")


def credentials_path() -> Path:
    """`~/.config/ai/confluence/<profile>.json`: one secret file per service and profile.

    The profile is the setting `CONFLUENCE_PROFILE` (default `default`), so a machine that
    already keeps its Confluence credentials under another profile name reuses that file.
    """
    profile = lookup_setting("CONFLUENCE_PROFILE", None, None) or "default"
    if not PROFILE_SHAPE.match(profile):
        raise ConfluenceError(f"CONFLUENCE_PROFILE {profile!r} is not a valid profile name")
    return config_home() / "confluence" / f"{profile}.json"


def _secret_file() -> tuple[Path, dict[str, str]] | None:
    """The secret file and its values; the former file when the new one is absent. None: neither."""
    path = credentials_path()
    if not path.exists():
        former = FORMER_CREDENTIALS_PATH.expanduser()
        if not former.exists():
            return None
        print(f"deprecated: {FORMER_CREDENTIALS_PATH}, move its secrets to {path}", file=sys.stderr)
        path = former
    if path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise ConfluenceError(f"{path} is readable by other users; run: chmod 600 {path}")
    return path, _read_json_credentials(path)


# Confluence Cloud tolerates far more, but a documentation sync has no reason to push it.
MAX_RETRIES = 5
BACKOFF_BASE = 2.0

TRACE_FOR_URLS = 5  # show full cursors only at -vvv


class ConfluenceError(RuntimeError):
    """An API call failed in a way retrying will not fix."""


@dataclass(frozen=True)
class Credentials:
    email: str
    token: str

    @staticmethod
    def load() -> Credentials:
        """Environment first, then `~/.config/ai/confluence/default.json` (mode 600).

        The token is never written into a repository, a settings file or the vault: those are
        shared or synced to machines the token has no business on.
        """
        email = os.environ.get("CONFLUENCE_EMAIL")
        token = os.environ.get("CONFLUENCE_API_TOKEN")

        if not email or not token:
            found = _secret_file()
            if found:
                email = email or found[1].get("CONFLUENCE_EMAIL")
                token = token or found[1].get("CONFLUENCE_API_TOKEN")

        if not email or not token:
            raise ConfluenceError(
                "No Confluence credentials. Create an API token at "
                "https://id.atlassian.com/manage-profile/security/api-tokens then write, in your "
                "own editor, mode 600:\n"
                f"  {credentials_path()}\n"
                '    {"CONFLUENCE_EMAIL": "you@example.com", "CONFLUENCE_API_TOKEN": "..."}\n'
                "(or export CONFLUENCE_EMAIL / CONFLUENCE_API_TOKEN)"
            )
        return Credentials(email=email, token=token)


def default_base_url() -> str | None:
    """`CONFLUENCE_BASE_URL`: the environment, `./.env`, then the user settings files.

    The fallback when neither `--base-url` nor the space config names an instance. There is
    deliberately no built-in default: a sync must never reach an instance nobody named.
    The former credentials file carried this key too; it is read there for one release.
    """
    value = lookup_setting("CONFLUENCE_BASE_URL", None, None)
    if not value and not credentials_path().exists() and FORMER_CREDENTIALS_PATH.expanduser().exists():
        value = _read_json_credentials(FORMER_CREDENTIALS_PATH.expanduser()).get("CONFLUENCE_BASE_URL")
        if value:
            print(f"deprecated: {FORMER_CREDENTIALS_PATH}, move CONFLUENCE_BASE_URL to "
                  f"{settings_files()[0]}", file=sys.stderr)
    return value.rstrip("/") if value else None


def _read_json_credentials(path: Path) -> dict[str, str]:
    """String values of a flat JSON object. Never echoes the file on a parse error."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfluenceError(f"{path} is not valid JSON (line {exc.lineno}, column {exc.colno})") from None
    if not isinstance(data, dict):
        raise ConfluenceError(f"{path} must hold a JSON object")
    return {key: value.strip() for key, value in data.items() if isinstance(value, str)}


class ConfluenceClient:
    """Thin, synchronous, retrying client. One instance per run."""

    def __init__(self, base_url: str, credentials: Credentials | None = None, timeout: float = 60.0) -> None:
        self.base_url = base_url.rstrip("/")  # e.g. https://example.atlassian.net/wiki
        parts = urlsplit(self.base_url)
        self.site_url = f"{parts.scheme}://{parts.netloc}"
        self._user_cache: dict[str, str] = {}
        creds = credentials or Credentials.load()
        self._client = httpx.Client(
            auth=(creds.email, creds.token),
            timeout=timeout,
            headers={"Accept": "application/json"},
            follow_redirects=True,
        )

    def __enter__(self) -> ConfluenceClient:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    # --- transport -----------------------------------------------------------------

    def _request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        """Retry on 429 and 5xx, honouring Retry-After when the server sends it."""
        last_error: str = ""
        for attempt in range(MAX_RETRIES):
            logger.debug("%s %s", method, _redact(url))
            response = self._client.request(method, url, **kwargs)
            # Guarded, not just passed to trace(): log arguments are evaluated eagerly, so
            # an unguarded call would time and measure every response even when nothing is
            # listening — and `.elapsed` raises outright on a response that was not read.
            if logger.isEnabledFor(TRACE_FOR_URLS):
                trace(
                    logger,
                    "  → %s in %s, %s bytes%s",
                    response.status_code,
                    _elapsed(response),
                    len(response.content),
                    _rate_limit_note(response),
                )
            if response.status_code < 400:
                return response
            if response.status_code in (429, 500, 502, 503, 504):
                delay = _retry_after(response) or BACKOFF_BASE**attempt
                last_error = f"{response.status_code} {response.reason_phrase}"
                logger.warning(
                    "%s on %s — retry %d/%d in %.1fs", last_error, _redact(url), attempt + 1, MAX_RETRIES, delay
                )
                time.sleep(delay)
                continue
            raise ConfluenceError(f"{method} {url} -> {response.status_code} {response.text[:500]}")
        raise ConfluenceError(f"{method} {url} still failing after {MAX_RETRIES} attempts ({last_error})")

    def get(self, path: str, **params: Any) -> dict[str, Any]:
        url = path if path.startswith("http") else f"{self.base_url}{path}"
        clean = {k.replace("_", "-"): v for k, v in params.items() if v is not None}
        # `params or None`, never `params={}`: httpx REPLACES the URL's query string when
        # params is supplied, so an empty dict silently strips the pagination cursor off a
        # `_links.next` URL — and the same page is then fetched forever.
        return self._request("GET", url, params=clean or None).json()

    def paginate(self, path: str, **params: Any) -> Iterator[dict[str, Any]]:
        """Walk v2 cursor pagination. `_links.next` is site-relative, not endpoint-relative."""
        payload = self.get(path, **params)
        seen_cursors: set[str] = set()
        page = 1
        total = 0
        while True:
            batch = payload.get("results", [])
            total += len(batch)
            trace(logger, "  page %d: %d result(s), %d so far", page, len(batch), total)
            yield from batch

            next_link = (payload.get("_links") or {}).get("next")
            if not next_link:
                logger.debug("paginated %s: %d result(s) over %d page(s)", path, total, page)
                return
            if next_link in seen_cursors:
                # Defence in depth against the bug above ever coming back: a cursor that
                # does not advance would otherwise spin until the process is killed.
                raise ConfluenceError(
                    f"Pagination stalled on {path}: the API returned the same cursor twice "
                    f"after {total} result(s). Refusing to loop."
                )
            seen_cursors.add(next_link)
            page += 1
            payload = self.get(f"{self.site_url}{next_link}")

    # --- endpoints -----------------------------------------------------------------

    def get_space(self, key: str) -> dict[str, Any]:
        results = self.get("/api/v2/spaces", keys=key).get("results", [])
        if results:
            logger.info("space %s (%s), id %s", results[0]["key"], results[0]["name"], results[0]["id"])
            return results[0]

        # Space keys are case-sensitive in the `keys` filter, and they are not obviously
        # cased ("TeamDocs", "kb"). Falling back beats making the user guess.
        logger.debug("no exact match for %r, scanning all spaces case-insensitively", key)
        for space in self.paginate("/api/v2/spaces", limit=250):
            if space["key"].lower() == key.lower():
                logger.warning("space key %r matched %r — use the exact casing next time", key, space["key"])
                return space
        raise ConfluenceError(f"No space with key {key!r} is visible to these credentials.")

    def list_pages(self, space_id: str, status: str = "current") -> list[dict[str, Any]]:
        """Every page in the space, without bodies. This is the delta check."""
        return list(self.paginate(f"/api/v2/spaces/{space_id}/pages", limit=250, status=status))

    def get_page(self, page_id: str, body_format: str = "atlas_doc_format") -> dict[str, Any]:
        return self.get(f"/api/v2/pages/{page_id}", body_format=body_format)

    def get_labels(self, page_id: str) -> list[str]:
        return [label["name"] for label in self.paginate(f"/api/v2/pages/{page_id}/labels", limit=250)]

    def get_attachments(self, page_id: str) -> list[dict[str, Any]]:
        return list(self.paginate(f"/api/v2/pages/{page_id}/attachments", limit=250))

    def get_user_name(self, account_id: str | None) -> str:
        """Display name for an account id, memoised.

        v2 returns author ids only, and there is no v2 users endpoint — this is the one
        place the older v1 API is still needed. A failure here is cosmetic, so it degrades
        to an empty string rather than aborting a sync over an attribution line.
        """
        if not account_id:
            return ""
        if account_id not in self._user_cache:
            try:
                payload = self.get("/rest/api/user", accountId=account_id)
                self._user_cache[account_id] = payload.get("displayName", "")
            except ConfluenceError:
                self._user_cache[account_id] = ""
        return self._user_cache[account_id]

    def download(self, download_link: str, destination: Path) -> None:
        """`downloadLink` is relative to the `/wiki` base, not the site root."""
        url = download_link if download_link.startswith("http") else f"{self.base_url}{download_link}"
        destination.parent.mkdir(parents=True, exist_ok=True)
        response = self._request("GET", url, headers={"Accept": "*/*"})
        destination.write_bytes(response.content)


def _redact(url: str) -> str:
    """Cursors are long and opaque; keep the line readable unless someone wants the cursor."""
    if logger.isEnabledFor(TRACE_FOR_URLS) or "cursor=" not in url:
        return url
    head, _, _ = url.partition("cursor=")
    return f"{head}cursor=…"


def _elapsed(response: httpx.Response) -> str:
    try:
        return f"{response.elapsed.total_seconds() * 1000:.0f} ms"
    except RuntimeError:  # a streamed response that was never read
        return "unknown time"


def _rate_limit_note(response: httpx.Response) -> str:
    remaining = response.headers.get("X-RateLimit-Remaining")
    return f", {remaining} requests left in window" if remaining else ""


def _retry_after(response: httpx.Response) -> float | None:
    raw = response.headers.get("Retry-After")
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def body_text(page: dict[str, Any], body_format: str) -> str | None:
    """Pull the body payload out of a v2 page response.

    v2 keys the body by format, e.g. `{"body": {"atlas_doc_format": {"value": "...json..."}}}`.
    Returns None when the page has no body in that format at all — which is the signal to
    fall back to the rendered-HTML path.
    """
    body = (page.get("body") or {}).get(body_format) or {}
    value = body.get("value")
    return value if value else None
