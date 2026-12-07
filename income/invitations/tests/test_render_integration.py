"""End-to-end renders through headless Chromium and ffmpeg. Skipped when node + Playwright or
ffmpeg are missing; no network is used (fonts are local files)."""

import json
import os
import statistics
import subprocess
import tempfile
import unittest

from tests import _util
from invite import media

AVAILABLE = _util.browser_available()
EXAMPLES = os.path.join(_util.CODE_DIR, "examples")


@unittest.skipUnless(AVAILABLE, "node + Playwright + ffmpeg not available")
class RenderIntegrationTest(unittest.TestCase):
    def load(self, name):
        with open(os.path.join(EXAMPLES, name), encoding="utf-8") as fh:
            return json.load(fh)

    def test_brit_proof_and_final_stills_pdf_confirm(self):
        import render

        with tempfile.TemporaryDirectory() as d:
            for proof in (True, False):
                rep = render.render(self.load("brit.json"), d, proof=proof, only=("status", "chat", "print", "confirm"))
                self.assertTrue(rep["ok"], json.dumps(rep, ensure_ascii=False)[:2000])
                prefix = "proof" if proof else "final"
                for key, fname in render.out_names(prefix).items():
                    if key != "video":
                        floor = 100 if key == "confirm" else 1000  # the final note is a few lines
                        self.assertTrue(os.path.getsize(os.path.join(d, fname)) > floor, fname)
                self.assertEqual(rep["pdf"]["watermark"], proof)
                self.assertTrue(all(f["embedded"] for f in rep["pdf"]["fonts"]))
                self.assertEqual(rep["pdf"]["size_mm"], [133.0, 183.8])
                for pg in rep["pages"]:
                    self.assertEqual(pg["fit"]["watermark"], proof)
            with open(os.path.join(d, "proof_confirm.txt"), encoding="utf-8") as fh:
                self.assertIn("כ״ו בשבט תשפ״ז", fh.read())
            with open(os.path.join(d, "final_confirm.txt"), encoding="utf-8") as fh:
                self.assertIn("הקבצים הסופיים מצורפים", fh.read())

    def test_full_henna_order_fits_the_chat_format(self):
        # opening, two names, schedule, address, hosts and the 'דוגמה' label fell under the 22 px floor in chat
        import render

        order = {"event": "henna", "names": ["אור", "דניאל"], "date": "2027-06-15", "venue": "אולם הדוגמה",
                 "address": "רחוב הדוגמה 8, אשדוד", "hosts": ["משפחות פלוני ואלמוני"], "template": "henna-royal"}
        with tempfile.TemporaryDirectory() as d:
            rep = render.render(order, d, only=("chat",), sample=True)
            self.assertTrue(rep["ok"], json.dumps(rep["pages"], ensure_ascii=False)[:2000])

    def test_names_show_in_the_first_video_frame(self):
        """WhatsApp builds a video's preview from its start, so frame 0 must already show the names."""
        import render

        def stddev(src, box, args):
            x, y = int(box["left"]), int(box["top"])
            w, h = int(box["right"] - box["left"]), int(box["bottom"] - box["top"])
            raw = subprocess.run(["ffmpeg", "-loglevel", "error"] + args + ["-i", src, "-frames:v", "1", "-vf",
                                  f"crop={w}:{h}:{x}:{y},format=gray", "-f", "rawvideo", "-"],
                                 capture_output=True, check=True).stdout
            return statistics.pstdev(raw)

        with tempfile.TemporaryDirectory() as d:
            rep = render.render(self.load("kids-birthday.json"), d, only=("status", "video"), seconds=1, fps=10)
            box = rep["pages"][0]["fit"]["hero"]
            self.assertIsNotNone(box)
            still = stddev(os.path.join(d, "final_status_1080x1920.png"), box, [])
            first = stddev(os.path.join(d, "final_video_1080x1920.mp4"), box, ["-ss", "0"])
            self.assertGreater(still, 10)
            self.assertGreater(first, 0.6 * still, (first, still))

    def test_short_video_is_h264_1080x1920(self):
        import render

        with tempfile.TemporaryDirectory() as d:
            rep = render.render(self.load("kids-birthday.json"), d, only=("video",), seconds=2, fps=10)
            info = media.probe_video(os.path.join(d, "final_video_1080x1920.mp4"))
            self.assertEqual((info["codec"], info["width"], info["height"], info["pix_fmt"]),
                             ("h264", 1080, 1920, "yuv420p"))
            self.assertAlmostEqual(info["seconds"], 2.0, delta=0.2)
            self.assertEqual(rep["pages"][0]["video"]["ffmpegCode"], 0)

    def test_music_is_mixed_in_and_cut_to_length(self):
        import subprocess

        import render

        with tempfile.TemporaryDirectory() as d:
            tone = os.path.join(d, "tone.wav")  # a tone made here, so no licence question
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=8",
                            tone], check=True)
            render.render(self.load("brit.json"), d, only=("video",), seconds=3, fps=10, music=tone)
            info = media.probe_video(os.path.join(d, "final_video_1080x1920.mp4"))
            self.assertTrue(info["audio"])
            self.assertAlmostEqual(info["seconds"], 3.0, delta=0.25)


if __name__ == "__main__":
    unittest.main()
