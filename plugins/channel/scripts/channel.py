"""What every skill of this plugin shares: the settings of the channel, its connections, one HTTP call.

The settings are the `channel` section of `.scouting/site.json` (references/channel-settings.md).
A key comes from ai_config.secrets() only, and is never printed. Python stdlib only.
"""
from __future__ import annotations

import http.client
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import ai_config

NETWORKS = ("tiktok", "instagram", "youtube")
USES = ("publish", "stats")
VARIABLES = {
    "zernio": ("ZERNIO_API_KEY",),
    "meta": ("META_ACCESS_TOKEN",),
    "youtube": ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"),
}
ZERNIO = "https://api.zernio.com/v2"
GRAPH = "https://graph.facebook.com/v27.0"
YOUTUBE = "https://www.googleapis.com/youtube/v3"
CONNECTION = re.compile(r"^[a-z0-9][a-z0-9._-]*/[a-z0-9][a-z0-9._-]*$")


class Stop(Exception):
    """The settings do not allow the work: say it and stop, never guess."""


class Unavailable(Exception):
    """One source cannot be read or reached. The message holds no key.

    `refused` is true when the service answered that it did not do the work: a write that was refused may be
    sent again. Otherwise (a cut, a time-out, an error of the service) it may have been done.
    """

    def __init__(self, message: str, refused: bool = False, data: dict | None = None):
        super().__init__(message)
        self.refused, self.data = refused, data or {}


# --- settings ---------------------------------------------------------------------------------

class Channel:
    def __init__(self, root: Path, data: dict):
        self.root = root
        section = data.get("channel")
        if not isinstance(section, dict):
            raise Stop(f"{root}/.scouting/site.json has no `channel` section")
        self.data = section
        self.name = section.get("name") or root.name
        accounts = section.get("accounts")
        if not isinstance(accounts, dict) or not accounts:
            raise Stop("channel.accounts is missing: one connection per network")
        unknown = [n for n in accounts if n not in NETWORKS]
        if unknown:
            raise Stop(f"channel.accounts: unknown network {', '.join(unknown)} (known: {', '.join(NETWORKS)})")
        self.accounts = accounts
        self.networks = [n for n in NETWORKS if n in accounts]
        for network in self.networks:
            for use in USES:
                self.connection(network, use)

    def connection(self, network: str, use: str) -> tuple[str, str] | None:
        """(service, profile) for one network and one use, None when the channel does not have it."""
        value = self.accounts[network]
        if isinstance(value, dict):
            value = value.get(use)
            if value is None:
                return None
        if not isinstance(value, str) or not CONNECTION.match(value):
            raise Stop(f"channel.accounts.{network}: expected \"service/name\", or "
                       f"{{\"publish\": \"service/name\", \"stats\": \"service/name\"}}")
        service, profile = value.split("/")
        return service, profile

    def handle(self, network: str) -> str | None:
        """The account name on the network, needed only when a connection reaches several."""
        name = (self.data.get("handles") or {}).get(network)
        return name.lstrip("@") if isinstance(name, str) and name else None

    def path(self, key: str) -> Path:
        value = self.data.get(key)
        if not isinstance(value, str) or not value:
            raise Stop(f"channel.{key} is missing in .scouting/site.json")
        path = (self.root / value).resolve()
        if not path.is_relative_to(self.root.resolve()):
            raise Stop(f"channel.{key} leaves the repository: {value}")
        return path

    def published(self) -> dict[str, dict[str, str]]:
        """{network: {slug: address}}: the videos of the channel, as `channel.published` lists them."""
        path = self.path("published")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise Stop(f"channel.published: no file {self.data['published']}. A new channel, nothing published yet: create it "
                       "with {} in it. Otherwise the path is wrong or this checkout is behind: fix that first, this list is "
                       "what prevents a second publication") from None
        except ValueError as exc:
            raise Stop(f"{self.data['published']} is not JSON: {exc}") from None
        if not isinstance(data, dict) or not all(isinstance(data.get(n, {}), dict) for n in NETWORKS):
            raise Stop(f"{self.data['published']}: expected {{\"tiktok\": {{\"my-video\": \"https://…\"}}, …}}")
        return {n: data.get(n, {}) for n in NETWORKS}


def load(start: Path | None = None) -> Channel:
    """The channel of the current directory or of the nearest parent with a site contract."""
    here = (start or Path.cwd()).resolve()
    for folder in (here, *here.parents):
        contract = folder / ".scouting" / "site.json"
        if contract.is_file():
            try:
                data = json.loads(contract.read_text(encoding="utf-8"))
            except ValueError as exc:
                raise Stop(f"{contract} is not JSON: {exc}") from None
            return Channel(folder, data if isinstance(data, dict) else {})
    raise Stop(f"no .scouting/site.json in {here} or above")


# --- keys -------------------------------------------------------------------------------------

_keys: dict[tuple[str, str], ai_config.Secrets] = {}
_keys_lock = threading.Lock()


def keys(service: str, profile: str) -> ai_config.Secrets:
    """The keys of one connection, read once per run."""
    with _keys_lock:
        if (service, profile) not in _keys:
            try:
                _keys[service, profile] = ai_config.secrets(service, profile, required=VARIABLES[service], create=False)
            except (ai_config.ActionNeeded, ai_config.ConfigError) as exc:
                # the message may end in a record that is committed: no home folder in it
                raise Unavailable(str(exc).replace(str(Path.home()), "~")) from None
        return _keys[service, profile]


