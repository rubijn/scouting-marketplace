"""Pure parts of the voice-takes script (no audio, no model)."""
import importlib.util
import io
import json
import pathlib
import sys
import tempfile
import types
import unittest
from array import array
from contextlib import redirect_stdout
from unittest import mock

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


class SplitAgain(unittest.TestCase):
    """The real cmd_split; only the sound and the model are replaced."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = pathlib.Path(tmp.name)
        self.work = self.d / ".check/takes"
        self.write(LINES[:2])

    def write(self, lines):
        (self.d / "narration.md").write_text("# Essai\n\n" + "\n".join(lines) + "\n", encoding="utf-8")

    def split(self, said=" ".join(LINES[:2])):
        heard = [types.SimpleNamespace(word=w["w"], start=w["s"], end=w["e"]) for w in words(said)]
        model = types.SimpleNamespace(transcribe=lambda *a, **k: ([types.SimpleNamespace(words=heard)], None))
        measured = {"lufs": -20.0, "crete": -3.0, "ton": 5.0, "pauses": [], "sature": False}
        fakes = {"recordings": lambda d, raw: [d / "MIC1.wav"], "load": lambda *a: array("f", [0.0] * 10), "envelope": lambda x: [],
                 "missed_voice": lambda env, ws: [], "bounds": lambda env, ws, i, j: (ws[i]["s"], ws[j - 1]["e"]),
                 "measure": lambda x: dict(measured), "open_model": lambda *a: model,
                 "ff": lambda *a, **k: pathlib.Path(a[-1]).write_bytes(b"cut")}
        out = io.StringIO()
        with mock.patch.multiple(takes, **fakes), redirect_stdout(out):
            takes.cmd_split(self.d, types.SimpleNamespace(raw=None, lang="fr", model=said, device="cpu"))
        return self.lines(), out.getvalue()

    def lines(self):
        return json.loads((self.d / "takes.json").read_text(encoding="utf-8"))["lignes"]

    def add(self, choose=True, **keys):
        data = json.loads((self.d / "takes.json").read_text(encoding="utf-8"))
        line = data["lignes"][0]
        take = {**line["prises"][0], "id": "montée", "wav": "01-main.wav", **keys}
        line["prises"].append(take)
        if choose:
            line["choix"] = take["id"]
        takes.save(self.d, data)
        (self.work / take["wav"]).write_bytes(b"by hand")
        return take

    def test_take_added_by_hand_its_clip_and_its_choice_are_kept(self):
        self.split()
        take = self.add()
        (self.work / "09-9.wav").write_bytes(b"old cut")
        for _ in range(2):
            ls, _ = self.split()
            self.assertEqual([t["id"] for t in ls[0]["prises"]], ["MIC1", "montée"])
            self.assertEqual(ls[0]["prises"][1], take)
            self.assertEqual((ls[0]["choix"], ls[0]["refaire"], ls[1]["choix"]), ("montée", False, "MIC1"))
        self.assertEqual((self.work / "01-main.wav").read_bytes(), b"by hand")
        self.assertEqual(sorted(f.name for f in self.work.glob("*.wav")), ["01-1.wav", "01-main.wav", "02-1.wav"])

    def test_not_chosen_it_is_kept_without_being_proposed(self):
        self.split()
        self.add(choose=False)
        ls, _ = self.split()
        self.assertEqual((ls[0]["choix"], len(ls[0]["prises"])), ("MIC1", 2))

    def test_line_with_only_a_take_added_by_hand(self):
        self.split()
        self.add()
        ls, _ = self.split(LINES[1])
        self.assertEqual(([t["id"] for t in ls[0]["prises"]], ls[0]["choix"], ls[0]["refaire"]), (["montée"], "montée", False))

    def test_a_cut_never_takes_the_id_of_a_take_added_by_hand(self):
        self.split()
        self.add(id="MIC1 n°2")
        ls, _ = self.split(" ".join([LINES[0], LINES[0], LINES[1]]))
        self.assertEqual([(t["id"], t["wav"]) for t in ls[0]["prises"]],
                         [("MIC1 n°1", "01-1.wav"), ("MIC1 n°2 bis", "01-2.wav"), ("MIC1 n°2", "01-main.wav")])
        self.assertEqual(ls[0]["choix"], "MIC1 n°2")

    def test_line_gone_from_the_narration_is_reported(self):
        self.split()
        self.add()
        self.write([LINES[1]])
        ls, out = self.split()
        self.assertEqual([l["texte"] for l in ls], [LINES[1]])
        self.assertIn("NOT kept", out)
        self.assertIn('"wav": "01-main.wav"', out)
        self.assertTrue((self.work / "01-main.wav").exists())


if __name__ == "__main__":
    unittest.main()
