#!/usr/bin/env python3
"""Publish one video of the channel on TikTok, Instagram and YouTube, once.

    publish.py SLUG [options]                  dry run: checks everything, prints what would go out and a code
    publish.py SLUG [options] --confirm CODE   sends it: the code is the one of this exact video, text and settings
    publish.py --settle [SLUG]                 follows what was sent, writes the addresses; never sends anything

    --networks tiktok instagram youtube   default: every network of the channel where the video is not yet
    --video FILE        default: channel.video
    --at 2026-01-31T19:00       local time of the channel (channel.timezone); default: now
    --cover MS          the picture of the film used as cover, TikTok and Instagram
    --thumbnail FILE    JPEG or PNG, 2 MB at most, YouTube
    --via instagram=zernio/my-channel     another connection than channel.accounts, for this time
    --root DIR          the repository of the channel (default: the current directory or a parent)

Settings: the `channel` section of .scouting/site.json (references/channel-settings.md).

Never twice: `channel.published` holds what is online, and under `pending` what was sent and not yet seen
online, written before the step that may publish. A network that is there is never sent again. What is pending
is only followed: its address is written once the video is online, and the entry is removed only when the
network says that nothing was published.

Exit codes: 0 done, 1 something to fix before sending, 2 at least one network failed or is still unknown.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import time
import uuid
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import channel as ch  # noqa: E402

YOUTUBE_UPLOAD = "https://www.googleapis.com/upload/youtube/v3"
META_UPLOAD = "https://rupload.facebook.com/ig-api-upload/v27.0"
KINDS = {".mp4": "video/mp4", ".mov": "video/quicktime", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}
EVERY, TURNS = 10, 30          # seconds between two looks at a network, and how many
UNKNOWN = dt.timedelta(minutes=15)  # how long a send with no answer may still show up


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def stamp(t: dt.datetime) -> str:
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def moment(text: str) -> dt.datetime:
    """A time as the networks write it: « …Z », « …+0000 », with or without milliseconds."""
    return dt.datetime.fromisoformat(re.sub(r"\+0000$", "+00:00", text.replace("Z", "+00:00")))


def digest(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fingerprint(text: str) -> str:
    """A caption, whatever the network does with its spaces."""
    return hashlib.sha256("".join(text.split()).encode()).hexdigest()[:16]


# --- the log ----------------------------------------------------------------------------------

class Log:
    """`channel.published`: {network: {slug: address}}, and pending: {slug: {network: what was sent}}."""

    def __init__(self, channel: ch.Channel):
        self.path = channel.path("published")
        channel.published()  # says what is wrong with the file, if anything
        self.data = json.loads(self.path.read_text(encoding="utf-8"))
        self.write = True

    def address(self, network: str, slug: str) -> str | None:
        return self.data.get(network, {}).get(slug)

    def pending(self, slug: str) -> dict:
        return self.data.get("pending", {}).get(slug, {})

    def sent(self, network: str, slug: str, **entry) -> None:
        self.data.setdefault("pending", {}).setdefault(slug, {}).setdefault(network, {}).update(entry)
        self.save()

    def close(self, network: str, slug: str, address: str | None = None) -> None:
        """Online at `address`; without one, nothing was published and the network may be tried again."""
        if address:
            self.data.setdefault(network, {})[slug] = address
        waiting = self.data.get("pending", {})
        waiting.get(slug, {}).pop(network, None)
        if not waiting.get(slug):
            waiting.pop(slug, None)
        if not waiting:
            self.data.pop("pending", None)
        self.save()

    def save(self) -> None:
        if not self.write:
            return
        draft = self.path.with_name(self.path.name + ".tmp")
        with draft.open("w", encoding="utf-8") as f:
            f.write(json.dumps(self.data, ensure_ascii=False, indent=2) + "\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(draft, self.path)

    @contextlib.contextmanager
    def locked(self):
        """One run at a time on this log."""
        folder = os.open(self.path.parent, os.O_RDONLY)
        try:
            try:
                fcntl.flock(folder, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                raise ch.Stop("another run is using this list, wait for its end") from None
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
            yield
        finally:
            os.close(folder)


def known_elsewhere(channel: ch.Channel, slug: str, networks: list[str]) -> dict[str, str]:
    """Networks that another checkout of the repository, or its main branch, already holds for this video."""
    def git(*args):
        try:
            done = subprocess.run(["git", "-C", str(channel.root), *args], capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.SubprocessError):
            return ""
        return done.stdout if done.returncode == 0 else ""

    top = git("rev-parse", "--show-toplevel").strip()
    if not top:
        return {}
    path = channel.path("published")
    relative = path.relative_to(Path(top).resolve())
    places = {b: git("show", f"{b}:{relative.as_posix()}") for b in ("origin/HEAD", "origin/main")}
    for line in git("worktree", "list", "--porcelain").splitlines():
        other = Path(line.removeprefix("worktree ")) / relative if line.startswith("worktree ") else None
        if other and other.resolve() != path and other.is_file():
            places[str(other.parent)] = other.read_text(encoding="utf-8", errors="replace")
    found = {}
    for place, text in places.items():
        try:
            data = json.loads(text)
        except ValueError:
            continue
        for n in networks:
            if data.get(n, {}).get(slug) or n in data.get("pending", {}).get(slug, {}):
                found.setdefault(n, place)
    return found


# --- what goes out ----------------------------------------------------------------------------

HEADINGS = {"tiktok": "TikTok", "instagram": "Instagram", "youtube": "YouTube"}


def section(md: str, heading: str) -> str | None:
    found = re.search(rf"^## (?:{heading})\b[^\n]*\n(.*?)(?=^## |\Z)", md, re.S | re.M | re.I)
    return found.group(1) if found and "```text\n" in found.group(1) else None


def texts(md: str, networks: list[str]) -> dict[str, dict]:
    """{network: {text, title}}: the ```text block under the heading of the network, else under « ## Caption »."""
    out = {}
    for n in networks:
        own = section(md, HEADINGS[n])
        part = own or section(md, "Caption|Légende")
        block = part and re.search(r"```text\n(.*?)\n```", part, re.S)
        if not block or not block.group(1).strip():
            raise ch.Stop(f"no ```text block under « ## {HEADINGS[n]} » nor « ## Caption » in the publication file")
        out[n] = {"text": block.group(1).strip()}
        if n == "youtube":
            title = re.search(r"^(?:Title|Titre) ?: `(.+)`", part, re.M)
            if not title and not own:  # one caption for all: the title of the page is the one of the video
                title = re.search(r"^# (?:Short video: |Vidéo courte : )?(.+)$", md, re.M)
            if not title:
                raise ch.Stop("YouTube needs a line « Title: `…` » above its text")
            out[n]["title"] = title.group(1).strip()
    return out


