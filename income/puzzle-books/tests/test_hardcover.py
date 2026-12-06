"""Hardcover editions: interior, case-laminate cover, listing; and the promise that
the paperback output does not change by a single byte."""
import copy
import hashlib
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import helpers  # noqa: E402
from puzzlebooks import books, hardcover, kdp, layout, metadata, pdf_cover, pdf_interior  # noqa: E402
from puzzlebooks import pdfcheck  # noqa: E402

FONTS = layout.fonts_available()
INCH = layout.INCH
SERIES = "Test Series Books"

# sha256 of the small test books built by the paperback code before the hardcover
# work started (tools: helpers.small_ladder / small_birds, author "Test Author", 2026)
GOLDEN = {
    "sudoku_interior": "b26e553470e6d161b633b01c5fa979a5c62cff7f1fecc6e4709372dc96c0bcab",
    "sudoku_cover": "990539084904517abdd539e473f5ad61fb244802d006b3a45d455c3aec8b50f8",
    "sudoku_metadata_md": "dfe375fa1a3e6a380365078d909f5f3d2012d8cc99ab7c4ae61fc032bbf9ba43",
    "birds_interior": "364eb6422071197e9848cd7d93d6e7cbd7abfb44c2b423fc95f1150e4dac2323",
    "birds_cover": "5520deb3be609af13bc0556a704c58cde8a09622da5272b549ea86b80753ffb6",
    "birds_metadata_md": "4bcf273b2dfbf32d628f4fc7e0e76f9875a0855b460bc3d634fa665301363f25",
    "printable_letter": "d09a7452de64820aa09244dc4d440150c8cd6259b5abee0bb2c4ef61f709fac5",
}


