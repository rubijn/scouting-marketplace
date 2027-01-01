"""motion_takes.py: the pure parts, then find and build on generated videos when ffmpeg is there."""
import importlib.util
import io
import json
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout

P = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "motion_takes.py"
spec = importlib.util.spec_from_file_location("motion_takes", P)
mt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mt)
INFO = {"width": 200, "height": 400, "fps": 30.0, "duration": 4.0}


def cfg(**k):
    return {"versions": [{"key": "a", "file": "a.mp4"}, {"key": "b", "file": "b.mp4"}], "moments": [{"name": "fall", "start": 1, "end": 2}], **k}


class Parts(unittest.TestCase):
    def test_close_differences_are_one_moment(self):
        self.assertEqual(mt.group([10, 11, 15, 60], 30), [(10, 15), (60, 60)])
        self.assertEqual(mt.group([], 30), [])

    def test_zone_stays_inside_the_frame(self):
        self.assertEqual(mt.zone({0, 11}, 10, 195, 400), [0, 0, 40, 40])
        self.assertEqual(mt.zone({9}, 10, 195, 400), [180, 0, 15, 20])

    def test_a_good_file_passes(self):
        mt.check(cfg(crop=[0, 0, 200, 100]), INFO)
        mt.check(cfg(moments=[{"name": "x", "start": 0, "end": 4, "choice": "redo"}]), INFO)

    def test_what_is_refused(self):
        for bad in (cfg(versions=[{"key": "a"}]), cfg(versions=[{"key": "a"}, {"key": "a"}]), cfg(versions=[{"key": "a"}, {"key": "t"}]),
                    cfg(moments=[]), cfg(moments=[{"name": "x", "start": 2, "end": 1}]), cfg(moments=[{"name": "x", "start": 3, "end": 9}]),
                    cfg(moments=[{"name": "x", "start": 0, "end": 1, "choice": "z"}]), cfg(crop=[100, 0, 200, 100])):
            with self.assertRaises(SystemExit, msg=bad):
                mt.check(bad, INFO)

    def test_renders_of_another_shape_are_refused(self):
        mt.same_shape({"a": INFO, "b": {**INFO, "duration": 4.03}})
        for other in ({"width": 100}, {"fps": 24.0}, {"duration": 5.0}):
            with self.assertRaises(SystemExit):
                mt.same_shape({"a": INFO, "b": {**INFO, **other}})


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs ffmpeg")
class Videos(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = pathlib.Path(self.tmp.name).resolve() / "my video"
        (self.d / ".check" / "motion").mkdir(parents=True)
        self.a, self.b = (self.d / ".check" / "motion" / f"{k}.mp4" for k in "ab")
        # a white square that differs between 1 and 2 s only, 40 px further right in b
        for f, x in ((self.a, "60"), (self.b, "if(between(t\\,1\\,1.99)\\,100\\,60)")):
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=200x400:r=30:d=3", "-f", "lavfi", "-i", "color=white:s=40x40:r=30:d=3",
                            "-filter_complex", f"[0][1]overlay=x='{x}':y=200", "-pix_fmt", "yuv420p", "-c:v", "libx264", str(f)], check=True)

    def tearDown(self):
        self.tmp.cleanup()

    def test_find_gives_the_time_and_the_zone(self):
        found = mt.differences(self.a, self.b, mt.probe(self.a))
        self.assertEqual(len(found), 1, found)
        self.assertAlmostEqual(found[0]["start"], 1.0, delta=0.05)
        self.assertAlmostEqual(found[0]["end"], 2.0, delta=0.05)
        x, y, w, h = found[0]["zone"]
        self.assertTrue(x <= 60 and x + w >= 140 and y <= 200 and y + h >= 240 and w <= 120, found)
        self.assertEqual(mt.differences(self.a, self.a, mt.probe(self.a)), [])

    def test_build(self):
        (self.d / "motion-takes.json").write_text(json.dumps({
            "title": "</script> test", "versions": [{"key": "a", "file": ".check/motion/a.mp4", "label": "today"}, {"key": "b", "file": ".check/motion/b.mp4"}],
            "moments": [{"name": "jump", "start": 0.8, "end": 2.2, "look": "the square jumps", "crop": [40, 180, 120, 80]}]}), encoding="utf-8")
        with redirect_stdout(io.StringIO()):
            page = mt.build(self.d)
        text = page.read_text(encoding="utf-8")
        self.assertEqual(text.count("</script>"), 1)
        data = json.loads(re.search(r"const D=(\{.*?\}),M=D", text).group(1))
        self.assertEqual([v["src"] for v in data["versions"]], ["a.mp4", "b.mp4"])
        self.assertEqual((data["crop"], data["fps"]), ([0, 0, 200, 400], 30))

    def test_a_missing_render_is_named(self):
        (self.d / "motion-takes.json").write_text(json.dumps(cfg()), encoding="utf-8")
        with self.assertRaises(SystemExit) as e:
            mt.build(self.d)
        self.assertIn("a.mp4", str(e.exception))


if __name__ == "__main__":
    unittest.main()
