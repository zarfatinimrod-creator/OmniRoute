"""The answer badges on the answer page read clearly (checks.badges)."""
import os
import shutil
import tempfile
import unittest

from helpers import ROOT  # noqa: F401

from reportlab.pdfgen import canvas

from abooks import checks

needs_pdftoppm = unittest.skipIf(shutil.which("pdftoppm") is None, "pdftoppm not installed")


def one_badge(path, white_disc):
    """A page with art under a badge at (200, 400): a white disc hides it, or not."""
    c = canvas.Canvas(path, pagesize=(612, 792))
    c.setFillGray(0)
    for k in range(-3, 4):                       # hatching, like a picture behind
        c.rect(200 + 5 * k - 1, 380, 2, 40, stroke=0, fill=1)
    c.setLineWidth(2)
    c.setFillGray(1)
    c.circle(200, 400, 12, stroke=1, fill=1 if white_disc else 0)
    c.setFillGray(0)
    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(200, 400 - 16 * 0.36, "4")
    c.save()
    w = c.stringWidth("4", "Helvetica-Bold", 16)
    return [{"page": 1, "cx": 200, "cy": 400, "r": 12, "text": "4", "w": w,
             "base": 400 - 16 * 0.36, "size": 16}]


@needs_pdftoppm
class BadgeTest(unittest.TestCase):
    def test_white_badge_passes_and_clear_badge_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = os.path.join(tmp, "good.pdf")
            self.assertEqual(checks.badges(good, one_badge(good, True)), [])
            bad = os.path.join(tmp, "bad.pdf")
            faults = checks.badges(bad, one_badge(bad, False))
            self.assertTrue(any("white around the number" in f for f in faults), faults)


if __name__ == "__main__":
    unittest.main()