def digest(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def thicker(data, times=4):
    """The puzzles of a small book repeated, so the book reaches the hardcover minimum
    of 76 pages. Puzzles stay grouped by rung or habitat and are renumbered."""
    data = copy.deepcopy(data)
    key = "rung" if data["kind"] == "sudoku" else "habitat"
    order = []
    for p in data["puzzles"]:
        if p[key] not in order:
            order.append(p[key])
    puzzles = []
    for group in order:
        mine = [p for p in data["puzzles"] if p[key] == group]
        for _ in range(times):
            for p in mine:
                puzzles.append(dict(copy.deepcopy(p), number=len(puzzles) + 1))
    data["puzzles"] = puzzles
    if "totals" in data:
        data["totals"] = dict(data["totals"], puzzles=len(puzzles))
    return data


@unittest.skipUnless(FONTS, "Liberation fonts are not installed")
class PaperbackUnchanged(unittest.TestCase):
    def test_small_paperbacks_are_byte_identical_to_before(self):
        with tempfile.TemporaryDirectory() as folder:
            got = {}
            book, data = helpers.small_ladder()
            path = os.path.join(folder, "s.pdf")
            info = pdf_interior.build_sudoku(book, data, "Test Author", path, year=2026)
            got["sudoku_interior"] = digest(path)
            cover_path = os.path.join(folder, "sc.pdf")
            cover = pdf_cover.build(book, data, "Test Author", 164, cover_path)
            got["sudoku_cover"] = digest(cover_path)
            text = metadata.to_markdown(metadata.build(book, data, info, cover, "Test Author"))
            got["sudoku_metadata_md"] = hashlib.sha256(text.encode()).hexdigest()
            letter = os.path.join(folder, "l.pdf")
            pdf_interior.build_sudoku(book, data, "Test Author", letter, page_size=(612.0, 792.0),
                                      edition="printable", year=2026)
            got["printable_letter"] = digest(letter)
            book, data = helpers.small_birds()
            path = os.path.join(folder, "b.pdf")
            info = pdf_interior.build_wordsearch(book, data, "Test Author", path, year=2026)
            got["birds_interior"] = digest(path)
            cover_path = os.path.join(folder, "bc.pdf")
            cover = pdf_cover.build(book, data, "Test Author", 120, cover_path)
            got["birds_cover"] = digest(cover_path)
            text = metadata.to_markdown(metadata.build(book, data, info, cover, "Test Author"))
            got["birds_metadata_md"] = hashlib.sha256(text.encode()).hexdigest()
        self.assertEqual(got, GOLDEN)


@unittest.skipUnless(FONTS, "Liberation fonts are not installed")
class HardcoverInterior(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        book, data = helpers.small_ladder()
        cls.book, cls.data = book, thicker(data)
        cls.path = os.path.join(cls.folder.name, "hc.pdf")
        cls.info = pdf_interior.build_sudoku(cls.book, cls.data, "Test Author", cls.path,
                                             edition="hardcover", year=2026, series=SERIES)
        cls.paper = os.path.join(cls.folder.name, "pb.pdf")
        cls.paper_info = pdf_interior.build_sudoku(cls.book, cls.data, "Test Author", cls.paper,
                                                   year=2026)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_page_size_follows_the_hardcover_trim(self):
        self.assertEqual(self.book["hardcover"]["trim_in"], [8.25, 11])
        self.assertEqual(pdfcheck.problems(self.path, pages=self.info["pages"], size=(594, 792)), [])
        self.assertEqual(self.info["page_size_pt"], [594.0, 792.0])

    def test_same_pages_as_the_paperback(self):
        self.assertEqual(self.info["pages"], self.paper_info["pages"])
        self.assertGreaterEqual(self.info["pages"], kdp.HC_MIN_PAGES)
        self.assertEqual(self.info["pages"] % 2, 0)
        for key in ("solutions_page", "first_puzzle_page", "lesson_page_numbers"):
            self.assertEqual(self.info[key], self.paper_info[key])

    def test_bound_margins(self):
        self.assertEqual(self.info["gutter_in"], kdp.min_gutter(self.info["pages"]) + 0.25)

    def test_copyright_page_names_the_edition_not_the_series(self):
        # the series is undecided: a series line printed in the book could only be
        # corrected by uploading a new interior, so the printed book names none
        self.assertEqual(self.info["copyright_extra"], ["Hardcover edition."])
        self.assertNotIn("copyright_extra", self.paper_info)
        for slug in ("sudoku-ladder", "birdwatcher"):
            lines = books.load_book(slug)["hardcover"]["copyright_extra"]
            self.assertFalse(any("{series}" in t for t in lines), slug)

    def test_a_series_line_needs_a_series_name(self):
        book = copy.deepcopy(self.book)
        book["hardcover"]["copyright_extra"] = ["Hardcover edition.", "One of the {series}."]
        with self.assertRaises(layout.LayoutError):
            pdf_interior.build_sudoku(book, self.data, "Test Author",
                                      os.path.join(self.folder.name, "x.pdf"), edition="hardcover")
        self.assertEqual(pdf_interior.copyright_extra(book, "hardcover", SERIES),
                         ["Hardcover edition.", "One of the %s." % SERIES])

    def test_too_thin_for_a_hardcover(self):
        book, data = helpers.small_ladder()
        with self.assertRaises(ValueError):
            pdf_interior.build_sudoku(book, data, "Test Author",
                                      os.path.join(self.folder.name, "thin.pdf"),
                                      edition="hardcover", series=SERIES)

    def test_word_search_hardcover(self):
        book, data = helpers.small_birds()
        data = thicker(data, times=5)
        path = os.path.join(self.folder.name, "birds-hc.pdf")
        info = pdf_interior.build_wordsearch(book, data, "Test Author", path, year=2026,
                                             edition="hardcover", series=SERIES)
        self.assertEqual(pdfcheck.problems(path, pages=info["pages"], size=(432, 648)), [])
        self.assertGreaterEqual(info["pages"], kdp.HC_MIN_PAGES)
        self.assertEqual(info["edition"], "hardcover")


@unittest.skipUnless(FONTS, "Liberation fonts are not installed")
class HardcoverCover(unittest.TestCase):
    def build(self, slug, pages):
        book, data = (helpers.small_ladder(2, 1) if slug == "sudoku-ladder"
                      else helpers.small_birds(per_habitat=1))
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = os.path.join(folder.name, "cover.pdf")
        return book, path, pdf_cover.build_hardcover(book, data, "Test Author", pages, path)

    def test_sizes_follow_the_calculator(self):
        for slug, pages, size in (("sudoku-ladder", 164, (1341.58, 894.05)),
                                  ("birdwatcher", 120, (1010.45, 750.05))):
            book, path, info = self.build(slug, pages)
            self.assertEqual(pdfcheck.problems(path, pages=1, size=size), [], slug)
            facts = pdfcheck.inspect(path)
            self.assertEqual(facts["images"], 0)
            self.assertEqual(facts["rgb_operators"], [])
            g = kdp.hc_cover_geometry(*book["hardcover"]["trim_in"], pages)
            self.assertAlmostEqual(info["width_in"], round(g["width"], 4))
            self.assertAlmostEqual(info["spine_in"], round(g["spine"], 4))
            self.assertGreaterEqual(info["spine_text"]["clearance_in"], 0.0625 + 0.009)
            self.assertLessEqual(info["back_scale"], 1.0)

    def panel(self, name):
        layout.register_fonts()
        book = books.load_book("birdwatcher")
        g = pdf_cover.hc_geometry(book, 120)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        c = layout.new_canvas(os.path.join(folder.name, "x.pdf"), g["width"], g["height"])
        safe = g["back_safe"] if name == "back" else g["front_safe"]
        return g, pdf_cover.design_panel(c, safe, name)

    def write(self, panel, x, y):
        panel.text(x, y, "words", "Sans", 12, pdf_cover.PALETTES["birds"]["paper"])

    def test_text_in_the_middle_of_a_board_is_fine(self):
        g, panel = self.panel("front")
        x0, y0, x1, y1 = g["front_safe"]
        self.write(panel, (x0 + x1) / 2, (y0 + y1) / 2)
        panel.check_rect(g["front_safe"])

    def test_text_in_the_hinge_is_refused(self):
        g, panel = self.panel("front")
        self.write(panel, g["spine_x1"] + 0.2 * INCH, g["height"] / 2)
        with self.assertRaises(pdf_cover.CoverError):
            panel.check_rect(g["front_safe"])

    def test_text_near_a_board_edge_is_refused(self):
        g, panel = self.panel("front")
        self.write(panel, g["front_x0"] + 3 * INCH, g["board_y1"] - 0.4 * INCH)
        with self.assertRaises(pdf_cover.CoverError):
            panel.check_rect(g["front_safe"])

    def test_text_in_the_barcode_zone_is_refused(self):
        g, panel = self.panel("back")
        zone = g["barcode_zones"][0]
        self.write(panel, zone[0] + 0.5 * INCH, g["back_safe"][1] + 0.3 * INCH)
        with self.assertRaises(pdf_cover.CoverError):
            panel.check_rect(g["back_safe"], g["barcode_zones"])

    def test_the_back_cover_text_follows_the_hardcover_edits(self):
        view = pdf_cover.hardcover_view(books.load_book("birdwatcher"))
        text = " ".join(view["back_cover"]["paragraphs"])
        self.assertNotIn("glove box", text)
        self.assertIn("fits a day bag.", text)
        self.assertIn("The 6\u00a0x\u00a09 size", text)

    def test_6_x_9_never_breaks_across_lines(self):
        layout.register_fonts()
        view = pdf_cover.hardcover_view(books.load_book("birdwatcher"))
        paragraph = view["back_cover"]["paragraphs"][-1]
        for width in range(60, 400, 3):
            for line in layout.wrap(paragraph, "Sans", 12, width):
                self.assertFalse(line.endswith((" 6", " x")) or line.startswith(("x", "9 ")),
                                 (width, line))
        # paperback texts hold plain spaces only, so their lines (and bytes) do not change
        self.assertEqual(layout.wrap("a b\tc  d", "Sans", 12, 1), ["a", "b", "c", "d"])

    def test_a_cover_edit_that_does_not_match_is_refused(self):
        book = copy.deepcopy(books.load_book("birdwatcher"))
        book["hardcover"]["cover_replace"] = [["no such words", "x"]]
        with self.assertRaises(pdf_cover.CoverError):
            pdf_cover.hardcover_view(book)


class HardcoverListing(unittest.TestCase):
    def metas(self, slug):
        book = books.load_book(slug)
        if slug == "sudoku-ladder":
            data = {"puzzles": [{}] * 120}
            interior = {"pages": 164, "lesson_pages": 8, "gutter_in": 0.75, "min_reader_text_pt": 16}
            paper_cover = {"width_in": 17.6193, "height_in": 11.25, "spine_in": 0.3693}
            hc_cover = {"width_in": 18.6331, "height_in": 12.4173, "spine_in": 0.5583,
                        "board_in": [8.4469, 11.2362], "wrap_in": 0.5906, "hinge_in": 0.3937}
        else:
            data = {"puzzles": [{}] * 90, "habitats": [{}] * 8,
                    "totals": {"puzzles": 90, "names_to_find": 1020, "different_birds": 415}}
            interior = {"pages": 120, "gutter_in": 0.625, "min_reader_text_pt": 16}
            paper_cover = {"width_in": 12.5202, "height_in": 9.25, "spine_in": 0.2702}
            hc_cover = {"width_in": 14.034, "height_in": 10.4173, "spine_in": 0.4592,
                        "board_in": [6.1969, 9.2362], "wrap_in": 0.5906, "hinge_in": 0.3937}
        paper = metadata.build(book, data, interior, paper_cover, "Test Author")
        hard = hardcover.build(book, data, dict(interior, gutter_in=interior["gutter_in"]), hc_cover,
                               "Test Author", SERIES)
        return book, paper, hard

    def test_sudoku_hardcover_listing(self):
        book, paper, hard = self.metas("sudoku-ladder")
        self.assertEqual(hardcover.problems(hard, paper), [])
        text = hard["description"]
        self.assertIn("one puzzle per 8.25 x 11 inch page", text)
        self.assertNotIn("8.5 x 11", text)
        self.assertIn("164 pages", text)
        self.assertIn("same as in the paperback edition", text)
        self.assertTrue(text.endswith("One of the %s." % SERIES))
        self.assertLessEqual(len(text), 4000)
        self.assertEqual(hard["price"]["royalty_per_copy_usd"], 3.56)
        self.assertEqual(hard["price"]["list_price_usd"], 19.99)
        self.assertIsNone(hard["price"]["expanded_distribution_royalty_usd"])
        self.assertEqual(hard["print"]["format"], "Hardcover")
        markdown = hardcover.to_markdown(hard)
        self.assertIn("Amazon.co.uk", markdown)
        self.assertNotIn("{", markdown)
        # the same instruction as the addendum: the Series field stays empty
        self.assertIn("- Series: leave empty; the books are added on the series page", markdown)

    def test_bird_hardcover_listing(self):
        book, paper, hard = self.metas("birdwatcher")
        self.assertEqual(hardcover.problems(hard, paper), [])
        text = hard["description"]
        self.assertIn("fits a day bag.", text)
        self.assertNotIn("glove box", text)
        self.assertIn("The 90 puzzles are the same as in the paperback edition.", text)
        self.assertEqual(hard["price"]["royalty_per_copy_usd"], 3.10)

    def test_a_changed_author_breaks_the_link(self):
        book, paper, hard = self.metas("birdwatcher")
        hard["author"] = "Someone Else"
        self.assertTrue(any("author" in f for f in hardcover.problems(hard, paper)))

    def test_an_edit_that_does_not_match_is_refused(self):
        book = copy.deepcopy(books.load_book("birdwatcher"))
        book["hardcover"]["description_replace"] = [["no such words", "x"]]
        with self.assertRaises(ValueError):
            hardcover.description_paragraphs(book, SERIES, {})


if __name__ == "__main__":
    unittest.main()
