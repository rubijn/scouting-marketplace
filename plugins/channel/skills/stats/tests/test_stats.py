"""stats.py on a made-up channel: every network is answered by a fake, nothing leaves the machine."""
import contextlib
import datetime as dt
import importlib.util
import io
import json
import pathlib
import tempfile
import unittest
from unittest import mock

P = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "stats.py"
spec = importlib.util.spec_from_file_location("channel_stats", P)
stats = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stats)
ch = stats.ch

NOW = dt.datetime(2026, 1, 31, 12, tzinfo=dt.timezone.utc)
TT, IG, YT = "https://www.tiktok.com/@me/video/", "https://www.instagram.com/reel/", "https://www.youtube.com/shorts/"
PUBLISHED = {
    "tiktok": {"one": TT + "111", "two": "2026-01-20 post zpost2"},
    "instagram": {"one": IG + "AAA/", "two": IG + "BBB/"},
    "youtube": {"one": YT + "aaaaaaaaaaa", "two": YT + "bbbbbbbbbbb", "later": YT + "ccccccccccc", "other": YT + "ddddddddddd"},
}
ACCOUNTS = {"tiktok": "zernio/me", "instagram": "meta/me", "youtube": "youtube/me"}


def zernio_post(network, address, post=None, **metrics):
    return {"postId": post, "platformPostId": "x", "platformPostUrl": address, "publishedAt": "2026-01-10T10:00:00Z",
            "metrics": {"averageWatchTime": 3450, "skipRate": 40.25, **metrics},
            "breakdowns": {"impressionSources": {"forYou": 0.9, "follow": 0}, "retentionCurve": {"0": 1, "1": 0.8, "3": 0.4}}}