def too_long(network: str, text: str, title: str | None) -> list[str]:
    tags = len(re.findall(r"#\w", text))
    if network == "youtube":
        return [m for bad, m in ((len(title) > 100, f"the title has {len(title)} characters, 100 at most"),
                                 (len(text.encode()) > 5000, "the description is over 5000 bytes"),
                                 (re.search("[<>]", title + text), "YouTube refuses < and >")) if bad]
    size = len(text.encode("utf-16-le")) // 2
    # Instagram: 5 hashtags since December 2025 (help.instagram.com/351460621611097); its page for developers still says 30
    return [m for bad, m in ((size > 2200, f"the text has {size} characters, 2200 at most"),
                             (network == "instagram" and tags > 5, f"{tags} hashtags, 5 at most")) if bad]


def the_video(channel: ch.Channel, slug: str, given: Path | None) -> Path:
    if given:
        file = given.expanduser().resolve()
        if not file.is_file():
            raise ch.Stop(f"no video {given}")
    else:
        pattern = channel.data.get("video")
        if not isinstance(pattern, str):
            raise ch.Stop("give the video with --video, or set channel.video")
        files = sorted(channel.root.glob(pattern.replace("{slug}", slug)))
        if len(files) != 1:
            raise ch.Stop(f"expected one video for {pattern.replace('{slug}', slug)}, found {len(files)}")
        file = files[0]
    if file.suffix.lower() not in (".mp4", ".mov"):
        raise ch.Stop(f"{file.name}: a video is a .mp4 or a .mov")
    return file


def check_master(video: Path, sha: str) -> None:
    """A video made from a storyboard goes out only as the validated master (plugin vertical-video)."""
    if not (video.parent / "storyboard.json").is_file():
        return
    master = video.parent / "master.json"
    if not master.is_file():
        raise ch.Stop(f"{video.parent.name} has a storyboard and no master.json: the video is not validated")
    data = json.loads(master.read_text(encoding="utf-8"))
    if data.get("mp4") != video.name or data.get("mp4_sha256") != sha:
        raise ch.Stop(f"{video.name} is not the validated master of master.json")


