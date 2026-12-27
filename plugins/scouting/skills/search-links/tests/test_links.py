"""links.py (pure parts and the files it writes) and receiver.py (what it accepts)."""
import importlib.util
import io
import json
import pathlib
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stdout
from http.server import HTTPServer
from types import SimpleNamespace

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"


def module(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


links, receiver = module("links"), module("receiver")

TIKTOK = [{"id": "111", "q": ["cast iron pan"], "author": "pan.fan", "followers": 500, "views": 90000, "likes": 4000, "duration": 14,
           "time": 1767225600, "text": "The pan that\tnever sticks", "ai": 1},
          {"id": "222", "q": ["cast iron pan"], "author": "long.cook", "followers": 80000, "views": 1200, "likes": 30, "duration": 190,
           "time": 1767225600, "text": "Full recipe", "ai": 0}]
YOUTUBE = [{"id": "abcDEF12345", "q": ["cast iron pan"], "kind": "short", "text": "Seasoning in 20 s", "counts": "2,7 M de vues · il y a 1 an"},
           {"id": "zyxWVU98765", "q": ["pan review"], "kind": "video", "text": "Ten pans compared", "author": "Example Kitchen",
            "counts": "12,345 views", "length": "12:34", "age": "3 weeks ago"}]
INSTAGRAM = [{"id": "Cabc123defg", "q": ["cast iron pan"], "author": "iron.daily", "likes": 210, "time": 1767225600, "media": 2,
              "product": "clips", "text": "Comment PAN and I'll send you the recipe"},
             {"id": "Cxyz987uvwx", "q": ["cast iron pan"]}]


def run_folder(tmp):
    run = pathlib.Path(tmp)
    for name, data in (("tiktok", TIKTOK), ("youtube", YOUTUBE), ("instagram", INSTAGRAM)):
        (run / f"raw-{name}.json").write_text(json.dumps(data), encoding="utf-8")
    return run


class Parsing(unittest.TestCase):
    def test_counts_in_several_notations(self):
        for text, want in (("2,7 M de vues", 2_700_000), ("2.7M views", 2_700_000), ("12 k vues", 12_000), ("1 234 vues", 1234),
                           ("12,345 views", 12345), ("1,3 Md de vues", 1_300_000_000), ("345 vues", 345)):
            self.assertEqual(links.count(text), want, text)
        self.assertIsNone(links.count("No views"))
        self.assertIsNone(links.count(None))

    def test_lengths(self):
        self.assertEqual(links.seconds("12:34"), 754)
        self.assertEqual(links.seconds("1:02:03"), 3723)
        self.assertIsNone(links.seconds("LIVE"))

    def test_a_cut_emoji_does_not_break_the_files(self):
        self.assertEqual(links.clean("oops \ud83d"), "oops")


class Records(unittest.TestCase):
    def test_one_record_per_engine(self):
        t = links.record("tiktok", TIKTOK[0])
        self.assertEqual(t["url"], "https://www.tiktok.com/@pan.fan/video/111")
        self.assertEqual((t["date"], t["flags"], t["text"]), ("2026-01-01", ["ai-label"], "The pan that never sticks"))
        s, v = links.record("youtube", YOUTUBE[0]), links.record("youtube", YOUTUBE[1])
        self.assertEqual((s["url"], s["views"], s["date"]), ("https://www.youtube.com/shorts/abcDEF12345", 2_700_000, "il y a 1 an"))
        self.assertEqual((v["url"], v["views"], v["duration"], v["author"]), ("https://www.youtube.com/watch?v=zyxWVU98765", 12345, 754, "Example Kitchen"))
        i, bare = links.record("instagram", INSTAGRAM[0]), links.record("instagram", INSTAGRAM[1])
        self.assertEqual(i["url"], "https://www.instagram.com/reel/Cabc123defg/")
        self.assertEqual((bare["url"], bare["flags"]), ("https://www.instagram.com/p/Cxyz987uvwx/", ["link-only"]))


class Run(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.run = run_folder(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def call(self, fn, **kw):
        out = io.StringIO()
        with redirect_stdout(out):
            fn(SimpleNamespace(run=self.run, **kw))
        return out.getvalue()

    def normalize(self, **kw):
        return self.call(links.cmd_normalize, **{"max_duration": None, "min_views": None, "since": None, **kw})

    def test_normalize_numbers_filters_and_merges_two_exports(self):
        again = [dict(TIKTOK[0], q=["iron skillet"], text="short")]
        (self.run / "raw-tiktok-2.json").write_text(json.dumps(again), encoding="utf-8")
        self.normalize(max_duration=60)
        rows = json.loads((self.run / "links.json").read_text(encoding="utf-8"))
        self.assertEqual([r["n"] for r in rows], list(range(1, 7)))
        first = next(r for r in rows if r["id"] == "111")
        self.assertEqual((sorted(first["queries"]), first["text"]), (["cast iron pan", "iron skillet"], "The pan that never sticks"))
        self.assertEqual(next(r for r in rows if r["id"] == "222")["filtered"], "longer than 60 s")

    def test_batch_shows_only_unread_links(self):
        self.normalize(max_duration=60)
        n = {r["id"]: r["n"] for r in json.loads((self.run / "links.json").read_text(encoding="utf-8"))}
        (self.run / "verdicts.tsv").write_text(f"{n['111']}\tkeep\tshort and on topic\n", encoding="utf-8")
        shown = self.call(links.cmd_batch, size=80)
        self.assertTrue(shown.startswith("3 unread"), shown[:40])
        self.assertNotIn("pan.fan", shown)
        self.assertNotIn("long.cook", shown)

    def test_report_sorts_by_label_and_the_last_verdict_wins(self):
        self.normalize(max_duration=60)
        n = {r["id"]: r["n"] for r in json.loads((self.run / "links.json").read_text(encoding="utf-8"))}
        (self.run / "verdicts.tsv").write_text(
            f"{n['111']}\ttutorial\tfirst thought\n{n['111']}\tKeep\tshort and on topic\n{n['Cabc123defg']}\tbait\tasks for a comment\n", encoding="utf-8")
        self.call(links.cmd_report, keep="keep")
        page = (self.run / "links-tiktok.md").read_text(encoding="utf-8")
        self.assertLess(page.index("## keep (1)"), page.index("## filtered (1)"))
        self.assertEqual((self.run / "links-tiktok.txt").read_text(encoding="utf-8"), "https://www.tiktok.com/@pan.fan/video/111\n")
        self.assertIn("| pan.fan | 500 | 1 | 90k | 180 |", (self.run / "accounts-tiktok.md").read_text(encoding="utf-8"))
        self.assertIn("## unread (1)", (self.run / "links-youtube.md").read_text(encoding="utf-8"))
        self.assertEqual((self.run / "links-instagram.txt").read_text(encoding="utf-8"), "")
        self.assertEqual(len((self.run / "links.tsv").read_text(encoding="utf-8").splitlines()), 7)

    def test_a_pipe_in_an_account_name_keeps_the_columns(self):
        piped = [{"id": "pipePIPE123", "q": ["pan review"], "kind": "video", "text": "Pans | ranked", "author": "Pans | Daily", "counts": "900 views"},
                 {"id": "pipePIPE456", "q": ["pan review"], "kind": "video", "text": "More pans", "author": "Pans | Daily", "counts": "800 views"}]
        (self.run / "raw-youtube.json").write_text(json.dumps(piped), encoding="utf-8")
        self.normalize()
        self.assertIn("| @Pans / Daily |", self.call(links.cmd_batch, size=80))
        n = [r["n"] for r in json.loads((self.run / "links.json").read_text(encoding="utf-8")) if r["engine"] == "youtube"]
        (self.run / "verdicts.tsv").write_text("".join(f"{x}\tkeep\t\n" for x in n), encoding="utf-8")
        self.call(links.cmd_report, keep="keep")
        for page, columns in (("links-youtube.md", 8), ("accounts-youtube.md", 5)):
            lines = [x for x in (self.run / page).read_text(encoding="utf-8").splitlines() if "Pans / Daily" in x]
            self.assertTrue(lines, page)
            self.assertEqual({x.count("|") for x in lines}, {columns + 1}, page)
        self.assertIn("Pans | Daily", (self.run / "links.tsv").read_text(encoding="utf-8"))

    def test_daily_prints_bare_links_never_a_caption(self):
        self.normalize()
        n = {r["id"]: r["n"] for r in json.loads((self.run / "links.json").read_text(encoding="utf-8"))}
        (self.run / "verdicts.tsv").write_text(f"{n['Cabc123defg']}\tkeep\t\n{n['111']}\tkeep\t\n", encoding="utf-8")
        printed = self.call(links.cmd_daily, keep="keep", max=20)
        self.assertEqual(printed, "* https://www.tiktok.com/@pan.fan/video/111\n\n* https://www.instagram.com/reel/Cabc123defg/\n")


class Receiver(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = pathlib.Path(self.tmp.name)
        self.server = HTTPServer(("127.0.0.1", 0), lambda *a: None)
        self.origin = f"http://127.0.0.1:{self.server.server_port}"
        self.server.RequestHandlerClass = receiver.make_handler(self.out, "tok", self.origin, {"last": 0})
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def post(self, path, body, origin=None):
        request = urllib.request.Request(self.origin + path, data=body, method="POST", headers={"Origin": origin or self.origin})
        try:
            with urllib.request.urlopen(request, timeout=5) as answer:
                return answer.status, answer.read().decode()
        except urllib.error.HTTPError as error:
            return error.code, error.read().decode()

    def test_writes_a_list_and_never_overwrites(self):
        body = json.dumps([{"id": "1"}, {"id": "2"}]).encode()
        self.assertEqual(self.post("/tok/save?name=TikTok", body), (200, f"wrote raw-tiktok.json: 2 entries, {len(body)} bytes"))
        self.assertEqual(self.post("/tok/save?name=tiktok", body)[1].split(":")[0], "wrote raw-tiktok-2.json")
        self.assertEqual((self.out / "raw-tiktok.json").read_bytes(), body)

    def test_refuses_a_wrong_token_another_origin_and_what_is_not_a_list(self):
        self.assertEqual(self.post("/nope/save?name=x", b"[]")[0], 403)
        self.assertEqual(self.post("/tok/save?name=x", b"[1]", origin="https://example.com")[0], 403)
        self.assertEqual(self.post("/tok/save?name=x", b"{}")[0], 400)
        self.assertEqual(self.post("/tok/save?name=x", b"not json")[0], 400)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_a_name_cannot_leave_the_run_folder(self):
        self.post("/tok/save?name=../../etc/x", b"[1]")
        self.assertEqual([p.name for p in self.out.iterdir()], ["raw-etcx.json"])


if __name__ == "__main__":
    unittest.main()
