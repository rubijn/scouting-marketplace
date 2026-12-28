"""What every skill of this plugin shares: the settings of the channel, its connections, one HTTP call.

The settings are the `channel` section of `.scouting/site.json` (references/channel-settings.md).
A key comes from ai_config.secrets() only, and is never printed. Python stdlib only.
"""
from __future__ import annotations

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
CONNECTION = re.compile(r"^[a-z0-9][a-z0-9._-]*/[a-z0-9][a-z0-9._-]*$")


class Stop(Exception):
    """The settings do not allow the work: say it and stop, never guess."""


class Unavailable(Exception):
    """One source cannot be read or reached. The message holds no key."""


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
            raise Stop(f"channel.published: no file {self.data['published']}") from None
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


def _reason(body: bytes) -> str:
    """What the service says of its error: `error` is a text or an object, depending on the service."""
    try:
        data = json.loads(body)
    except ValueError:
        return ""
    if not isinstance(data, dict):
        return ""
    error = data.get("error")
    if isinstance(error, dict):
        return " ".join(str(error[k]) for k in ("code", "message") if error.get(k))
    return " ".join(str(x) for x in (error, data.get("error_description")) if x)


def call(what: str, url: str, *, params: dict | None = None, token: str | None = None,
         form: dict | None = None, tries: int = 4) -> dict:
    """One call that answers JSON: a read, or a POST when `form` is given. Waits and retries on 429."""
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    headers = {"User-Agent": "channel-plugin", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"  # never in the address
    body = urllib.parse.urlencode(form).encode() if form is not None else None
    for attempt in range(1, tries + 1):
        try:
            with _opener.open(urllib.request.Request(url, data=body, headers=headers), timeout=30) as answer:
                return json.load(answer)
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt < tries:
                wait = exc.headers.get("Retry-After") or ""
                time.sleep(min(int(wait) if wait.isdigit() else 2, 60))
                continue
            raise Unavailable(f"{what}: HTTP {exc.code} {_reason(exc.read())}".strip()) from None
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise Unavailable(f"{what}: {getattr(exc, 'reason', None) or type(exc).__name__}") from None
        except ValueError:
            raise Unavailable(f"{what}: the answer is not JSON") from None
    raise AssertionError("unreachable")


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