class Send:
    """One video for one network: everything a publisher needs."""

    def __init__(self, channel, slug, network, service, profile, text, title, video, at, cover, thumbnail):
        self.slug, self.network, self.service, self.profile = slug, network, service, profile
        self.text, self.title, self.video, self.at = text, title, video, at
        self.cover = cover if network != "youtube" else None
        self.thumbnail = thumbnail if network == "youtube" else None
        self.ai, self.language = channel.data["ai_label"], channel.data.get("language")
        self.handle, self.youtube = channel.handle(network), channel.data.get("youtube") or {}
        self.account: dict = {}  # filled by check()
        self.remarks: list[str] = []

    @property
    def keys(self):  # read when a network is checked: a missing key must not hide what else is wrong
        return ch.keys(self.service, self.profile)

    def plan(self) -> dict:
        """What the owner approves. Any change here changes the code."""
        return {"account": self.account["name"], "account_id": self.account["id"], "connection": f"{self.service}/{self.profile}",
                "text": self.text, "title": self.title, "when": stamp(self.at) if self.at else "now", "cover_ms": self.cover,
                "thumbnail": self.thumbnail and digest(self.thumbnail), "ai_label": self.ai,
                **({"made_for_kids": self.youtube["made_for_kids"], "category": self.youtube["category"]} if self.network == "youtube" else {})}


# --- publishers: check() reads, send() publishes, follow() reads what became of it -------------------
# follow() answers ("online", address), ("waiting", why) or ("nothing", why): in the last case only, the
# network may be tried again.

class Zernio:
    networks = ("tiktok", "instagram", "youtube")
    schedules = True
    uploads: dict[tuple, str] = {}

    @staticmethod
    def call(key, method, path, **more):
        return ch.call(f"Zernio {method} {path.split('?')[0]}", ch.ZERNIO + path, token=key, **more)

    @classmethod
    def body(cls, s: Send, media: str | None) -> dict:
        if s.network == "tiktok":
            options = {"privacyLevel": "PUBLIC_TO_EVERYONE", "allowComment": True, "allowDuet": True, "allowStitch": True,
                       "videoMadeWithAi": s.ai, "commercialContentType": "none", "contentPreviewConfirmed": True,
                       "expressConsentGiven": True, **({"videoCoverTimestampMs": s.cover} if s.cover is not None else {})}
        elif s.network == "instagram":
            options = {"isAiGenerated": s.ai, **({"thumbOffset": s.cover} if s.cover is not None else {})}
        else:
            options = {"title": s.title, "visibility": "public", "madeForKids": s.youtube["made_for_kids"],
                       "containsSyntheticMedia": s.ai, "categoryId": s.youtube["category"], "tags": hashtags(s.text),
                       **({"defaultLanguage": s.language, "defaultAudioLanguage": s.language} if s.language else {})}
        return {"content": s.text, **({"mediaItems": [{"type": "video", "url": media}]} if media else {}),
                "platforms": [{"platform": s.network, "accountId": s.account["id"], "platformOptions": options}],
                **({"scheduledFor": stamp(s.at)} if s.at else {"publishNow": True})}

    @classmethod
    def validate(cls, s: Send, media: str | None) -> None:
        """Zernio's own dry run. Before the upload, the missing video is the one thing it may complain about."""
        answer = cls.call(s.keys["ZERNIO_API_KEY"], "POST", "/posts/validations", data=cls.body(s, media))
        for issue in answer.get("issues") or []:
            if not media and "require media" in (issue.get("message") or ""):
                continue
            if issue.get("severity") == "error":
                raise ch.Unavailable(f"Zernio refuses this post: {issue.get('message')}", refused=True)
            s.remarks.append(f"Zernio: {issue.get('message')}")
        for d in answer.get("destinations") or []:
            direct = d.get("tiktokDirectPost") or {}
            if direct.get("canPublish") is False:
                raise ch.Unavailable(f"TikTok does not accept a post now: {direct.get('reason')}", refused=True)

    @classmethod
    def check(cls, s: Send) -> None:
        if s.thumbnail:
            raise ch.Stop("a YouTube thumbnail goes through a youtube/… connection only")
        rows = [a for a in ch.zernio_rows(s.keys["ZERNIO_API_KEY"], "/accounts") if a.get("platform") == s.network]
        account = ch.choose(rows, s.handle if s.network != "youtube" else None, s.network)
        s.account = {"id": account["id"], "name": account.get("username")}
        cls.validate(s, None)

    @classmethod
    def upload(cls, s: Send) -> str:
        done = (s.profile, s.video)
        if done not in cls.uploads:  # one upload serves every network of the run
            size, kind = s.video.stat().st_size, KINDS[s.video.suffix.lower()]
            key = s.keys["ZERNIO_API_KEY"]
            place = cls.call(key, "POST", "/media/uploads", data={"filename": s.video.name, "contentType": kind, "size": size},
                             headers={"Idempotency-Key": uuid.uuid4().hex})
            with s.video.open("rb") as f:
                ch.exchange("Zernio, upload", place["uploadUrl"], body=f, method="PUT", tries=1, timeout=1800,
                            headers={"Content-Type": kind, "Content-Length": str(size)})
            cls.uploads[done] = cls.call(key, "POST", f"/media/uploads/{place['id']}/complete", data={})["url"]
        return cls.uploads[done]

    @classmethod
    def send(cls, s: Send, log: Log) -> None:
        media = cls.upload(s)
        cls.validate(s, media)
        key = f"{s.slug}:{s.network}:{uuid.uuid4().hex[:12]}"
        log.sent(s.network, s.slug, connection=f"zernio/{s.profile}", at=stamp(now()), key=key,
                 **({"scheduled": stamp(s.at)} if s.at else {}))
        try:
            post = cls.call(s.keys["ZERNIO_API_KEY"], "POST", "/posts", data={**cls.body(s, media), "externalId": key},
                            headers={"Idempotency-Key": key})
        except ch.Unavailable as exc:
            if (exc.data.get("error") or {}).get("code") == "idempotency_conflict":
                exc.refused = False  # the first request is still being worked on
            raise
        log.sent(s.network, s.slug, post=post["id"])

    @classmethod
    def follow(cls, network: str, entry: dict, keys, late: bool) -> tuple[str, str]:
        key = keys["ZERNIO_API_KEY"]
        if not entry.get("post"):
            found = ch.zernio_rows(key, "/posts", externalId=entry["key"])
            if not found:
                return ("nothing", "Zernio never received it") if late else ("waiting", "Zernio does not show it yet")
            entry["post"] = found[0]["id"]
        try:
            post = cls.call(key, "GET", f"/posts/{entry['post']}")
        except ch.Unavailable as exc:
            if (exc.data.get("error") or {}).get("code") == "post_not_found":
                return "nothing", "the post was deleted in Zernio"
            raise
        leg = next((p for p in post.get("platforms") or [] if p.get("platform") == network), None)
        if leg is None:
            return "nothing", "the network was removed from the post in Zernio"
        state = leg.get("status")
        if state == "published":
            address = ch.bare(leg.get("platformPostUrl"))
            return ("online", address) if address else ("waiting", "online, its address is not known yet")
        if state in ("failed", "cancelled"):
            return "nothing", f"{state}: {(leg.get('error') or {}).get('message') or 'no reason given'}"
        if post.get("status") == "draft":
            return "waiting", "a draft in Zernio: publish it or delete it there"
        when = leg.get("scheduledFor") or post.get("scheduledFor")
        return "waiting", f"scheduled for {when}" if post.get("status") == "scheduled" and when else f"{state} at Zernio"


