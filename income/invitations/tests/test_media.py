import os
import tempfile
import unittest

from tests import _util  # noqa: F401
from invite import media


class MediaTest(unittest.TestCase):
    def test_ffmpeg_args_h264_yuv420p_no_music(self):
        a = media.ffmpeg_args("out.mp4")
        joined = " ".join(a)
        for part in ["libx264", "yuv420p", "-framerate 30", "+faststart", "out.mp4"]:
            self.assertIn(part, joined)
        self.assertNotIn("1:a", joined)

    def test_ffmpeg_args_with_music_fade_and_cut(self):
        joined = " ".join(media.ffmpeg_args("out.mp4", music="song.mp3"))
        self.assertIn("-i song.mp3", joined)
        self.assertIn("afade", joined)
        self.assertIn("-t 18", joined)

    def test_video_defaults_inside_brief(self):
        self.assertTrue(15 <= media.VIDEO_SECONDS <= 20)

    def test_capture_times(self):
        t = media.capture_times()
        self.assertEqual(len(t), 540)  # 18 s at 30 fps
        self.assertEqual(t[:3], [0.0, 33.333, 66.667])  # the reveal: every frame
        self.assertEqual(t[240], t[241])  # 8-16 s: each capture written twice
        self.assertLess(t[241], t[242])
        self.assertEqual(set(t[480:]), {16000})  # the last 2 s hold one frame
        self.assertEqual(len(set(t)), 361)
        self.assertEqual(t, sorted(t))
        self.assertEqual(len(set(media.capture_times(2, 10))), 20)  # short videos: every frame

    def test_check_video(self):
        good = {"codec": "h264", "width": 1080, "height": 1920, "seconds": 18.0, "pix_fmt": "yuv420p"}
        self.assertEqual(media.check_video(good), [])
        bad = dict(good, codec="vp9", seconds=31.0, pix_fmt="yuv444p", width=720)
        self.assertEqual(len(media.check_video(bad)), 4)

    def test_finish_pdf_flags_wrong_size(self):
        try:
            from pypdf import PdfWriter
        except ImportError:
            self.skipTest("pypdf not installed")
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a4.pdf")
            w = PdfWriter()
            w.add_blank_page(595, 842)
            with open(p, "wb") as fh:
                w.write(fh)
            info = media.finish_pdf(p)
            self.assertTrue(any(x.startswith("page is") for x in info["problems"]), info["problems"])


if __name__ == "__main__":
    unittest.main()
