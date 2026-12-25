import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import _path  # noqa: F401

BUILD = os.path.join(_path.ROOT, "build")
if BUILD not in sys.path:
    sys.path.insert(0, BUILD)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs ffmpeg and ffprobe")
class GalleryVideo(unittest.TestCase):
    """The gig video must play everywhere: H.264 High (not High 4:4:4), yuv420p, AAC,
    1280x720 with no flat bars at the edges (Fiverr: 16:9, no black bars)."""

    def test_profile_pixel_format_and_no_bars(self):
        from PIL import Image

        import make_gigs

        with tempfile.TemporaryDirectory() as d:
            stills = []
            for k, colour in enumerate(((200, 60, 60), (60, 160, 90))):
                p = os.path.join(d, f"s{k}.png")
                Image.new("RGB", (1280, 769), colour).save(p)
                stills.append(p)
            end = os.path.join(d, "end.png")
            Image.new("RGB", (1280, 720), (40, 60, 160)).save(end)
            out = os.path.join(d, "v.mp4")
            make_gigs.make_video("t", stills, end, out, d, hold=2)
            info = json.loads(subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,profile,pix_fmt,width,height",
                 "-of", "json", out], check=True, capture_output=True, text=True).stdout)
            v = next(s for s in info["streams"] if s["codec_type"] == "video")
            a = next(s for s in info["streams"] if s["codec_type"] == "audio")
            self.assertEqual((v["codec_name"], v["profile"], v["pix_fmt"]), ("h264", "High", "yuv420p"))
            self.assertEqual((v["width"], v["height"]), (1280, 720))
            self.assertEqual(a["codec_name"], "aac")
            frame = os.path.join(d, "f.png")
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", "0.5", "-i", out, "-frames:v", "1", frame],
                           check=True)
            with Image.open(frame) as im:
                rgb = im.convert("RGB")
                edge, middle = rgb.getpixel((2, 360)), rgb.getpixel((640, 360))
            self.assertLess(max(abs(x - y) for x, y in zip(edge, middle)), 12, (edge, middle))


if __name__ == "__main__":
    unittest.main()