class Web:
    """The services, as far as stats.py reads them. `down` answers an error for the addresses that hold it."""

    def __init__(self, down=(), accounts=("me",)):
        self.down, self.accounts, self.calls = down, accounts, []

    def __call__(self, what, url, *, params=None, token=None, form=None, tries=4):
        self.calls.append((url, params, form))
        params = params or {}
        for d in self.down:
            if d in url:
                raise ch.Unavailable(f"{what}: HTTP 500")
        if url.startswith(ch.ZERNIO):
            return self.zernio(url.removeprefix(ch.ZERNIO), params)
        if url.startswith(ch.GRAPH):
            return self.meta(url.removeprefix(ch.GRAPH + "/"), params)
        if url.endswith("/token"):
            return {"access_token": "short-lived"}
        return self.report(params) if url == stats.ANALYTICS else self.youtube(url.rsplit("/", 1)[1], params)

    def zernio(self, path, params):
        if path == "/accounts":
            return {"data": [{"id": n + a, "platform": n, "username": a} for a in self.accounts for n in ("tiktok", "instagram")]}
        if path == "/metrics/accounts":
            return {"data": [{"accountId": "tiktokme", "metrics": {"followers": 7}}]}
        if params["accountId"].startswith("instagram"):
            return {"data": [zernio_post("instagram", IG + "AAA/?utm=1", views=10, reach=9)]}
        if not params.get("cursor"):
            return {"data": [zernio_post("tiktok", TT + "111?utm=1", views=100, likes=3)], "pagination": {"hasMore": True, "nextCursor": "c"}}
        return {"data": [zernio_post("tiktok", None, post="zpost2", views=201, likes=None), zernio_post("tiktok", TT + "999", views=5)]}

    def meta(self, path, params):
        if path.startswith("me/"):
            return {"data": [{"id": "ig" + a, "username": a} for a in self.accounts]}
        if path.endswith("/media"):
            return {"data": [{"id": "m1", "permalink": IG + "AAA/", "timestamp": "2026-01-10T10:00:00Z", "media_product_type": "REELS"},
                             {"id": "m9", "permalink": IG + "ZZZ/", "media_product_type": "REELS"},
                             {"id": "m8", "permalink": "https://www.instagram.com/p/YYY/", "media_product_type": "FEED"}]}
        if path.endswith("/insights"):
            return {"data": [{"name": "views", "values": [{"value": 50}]}, {"name": "saved", "total_value": {"value": 2}},
                             {"name": "ig_reels_avg_watch_time", "values": [{"value": 5000}]}]}
        return {"id": path, "username": "me", "followers_count": 4}

    def youtube(self, resource, params):
        if resource == "channels":
            return {"items": [{"id": "UC1", "snippet": {"title": "Me"}, "statistics": {"subscriberCount": "16"}}]}
        def video(i, channel="UC1", privacy="public", **n):
            return {"id": i, "snippet": {"channelId": channel, "publishedAt": "2026-01-10T10:00:00Z"}, "status": {"privacyStatus": privacy}, "statistics": n}
        every = [video("aaaaaaaaaaa", viewCount="30", likeCount="1", commentCount="0"), video("bbbbbbbbbbb", viewCount="0"),
                 video("ccccccccccc", privacy="private", viewCount="0"), video("ddddddddddd", channel="UC2", viewCount="9000")]
        return {"items": [v for v in every if v["id"] in params["id"].split(",")]}

    def report(self, params):
        def rows(names, *lines): return {"columnHeaders": [{"name": n} for n in names], "rows": [list(x) for x in lines]}
        if params["dimensions"] == "video":
            return rows(["video", *params["metrics"].split(",")], ["aaaaaaaaaaa", 20, 15, 12, 61.25, 1, 2])
        if params["dimensions"] == "insightTrafficSourceType":
            return rows(["insightTrafficSourceType", "views"], ["SHORTS", 15], ["YT_SEARCH", 5])
        return rows(["elapsedVideoTimeRatio", "relativeRetentionPerformance"], [0.1, 0.456], [1.0, 0.7])


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = pathlib.Path(folder.name).resolve()
        (self.root / ".scouting").mkdir()
        (self.root / "published.json").write_text(json.dumps(PUBLISHED))
        self.settings()
        keys = mock.patch.object(ch, "keys", lambda service, profile: {k: "the-secret" for k in ch.VARIABLES[service]})
        keys.start()
        self.addCleanup(keys.stop)

    def settings(self, **changes):
        section = {"name": "Me", "accounts": ACCOUNTS, "published": "published.json", "stats": "stats", **changes}
        (self.root / ".scouting" / "site.json").write_text(json.dumps({"channel": section}))

    def run_stats(self, *args, web=None):
        self.web = web or Web()
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(ch, "call", self.web), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = stats.main(["--root", str(self.root), *args], now=NOW)
        self.out, self.err = out.getvalue(), err.getvalue()
        return code

    def record(self):
        return json.loads((self.root / "stats" / "2026-01-31.json").read_text())


