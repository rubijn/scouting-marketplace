"""The review page of a video: shots of both storyboard formats, and a real extraction when ffmpeg is there."""
import importlib.util
import io
import json
import pathlib
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr

P = pathlib.Path(__file__).resolve().parents[2] / "plugins/vertical-video/skills/video-notes/scripts/video_notes.py"
spec = importlib.util.spec_from_file_location("video_notes", P)
notes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(notes)


class Shots(unittest.TestCase):
    def test_start_times(self):
        got = notes.shots({"plans": [{"id": "1", "titre": "A", "debut": 0}, {"id": "2", "titre": "B", "debut": 1.5}]}, 30, 90)
        self.assertEqual(got, [{"id": "1", "titre": "A", "debut": 0}, {"id": "2", "titre": "B", "debut": 45}])

    def test_durations_and_two_line_titles(self):
        got = notes.shots({"ecrans": [{"id": "s1", "titre": ["Un", "deux"], "duree_s": 2}, {"id": "s2", "duree_s": 1}]}, 25, 75)
        self.assertEqual(got, [{"id": "s1", "titre": "Un deux", "debut": 0}, {"id": "s2", "titre": "", "debut": 50}])

    def test_shot_past_the_end_is_left_out_and_said(self):
        with redirect_stderr(io.StringIO()) as err:
            got = notes.shots({"plans": [{"id": "1", "debut": 0}, {"id": "2", "debut": 9}]}, 30, 60)
        self.assertEqual(([p["id"] for p in got], "1 shot(s)" in err.getvalue()), (["1"], True))

    def test_unknown_format(self):
        with self.assertRaises(SystemExit):
            notes.shots({"scenes": []}, 30, 60)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg is not installed")
class Page(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)

    def film(self, name, colour):
        path = self.root / name
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color={colour}:s=108x192:r=10:d=1", "-c:v", "mpeg4", str(path)], check=True)
        return path

    def test_build_rebuild_and_refuse_another_version(self):
        film, out = self.film("a.mp4", "red"), self.root / "page"
        index, data = notes.build(film, out, title="</script> piège")
        self.assertEqual((data["total"], data["ips"], data["largeur"], data["hauteur"]), (10, 10, 108, 192))
        html = index.read_text(encoding="utf-8")
        self.assertNotIn(notes.SLOT, html)
        self.assertEqual(html.count("</script>"), 1)
        notes.build(film, out, {"plans": [{"id": "1", "titre": "A", "debut": 0}]})
        (self.root / "b").mkdir()
        other = self.film("b/a.mp4", "blue")  # same name, other content
        with self.assertRaises(SystemExit):
            notes.build(other, out)
        self.assertEqual(json.loads((out / notes.SOURCE).read_text())["film"], "a.mp4")


if __name__ == "__main__":
    unittest.main()
