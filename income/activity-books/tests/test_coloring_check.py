"""checks.coloring finds spaces filled in black, too much ink and spaces too small."""
import os
import shutil
import tempfile
import unittest

from helpers import ROOT  # noqa: F401

from reportlab.pdfgen import canvas

from abooks import checks
from abooks.layout import BOTTOM, INSIDE, PAGE_H, PAGE_W, SAFE_H, SAFE_W

needs_pdftoppm = unittest.skipIf(shutil.which("pdftoppm") is None, "pdftoppm not installed")
PAGES = [{"number": 1, "kind": "coloring"}]
BOOK = {"text": {"coloring_back": "This side is left empty"}}


def picture(path, extra=None):
    """Page 1: an outlined circle in the picture frame, plus `extra(c, cx, cy)`."""
    c = canvas.Canvas(path, pagesize=(PAGE_W, PAGE_H))
    cx, cy = INSIDE + SAFE_W / 2, BOTTOM + SAFE_H / 2
    c.setLineWidth(2.5)
    c.circle(cx, cy, 150, stroke=1, fill=0)
    if extra:
        extra(c, cx, cy)
    c.save()
    return path


@needs_pdftoppm
class ColoringCheckTest(unittest.TestCase):
    def run_check(self, extra=None):
        with tempfile.TemporaryDirectory() as tmp:
            return checks.coloring(picture(os.path.join(tmp, "p.pdf"), extra), PAGES, BOOK)[0]

    def test_open_outline_passes(self):
        self.assertEqual(self.run_check(), [])

    def test_a_space_filled_in_black_fails(self):
        faults = self.run_check(lambda c, x, y: c.circle(x, y, 22, stroke=0, fill=1))
        self.assertTrue(any("filled in black" in f for f in faults), faults)

    def test_an_eye_sized_dot_passes(self):
        self.assertEqual(self.run_check(lambda c, x, y: c.circle(x, y, 5, stroke=0, fill=1)),
                         [])

    def test_a_space_too_small_to_color_fails(self):
        def ring(c, x, y):
            c.setLineWidth(2)
            c.circle(x, y, 40, stroke=1, fill=0)
            c.circle(x, y, 44, stroke=1, fill=0)
        faults = self.run_check(ring)
        self.assertTrue(any("under 0.15 sq in" in f for f in faults), faults)

    def test_too_much_ink_fails(self):
        def stripes(c, x, y):                    # thin dark lines all over: much ink
            for k in range(-30, 31):
                c.rect(x + 8 * k - 1.5, y - 250, 3, 500, stroke=0, fill=1)
        faults = self.run_check(stripes)
        self.assertTrue(any("% ink" in f for f in faults), faults)


if __name__ == "__main__":
    unittest.main()
