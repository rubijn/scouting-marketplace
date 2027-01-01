"""todo_review.py: what it reads, what it refuses, what it writes and what it puts back."""
import importlib.util
import io
import json
import pathlib
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "todo_review.py"
spec = importlib.util.spec_from_file_location("todo_review", SCRIPT)
tr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tr)

DAY = "2026-03-20"


def note(action="test", status="todo", priority="medium", rating="3", created="2026-03-01", lab="",
         extra="", summary="Try it once", body="## Steps\n\n- [ ] Run it\n\n## Log\n"):
    return (f'---\ncategories:\n  - "[[Todo]]"\ntags:\n  - todo\n  - todo/{action}\n{extra}  - locale/en\n'
            f'status: {status}\nlab: "{lab}"\npriority: {priority}\ncreated_at: {created}\ndone_at: ""\n'
            f'rating: {rating}\nsummary: "{summary}"\n---\n\n{body}')


class Review(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.vault, self.run_dir = pathlib.Path(tmp.name) / "my-vault", pathlib.Path(tmp.name) / "run"
        (self.vault / "todo").mkdir(parents=True)
        self.write("Pan A - test", note(created="2026-03-04"))
        self.write("Pan B - test", note(created="2026-03-02", rating="5"))
        self.write("Pan C - test", note())
        self.write("Pan A - article", note(action="write"))
        self.write("Old - test", note(status="done"))

    def write(self, name, text):
        (self.vault / "todo" / f"{name}.md").write_text(text, encoding="utf-8")

    def read(self, name):
        return (self.vault / "todo" / f"{name}.md").read_text(encoding="utf-8")

    def cli(self, *args):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(out):
            code = tr.main([str(a) for a in args])
        return code, out.getvalue()

    def step(self, command, *args):
        return self.cli(command, "--vault", self.vault, "--run", self.run_dir, "--date", DAY, *args)

    def plan(self, draft=None, **plan):
        self.step("inventory")
        if draft:
            (self.run_dir / "pans.md").write_text(draft, encoding="utf-8")
        (self.run_dir / "plan.json").write_text(json.dumps(plan), encoding="utf-8")

    def draft(self, members=("Pan A - test", "Pan B - test"), **kw):
        kw = {"created": "2026-03-02", "rating": "5", "extra": "  - todo/group\n", **kw}
        return note(body="## Question\n\nWhich pan?\n\n" + "\n".join(f"- [[{m}]]" for m in members) + "\n\n## Log\n", **kw)

    GROUP = {"name": "Pans - group", "draft": "pans.md", "members": ["Pan A - test", "Pan B - test"]}

    def snapshot(self):
        return {p.name: p.read_text(encoding="utf-8") for p in (self.vault / "todo").glob("*.md")}

    def refused(self, words):
        before = self.snapshot()
        code, out = self.step("apply")
        self.assertEqual(code, 1, out)
        self.assertIn(words, out)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.vault / tr.RECORDS).exists())

    def test_inventory_lists_open_todos_only(self):
        code, out = self.step("inventory")
        text = (self.run_dir / "inventory.md").read_text(encoding="utf-8")
        self.assertEqual(code, 0)
        self.assertIn("open 4 · shown in Open 3", out)
        self.assertIn("**Pan A - test** (medium · 16d", text)
        self.assertNotIn("Old - test", text)

    def test_group_then_undo_restores_every_byte(self):
        before = self.snapshot()
        self.plan(self.draft(), groups=[self.GROUP])
        code, out = self.step("apply")
        self.assertEqual(code, 0, out)
        self.assertIn("Open view: 3 -> 2", out)
        self.assertIn('group: "[[Pans - group]]"\npriority: medium', self.read("Pan A - test"))
        self.assertIn("status: todo", self.read("Pan A - test"))
        code, out = self.cli("undo", "--vault", self.vault, "--record", f"{tr.RECORDS}/{DAY}.json")
        self.assertEqual((code, self.snapshot()), (0, before), out)

    def test_undo_keeps_later_edits(self):
        self.plan(self.draft(), groups=[self.GROUP])
        self.step("apply")
        self.write("Pan A - test", self.read("Pan A - test").replace("- [ ] Run it", "- [x] Run it"))
        self.write("Pans - group", self.read("Pans - group") + "- a result\n")
        code, out = self.cli("undo", "--vault", self.vault, "--record", f"{tr.RECORDS}/{DAY}.json")
        self.assertEqual(code, 1)
        self.assertIn("group edited since, kept", out)
        self.assertIn("- [x] Run it", self.read("Pan A - test"))
        self.assertNotIn("group:", self.read("Pan A - test"))

    def test_adding_to_an_existing_group(self):
        self.write("Pans - group", self.draft(members=("Pan A - test",)))
        self.write("Pan A - test", note(created="2026-03-04").replace("priority:", 'group: "[[Pans - group]]"\npriority:'))
        before = self.snapshot()
        self.plan(self.draft(), groups=[{**self.GROUP, "members": ["Pan B - test"]}])
        code, out = self.step("apply")
        self.assertEqual(code, 0, out)
        self.assertIn("[[Pan B - test]]", self.read("Pans - group"))
        self.cli("undo", "--vault", self.vault, "--record", f"{tr.RECORDS}/{DAY}.json")
        self.assertEqual(self.snapshot(), before)

    def test_duplicate_close_and_priority(self):
        before = self.snapshot()
        self.plan(duplicates=[{"name": "Pan A - test", "keep": "Pan B - test", "reason": "Same task"}],
                  close=[{"name": "Pan C - test", "status": "done", "reason": "Already answered"}],
                  priorities=[{"name": "Pan B - test", "to": "high", "reason": "Due in May"}])
        code, out = self.step("apply")
        self.assertEqual(code, 0, out)
        a = self.read("Pan A - test")
        self.assertIn("status: dropped", a)
        self.assertIn(f"done_at: {DAY}", a)
        self.assertTrue(a.endswith(f"## Log\n\n- {DAY} — Same task\n"), a)
        self.assertIn("status: done", self.read("Pan C - test"))
        self.assertIn("priority: high", self.read("Pan B - test"))
        self.assertIn("rating: 5", self.read("Pan B - test"))
        self.cli("undo", "--vault", self.vault, "--record", f"{tr.RECORDS}/{DAY}.json")
        self.assertEqual({k: v.rstrip() for k, v in self.snapshot().items()}, {k: v.rstrip() for k, v in before.items()})

    def test_a_note_changed_since_the_inventory_stops_everything(self):
        self.plan(self.draft(), groups=[self.GROUP])
        self.write("Pan A - test", note(created="2026-03-04", status="doing", lab="labs/pan-a"))
        self.refused("changed since the inventory")

    def test_work_under_way_joins_only_a_group_with_the_same_lab(self):
        self.write("Pan A - test", note(created="2026-03-04", status="doing", lab="labs/pans"))
        self.plan(self.draft(), groups=[self.GROUP])
        self.refused("is under way")
        self.plan(self.draft(status="doing", lab="labs/pans"), groups=[self.GROUP])
        self.assertEqual(self.step("check")[0], 0)

    def test_what_a_group_draft_must_hold(self):
        for draft, words in ((self.draft(members=("Pan A - test",)), "does not link [[Pan B - test]]"),
                             (self.draft(extra=""), "needs the tags"),
                             (self.draft(created="2026-03-04"), "the oldest member's, 2026-03-02"),
                             (self.draft(rating="3"), "the highest of its members, 5")):
            with self.subTest(words):
                self.plan(draft, groups=[self.GROUP])
                self.refused(words)

    def test_one_fate_per_todo_and_known_names(self):
        self.plan(self.draft(), groups=[self.GROUP], close=[{"name": "Pan A - test", "status": "done", "reason": "x"}])
        self.refused("is used twice")
        self.plan(close=[{"name": "Nope", "status": "done", "reason": "x"}])
        self.refused("no todo named 'Nope'")
        self.plan(close=[{"name": "Old - test", "status": "done", "reason": "x"}])
        self.refused("already done")

    def test_a_reason_is_required(self):
        self.plan(close=[{"name": "Pan A - test", "status": "done"}])
        self.refused("missing reason")

    def test_seven_todos_are_too_many(self):
        names = [f"Pot {i}" for i in range(7)]
        for n in names:
            self.write(n, note())
        self.plan(self.draft(members=names, created="2026-03-01", rating="3"), groups=[{**self.GROUP, "members": names}])
        self.refused("6 at most")

    def test_high_limit_blocks_a_rise_and_warns_on_an_old_excess(self):
        up = [{"name": n, "to": "high", "reason": "x"} for n in ("Pan A - test", "Pan B - test")]
        self.plan(priorities=up)
        code, out = self.step("check", "--max-high", "1")
        self.assertEqual(code, 1, out)
        self.assertIn("2 todos would be high", out)
        for n in ("Pan A - test", "Pan B - test", "Pan C - test"):
            self.write(n, note(priority="high"))
        self.plan(priorities=[{"name": "Pan C - test", "to": "low", "reason": "x"}])
        code, out = self.step("check", "--max-high", "1")
        self.assertEqual(code, 0, out)
        self.assertIn("warning: 2 todos would be high", out)

    def test_a_refusal_is_remembered(self):
        self.plan(refused=[{"kind": "close", "names": ["Pan C - test"], "reason": "I still want it"}])
        self.assertEqual(self.step("apply")[0], 0)
        self.plan(close=[{"name": "Pan C - test", "status": "dropped", "reason": "x"}])
        self.assertIn(f"was refused on {DAY}", self.step("check")[1])
        self.assertIn("I still want it", (self.run_dir / "inventory.md").read_text(encoding="utf-8"))

    def test_open_members_of_a_closed_group_are_listed(self):
        self.write("Pans - group", self.draft(status="done"))
        self.write("Pan A - test", note().replace("priority:", 'group: "[[Pans - group]]"\npriority:'))
        self.step("inventory")
        self.assertIn("**Pan A - test** → Pans - group (done)", (self.run_dir / "inventory.md").read_text(encoding="utf-8"))

    def test_decomposed_accents_in_names(self):
        self.write("Poe\u0302le - test", note())
        self.plan(close=[{"name": "Po\u00eale - test", "status": "dropped", "reason": "x"}])
        self.assertEqual(self.step("check")[0], 0)

    TABLE = ("## Question\n\nWhich pan?\n\n## Measures\n\n| Case | Time |\n| --- | --- |\n| [[Egg]] | 3 min |\n\n"
             "## Candidates\n\n| Order | Candidate | Todo | Why | Verdict |\n| --- | --- | --- | --- | --- |\n"
             "| — | [[Old pan\\|the old one]] | none | reference | fine |\n"
             "| 1 | [[Pan A]] | [[Pan A - test]] | here | |\n| 2 | [[Pan C]] | none | seen | |\n\n## Log\n")

    def group(self, body=None, **kw):
        self.write("Pans - group", note(extra="  - todo/group\n  - kitchen\n", body=body or self.TABLE, **kw))
        self.write("Pan A - test", note().replace("priority:", 'group: "[[Pans - group]]"\npriority:'))

    def attach(self, todo="Pan B - test", *args):
        return self.cli("attach", "--vault", self.vault, "--todo", todo, "--group", "Pans - group",
                        "--why", "lighter | cheaper", "--date", DAY, *args)

    def test_groups_prints_the_questions(self):
        self.group()
        code, out = self.cli("groups", "--vault", self.vault)
        self.assertEqual(code, 0)
        self.assertIn("last review never · 4 open todos", out)
        self.assertIn("## Pans - group\n1/6 members · todo · kitchen\nWhich pan?", out)

    def test_attach_adds_a_row_to_the_candidates(self):
        self.group()
        self.write("Pan B - test", note().replace("priority:", 'group: ""\nsource: "[[Pan B]]"\npriority:'))
        code, out = self.attach()
        self.assertEqual(code, 0, out)
        self.assertIn("2/6 members", out)
        text = self.read("Pans - group")
        self.assertIn("| 2 | [[Pan C]] | none | seen | |\n"
                      "| 3 | [[Pan B]] | [[Pan B - test]] | lighter \\| cheaper |  |\n\n## Log", text)
        self.assertTrue(text.endswith(f"- {DAY} — [[Pan B - test]]: lighter | cheaper\n"), text)
        member = self.read("Pan B - test")
        self.assertEqual(member.count("group:"), 1)
        self.assertIn('group: "[[Pans - group]]"', member)
        self.assertEqual(self.attach()[0], 1)

    def test_attach_fills_the_row_of_a_candidate_without_todo(self):
        self.group()
        self.assertEqual(self.attach("Pan C - test", "--candidate", "[[Pan C]]")[0], 0)
        text = self.read("Pans - group")
        self.assertIn("| 2 | [[Pan C]] | [[Pan C - test]] | seen |  |", text)
        self.assertNotIn("| 3 |", text)
        self.assertIn("[[Old pan\\|the old one]]", text)

    def test_attach_refuses_and_writes_nothing(self):
        cases = {"under way": lambda: self.write("Pan B - test", note(status="doing", lab="x")),
                 "is closed": lambda: self.write("Pan B - test", note(status="done")),
                 "not an open group": lambda: self.group(status="done"),
                 "no candidates table": lambda: self.group(body="## Question\n\nWhich pan?\n"),
                 "already has 6": lambda: [self.write(f"M{i} - test", note().replace(
                     "priority:", 'group: "[[Pans - group]]"\npriority:')) for i in range(5)]}
        for words, prepare in cases.items():
            with self.subTest(words):
                self.group()
                self.write("Pan B - test", note())
                prepare()
                before = self.snapshot()
                code, out = self.attach()
                self.assertEqual((code, self.snapshot()), (1, before))
                self.assertIn(words, out)

    def test_a_backlog_filed_late_counts_as_new(self):
        self.plan(close=[{"name": "Pan C - test", "status": "done", "reason": "Answered"}])
        self.step("apply")
        for i in range(26):  # created_at is before the review
            self.write(f"Late {i} - test", note(created="2026-02-01"))
        code, out = self.cli("groups", "--vault", self.vault)
        self.assertIn(f"last review {DAY} · 26 open todos written since; a review is due", out)
        self.assertIn("created since 26", self.step("inventory")[1])

    def test_a_record_without_names_falls_back_on_the_dates(self):
        (self.vault / tr.RECORDS).mkdir(parents=True)
        (self.vault / tr.RECORDS / "2026-03-03.json").write_text('{"date": "2026-03-03"}', encoding="utf-8")
        self.assertIn("· 1 open todos written since", self.cli("groups", "--vault", self.vault)[1])

if __name__ == "__main__":
    unittest.main()
