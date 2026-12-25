"""Imposition: geometry, scale limits, and a synthetic book placed on sheets (rendered
with poppler to prove that the margins and the back cover are cut away)."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bookstores import impose  # noqa: E402

INCH = 72.0


class GeometryTest(unittest.TestCase):
    def test_inside_margin_is_left_on_odd_pages(self):
        self.assertEqual(impose.safe_rect(1, (6, 9), 0.7), (0.7 * INCH, 36, 6 * INCH - 36, 9 * INCH - 36))
        self.assertEqual(impose.safe_rect(2, (6, 9), 0.7), (36, 36, 6 * INCH - 0.7 * INCH, 9 * INCH - 36))

    def test_scale_fits_the_sheet_and_respects_the_limits(self):
        content = (4.8 * INCH, 8 * INCH)  # a 6 x 9 page cut to its safe area
        self.assertAlmostEqual(impose.fit_scale(content, impose.LETTER, 0.5), 1.25)
        self.assertAlmostEqual(impose.fit_scale(content, impose.LETTER, 0.5, high=1.2), 1.2)
        with self.assertRaises(impose.ImposeError):
            impose.fit_scale((8 * INCH, 10.5 * INCH), impose.LETTER, 0.5, low=1.0)

    def test_a_letter_size_book_fits_a4_at_full_size_with_a_narrower_border(self):
        content = (8.5 * INCH - 0.625 * INCH - 0.5 * INCH, 10 * INCH)
        with self.assertRaises(impose.ImposeError):
            impose.fit_scale(content, impose.A4, 0.5, low=1.0)
        self.assertGreaterEqual(impose.fit_scale(content, impose.A4, 0.4, low=1.0), 1.0)
        self.assertIn(0.4, impose.SHEET_MARGINS_IN)

    def test_placement_centres_the_scaled_rectangle(self):
        rect, scale = (50.4, 36, 396, 612), 1.25
        tx, ty = impose.placement(rect, scale, impose.A4)
        x0, y0 = tx + scale * rect[0], ty + scale * rect[1]
        x1, y1 = tx + scale * rect[2], ty + scale * rect[3]
        self.assertAlmostEqual((x0 + x1) / 2, impose.A4[0] / 2)
        self.assertAlmostEqual((y0 + y1) / 2, impose.A4[1] / 2)



@unittest.skipUnless(shutil.which("pdftoppm"), "poppler's pdftoppm is not installed")
class ImposeBookTest(unittest.TestCase):
    """A 3-page 6 x 9 book: red ink in every margin, blue inside the safe area, behind a
    blue cover page drawn at the sheet size. After imposition no red may be left."""

    @classmethod
    def setUpClass(cls):
        from reportlab.pdfgen import canvas

        cls.dir = tempfile.mkdtemp()
        cls.interior = os.path.join(cls.dir, "interior.pdf")
        c = canvas.Canvas(cls.interior, pagesize=(6 * INCH, 9 * INCH))
        for number in (1, 2, 3):
            c.setFillColorRGB(1, 0, 0)
            c.rect(0, 0, 6 * INCH, 9 * INCH, stroke=0, fill=1)
            x0, y0, x1, y1 = impose.safe_rect(number, (6, 9), 0.75)
            c.setFillColorRGB(0, 0, 1)
            c.rect(x0, y0, x1 - x0, y1 - y0, stroke=0, fill=1)
            c.showPage()
        c.save()
        cls.cover = os.path.join(cls.dir, "cover.pdf")
        c = canvas.Canvas(cls.cover, pagesize=impose.LETTER)
        c.setFillColorRGB(0, 0, 1)
        c.rect(0, 0, impose.LETTER[0], impose.LETTER[1], stroke=0, fill=1)
        c.showPage()
        c.save()
        cls.out = os.path.join(cls.dir, "letter.pdf")
        cls.summary = impose.impose_book(cls.interior, (6, 9), 0.75, impose.LETTER, cls.out,
                                         front_pdfs=[cls.cover], title="A Book", author="Pen Name")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir)

    def colours(self, page):
        from PIL import Image

        base = os.path.join(self.dir, "p%d" % page)
        subprocess.run(["pdftoppm", "-png", "-r", "30", "-singlefile", "-f", str(page), "-l", str(page),
                        self.out, base], check=True)
        with Image.open(base + ".png") as im:
            im = im.convert("RGB")
            w, h = im.size
            px = im.load()
        is_red = lambda p: p[0] > 150 and p[1] < 100 and p[2] < 100  # noqa: E731
        is_blue = lambda p: p[2] > 150 and p[0] < 100 and p[1] < 100  # noqa: E731
        blue = sum(1 for y in range(h) for x in range(w) if is_blue(px[x, y]))
        # the renderer rounds a clipping edge out to whole pixels, so one pixel row of the
        # cut-away ink may show along the edge of the content; red away from it is a fault
        red = 0
        for y in range(h):
            for x in range(w):
                if is_red(px[x, y]) and not any(
                        is_blue(px[i, j]) for i in range(max(0, x - 1), min(w, x + 2))
                        for j in range(max(0, y - 1), min(h, y + 2))):
                    red += 1
        return red, blue, (w, h)

    def test_summary(self):
        s = self.summary
        self.assertEqual((s["pages"], s["book_pages"], s["pages_before_book"]), (4, 3, 1))
        self.assertTrue(1.0 <= s["scale"] <= impose.SCALE_MAX)

    def test_metadata_names_the_edition_and_the_author(self):
        from pypdf import PdfReader

        meta = PdfReader(self.out).metadata
        self.assertEqual((meta.get("/Title"), meta.get("/Author")), ("A Book (printable edition)", "Pen Name"))

    def test_a_front_page_of_another_size_is_refused(self):
        with self.assertRaises(impose.ImposeError):
            impose.impose_book(self.interior, (6, 9), 0.75, impose.A4, os.path.join(self.dir, "a4.pdf"),
                               front_pdfs=[self.cover])

    def test_every_page_is_a_sheet(self):
        from pypdf import PdfReader

        for page in PdfReader(self.out).pages:
            self.assertEqual((float(page.mediabox.width), float(page.mediabox.height)), impose.LETTER)

    def test_margins_and_back_cover_are_cut_away(self):
        for page in (1, 2, 3, 4):
            red, blue, size = self.colours(page)
            self.assertEqual(red, 0, "page %d shows red (a margin)" % page)
            self.assertGreater(blue, size[0] * size[1] // 3, "page %d lost its content" % page)


if __name__ == "__main__":
    unittest.main()