class Meta:
    networks = ("instagram",)
    schedules = False

    @staticmethod
    def graph(token: str, path: str, form: dict | None = None, **params) -> dict:
        return ch.call(f"Instagram {path}", f"{ch.GRAPH}/{path}", token=token, params=params, form=form)

    @classmethod
    def check(cls, s: Send) -> None:
        token = s.keys["META_ACCESS_TOKEN"]
        rows = cls.graph(token, "me/assigned_instagram_accounts", fields="id,username").get("data") or []
        account = ch.choose(rows, s.handle, "instagram")
        s.account = {"id": account["id"], "name": account["username"]}
        quota = (cls.graph(token, f"{account['id']}/content_publishing_limit", fields="quota_usage,config").get("data") or [{}])[0]
        used, limit = quota.get("quota_usage", 0), (quota.get("config") or {}).get("quota_total")
        if limit is not None and used >= limit:
            raise ch.Unavailable(f"Instagram: {used} posts in 24 hours, the limit is {limit}", refused=True)

    @classmethod
    def upload(cls, s: Send) -> str:
        """A container that Instagram says is ready. Nothing is public before media_publish: left alone, it expires in 24 hours."""
        token = s.keys["META_ACCESS_TOKEN"]
        box = cls.graph(token, f"{s.account['id']}/media", form={
            "media_type": "REELS", "upload_type": "resumable", "caption": s.text, **({"thumb_offset": s.cover} if s.cover is not None else {}),
            **({"is_ai_generated": "true"} if s.ai else {})})["id"]
        size, said = str(s.video.stat().st_size), ""
        try:
            with s.video.open("rb") as f:
                ch.exchange("Instagram, upload", f"{META_UPLOAD}/{box}", body=f, method="POST", tries=1, timeout=1800, headers={
                    "Authorization": f"OAuth {token}", "offset": "0", "file_size": size, "Content-Length": size})
        except ch.Unavailable as exc:
            # Meta gives this answer after about 35 seconds and may still be working on the video: only the container knows
            if (exc.data.get("debug_info") or {}).get("type") != "ProcessingFailedError":
                raise
            said = f" (the upload had answered: {exc})"
        for _ in range(TURNS):
            state = cls.graph(token, box, fields="status_code,status,video_status")
            phases = state.get("video_status") or {}
            failed = [f"{k} {v}" for k, v in phases.items() if isinstance(v, dict) and v.get("status") == "error"]
            if state["status_code"] != "IN_PROGRESS" or failed:
                break
            time.sleep(EVERY)
        if state["status_code"] != "FINISHED":
            why = " ".join([state["status_code"], state.get("status") or "", *failed]).strip()
            raise ch.Unavailable(f"Instagram did not accept the video: {why}{said}", refused=True)
        return box

    @classmethod
    def send(cls, s: Send, log: Log) -> None:
        token, account = s.keys["META_ACCESS_TOKEN"], s.account["id"]
        box = cls.upload(s)
        log.sent(s.network, s.slug, connection=f"meta/{s.profile}", at=stamp(now()), container=box, account=account, text=fingerprint(s.text))
        try:
            media = cls.graph(token, f"{account}/media_publish", form={"creation_id": box})["id"]
        except ch.Unavailable as exc:
            exc.refused = False  # the state of the container says what happened, not this answer
            raise
        log.sent(s.network, s.slug, media=media)

    @classmethod
    def follow(cls, network: str, entry: dict, keys, late: bool) -> tuple[str, str]:
        token = keys["META_ACCESS_TOKEN"]
        if entry.get("media"):
            address = cls.graph(token, entry["media"], fields="permalink").get("permalink")
            return ("online", address) if address else ("waiting", "online, its address is not known yet")
        state = cls.graph(token, entry["container"], fields="status_code").get("status_code")
        if state == "PUBLISHED":
            since = moment(entry["at"]) - dt.timedelta(minutes=1)
            for p in cls.graph(token, f"{entry['account']}/media", fields="permalink,caption,timestamp", limit=25).get("data") or []:
                if moment(p["timestamp"]) >= since and fingerprint(p.get("caption") or "") == entry["text"]:
                    return "online", p["permalink"]
            return "waiting", "Instagram says it is published and does not list it: look at the account"
        if state in ("ERROR", "EXPIRED") or (state == "FINISHED" and late):
            return "nothing", f"Instagram never published it ({state})"
        return "waiting", f"Instagram: {state}"


