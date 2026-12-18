"""One small real render through the catalogue's Chromium renderer (skipped when node or
Playwright is missing). No network: the page is a local SVG."""
import os
import shutil
import subprocess
import tempfile
import unittest

from _kit import podexports  # noqa: F401
from PIL import Image

from podexports import checks
from podexports import displate as D


def have_renderer():
    if not shutil.which("node"):
        return False
    try:
        subprocess.run(["node", "-e", "require('playwright')"], check=True, capture_output=True, timeout=60,
                       cwd=podexports.use_catalog())
        return True
    except Exception:
        return False


@unittest.skipUnless(have_renderer(), "node with playwright not available")
class Render(unittest.TestCase):
    def test_small_render_keeps_the_background_at_the_edges(self):
        from designcat import render

        cv = D.hills_circle("test-seed")
        tmp = tempfile.mkdtemp()
        svg = os.path.join(tmp, "p.svg")
        with open(svg, "w", encoding="utf-8") as fh:
            fh.write(cv.to_string())
        out = os.path.join(tmp, "p.png")
        render.render([dict(svg=svg, out=out, width=406, height=290, background=cv.background, stretch=True)], workers=1)
        with Image.open(out) as im:
            self.assertEqual(im.size, (406, 290))
        m = checks.clear_margin(out, cv.background)
        self.assertGreaterEqual(min(m.values()), D.MARGIN // 10, m)


if __name__ == "__main__":
    unittest.main()