# --- HTTP -------------------------------------------------------------------------------------

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # a key never follows a redirection
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def _answer(body: bytes) -> dict:
    try:
        data = json.loads(body)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _reason(data: dict) -> str:
    """What the service says of its error: `error` is a text or an object, depending on the service."""
    error = data.get("error") or data.get("debug_info")  # `debug_info`: the upload server of Meta
    if isinstance(error, dict):
        return " ".join(str(error[k]) for k in ("code", "type", "message") if error.get(k) and (k != "type" or "code" not in error))
    return " ".join(str(x) for x in (error, data.get("error_description")) if x)


def _excerpt(body: bytes) -> str:
    """The start of an answer that has no known form: without it, nobody can tell why the service refused."""
    text = " ".join(re.sub(r"<[^>]*>", " ", body.decode("utf-8", "replace")).split())
    text = re.sub(r"[\w-]{60,}", "[…]", text)  # as long as a key: never shown
    return f"(unknown answer: {text[:300]})" if text else "(no reason given)"


def exchange(what: str, url: str, *, params: dict | None = None, headers: dict | None = None, body=None,
             method: str | None = None, tries: int = 4, timeout: int = 30) -> tuple[bytes, dict]:
    """One HTTP exchange: the body and the headers of the answer. Waits and retries on 429 only.

    `body` is bytes, or an open file with its Content-Length in `headers`.
    """
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    headers = {"User-Agent": "channel-plugin", "Accept": "application/json", **(headers or {})}
    for attempt in range(1, tries + 1):
        try:
            with _opener.open(urllib.request.Request(url, data=body, headers=headers, method=method), timeout=timeout) as answer:
                return answer.read(), {k.lower(): v for k, v in answer.headers.items()}
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt < tries:
                wait = exc.headers.get("Retry-After") or ""
                time.sleep(min(int(wait) if wait.isdigit() else 2, 60))
                continue
            said = exc.read()
            data = _answer(said)
            raise Unavailable(f"{what}: HTTP {exc.code} {_reason(data) or _excerpt(said)}",
                              refused=400 <= exc.code < 500 and exc.code != 408, data=data) from None
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as exc:
            raise Unavailable(f"{what}: {getattr(exc, 'reason', None) or type(exc).__name__}") from None
    raise AssertionError("unreachable")


def call(what: str, url: str, *, params: dict | None = None, token: str | None = None, form: dict | None = None,
         data: dict | None = None, headers: dict | None = None, tries: int = 4) -> dict:
    """One call that answers JSON: a read, or a POST when `form` (fields) or `data` (JSON) is given."""
    headers = dict(headers or {})
    if token:
        headers["Authorization"] = f"Bearer {token}"  # never in the address
    body = None
    if form is not None:
        body = urllib.parse.urlencode(form).encode()
    elif data is not None:
        body, headers["Content-Type"] = json.dumps(data).encode(), "application/json"
    raw, _ = exchange(what, url, params=params, headers=headers, body=body, tries=tries)
    try:
        return json.loads(raw)
    except ValueError:
        raise Unavailable(f"{what}: the answer is not JSON") from None


def youtube_token(keys) -> str:
    """An access to YouTube for one hour."""
    answer = call("YouTube access", "https://oauth2.googleapis.com/token", form={
        "client_id": keys["YOUTUBE_CLIENT_ID"], "client_secret": keys["YOUTUBE_CLIENT_SECRET"],
        "refresh_token": keys["YOUTUBE_REFRESH_TOKEN"], "grant_type": "refresh_token"})
    if not answer.get("access_token"):
        raise Unavailable("YouTube access: Google gave no token")
    return answer["access_token"]


def choose(rows: list[dict], wanted: str | None, network: str) -> dict:
    """The account of the channel among those a connection reaches."""
    if wanted:
        rows = [r for r in rows if (r.get("username") or "").lower() == wanted.lower()]
        if not rows:
            raise Unavailable(f"the connection does not reach the {network} account {wanted}")
    if not rows:
        raise Unavailable(f"the connection reaches no {network} account")
    if len(rows) > 1:
        names = ", ".join(str(r.get("username")) for r in rows)
        raise Unavailable(f"the connection reaches several {network} accounts ({names}): "
                          f"name one in channel.handles.{network}")
    return rows[0]


def zernio_rows(key: str, path: str, **params) -> list[dict]:
    """Every row of a list of Zernio. A page may be empty and not be the last one."""
    rows, cursor = [], None
    while True:
        page = call(f"Zernio {path}", ZERNIO + path, token=key,
                    params={**params, "limit": 100, **({"cursor": cursor} if cursor else {})})
        rows += page.get("data") or []
        paging = page.get("pagination") or {}
        cursor = paging.get("nextCursor") if paging.get("hasMore") else None
        if not cursor:
            return rows


# --- addresses --------------------------------------------------------------------------------

_POST_ID = re.compile(r"tiktok\.com/.*/video/(\d+)|instagram\.com/(?:[\w.]+/)?(?:reels?|p)/([\w-]+)"
                      r"|[?&]v=([\w-]+)|youtu\.be/([\w-]+)|youtube\.com/shorts/([\w-]+)")


def post_id(address: str | None) -> str | None:
    """The id the network gives a post, read from its address."""
    found = _POST_ID.search(address or "")
    return next(filter(None, found.groups()), None) if found else None


def tool_post_id(value: str | None) -> str | None:
    """« 2026-01-31 post abc123 »: the id of the publishing tool, kept when the network gave no address."""
    found = re.search(r"\bpost (\w+)$", value or "")
    return found.group(1) if found else None


def bare(address: str | None) -> str:
    """An address without its tracking parameters nor its final slash."""
    address = address or ""
    return address.split("&")[0] if "youtube.com/watch" in address else address.split("?")[0].rstrip("/")