class YouTube:
    networks = ("youtube",)
    schedules = True

    @staticmethod
    def data(token: str, resource: str, **params) -> list[dict]:
        return ch.call(f"YouTube {resource}", f"{ch.YOUTUBE}/{resource}", token=token, params=params).get("items") or []

    @classmethod
    def check(cls, s: Send) -> None:
        mine = cls.data(ch.youtube_token(s.keys), "channels", part="snippet", mine="true")
        if not mine:
            raise ch.Unavailable("no YouTube channel on this account")
        if s.handle and s.handle != mine[0]["id"]:
            raise ch.Stop(f"the YouTube connection opens {mine[0]['snippet']['title']} ({mine[0]['id']}), not channel.handles.youtube")
        s.account = {"id": mine[0]["id"], "name": mine[0]["snippet"]["title"]}
        if s.thumbnail and (s.thumbnail.suffix.lower() not in (".jpg", ".jpeg", ".png") or s.thumbnail.stat().st_size > 2_000_000):
            raise ch.Stop("the thumbnail is a JPEG or a PNG of 2 MB at most")

    @classmethod
    def send(cls, s: Send, log: Log) -> None:
        access = {"Authorization": f"Bearer {ch.youtube_token(s.keys)}"}
        kind, size = KINDS[s.video.suffix.lower()], str(s.video.stat().st_size)
        # YouTube wants a scheduled video private until its time
        status = {"privacyStatus": "private", "publishAt": stamp(s.at)} if s.at else {"privacyStatus": "public"}
        page = {"snippet": {"title": s.title, "description": s.text, "categoryId": s.youtube["category"], "tags": hashtags(s.text),
                            **({"defaultLanguage": s.language, "defaultAudioLanguage": s.language} if s.language else {})},
                "status": {**status, "containsSyntheticMedia": s.ai, "selfDeclaredMadeForKids": s.youtube["made_for_kids"]}}
        _, answer = ch.exchange("YouTube, opening the upload", f"{YOUTUBE_UPLOAD}/videos", params={"uploadType": "resumable", "part": "snippet,status"},
                                body=json.dumps(page).encode(), tries=1, headers={
                                    **access, "Content-Type": "application/json; charset=UTF-8", "X-Upload-Content-Type": kind, "X-Upload-Content-Length": size})
        # the address of the upload is never written: whoever has it can send a video
        log.sent(s.network, s.slug, connection=f"youtube/{s.profile}", at=stamp(now()), title=s.title)
        with s.video.open("rb") as f:
            raw, _ = ch.exchange("YouTube, upload", answer["location"], body=f, method="PUT", tries=1, timeout=1800,
                                 headers={**access, "Content-Type": kind, "Content-Length": size})
        video = json.loads(raw)["id"]
        log.close(s.network, s.slug, cls.address(video))  # at once: whatever follows, it is never sent again
        if s.thumbnail:
            try:
                ch.exchange("YouTube, thumbnail", f"{YOUTUBE_UPLOAD}/thumbnails/set", params={"uploadType": "media", "videoId": video}, tries=1, timeout=120,
                            body=s.thumbnail.read_bytes(), headers={**access, "Content-Type": KINDS[s.thumbnail.suffix.lower()]})
            except ch.Unavailable as exc:
                s.remarks.append(f"the video is sent, its thumbnail is not: set it in YouTube Studio ({exc})")

    @staticmethod
    def address(video: str) -> str:
        return f"https://www.youtube.com/shorts/{video}"

    @classmethod
    def follow(cls, network: str, entry: dict, keys, late: bool) -> tuple[str, str]:
        token = ch.youtube_token(keys)
        uploads = cls.data(token, "channels", part="contentDetails", mine="true")[0]["contentDetails"]["relatedPlaylists"]["uploads"]
        since = moment(entry["at"]) - dt.timedelta(minutes=1)
        for v in cls.data(token, "playlistItems", part="snippet", playlistId=uploads, maxResults=25):
            if v["snippet"]["title"].strip() == entry["title"].strip() and moment(v["snippet"]["publishedAt"]) >= since:
                return "online", cls.address(v["snippet"]["resourceId"]["videoId"])
        return ("nothing", "YouTube never received it") if late else ("waiting", "YouTube does not show it yet")


