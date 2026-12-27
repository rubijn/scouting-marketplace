"""Pure parts of benchmark.py: no network, no video."""
import importlib.util
import io
import json
import pathlib
import tempfile
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace

P = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "benchmark.py"
spec = importlib.util.spec_from_file_location("benchmark", P)
benchmark = importlib.util.module_from_spec(spec)
spec.loader.exec_module(benchmark)


def videos(account, views, date="20260101"):
    return [dict(account=account, views=v, followers=1000.0, duration=20.0, date=date, id=f"{account}{i}", url=f"https://example.com/{account}/{i}", title="t")
            for i, v in enumerate(views)]


class Listing(unittest.TestCase):
    def test_addresses(self):
        self.assertEqual(benchmark.listing_url("https://www.youtube.com/@some.channel/", "shorts"), "https://www.youtube.com/@some.channel/shorts")
        self.assertEqual(benchmark.listing_url("https://www.youtube.com/@some.channel/videos", "shorts"), "https://www.youtube.com/@some.channel/videos")
        self.assertEqual(benchmark.listing_url("https://www.tiktok.com/@someone", "shorts"), "https://www.tiktok.com/@someone")
        self.assertEqual(benchmark.slug("https://www.youtube.com/@some.channel/shorts"), "some.channel")

    def test_a_line_without_counters_is_left_out(self):
        text = "120\t3000\t21\t20260102\tabc\thttps://example.com/abc\tA title\twith a tab\nNA\tNA\tNA\tNA\tdef\thttps://example.com/def\tNo counters\n90\tNA\t15.5\tNA\tghi\thttps://example.com/ghi\tOk\n"
        rows = benchmark.parse_listing(text, "acc")
        self.assertEqual([(r["id"], r["views"], r["followers"], r["duration"], r["date"]) for r in rows], [("ghi", 90, None, 15.5, "")])

    def test_stats_of_an_account(self):
        s = benchmark.account_stats(videos("a", [100, 200, 300, 400, 5000]))
        self.assertEqual((s["n"], s["median"], s["best"], s["very_viewed"]), (5, 300, 5000, 1))


class Sampling(unittest.TestCase):
    def setUp(self):
        self.rows = videos("a", range(100, 1300, 100)) + videos("b", range(10, 130, 10)) + videos("a", [999999], date="20260301")

    def test_most_and_least_of_each_account_under_shuffled_codes(self):
        key = benchmark.pick_sample(self.rows, 3, 3, False, 40, "20260201", seed=1)
        self.assertEqual(len(key), 12)
        a = sorted((v["views"], v["group"], v["rank"]) for v in key.values() if v["account"] == "a")
        self.assertEqual(a, [(100, "least", 0), (200, "least", 9), (300, "least", 18), (1000, "most", 82), (1100, "most", 91), (1200, "most", 100)])
        self.assertNotIn(999999, [v["views"] for v in key.values()])  # too recent: its counter still moves
        self.assertNotEqual([v["account"] for v in key.values()], sorted(v["account"] for v in key.values()))  # codes do not follow the accounts
        self.assertEqual(key, benchmark.pick_sample(self.rows, 3, 3, False, 40, "20260201", seed=1))

    def test_all_with_a_cap(self):
        key = benchmark.pick_sample(self.rows, 0, 0, True, 5, "20260201", seed=2)
        self.assertEqual(sorted(v["account"] for v in key.values()), ["a"] * 5 + ["b"] * 5)


class Curves(unittest.TestCase):
    def test_hold_is_relative_to_the_start(self):
        points = [[0.5, 0.8], [1.5, 1.0], [2.5, 0.6], [3.5, 0.5], [4.5, 0.2]]
        self.assertEqual((benchmark.hold(points, 1), benchmark.hold(points, 3)), (80, 60))
        self.assertIsNone(benchmark.hold([], 3))


class Comparing(unittest.TestCase):
    def setUp(self):
        self.account = {f"V{i}": ("a" if i < 8 else "b") for i in range(16)}
        self.rank = {c: float(100 * (i % 8) / 7) for i, c in enumerate(self.account)}
        self.strong = {c: int(self.rank[c] > 50) for c in self.account}   # the trait sits on the best half of each account
        self.none = {c: i % 2 for i, c in enumerate(self.account)}        # the trait alternates: no link with the rank

    def test_a_trait_on_the_best_half_shows_and_an_alternating_one_does_not(self):
        diff, used = benchmark.effect(self.strong, self.rank, self.account)
        self.assertEqual((round(diff), used), (57, ["a", "b"]))
        self.assertLess(benchmark.chance(self.strong, self.rank, self.account, diff, rounds=500), 0.05)
        flat, _ = benchmark.effect(self.none, self.rank, self.account)
        self.assertGreater(benchmark.chance(self.none, self.rank, self.account, flat, rounds=500), 0.2)

    def test_an_account_with_one_video_on_a_side_is_not_counted(self):
        lone = {c: int(c == "V0") if self.account[c] == "a" else self.strong[c] for c in self.account}
        self.assertEqual(benchmark.effect(lone, self.rank, self.account)[1], ["b"])

    def test_only_the_videos_both_readers_agree_on_are_kept(self):
        one = {"V0": {"face": 1, "note": "x"}, "V1": {"face": 0}, "V2": {"face": 1}}
        two = {"V0": {"face": 1}, "V1": {"face": 1}, "V2": {"face": 1}, "V3": {"face": 0}}
        values, share = benchmark.agreed([one, two], "face")
        self.assertEqual((values, round(share, 2)), ({"V0": 1, "V2": 1}, 0.67))
        self.assertEqual(benchmark.agreed([one], "face"), ({"V0": 1, "V1": 0, "V2": 1}, None))

    def test_compare_writes_the_table_with_the_measured_traits(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = pathlib.Path(tmp)
            key = {c: dict(account=self.account[c], rank=self.rank[c], views=1, id=c, url="https://example.com/" + c) for c in self.account}
            (run / "key.json").write_text(json.dumps(key), encoding="utf-8")
            (run / "measures.json").write_text(json.dumps({c: dict(cuts_3s=[1.2] if self.strong[c] else [], first_motion=0.1) for c in self.account}), encoding="utf-8")
            (run / "r1.json").write_text(json.dumps({c: {"face_at_0s": self.strong[c], "note": "n"} for c in self.account}), encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                benchmark.cmd_compare(SimpleNamespace(run=run, readings=[run / "r1.json"]))
            page = (run / "compare.md").read_text(encoding="utf-8")
            self.assertIn("| face_at_0s | 8 | 8 | +57 | 0.00 | 2 | - |", page)
            self.assertIn("| cut_before_3s | 8 | 8 | +57 |", page)
            self.assertIn("| moves_before_half_second | 16 | 0 | too few | - | 0 | - |", page)
            self.assertNotIn("attention held", page)


if __name__ == "__main__":
    unittest.main()
