"""notes.py: the pure parts, then a whole page built from generated videos when ffmpeg is there."""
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

P = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "notes.py"
spec = importlib.util.spec_from_file_location("notes", P)
notes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(notes)


class Shots(unittest.TestCase):
    def test_from_the_board_of_an_episode(self):
        board = {"screens": [{"id": "s2", "start": 2.5, "head": ["Two", "lines"]}, {"id": "s1", "start": 0.2}]}
        self.assertEqual(notes.read_shots(board, 30), [{"id": "s1", "titre": "", "debut": 0}, {"id": "s2", "titre": "Two lines", "debut": 75}])

    def test_from_a_list_of_plans(self):
        self.assertEqual(notes.read_shots({"plans": [{"id": 1, "titre": "A", "debut": 0}, {"id": 2, "titre": "B", "debut": 1.5}]}, 24)[1],
                         {"id": "2", "titre": "B", "debut": 36})

    def test_another_file_is_refused(self):
        for data in ({"ecrans": []}, {"plans": []}):
            with self.assertRaises(SystemExit):
                notes.read_shots(data, 24)

    def test_from_cuts(self):
        self.assertEqual([s["debut"] for s in notes.cut_shots([0.0, 1.0, 1.001, 2.0, 9.0], 24, 72)], [0, 24, 48])


class Copy(unittest.TestCase):
    good = {"codec_name": "h264", "pix_fmt": "yuv420p"}

    def test_steady(self):
        self.assertTrue(notes.steady([k / 24 for k in (0, 2, 1, 3)], 24))    # stored out of order: B-frames
        self.assertFalse(notes.steady([0, 1 / 24, 3 / 24, 4 / 24], 24))      # a missing frame shifts every number after it
        self.assertFalse(notes.steady([], 24))

    def test_what_is_played_as_it_is(self):
        t = [0, 1 / 24]
        self.assertTrue(notes.copyable(self.good, t, 24))
        for other in ({"codec_name": "hevc"}, {"pix_fmt": "yuv420p10le"}, {"color_transfer": "arib-std-b67"}, {"color_space": "smpte170m"},
                      {"side_data_list": [{"rotation": -90}]}):
            self.assertFalse(notes.copyable({**self.good, **other}, t, 24), other)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg is not installed")
class Page(unittest.TestCase):
    def setUp(self):
        self.d = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()) if hasattr(self, "enterContext") else tempfile.mkdtemp())

    def film(self, name, *codec):
        f = self.d / name
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:s=180x320:r=24:d=1", "-f", "lavfi", "-i", "testsrc=s=180x320:r=24:d=1",
                        "-f", "lavfi", "-i", "sine=d=2", "-filter_complex", "[0][1]concat=n=2:v=1[v]", "-map", "[v]", "-map", "2", *codec, str(f)], check=True)
        return f

    def data(self, out):
        return json.loads(re.search(r"const D=(\{.*?\}),\$=", (out / "index.html").read_text(encoding="utf-8"))[1])

    def build(self, *a, **k):
        with redirect_stdout(io.StringIO()):
            return notes.build(*a, **k)

    def test_h264_without_a_storyboard(self):
        film = self.film("film.mp4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac")
        out = self.build(film)
        d = self.data(out)
        self.assertEqual((d["total"], d["ips"], d["largeur"], d["hauteur"], [p["debut"] for p in d["plans"]]), (48, 24.0, 180, 320, [0, 24]))
        self.assertEqual(len(list((out / "images").glob("*.jpg"))), 48)
        self.assertEqual(self.build(film, title="A </script> title"), out)      # same video, same folder, page written again
        self.assertEqual(self.data(out)["titre"], "A </script> title")

    def test_another_codec_keeps_its_frames(self):
        out = self.build(self.film("film.mov", "-c:v", "mpeg4", "-c:a", "pcm_s16le"))
        self.assertEqual(self.data(out)["total"], 48)
        codecs = {s["codec_name"] for s in notes.probe(out / "video.mp4", "-show_streams")["streams"]}
        self.assertEqual(codecs, {"h264", "aac"})

    def test_the_storyboard_of_a_longer_version_is_refused(self):
        s = self.d / "s.json"
        s.write_text(json.dumps({"plans": [{"id": "1", "debut": 0}, {"id": "2", "debut": 30}]}), encoding="utf-8")
        with self.assertRaises(SystemExit):
            self.build(self.film("film.mp4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac"), s)


if __name__ == "__main__":
    unittest.main()