PUBLISHERS = {"zernio": Zernio, "meta": Meta, "youtube": YouTube}


def hashtags(text: str) -> list[str]:
    return re.findall(r"#(\w+)", text)


# --- what became of what was sent -----------------------------------------------------------------

def settle(channel: ch.Channel, log: Log, slug: str | None = None) -> bool:
    """Read the state of everything pending and write it. Sends nothing. True when a network failed."""
    trouble = False
    for name in [slug] if slug else list(log.data.get("pending", {})):
        for network, entry in list(log.pending(name).items()):
            service, profile = entry["connection"].split("/")
            started = max(moment(entry[k]) for k in ("at", "scheduled") if entry.get(k))
            try:
                state, said = PUBLISHERS[service].follow(network, entry, ch.keys(service, profile), now() - started > UNKNOWN)
            except ch.Unavailable as exc:
                state, said, trouble = "waiting", f"cannot be read now: {exc}", True
            print(f"{name}, {network}: {state}, {said}")
            if state == "online":
                log.close(network, name, said)
            elif state == "nothing":
                trouble = True
                log.close(network, name)
            else:
                log.save()
    # addresses that the publishing tool did not have yet when the video went out
    for network in channel.networks:
        connection = channel.connection(network, "publish")
        for name, value in list(log.data.get(network, {}).items()):
            post = ch.tool_post_id(value)
            if post and (not slug or slug == name) and connection and connection[0] == "zernio":
                with contextlib.suppress(ch.Unavailable):
                    state, said = Zernio.follow(network, {"post": post}, ch.keys(*connection), False)
                    if state == "online":
                        print(f"{name}, {network}: address found, {said}")
                        log.close(network, name, said)
    return trouble


# --- the run ----------------------------------------------------------------------------------

