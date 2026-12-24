"""Pure parts of the voice-takes script (no audio, no model)."""
import importlib.util
import io
import json
import pathlib
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stdout

P = pathlib.Path(__file__).resolve().parents[2] / "plugins/vertical-video/skills/voice-takes/scripts/takes.py"
spec = importlib.util.spec_from_file_location("takes", P)
takes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(takes)

LINES = ["Le chat dort sur le toit.", "Il fait treize degrés.", "Tout est sur example point net."]


def words(text):
    return [{"w": " " + w, "s": i * 0.4, "e": i * 0.4 + 0.3} for i, w in enumerate(text.split())]


class Attempts(unittest.TestCase):
    def find(self, text):
        ws = words(text)
        return [(li, " ".join(w["w"].strip() for w in ws[i:j])) for i, j, li, _ in takes.find_attempts(ws, LINES, "fr")]

    def test_every_attempt_in_any_order_without_the_cue(self):
        got = self.find("Il fait 13 degrés. Le chat dort sur le toit. Je reprends. Le chat dort sur le toit.")
        self.assertEqual([li for li, _ in got], [1, 0, 0])
        self.assertNotIn("reprends", " ".join(t for _, t in got))

    def test_misheard_word_still_matches(self):
        self.assertEqual([li for li, _ in self.find("Le chat mort sur le toit.")], [0])

    def test_address_is_heard_with_dots(self):
        self.assertEqual([li for li, _ in self.find("Tout est sur example.net.")], [2])

    def test_unrelated_words_match_nothing(self):
        self.assertEqual(self.find("Bonjour, un deux, un deux, essai micro."), [])


class Gaps(unittest.TestCase):
    def test_only_real_differences(self):
        self.assertEqual(takes.gaps_in_words("Il fait treize degrés.", "il fait 13 degrés", "fr"), [])
        self.assertEqual(takes.gaps_in_words("Voilà ce qui manquait.", "Voilà ce qui manque.", "fr"), ["manquait → manque"])


class MissedVoice(unittest.TestCase):
    def test_voice_without_words_is_reported(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("numpy absent")
        env = np.full(1000, -80.0)
        env[100:200] = env[500:640] = -20
        got = takes.missed_voice(env, [{"w": "oui", "s": 1.0, "e": 2.0}])
        self.assertEqual([(round(a), round(b)) for a, b in got], [(5, 6)])


class Apply(unittest.TestCase):
    def run_apply(self, text):
        d = pathlib.Path(tempfile.mkdtemp())
        (d / ".check/takes").mkdir(parents=True)
        (d / "narration.md").write_text("# Essai\n\n" + "\n".join(LINES[:2]) + "\n")
        t = lambda i: {"id": i, "de": 0, "a": 1, "duree": 1, "pauses": [], "ecarts": [], "sature": False, "wav": "x.wav"}
        line = lambda n: {"n": n, "texte": LINES[n - 1], "choix": "A", "pourquoi": "", "refaire": False, "remarque": "", "prises": [t("A"), t("B n°2")]}
        (d / "takes.json").write_text(json.dumps({"lignes": [line(1), line(2)], "hors_texte": []}))
        old, sys.stdin = sys.stdin, io.StringIO(text)
        try:
            with redirect_stdout(io.StringIO()):
                takes.cmd_apply(d, types.SimpleNamespace())
        finally:
            sys.stdin = old
        return json.loads((d / "takes.json").read_text())["lignes"], (d / ".check/takes/index.html").read_text()

    def test_choices_remarks_and_page(self):
        ls, page = self.run_apply("1: B n°2 · à refaire · plus lent\n2: A\n")
        self.assertEqual((ls[0]["choix"], ls[0]["refaire"], ls[0]["remarque"]), ("B n°2", True, "plus lent"))
        self.assertEqual((ls[1]["choix"], ls[1]["refaire"]), ("A", False))
        self.assertNotIn("/*DATA*/null", page)

    def test_unknown_take_is_refused(self):
        with self.assertRaises(SystemExit):
            self.run_apply("1: C\n")


if __name__ == "__main__":
    unittest.main()