class Record(Case):
    def test_the_three_networks(self):
        self.assertEqual(self.run_stats(), 0, self.err)
        v = self.record()["videos"]
        n = v["networks"]
        self.assertEqual((n["tiktok"]["videos"], n["tiktok"]["views"], n["tiktok"]["views_median"], n["tiktok"]["followers"]), (2, 301, 150.5, 7))
        self.assertEqual((n["instagram"]["source"], n["instagram"]["views"], n["instagram"]["followers"]), ("instagram api", 50, 4))
        self.assertEqual((n["youtube"]["views"], n["youtube"]["followers"], n["youtube"]["retention_curves"]), (30, 16, 2))
        one = v["videos"]["one"]
        self.assertEqual(one["tiktok"]["url"], TT + "111")
        self.assertEqual(one["tiktok"]["avg_watch_s"], 3.5)
        self.assertEqual(one["tiktok"]["retention"], {"1s": 0.8, "2s": 0.6, "3s": 0.4, "5s": None, "10s": None, "20s": None, "30s": None})
        self.assertEqual((one["instagram"]["saves"], one["instagram"]["avg_watch_s"]), (2, 5))
        self.assertEqual((one["youtube"]["engaged_share"], one["youtube"]["relative_retention"]), (0.75, {"start": 0.46, "end": 0.7}))
        self.assertEqual(self.record()["taken_at"], "2026-01-31T12:00:00.000Z")

    def test_a_video_without_address_is_found_by_the_id_of_the_publishing_tool(self):
        self.run_stats()
        self.assertEqual(self.record()["videos"]["videos"]["two"]["tiktok"]["views"], 201)

    def test_an_absent_figure_is_not_a_zero(self):
        self.run_stats()
        v = self.record()["videos"]
        self.assertIsNone(v["videos"]["two"]["tiktok"]["likes"])
        self.assertIsNone(v["networks"]["tiktok"]["comments"])
        self.assertIsNone(v["videos"]["two"]["youtube"]["shares"])

    def test_posts_that_the_list_does_not_hold_are_reported(self):
        self.run_stats()
        self.assertEqual(sorted(self.record()["videos"]["posts_not_in_video_published"]), [IG + "ZZZ", TT + "999"])
        self.assertIn(TT + "999", self.out)

    def test_youtube_leaves_out_a_scheduled_video_and_one_of_another_channel(self):
        self.run_stats()
        v = self.record()["videos"]
        self.assertEqual(v["networks"]["youtube"]["not_public"], ["later"])
        self.assertEqual({s for s, x in v["videos"].items() if "youtube" in x}, {"one", "two"})

    def test_quick_makes_no_call_per_video(self):
        self.run_stats("--quick")
        reports = [p for u, p, _ in self.web.calls if u == stats.ANALYTICS]
        self.assertEqual(len(reports), 2)
        self.assertNotIn("retention_curves", self.record()["videos"]["networks"]["youtube"])

    def test_instagram_through_zernio(self):
        self.settings(accounts={"instagram": {"publish": "meta/me", "stats": "zernio/me"}})
        self.assertEqual(self.run_stats(), 0, self.err)
        n = self.record()["videos"]
        self.assertEqual((n["networks"]["instagram"]["source"], n["videos"]["one"]["instagram"]["skip_rate"]), ("zernio", 40.3))
        self.assertEqual(list(n["networks"]), ["instagram"])
        self.assertNotIn("TT 2 s", self.out)


class Failures(Case):
    def test_a_network_down_is_missing_with_its_reason_and_the_others_are_read(self):
        self.assertEqual(self.run_stats(web=Web(down=["zernio"])), 2)
        v = self.record()["videos"]
        self.assertEqual((v["missing_networks"], list(v["networks"])), (["tiktok"], ["instagram", "youtube"]))
        self.assertIn("HTTP 500", v["missing_reasons"]["tiktok"])
        self.assertIn("no access", self.out)

    def test_nothing_is_written_when_no_network_answers(self):
        self.assertEqual(self.run_stats(web=Web(down=["https://"])), 2)
        self.assertFalse((self.root / "stats").exists())

    def test_several_accounts_need_a_name(self):
        web = Web(accounts=("me", "you"))
        self.assertEqual(self.run_stats(web=web), 2)
        self.assertIn("channel.handles.tiktok", self.err)
        self.settings(handles={"tiktok": "@me", "instagram": "me"})
        self.assertEqual(self.run_stats(web=web), 0, self.err)

    def test_a_service_that_cannot_give_the_figures(self):
        self.settings(accounts={"tiktok": "meta/me", "youtube": {"publish": "youtube/me"}})
        self.assertEqual(self.run_stats(), 2)
        self.assertIn("possible: zernio", self.err)
        self.assertIn("names no connection for `stats`", self.err)

    def test_settings_to_fix_stop_before_any_call(self):
        for changes, said in (({"accounts": {}}, "channel.accounts is missing"), ({"accounts": {"myspace": "a/b"}}, "unknown network"),
                              ({"accounts": {"tiktok": "zernio"}}, "expected"), ({"published": None}, "channel.published is missing"),
                              ({"published": "absent.json"}, "with {} in it"), ({"stats": "../elsewhere"}, "leaves the repository")):
            with self.subTest(said):
                self.settings(**changes)
                self.assertEqual(self.run_stats(), 1)
                self.assertIn(said, self.err)
                self.assertEqual(self.web.calls, [])