def prepare(channel: ch.Channel, args, networks: list[str]) -> tuple[list[Send], str, Path]:
    """Every check that can be made without sending. The code stands for exactly this publication."""
    data, slug = channel.data, args.slug
    if not isinstance(data.get("ai_label"), bool):
        raise ch.Stop("channel.ai_label is missing: true when the videos hold AI-generated pictures or voices to declare, else false")
    if "youtube" in networks:
        y = data.get("youtube") or {}
        if not isinstance(y.get("made_for_kids"), bool) or not re.fullmatch(r"\d+", str(y.get("category", ""))):
            raise ch.Stop('channel.youtube is missing: {"category": "24", "made_for_kids": false}')
    at = None
    if args.at:
        zone = ZoneInfo(data["timezone"]) if data.get("timezone") else None
        at = dt.datetime.fromisoformat(args.at)
        at = at if at.tzinfo else at.replace(tzinfo=zone) if zone else at.astimezone()
        if at <= now() + dt.timedelta(minutes=5):
            raise ch.Stop(f"--at {args.at}: this time is past, or in less than five minutes")
    if not isinstance(data.get("publication"), str):
        raise ch.Stop("channel.publication is missing: the file that holds the texts of a video")
    file = (channel.root / data["publication"].replace("{slug}", slug)).resolve()
    if not file.is_relative_to(channel.root.resolve()) or not file.is_file():
        raise ch.Stop(f"no publication file {data['publication'].replace('{slug}', slug)}")
    written = texts(file.read_text(encoding="utf-8"), networks)
    video = the_video(channel, slug, args.video)
    sha = digest(video)
    check_master(video, sha)
    thumbnail = args.thumbnail and args.thumbnail.expanduser().resolve()
    if thumbnail and not thumbnail.is_file():
        raise ch.Stop(f"no thumbnail {args.thumbnail}")
    if thumbnail and "youtube" not in networks:
        raise ch.Stop("--thumbnail serves YouTube only")
    via = dict(v.partition("=")[::2] for v in args.via)
    if unknown := set(via) - set(networks):
        raise ch.Stop(f"--via: {', '.join(sorted(unknown))} is not among the networks of this run")
    sends = []
    for n in networks:
        connection = tuple(via[n].split("/")) if ch.CONNECTION.match(via.get(n, "")) else channel.connection(n, "publish") if n not in via else None
        if connection is None:
            raise ch.Stop(f"{n}: no connection to publish with")
        publisher = PUBLISHERS.get(connection[0])
        if publisher is None or n not in publisher.networks:
            raise ch.Stop(f"{n} cannot be published through {connection[0]}")
        if at and not publisher.schedules:
            raise ch.Stop(f"{n}: {connection[0]} cannot schedule. Leave out --at, or use --via {n}=zernio/… or --networks")
        if wrong := too_long(n, written[n]["text"], written[n].get("title")):
            raise ch.Stop(f"{n}: {'; '.join(wrong)}")
        sends.append(Send(channel, slug, n, *connection, written[n]["text"], written[n].get("title"), video, at, args.cover, thumbnail))
    if data.get("check"):
        command = [part.replace("{slug}", slug) for part in shlex.split(data["check"])]
        done = subprocess.run(command, cwd=channel.root, capture_output=True, text=True)
        if done.returncode:
            raise ch.Stop(f"channel.check refuses this video ({' '.join(command)}):\n{(done.stdout + done.stderr).strip()[-1500:]}")
    trouble = []
    for s in sends:
        try:
            PUBLISHERS[s.service].check(s)
        except (ch.Stop, ch.Unavailable) as exc:
            trouble.append(f"{s.network}: {exc}")
    if trouble:
        if not args.confirm:
            show(sends, video)
            print()
        raise ch.Stop("nothing can be sent yet.\n" + "\n".join(trouble))
    plan = {"slug": slug, "video": sha, "networks": {s.network: s.plan() for s in sends}}
    return sends, hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()[:8], video


def show(sends: list[Send], video: Path) -> None:
    print(f"Video: {video} ({video.stat().st_size / 1e6:.1f} MB)")
    for s in sends:
        when = s.at.strftime("%Y-%m-%d %H:%M %Z") if s.at else "at once"
        print(f"\n--- {s.network}: {s.account.get('name') or 'account not checked'}, through {s.service}/{s.profile}, {when}")
        print(f"AI label: {'yes' if s.ai else 'no'}" + (f" · cover at {s.cover / 1000:g} s" if s.cover is not None else "")
              + (" · commercial content: none" if s.network == "tiktok" else "")
              + (f" · made for kids: {'yes' if s.youtube['made_for_kids'] else 'no'} · category {s.youtube['category']}"
                 f" · thumbnail: {s.thumbnail.name if s.thumbnail else 'chosen by YouTube'}\nTitle: {s.title}" if s.network == "youtube" else ""))
        print(f"\n{s.text}")
        for remark in s.remarks:
            print(f"! {remark}")


