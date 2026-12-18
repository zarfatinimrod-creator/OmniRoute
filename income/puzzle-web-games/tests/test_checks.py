"""The hand-written checkers the build relies on: PNG and GIF readers, zip rules, emoji and hype
word detection, store section parsing."""
import os
import shutil
import struct
import subprocess
import tempfile
import unittest
import zipfile
import zlib

import helpers  # noqa: F401  (puts tools/ on sys.path)
import checks  # noqa: E402

SDK = {"crazygames": "https://sdk.example/cg.js", "gamedistribution": "https://sdk.example/gd.js"}


def tiny_png(path, w, h):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    raw = b"".join(b"\x00" + b"\xff\xff\xff" * w for _ in range(h))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


class CheckersTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qpp-test-checks-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_png_size(self):
        p = os.path.join(self.tmp, "a.png")
        tiny_png(p, 7, 3)
        self.assertEqual(checks.png_size(p), (7, 3))
        bad = os.path.join(self.tmp, "b.png")
        with open(bad, "wb") as f:
            f.write(b"GIF89a" + b"\0" * 30)
        with self.assertRaises(ValueError):
            checks.png_size(bad)

    def test_gif_info_against_ffmpeg(self):
        # ffmpeg makes a 2-second, 10 fps, 40x30 looping GIF; the hand parser must agree.
        p = os.path.join(self.tmp, "a.gif")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                        "testsrc=size=40x30:rate=10:duration=2", "-loop", "0", p], check=True)
        w, h, frames, secs = checks.gif_info(p)
        self.assertEqual((w, h), (40, 30))
        self.assertEqual(frames, 20)
        self.assertAlmostEqual(secs, 2.0, places=1)

    def test_check_zip_catches_problems(self):
        good = os.path.join(self.tmp, "good")
        os.makedirs(os.path.join(good, "fonts"))
        with open(os.path.join(good, "index.html"), "w") as f:
            f.write('<!doctype html><script src="js/a.js"></script>')
        os.makedirs(os.path.join(good, "js"))
        with open(os.path.join(good, "js", "a.js"), "w") as f:
            f.write("var a = 1;")
        with open(os.path.join(good, "fonts", "OFL.txt"), "w") as f:
            f.write("SIL Open Font License")

        def zipdir(src, name, extra=None):
            zp = os.path.join(self.tmp, name)
            with zipfile.ZipFile(zp, "w") as z:
                for base, _, files in os.walk(src):
                    for fn in files:
                        full = os.path.join(base, fn)
                        z.write(full, os.path.relpath(full, src))
                for arc, text in (extra or {}).items():
                    z.writestr(arc, text)
            return zp

        self.assertEqual(checks.check_zip(zipdir(good, "ok.zip"), "itch", SDK), [])
        tracker = zipdir(good, "net.zip", {"js/b.js": "fetch('https://example.com/collect')"})
        self.assertTrue(checks.check_zip(tracker, "itch", SDK))
        nested = os.path.join(self.tmp, "nested.zip")
        with zipfile.ZipFile(nested, "w") as z:
            z.writestr("game/index.html", "<!doctype html>")
        self.assertTrue(checks.check_zip(nested, "itch", SDK))
        missing = os.path.join(self.tmp, "missing.zip")
        with zipfile.ZipFile(missing, "w") as z:
            z.writestr("index.html", '<script src="js/A.js"></script>')  # wrong case
            z.writestr("js/a.js", "var a = 1;")
            z.writestr("fonts/OFL.txt", "SIL Open Font License")
        self.assertEqual(checks.check_zip(missing, "itch", SDK), ["missing referenced file js/A.js"])
        portal = zipdir(good, "portal.zip", {"js/c.js": "// crazygames adapter"})
        self.assertTrue(checks.check_zip(portal, "itch", SDK))
        self.assertTrue(checks.check_zip(zipdir(good, "cg.zip"), "crazygames", SDK))  # SDK url missing

    def test_edge_check(self):
        # A paper-coloured 60x40 image with a dark box: inside it passes, touching the edge fails.
        paper = "0xf6f1e4"
        inside = os.path.join(self.tmp, "inside.png")
        edge = os.path.join(self.tmp, "edge.png")
        for path, x in ((inside, 20), (edge, 52)):
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                            "color=c=%s:size=60x40" % paper, "-frames:v", "1", "-vf",
                            "drawbox=x=%d:y=10:w=8:h=8:color=0x333333:t=fill" % x, path], check=True)
        self.assertEqual(checks.edge_problems(inside), [])
        self.assertEqual(len(checks.edge_problems(edge)), 1)

    def test_freeze_check(self):
        # 6 s of moving test pattern has no still stretch; 3 s still then 3 s moving has one at 0 s;
        # a still stretch that lasts to the end of the file counts too.
        moving = os.path.join(self.tmp, "moving.mp4")
        mixed = os.path.join(self.tmp, "mixed.mp4")
        tail = os.path.join(self.tmp, "tail.mp4")
        ff = ["ffmpeg", "-loglevel", "error", "-y"]
        subprocess.run(ff + ["-f", "lavfi", "-i", "testsrc=size=160x120:rate=15:duration=6",
                             "-pix_fmt", "yuv420p", moving], check=True)
        subprocess.run(ff + ["-f", "lavfi", "-i", "testsrc=size=160x120:rate=15:duration=3",
                             "-f", "lavfi", "-i", "color=c=gray:size=160x120:rate=15:duration=3",
                             "-filter_complex", "[1][0]concat=n=2:v=1", "-pix_fmt", "yuv420p", mixed],
                       check=True)
        subprocess.run(ff + ["-f", "lavfi", "-i", "testsrc=size=160x120:rate=15:duration=3",
                             "-f", "lavfi", "-i", "color=c=gray:size=160x120:rate=15:duration=3",
                             "-filter_complex", "[0][1]concat=n=2:v=1", "-pix_fmt", "yuv420p", tail],
                       check=True)
        self.assertEqual(checks.video_freezes(moving), [])
        self.assertEqual(checks.video_freezes(mixed), [0.0])
        self.assertEqual(len(checks.video_freezes(tail)), 1)
        self.assertAlmostEqual(checks.video_freezes(tail)[0], 3.0, delta=0.2)

    def test_text_rules(self):
        self.assertTrue(checks.emoji_in("solved \U0001F600"))
        self.assertFalse(checks.emoji_in("Solved. Time 1:35 – no hints"))
        self.assertEqual(checks.banned_in("The best and most addictive game"), ["best", "addictive"])
        self.assertEqual(checks.banned_in("A calm puzzle"), [])
        md = "# x\n\n## Tags\n\na, b,\nc\n\n## Description\n\nText here.\n"
        self.assertEqual(checks.tag_list(md), ["a", "b", "c"])
        self.assertEqual(checks.section(md, "Description"), "Text here.")
        self.assertIsNone(checks.section(md, "Instructions"))
        self.assertEqual(checks.number_word(6), "six")


if __name__ == "__main__":
    unittest.main()
