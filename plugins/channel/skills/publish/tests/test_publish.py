"""publish.py on a made-up channel: the networks are a fake that remembers what was published."""
import contextlib
import datetime as dt
import hashlib
import importlib.util
import io
import json
import pathlib
import re
import tempfile
import unittest
from unittest import mock

P = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "publish.py"
spec = importlib.util.spec_from_file_location("channel_publish", P)
pub = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pub)
ch = pub.ch

NOW = dt.datetime(2026, 1, 31, 12, tzinfo=dt.timezone.utc)
TEXTS = """# Publication: my film

## TikTok

```text
Hello TikTok #one #two
```

## Instagram Reels

```text
Hello Instagram
```

## YouTube Shorts

Title: `My title`

```text
Hello YouTube #short
```
"""
ACCOUNTS = {"tiktok": "zernio/me", "instagram": "meta/me", "youtube": "youtube/me"}


class World:
    """The three services. `cut` names the step after which the answer is lost; `refuse` the one that is refused."""

    def __init__(self):
        self.now, self.cut, self.refuse, self.writes = NOW, None, None, []
        self.posts, self.boxes, self.media, self.videos = {}, {}, [], []
        self.leg = {"status": "published", "platformPostUrl": "https://www.tiktok.com/@me/video/7?x=1"}
        self.pages = {}
        self.answer, self.state = None, {"status_code": "FINISHED"}  # of the upload to Instagram, then of its container

    def step(self, name, act):
        """A write: refused before it is done, or done and its answer lost."""
        self.writes.append(name)
        if self.refuse == name:
            raise ch.Unavailable(f"{name}: HTTP 400 no", refused=True)
        if self.cut == f"before {name}":
            raise ch.Unavailable(f"{name}: timed out")
        answer = act()
        if self.cut == name:
            raise ch.Unavailable(f"{name}: timed out")
        return answer

    # what publish.py calls
    def call(self, what, url, *, params=None, token=None, form=None, data=None, headers=None, tries=4):
        params = params or {}
        if url.startswith(ch.ZERNIO):
            return self.zernio(url.removeprefix(ch.ZERNIO), params, data, headers or {})
        if url.startswith(ch.GRAPH):
            return self.meta(url.removeprefix(ch.GRAPH + "/"), params, form)
        if url.endswith("/token"):
            return {"access_token": "short"}
        return self.youtube(url.rsplit("/", 1)[1])

    def exchange(self, what, url, *, params=None, headers=None, body=None, method=None, tries=4, timeout=30):
        if what == "YouTube, opening the upload":
            page = json.loads(body)
            self.pages["next"] = page
            return self.step("open", lambda: (b"", {"location": "https://upload/secret-session"}))
        sent = body.read() if hasattr(body, "read") else body
        assert sent, what
        if what == "YouTube, upload":
            def add():
                self.videos.append({"id": f"vid{len(self.videos):08d}", "page": self.pages["next"], "at": pub.stamp(self.now)})
                return json.dumps({"id": self.videos[-1]["id"]}).encode(), {}
            return self.step("youtube", add)
        if what == "YouTube, thumbnail":
            return self.step("thumbnail", lambda: (b"{}", {}))
        if what == "Instagram, upload" and self.answer:
            raise ch.Unavailable(f"{what}: HTTP 400", refused=True, data=self.answer)
        return self.step("upload", lambda: (b"", {}))

    def zernio(self, path, params, data, headers):
        if path == "/accounts":
            return {"data": [{"id": n + "-id", "platform": n, "username": "me"} for n in ch.NETWORKS]}
        if path == "/posts/validations":
            self.pages["zernio"] = data
            issues = [] if data.get("mediaItems") else [{"severity": "error", "message": "Tiktok posts require media content"}]
            return {"valid": not issues, "issues": issues, "destinations": []}
        if path == "/media/uploads":
            return {"id": "up1", "uploadUrl": "https://storage/put"}
        if path.endswith("/complete"):
            return {"url": "https://media/x.mp4"}
        if path == "/posts" and data:
            assert headers["Idempotency-Key"] == data["externalId"]
            def add():
                self.posts[f"p{len(self.posts)}"] = data
                return {"id": f"p{len(self.posts) - 1}"}
            return self.step("zernio", add)
        if path == "/posts":
            return {"data": [{"id": i} for i, p in self.posts.items() if p["externalId"] == params["externalId"]]}
        post = self.posts[path.rsplit("/", 1)[1]]
        if post.get("scheduledFor") and pub.moment(post["scheduledFor"]) > self.now:
            return {"status": "scheduled", "platforms": [{"platform": post["platforms"][0]["platform"], "status": "pending", "scheduledFor": post["scheduledFor"]}]}
        return {"status": "published", "platforms": [{"platform": post["platforms"][0]["platform"], **self.leg}]}

    def meta(self, path, params, form):
        if path.startswith("me/"):
            return {"data": [{"id": "ig1", "username": "me"}]}
        if path.endswith("content_publishing_limit"):
            return {"data": [{"quota_usage": 1, "config": {"quota_total": 50}}]}
        if path == "ig1/media" and form:
            self.boxes["box1"] = {"form": form, "state": self.state["status_code"]}
            return {"id": "box1"}
        if path == "ig1/media_publish":
            def add():
                box = self.boxes[form["creation_id"]]
                assert box["state"] == "FINISHED"
                box["state"] = "PUBLISHED"
                self.media.append({"id": "m1", "permalink": "https://www.instagram.com/reel/AAA/", "caption": box["form"]["caption"] + "\n", "timestamp": self.now.strftime("%Y-%m-%dT%H:%M:%S+0000")})
                return {"id": "m1"}
            return self.step("instagram", add)
        if path == "ig1/media":
            return {"data": self.media}
        return {"permalink": self.media[0]["permalink"]} if path == "m1" else {**self.state, "status_code": self.boxes[path]["state"]}

    def youtube(self, resource):
        if resource == "channels":
            return {"items": [{"id": "UC1", "snippet": {"title": "My Channel"}, "contentDetails": {"relatedPlaylists": {"uploads": "UU1"}}}]}
        return {"items": [{"snippet": {"title": v["page"]["snippet"]["title"], "publishedAt": v["at"], "resourceId": {"videoId": v["id"]}}} for v in self.videos]}


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = pathlib.Path(folder.name).resolve()
        for d in (".scouting", "films/one"):
            (self.root / d).mkdir(parents=True)
        (self.root / "films/one/publication.md").write_text(TEXTS)
        (self.root / "films/one/one.mp4").write_bytes(b"film")
        self.log = self.root / "published.json"
        self.log.write_text('{"tiktok": {}, "en": {"kept": 1}}')
        self.settings()
        self.world = World()
        pub.Zernio.uploads.clear()
        def sleep(seconds): self.world.now += dt.timedelta(seconds=seconds)
        for target, name, value in ((ch, "call", self.world.call), (ch, "exchange", self.world.exchange), (pub, "now", lambda: self.world.now),
                                    (pub.time, "sleep", sleep), (ch, "keys", lambda s, p: {k: "the-secret" for k in ch.VARIABLES[s]})):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def settings(self, **changes):
        section = {"name": "Me", "accounts": ACCOUNTS, "published": "published.json", "publication": "films/{slug}/publication.md", "video": "films/{slug}/*.mp4",
                   "ai_label": True, "language": "en", "timezone": "Europe/Paris", "youtube": {"category": "24", "made_for_kids": False}, **changes}
        (self.root / ".scouting/site.json").write_text(json.dumps({"channel": {k: v for k, v in section.items() if v is not None}}))

    def run_it(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = pub.main(["--root", str(self.root), *args])
        self.out, self.err = out.getvalue(), err.getvalue()
        return code

    def publish(self, *args):
        """The dry run, then the same with its code."""
        self.assertEqual(self.run_it("one", *args), 0, self.err)
        return self.run_it("one", *args, "--confirm", re.search(r"--confirm (\w+)", self.out).group(1))

    @property
    def data(self):
        return json.loads(self.log.read_text())


class DryRun(Case):
    def test_shows_everything_and_sends_nothing(self):
        before = self.log.read_text()
        self.assertEqual(self.run_it("one"), 0, self.err)
        self.assertEqual((self.world.writes, self.log.read_text()), ([], before))
        for said in ("Hello TikTok", "Hello Instagram", "Title: My title", "AI label: yes", "made for kids: no", "zernio/me", "nothing was sent"):
            self.assertIn(said, self.out)
        self.assertNotIn("the-secret", self.out + self.err)

    def test_a_wrong_code_or_any_change_sends_nothing(self):
        self.run_it("one")
        code = re.search(r"--confirm (\w+)", self.out).group(1)
        self.assertEqual(self.run_it("one", "--confirm", "deadbeef"), 1)
        for change in (lambda: (self.root / "films/one/publication.md").write_text(TEXTS.replace("Hello TikTok", "Hi")),
                       lambda: (self.root / "films/one/one.mp4").write_bytes(b"other"), lambda: self.settings(ai_label=False)):
            change()
            self.assertEqual(self.run_it("one", "--confirm", code), 1)
            self.assertIn("something changed", self.err)
        self.assertEqual(self.run_it("one", "--networks", "tiktok", "--confirm", code), 1)
        self.assertEqual(self.world.writes, [])

    def test_what_must_be_fixed_first(self):
        for changes, args, said in (
                ({"ai_label": None}, [], "channel.ai_label"), ({"youtube": None}, [], "channel.youtube"), ({"publication": None}, [], "channel.publication"),
                ({"video": None}, [], "--video"), ({"check": "false"}, [], "channel.check refuses"), ({}, ["--at", "2026-01-30T10:00"], "past"),
                ({}, ["--at", "2026-02-02T10:00"], "cannot schedule"), ({}, ["--via", "tiktok=meta/me"], "cannot be published through"),
                ({"handles": {"youtube": "UC9"}}, [], "not channel.handles.youtube"), ({"accounts": {"tiktok": {"stats": "zernio/me"}}}, [], "no connection to publish")):
            with self.subTest(said):
                self.settings(**changes)
                self.assertEqual(self.run_it("one", *args), 1)
                self.assertIn(said, self.err)
        self.assertEqual(self.world.writes, [])

    def test_missing_keys_are_all_named_and_hide_nothing(self):
        def keys(service, profile):
            raise ch.Unavailable(f"no key for {service}/{profile}")
        with mock.patch.object(ch, "keys", keys):
            self.assertEqual(self.run_it("one"), 1)
        for network in ACCOUNTS:
            self.assertIn(f"--- {network}: account not checked", self.out)
            self.assertIn(f"\n{network}: no key for ", self.err)
        self.assertNotIn("--confirm", self.out + self.err)

    def test_only_the_validated_master_of_a_storyboard(self):
        film = self.root / "films/one"
        (film / "storyboard.json").write_text("{}")
        self.assertEqual(self.run_it("one"), 1)
        (film / "master.json").write_text(json.dumps({"mp4": "one.mp4", "mp4_sha256": "0"}))
        self.assertEqual(self.run_it("one"), 1)
        (film / "master.json").write_text(json.dumps({"mp4": "one.mp4", "mp4_sha256": hashlib.sha256(b"film").hexdigest()}))
        self.assertEqual(self.run_it("one"), 0, self.err)


class Publish(Case):
    def test_the_three_networks(self):
        (self.root / "face.jpg").write_bytes(b"jpg")
        self.assertEqual(self.publish("--cover", "400", "--thumbnail", str(self.root / "face.jpg")), 0, self.err)
        self.assertEqual({n: self.data[n]["one"] for n in ch.NETWORKS}, {
            "tiktok": "https://www.tiktok.com/@me/video/7", "instagram": "https://www.instagram.com/reel/AAA/", "youtube": "https://www.youtube.com/shorts/vid00000000"})
        self.assertNotIn("pending", self.data)
        self.assertEqual(self.data["en"], {"kept": 1})
        options = self.world.posts["p0"]["platforms"][0]["platformOptions"]
        self.assertEqual((options["videoMadeWithAi"], options["videoCoverTimestampMs"], self.world.posts["p0"]["publishNow"]), (True, 400, True))
        form = self.world.boxes["box1"]["form"]
        self.assertEqual((form["is_ai_generated"], form["thumb_offset"], form["caption"]), ("true", 400, "Hello Instagram"))
        page = self.world.videos[0]["page"]
        self.assertEqual(page["status"], {"privacyStatus": "public", "containsSyntheticMedia": True, "selfDeclaredMadeForKids": False})
        self.assertEqual((page["snippet"]["title"], page["snippet"]["tags"]), ("My title", ["short"]))
        self.assertIn("thumbnail", self.world.writes)
        self.assertNotIn("secret", self.log.read_text())

    def test_without_the_ai_label(self):
        self.settings(ai_label=False)
        self.publish()
        self.assertFalse(self.world.posts["p0"]["platforms"][0]["platformOptions"]["videoMadeWithAi"])
        self.assertNotIn("is_ai_generated", self.world.boxes["box1"]["form"])
        self.assertFalse(self.world.videos[0]["page"]["status"]["containsSyntheticMedia"])

    def test_a_second_run_sends_nothing(self):
        self.publish()
        writes = list(self.world.writes)
        self.assertEqual(self.run_it("one"), 0)
        self.assertIn("Nothing to send", self.out)
        self.assertEqual(self.world.writes, writes)

    def test_one_caption_for_all(self):
        (self.root / "films/one/publication.md").write_text("# Short video: The title\n\n## Caption (all)\n\n```text\nSame words\n```\n")
        self.assertEqual(self.publish(), 0, self.err)
        self.assertEqual((self.world.posts["p0"]["content"], self.world.videos[0]["page"]["snippet"]["title"]), ("Same words", "The title"))

    def test_scheduled(self):
        self.assertEqual(self.publish("--at", "2026-02-01T19:00", "--networks", "tiktok", "youtube"), 0, self.err)
        self.assertEqual(self.world.posts["p0"]["scheduledFor"], "2026-02-01T18:00:00Z")
        self.assertEqual(self.world.videos[0]["page"]["status"]["publishAt"], "2026-02-01T18:00:00Z")
        self.assertEqual(self.world.videos[0]["page"]["status"]["privacyStatus"], "private")
        self.assertIn("one", self.data["youtube"])
        self.assertEqual(self.data["pending"]["one"]["tiktok"]["post"], "p0")
        self.run_it("--settle")
        self.assertIn("scheduled for", self.out)
        self.world.now += dt.timedelta(days=2)
        self.assertEqual(self.run_it("--settle"), 0, self.err)
        self.assertEqual((self.data["tiktok"]["one"], self.data.get("pending")), ("https://www.tiktok.com/@me/video/7", None))

    def test_the_failure_of_one_does_not_stop_the_others(self):
        self.world.refuse = "zernio"
        self.assertEqual(self.publish(), 2)
        self.assertIn("refused, nothing published", self.err)
        self.assertEqual(({n for n in ch.NETWORKS if self.data.get(n, {}).get("one")}, self.data.get("pending")), ({"instagram", "youtube"}, None))
        self.world.refuse = None
        self.assertEqual(self.publish(), 0, self.err)
        self.assertEqual((len(self.world.posts), len(self.world.videos), len(self.world.media)), (1, 1, 1))

    def test_a_failure_at_the_network_may_be_tried_again(self):
        self.world.leg = {"status": "failed", "error": {"message": "too long"}}
        self.assertEqual(self.publish("--networks", "tiktok"), 2)
        self.assertNotIn("pending", self.data)
        self.assertIn("NOT published", self.out)


class NeverTwice(Case):
    """The answer is lost at the worst moment, or the machine stops there."""
    COUNT = {"tiktok": lambda w: len(w.posts), "instagram": lambda w: len(w.media), "youtube": lambda w: len(w.videos)}
    STEP = {"tiktok": "zernio", "instagram": "instagram", "youtube": "youtube"}

    def test_the_answer_is_lost_after_the_video_went_out(self):
        for network, count in self.COUNT.items():
            with self.subTest(network):
                self.world.cut = self.STEP[network]
                self.publish("--networks", network)
                self.world.cut = None
                self.run_it("one", "--networks", network)
                self.assertIn("Nothing to send", self.out)
                self.assertEqual(count(self.world), 1)
                self.assertTrue(self.data[network]["one"].startswith("https://"))

    def test_the_machine_stops_right_after_the_send(self):
        for network, count in self.COUNT.items():
            with self.subTest(network):
                step = self.world.step
                def stop(name, act, network=network):
                    answer = step(name, act)
                    if name == self.STEP[network]:
                        raise KeyboardInterrupt
                    return answer
                with mock.patch.object(self.world, "step", stop), self.assertRaises(KeyboardInterrupt):
                    self.publish("--networks", network)
                self.assertIn(network, self.data["pending"]["one"])
                self.assertEqual(self.run_it("--settle", "one"), 0, self.err)
                self.assertTrue(self.data[network]["one"].startswith("https://"))
                self.assertEqual(count(self.world), 1)

    def test_a_send_that_never_arrived_waits_before_it_may_be_tried_again(self):
        for network, count in self.COUNT.items():
            with self.subTest(network):
                step = self.world.step
                def stop(name, act, network=network):
                    if name == self.STEP[network]:
                        raise KeyboardInterrupt
                    return step(name, act)
                with mock.patch.object(self.world, "step", stop), self.assertRaises(KeyboardInterrupt):
                    self.publish("--networks", network)
                self.assertEqual(self.run_it("one", "--networks", network), 0)
                self.assertIn("never sent again while it is pending", self.out)
                self.assertIn("Nothing to send", self.out)
                self.assertNotIn("--confirm", self.out)
                self.world.now += dt.timedelta(minutes=20)
                self.run_it("--settle")
                self.assertNotIn("pending", self.data)
                self.assertEqual(count(self.world), 0)
                self.assertEqual(self.publish("--networks", network), 0, self.err)
                self.assertEqual(count(self.world), 1)

    def test_a_refusal_of_the_last_step_of_instagram_is_checked(self):
        self.world.refuse = "instagram"
        self.assertEqual(self.publish("--networks", "instagram"), 2)
        self.assertIn("instagram", self.data["pending"]["one"])
        self.world.now += dt.timedelta(minutes=20)
        self.run_it("--settle")
        self.assertNotIn("pending", self.data)

    def test_instagram_says_the_upload_failed_and_goes_on_with_the_video(self):
        self.world.answer = {"debug_info": {"retriable": False, "type": "ProcessingFailedError", "message": "Request processing failed"}}
        self.assertEqual(self.publish("--networks", "instagram"), 0, self.err)
        self.assertEqual((len(self.world.media), self.data["instagram"]["one"]), (1, "https://www.instagram.com/reel/AAA/"))

    def test_instagram_really_refuses_the_video(self):
        failed = {"debug_info": {"type": "ProcessingFailedError"}}
        for answer, state in ((failed, {"status_code": "ERROR", "status": "Error: 2207076"}), (failed, {"status_code": "IN_PROGRESS"}),
                              (failed, {"status_code": "IN_PROGRESS", "video_status": {"processing_phase": {"status": "error"}}}),
                              ({"debug_info": {"type": "OtherError"}}, {"status_code": "FINISHED"}), (None, {"status_code": "ERROR"})):
            with self.subTest(answer=answer, state=state):
                self.world.answer, self.world.state = answer, state
                self.assertEqual(self.publish("--networks", "instagram"), 2)
                self.assertIn("refused, nothing published", self.err)
                self.assertEqual((self.world.media, self.data.get("pending")), ([], None))
                self.assertNotIn("instagram", self.world.writes)

    def test_another_checkout_already_sent_it(self):
        with mock.patch.object(pub, "known_elsewhere", lambda *a: {"tiktok": "origin/main"}):
            self.assertEqual(self.run_it("one"), 1)
        self.assertIn("origin/main", self.err)

    def test_two_runs_at_once(self):
        log = pub.Log(ch.load(self.root))
        with log.locked():
            self.assertEqual(self.run_it("--settle"), 1)
        self.assertIn("another run", self.err)

    def test_settle_finds_an_address_that_was_missing(self):
        self.world.posts["p7"] = {"platforms": [{"platform": "tiktok"}]}
        self.log.write_text('{"tiktok": {"old": "2026-01-01 post p7"}}')
        self.assertEqual(self.run_it("--settle"), 0)
        self.assertEqual((self.data["tiktok"]["old"], self.world.writes), ("https://www.tiktok.com/@me/video/7", []))


class OtherCheckouts(unittest.TestCase):
    def test_the_main_branch_and_the_worktrees_are_read(self):
        import subprocess
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder).resolve() / "a"
            (root / ".scouting").mkdir(parents=True)
            (root / ".scouting/site.json").write_text(json.dumps({"channel": {"accounts": ACCOUNTS, "published": "published.json"}}))
            (root / "published.json").write_text("{}")
            def git(*args): subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com", *args], check=True, capture_output=True)
            git("init", "-q")
            git("add", "."), git("commit", "-qm", "one"), git("worktree", "add", "-q", str(root.parent / "b"))
            channel = ch.load(root)
            self.assertEqual(pub.known_elsewhere(channel, "one", list(ch.NETWORKS)), {})
            (root.parent / "b/published.json").write_text('{"tiktok": {"one": "x"}, "pending": {"one": {"youtube": {}}}}')
            self.assertEqual(set(pub.known_elsewhere(channel, "one", list(ch.NETWORKS))), {"tiktok", "youtube"})
            self.assertEqual(pub.known_elsewhere(channel, "two", list(ch.NETWORKS)), {})


class Limits(unittest.TestCase):
    def test_lengths(self):
        self.assertEqual(pub.too_long("tiktok", "é" * 2200, None), [])
        self.assertTrue(pub.too_long("tiktok", "😀" * 1101, None))
        self.assertEqual(pub.too_long("instagram", "#a " * 5, None), [])
        self.assertTrue(pub.too_long("instagram", "#a " * 6, None))
        self.assertTrue(pub.too_long("youtube", "a > b", "t"))
        self.assertTrue(pub.too_long("youtube", "a", "t" * 101))


if __name__ == "__main__":
    unittest.main()
