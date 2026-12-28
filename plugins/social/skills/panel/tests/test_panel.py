"""panel.py on made-up items: nothing tells the panel what is tested, and the counts find the real names again."""
import contextlib
import importlib.util
import io
import json
import pathlib
import tempfile
import unittest

P = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "panel.py"
spec = importlib.util.spec_from_file_location("panel_script", P)
panel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(panel)
HEAD = "segment,person,item,question,code\n"


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)
        self.files = []
        for name in ("angry", "happy", "sad"):
            path = self.dir / f"{name}.PNG"
            path.write_text(name)
            self.files.append(str(path))
        self.run_dir = self.dir / "run"

    def call(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = panel.main([str(a) for a in argv])
        return code, out.getvalue(), err.getvalue()

    def key(self):
        return json.loads((self.dir / "run.key.json").read_text())

    def codes(self, text):
        path = self.dir / "codes.csv"
        path.write_text(HEAD + text)
        return path

    def test_neutral_names_and_the_key_outside(self):
        self.assertEqual(self.call("prepare", self.run_dir, *self.files)[0], 0)
        found = sorted(str(p.relative_to(self.run_dir)) for p in self.run_dir.rglob("*") if p.is_file())
        self.assertEqual(found, [f"{s}/Q{q}.png" for s in (1, 2, 3) for q in (1, 2, 3)])

    def test_the_key_tells_the_truth(self):
        self.call("prepare", self.run_dir, *self.files)
        for segment, order in self.key().items():
            for place, name in order.items():
                self.assertEqual((self.run_dir / segment / f"{place}.png").read_text(), pathlib.Path(name).read_text())

    def test_no_item_twice_at_the_same_place(self):
        self.call("prepare", self.run_dir, *self.files)
        for place in ("Q1", "Q2", "Q3"):
            self.assertEqual(len({order[place] for order in self.key().values()}), 3)

    def test_first_is_first_for_everyone_and_the_rest_turns(self):
        self.call("prepare", self.run_dir, *self.files, "--first", self.files[1], "--segments", 2)
        self.assertEqual({order["Q1"] for order in self.key().values()}, {self.files[1]})
        self.assertEqual(len({order["Q2"] for order in self.key().values()}), 2)

    def test_one_item_only(self):
        self.assertEqual(self.call("prepare", self.run_dir, self.files[0], "--first", self.files[0])[0], 0)
        self.assertEqual(self.key()["3"], {"Q1": self.files[0]})

    def test_lines(self):
        texts = self.dir / "openings.txt"
        texts.write_text("Première, phrase\n\nDeuxième phrase\n", encoding="utf-8")
        self.assertEqual(self.call("prepare", self.run_dir, "--lines", texts, "--segments", 2)[0], 0)
        self.assertEqual((self.run_dir / "2" / "Q1.txt").read_text(encoding="utf-8"), "Deuxième phrase\n")

    def test_refusals(self):
        other = self.dir / "x.jpg"
        other.write_text("x")
        for argv in ((*self.files, other), (self.files[0], self.files[0]), (self.dir / "none.png",), (), (*self.files, "--segments", 0),
                     (self.files[0], "--first", self.files[1])):
            self.assertEqual(self.call("prepare", self.run_dir, *argv)[0], 1, argv)
            self.assertFalse(self.run_dir.exists(), argv)

    def test_a_panel_is_never_overwritten(self):
        self.call("prepare", self.run_dir, *self.files)
        before = self.key()
        self.assertEqual(self.call("prepare", self.run_dir, self.files[0])[0], 1)
        self.assertEqual(self.key(), before)

    def test_count_adds_up_the_same_item_across_segments(self):
        self.call("prepare", self.run_dir, *self.files, "--segments", 2)
        angry = {s: next(q for q, n in order.items() if n == self.files[0]) for s, order in self.key().items()}
        self.assertNotEqual(angry["1"], angry["2"])
        code, out, _ = self.call("count", self.run_dir, self.codes(f"1,Ann,{angry['1']},stay,stays\n2,Bob,{angry['2']},stay,stays\n"))
        self.assertEqual(code, 0)
        self.assertIn("| angry.PNG | stays | 1 | 1 | 2 |", out)
        self.assertNotIn("Incomplete", out)

    def test_count_keeps_a_text_whole(self):
        texts = self.dir / "openings.txt"
        texts.write_text("24/24, really\nand/or\n")
        self.call("prepare", self.run_dir, "--lines", texts, "--segments", 1)
        out = self.call("count", self.run_dir, self.codes("1,Ann,Q1,opens,opens\n"))[1]
        self.assertIn("| 24/24, really | opens |", out)

    def test_count_a_choice_of_none(self):
        self.call("prepare", self.run_dir, *self.files)
        out = self.call("count", self.run_dir, self.codes("1,Ann,Q1,opens,opens\n1,Bob,-,opens,opens\n"))[1]
        self.assertIn("| (none) | opens | 1 | 0 | 0 | 1 |", out)
        self.assertIn("segment 1: 2", out)
        self.assertNotIn("Incomplete", out)

    def test_count_says_who_is_incomplete(self):
        self.call("prepare", self.run_dir, *self.files)
        out = self.call("count", self.run_dir, self.codes(
            "1,Ann,Q1,sees,face\n1,Ann,Q2,sees,face\n1,Bob,Q1,sees,face\n1,Bob,Q1,opens,opens\n"))[1]
        self.assertIn("Incomplete: Bob (segment 1, 1 of 2)", out)
        self.assertIn("Incomplete: Ann (segment 1, 0 of 1)", out)

    def test_count_refuses_what_it_cannot_place(self):
        self.call("prepare", self.run_dir, *self.files)
        for bad in ("1,Ann,Q9,stay,stays\n", "9,Ann,Q1,stay,stays\n", "1,Ann,Q1,stay,\n", "1,Ann,Q1,stay,a,b\n",
                    "1,Ann,Q1,stay,stays\n1,Ann,Q1,stay,scrolls\n"):
            self.assertEqual(self.call("count", self.run_dir, self.codes(bad))[0], 1, bad)


if __name__ == "__main__":
    unittest.main()