class Files(Case):
    def test_dry_run_and_json(self):
        self.assertEqual(self.run_stats("--dry-run", "--json"), 0)
        self.assertEqual(json.loads(self.out)["videos"]["status"], "ok")
        self.assertFalse((self.root / "stats").exists())

    def test_the_keys_of_another_tool_stay_in_the_record_of_today(self):
        (self.root / "stats").mkdir()
        (self.root / "stats" / "2026-01-31.json").write_text('{"site": {"users": 3}, "videos": {"old": true}}')
        self.run_stats()
        self.assertEqual(self.record()["site"], {"users": 3})
        self.assertNotIn("old", self.record()["videos"])

    def test_against_the_newest_record_before_today(self):
        (self.root / "stats").mkdir()
        for date, views in (("2026-01-01", 1), ("2026-01-30", 300), ("2026-01-31", 999)):
            (self.root / "stats" / f"{date}.json").write_text(json.dumps({"videos": {"networks": {"tiktok": {"views": views}}}}))
        self.run_stats("--dry-run")
        self.assertIn("against 2026-01-30", self.out)
        self.assertIn("301 (+1)", self.out)

    def test_no_key_is_printed_nor_written_nor_put_in_an_address(self):
        self.run_stats()
        self.assertNotIn("the-secret", self.out + self.err + json.dumps(self.record()))
        self.assertFalse([u for u, params, _ in self.web.calls if "the-secret" in u + json.dumps(params)])


class Pure(unittest.TestCase):
    def test_post_id(self):
        for address, found in ((TT + "12?a=b", "12"), (IG + "A-b_/", "A-b_"), ("https://www.instagram.com/me/reel/AAA/", "AAA"), ("https://youtu.be/abc", "abc"),
                               ("https://www.youtube.com/watch?v=abc&t=1", "abc"), (YT + "abc", "abc"), ("2026-01-01 post zz", None), (None, None)):
            self.assertEqual(ch.post_id(address), found, address)

    def test_rounding_and_median(self):
        self.assertEqual([stats.rounded(x) for x in (0.25, 2.0, None)], [0.3, 2, None])
        self.assertEqual((stats.median([1, None, 3]), stats.median([]), stats.total([None])), (2, None, None))


class Call(unittest.TestCase):
    """channel.call against a local server."""

    def serve(self, *answers):
        import http.server
        import threading
        seen, left = [], list(answers)

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(dict(self.headers))
                code, headers, body = left.pop(0)
                self.send_response(code)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_port}/x", seen

    def test_waits_and_retries_when_the_service_asks_for_it(self):
        url, seen = self.serve((429, {"Retry-After": "0"}, b"{}"), (200, {}, b'{"ok": 1}'))
        self.assertEqual(ch.call("X", url, token="t"), {"ok": 1})
        self.assertEqual([h["Authorization"] for h in seen], ["Bearer t"] * 2)

    def test_the_reason_of_the_service_is_said(self):
        for body, said in ((b'{"error": {"code": 10, "message": "not allowed"}}', "HTTP 400 10 not allowed"),
                           (b'{"error": "invalid_grant", "error_description": "expired"}', "HTTP 400 invalid_grant expired"),
                           (b'{"debug_info": {"retriable": false, "type": "ProcessingFailedError", "message": "Bad file"}}',
                            "HTTP 400 ProcessingFailedError Bad file"),
                           (b'{"other": "' + b"k" * 80 + b'"}', r'HTTP 400 \(unknown answer: {"other": "\[…\]"}\)'),
                           (b"<html><h1>Bad   request</h1>", r"HTTP 400 \(unknown answer: Bad request\)"),
                           (b"<html>", r"HTTP 400 \(no reason given\)")):
            url, _ = self.serve((400, {}, body))
            with self.assertRaisesRegex(ch.Unavailable, said):
                ch.call("X", url)

    def test_a_key_never_follows_a_redirection(self):
        url, seen = self.serve((302, {"Location": "/elsewhere"}, b""))
        with self.assertRaisesRegex(ch.Unavailable, "HTTP 302"):
            ch.call("X", url, token="t")
        self.assertEqual(len(seen), 1)


if __name__ == "__main__":
    unittest.main()
