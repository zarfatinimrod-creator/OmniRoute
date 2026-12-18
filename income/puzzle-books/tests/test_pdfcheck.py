import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from reportlab.pdfgen import canvas

from puzzlebooks import layout, pdfcheck

FONTS = layout.fonts_available()


class Checker(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def path(self, name):
        return os.path.join(self.folder.name, name)

    def test_unembedded_font_is_reported(self):
        c = canvas.Canvas(self.path("plain.pdf"), pagesize=(432, 648))
        c.drawString(72, 500, "Helvetica is not embedded")
        c.showPage()
        c.save()
        faults = pdfcheck.problems(self.path("plain.pdf"), pages=1, size=(432, 648))
        self.assertTrue(any("not embedded" in f for f in faults), faults)

    @unittest.skipUnless(FONTS, "Liberation fonts are not installed")
    def test_clean_file_passes_and_wrong_size_or_count_fails(self):
        layout.register_fonts()
        c = layout.new_canvas(self.path("ok.pdf"), 432, 648)
        for _ in range(2):
            c.setFont("Sans", 16)
            c.setFillGray(0)
            c.drawString(72, 500, "embedded")
            c.showPage()
        c.save()
        self.assertEqual(pdfcheck.problems(self.path("ok.pdf"), pages=2, size=(432, 648)), [])
        self.assertTrue(pdfcheck.problems(self.path("ok.pdf"), pages=3, size=(432, 648)))
        self.assertTrue(pdfcheck.problems(self.path("ok.pdf"), pages=2, size=(612, 792)))
        facts = pdfcheck.inspect(self.path("ok.pdf"))
        self.assertEqual(facts["pages"], 2)
        self.assertEqual(facts["page_sizes"], [(432.0, 648.0)])
        self.assertEqual(facts["type3_fonts"], 0)

    @unittest.skipUnless(FONTS, "Liberation fonts are not installed")
    def test_rgb_colour_is_reported(self):
        layout.register_fonts()
        c = layout.new_canvas(self.path("rgb.pdf"), 432, 648)
        c.setFont("Sans", 16)
        c.setFillColorRGB(0.8, 0.1, 0.1)
        c.rect(72, 72, 100, 100, stroke=0, fill=1)
        c.drawString(72, 500, "red")
        c.showPage()
        c.save()
        faults = pdfcheck.problems(self.path("rgb.pdf"), pages=1, size=(432, 648))
        self.assertIn("RGB colour used", faults)

    @unittest.skipUnless(FONTS, "Liberation fonts are not installed")
    def test_mixed_page_sizes_are_reported(self):
        layout.register_fonts()
        c = layout.new_canvas(self.path("mixed.pdf"), 432, 648)
        c.setFont("Sans", 16)
        c.drawString(72, 500, "one")
        c.showPage()
        c.setPageSize((612, 792))
        c.setFont("Sans", 16)
        c.drawString(72, 500, "two")
        c.showPage()
        c.save()
        self.assertTrue(any("differ" in f for f in pdfcheck.problems(self.path("mixed.pdf"))))


if __name__ == "__main__":
    unittest.main()
