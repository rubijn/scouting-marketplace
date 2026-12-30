"""build_prompteur.py: the words, their times, the cues, and the page built from a small episode."""
import importlib.util
import io
import json
import pathlib
import re
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

P = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "build_prompteur.py"
spec = importlib.util.spec_from_file_location("build_prompteur", P)
bp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bp)


def line(text, *cues, **more):
    return dict({"text": text, "cues": list(cues)}, **more)


def bare(page):
    return re.sub(r"<[^>]+>", "", page)


class Karaoke(unittest.TestCase):
    def test_the_text_is_kept_whole(self):
        for text in ("Toi, tu gardes laquelle\u00a0?", "— Non : « jamais »,  dit-il.", "R&D < tout 😀 ici."):
            page, words = bp.karaoke(line(text))
            self.assertEqual(bare(page), text.replace("&", "&amp;").replace("<", "&lt;"))
            self.assertEqual(page.count('class="w'), len(words))

    def test_stress_inside_a_word_and_across_words(self):
        self.assertIn("l'<em>idée</em>", bp.karaoke(line("C'est l'idée.", emphasis=["idée"]))[0])
        page = bp.karaoke(line("les mêmes mots ici", emphasis=["mêmes mots"]))[0]
        self.assertIn("<em>mêmes</em></span><em> </em>", page)

    def test_same_times_as_the_silent_montage(self):
        text = "Une phrase, puis une autre."
        self.assertEqual([w[0] for w in bp.karaoke(line(text))[1]],
                         [round(d, 3) for d in bp.draft_timing.line_words(text)[1]])

    def test_slow_and_pause_change_the_clock(self):
        text = "un deux trois quatre"
        ref = bp.karaoke(line(text))[1]
        got = bp.karaoke(line(text, {"on": "deux trois", "cue": "slow"}, {"on": "trois", "cue": "pause", "s": 0.5}))[1]
        self.assertEqual([w[1] for w in got], [0, 0, 0.5, 0])
        self.assertEqual(got[0], ref[0])
        self.assertAlmostEqual(got[1][0], ref[1][0] * 1.4, places=2)
        self.assertEqual(bp.karaoke(line(text, {"on": "deux", "cue": "pause"}))[1][1][1], bp.PAUSE)

    def test_signs(self):
        page = bp.karaoke(line("un deux trois", {"on": "deux trois", "cue": "up"}))[0]
        self.assertEqual((page.count("c-up"), page.count("first")), (2, 1))
        self.assertIn("‖", bp.karaoke(line("un deux", {"on": "un", "cue": "pause"}))[0])

    def test_wrong_cues_stop_the_build(self):
        up = {"on": "un", "cue": "up"}
        for cues in ([up] * 3, [{"on": "un", "cue": "loud"}], [{"on": "trois", "cue": "up"}], [{"cue": "up"}],
                     [dict(up, s=1)], [{"on": "un", "cue": "pause", "s": 0}], [{"on": " ", "cue": "up"}]):
            with self.subTest(cues=cues), self.assertRaises(SystemExit):
                bp.karaoke(line("un deux", *cues))

    def test_starts_follow_the_pace_and_the_hold(self):
        words = [[1, 0], [1, 0.5], [2, 0]]
        self.assertEqual(bp.starts(words), [0, 1, 2.5])
        self.assertEqual(bp.starts(words, rate=9), [0, 0.5, 1.5])
        self.assertEqual(bp.starts(words, hold=4), [0, 2, 4.5])


class Page(unittest.TestCase):
    def run_in(self, d, *args):
        out = io.StringIO()
        with mock.patch("sys.argv", ["build_prompteur.py", str(d), *args]), redirect_stdout(out):
            bp.main()
        return out.getvalue()

    def test_init_build_compare(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = pathlib.Path(tmp)
            (d / "narration.md").write_text("# A & B\n\n## One\n\nUn deux trois.\n> a note\nQuatre cinq.\n", encoding="utf-8")
            self.run_in(d, "--init")
            data = json.loads((d / "prompteur.json").read_text(encoding="utf-8"))
            del data["lines"][0]["cues"]  # a file written before the cues
            (d / "prompteur.json").write_text(json.dumps(data), encoding="utf-8")
            self.run_in(d)
            page = (d / "prompteur.html").read_text(encoding="utf-8")
            self.assertIn("<title>Prompteur · A &amp; B</title>", page)
            self.assertNotIn("/*__DATA__*/", page)
            self.assertNotRegex(page, r"https?://")

            rec = {"lines": []}
            for l in data["lines"]:
                s = bp.starts(bp.karaoke(l)[1])
                rec["lines"].append({"text": l["text"], "words": [[w, 5 + x, 6 + x] for w, x in zip(l["text"].split(), s)]})
            (d / "timing.json").write_text(json.dumps(rec), encoding="utf-8")
            self.assertIn("100% of 3 words", self.run_in(d, "--compare", "timing.json"))
            rec["lines"][1]["words"][1][1] += 1
            (d / "timing.json").write_text(json.dumps(rec), encoding="utf-8")
            self.assertIn("NOT met", self.run_in(d, "--compare", "timing.json"))


if __name__ == "__main__":
    unittest.main()