def send_all(channel: ch.Channel, log: Log, sends: list[Send]) -> bool:
    """Each network on its own: the failure of one does not stop the others. True when one is in trouble."""
    trouble = False
    for s in sends:
        try:
            PUBLISHERS[s.service].send(s, log)
            print(f"{s.network}: sent")
        except ch.Unavailable as exc:
            trouble = True
            if exc.refused:
                log.close(s.network, s.slug)
                print(f"{s.network}: refused, nothing published: {exc}", file=sys.stderr)
            elif s.network in log.pending(s.slug):
                print(f"{s.network}: no clear answer, it may be online: {exc}", file=sys.stderr)
            else:
                print(f"{s.network}: not sent: {exc}", file=sys.stderr)
        for remark in s.remarks:
            print(f"! {s.network}: {remark}")
    slug = sends[0].slug
    for turn in range(TURNS):
        left = [e for e in log.pending(slug).values() if not (e.get("scheduled") and moment(e["scheduled"]) > now())]
        if not left:
            break
        time.sleep(EVERY if turn else 0)
        with contextlib.redirect_stdout(None):
            trouble |= settle(channel, log, slug)
    for n in [s.network for s in sends]:
        if address := log.address(n, slug):
            print(f"{n}: {address}")
        elif entry := log.pending(slug).get(n):
            print(f"{n}: {'scheduled for ' + entry['scheduled'] if entry.get('scheduled') else 'not seen online yet'}; later: publish.py --settle {slug}")
            trouble |= not entry.get("scheduled")
        else:
            print(f"{n}: NOT published")
            trouble = True
    return trouble


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Publish one video of the channel, once. Without --confirm: a dry run.")
    p.add_argument("slug", nargs="?")
    p.add_argument("--networks", nargs="+", choices=ch.NETWORKS)
    p.add_argument("--video", type=Path)
    p.add_argument("--at")
    p.add_argument("--cover", type=int)
    p.add_argument("--thumbnail", type=Path)
    p.add_argument("--via", action="append", default=[], metavar="NETWORK=SERVICE/NAME")
    p.add_argument("--confirm", metavar="CODE")
    p.add_argument("--settle", action="store_true")
    p.add_argument("--root", type=Path)
    args = p.parse_args(argv)
    if args.settle and args.confirm:
        p.error("--settle sends nothing: it goes without --confirm")
    if not args.settle and not args.slug:
        p.error("which video? give its slug")
    try:
        if args.slug and not re.fullmatch(r"\w[\w.-]*", args.slug):
            raise ch.Stop(f"{args.slug}: a slug holds letters, digits, dots and dashes")
        channel = ch.load(args.root)
        log = Log(channel)
        if args.settle:
            with log.locked():
                trouble = settle(channel, log, args.slug)
            print("Nothing pending." if not log.data.get("pending") else f"Still pending: {', '.join(log.data['pending'])}")
            return 2 if trouble else 0
        log.write = bool(args.confirm)
        with log.locked() if args.confirm else contextlib.nullcontext():
            settle(channel, log, args.slug)
            wanted = args.networks or channel.networks
            if absent := [n for n in wanted if n not in channel.networks]:
                raise ch.Stop(f"channel.accounts has no {', '.join(absent)}")
            for n in wanted:
                if address := log.address(n, args.slug):
                    print(f"{n}: already published, {address}")
                elif n in log.pending(args.slug):
                    print(f"{n}: already sent, never sent again while it is pending")
            todo = [n for n in wanted if not log.address(n, args.slug) and n not in log.pending(args.slug)]
            if not todo:
                print("Nothing to send.")
                return 0
            if other := known_elsewhere(channel, args.slug, todo):
                raise ch.Stop("already sent according to another copy of the list: "
                              + "; ".join(f"{n} in {place}" for n, place in other.items()) + ". Bring this checkout up to date first")
            sends, code, video = prepare(channel, args, todo)
            show(sends, video)
            if not args.confirm:
                print(f"\nDry run: nothing was sent. To publish exactly this, after the owner's yes: --confirm {code}")
                return 0
            if args.confirm != code:
                raise ch.Stop(f"--confirm {args.confirm} is not the code of this publication: something changed since the dry run. "
                              "Nothing was sent. Show the new dry run to the owner")
            print()
            return 2 if send_all(channel, log, sends) else 0
    except (ch.Stop, ch.Unavailable) as exc:
        print(f"publish: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"publish: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
