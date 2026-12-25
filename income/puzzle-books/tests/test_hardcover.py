"""Hardcover editions: interior, case-laminate cover, listing; and the promise that
the paperback output changes only where a ruling says so, never a puzzle."""
import copy
import hashlib
import json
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

# sha256 of the small test books built by the paperback code (tools: helpers.small_ladder /
# small_birds, author "Test Author", 2026). Fix round 2 changed two on purpose, by the
# controller's ruling (Book 1 is not published, so its byte identity was lifted for these
# changes only): both listings now answer Images Yes, and Book 1's ends with "The Sudoku
# Ladder, Book 1.". The narrower "Solves with" line changes no page of the small book (its
# lines are short); SolvesWithLine in test_interior.py covers it.
GOLDEN = {
    "sudoku_interior": "b26e553470e6d161b633b01c5fa979a5c62cff7f1fecc6e4709372dc96c0bcab",
    "sudoku_cover": "990539084904517abdd539e473f5ad61fb244802d006b3a45d455c3aec8b50f8",
    "sudoku_metadata_md": "3739e597017800485be47c01457ceb0a27b95ffd4fffe2cdc056b705505392f2",
    "birds_interior": "364eb6422071197e9848cd7d93d6e7cbd7abfb44c2b423fc95f1150e4dac2323",
    "birds_cover": "5520deb3be609af13bc0556a704c58cde8a09622da5272b549ea86b80753ffb6",
    "birds_metadata_md": "7fc0e76f18f5ae27ef325163e025a8d022c6402a17b8b67d08995ab7de8c8c71",
    "printable_letter": "d09a7452de64820aa09244dc4d440150c8cd6259b5abee0bb2c4ef61f709fac5",
}
# sha256 of "number givens solution" per line over the puzzles: the small test book (made by
# the generator from public seeds) and the real Book 1 (120 puzzles; checked only when
# PUZZLE_BOOK1_PUZZLES names its puzzles.json, which lives outside the repository)
SMALL_LADDER_PUZZLES = "89eb5d4b105b384c58da23abb76759b232de09d7398d89dbc0fb74b968bfcb11"
BOOK1_PUZZLES = "542031cc6a795c87c8657bdbcb3e72d13b754e6f493635e34268329b2491d3fc"


def puzzles_digest(data):
    text = "\n".join("%d %s %s" % (p["number"], p["givens"], p["solution"]) for p in data["puzzles"])
    return hashlib.sha256(text.encode()).hexdigest()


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


class PuzzlesUnchanged(unittest.TestCase):
    """The rulings of fix round 2 change pages and listings, never a puzzle or a solution."""

    def test_the_generator_still_makes_the_same_puzzles(self):
        book, data = helpers.small_ladder()
        self.assertEqual(puzzles_digest(data), SMALL_LADDER_PUZZLES)

    @unittest.skipUnless(os.environ.get("PUZZLE_BOOK1_PUZZLES"), "set PUZZLE_BOOK1_PUZZLES")
    def test_book_one_keeps_its_120_puzzles_and_solutions(self):
        with open(os.environ["PUZZLE_BOOK1_PUZZLES"], encoding="utf-8") as handle:
            data = json.load(handle)
        self.assertEqual(len(data["puzzles"]), 120)
        self.assertEqual(puzzles_digest(data), BOOK1_PUZZLES)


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
        # a series line printed in the book could only be corrected by uploading a new
        # interior, so the printed book names none: the description carries the series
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
                               "Test Author")
        return book, paper, hard

    def test_sudoku_hardcover_listing(self):
        book, paper, hard = self.metas("sudoku-ladder")
        self.assertEqual(hardcover.problems(hard, paper), [])
        text = hard["description"]
        self.assertIn("one puzzle per 8.25 x 11 inch page", text)
        self.assertNotIn("8.5 x 11", text)
        self.assertIn("164 pages", text)
        self.assertIn("same as in the paperback edition", text)
        # one ordered series (fix round 2): the description ends with name and number, the
        # same line as the paperback's
        self.assertTrue(text.endswith("\n\nThe Sudoku Ladder, Book 1."), text[-80:])
        self.assertTrue(paper["description"].endswith("\n\nThe Sudoku Ladder, Book 1."))
        self.assertNotIn("One of the", text)
        self.assertEqual(hard["series"], {"name": "The Sudoku Ladder", "number": 1})
        self.assertNotIn("series_name", hard)
        self.assertLessEqual(len(text), 4000)
        self.assertEqual(hard["price"]["royalty_per_copy_usd"], 3.56)
        self.assertEqual(hard["price"]["list_price_usd"], 19.99)
        self.assertIsNone(hard["price"]["expanded_distribution_royalty_usd"])
        self.assertEqual(hard["print"]["format"], "Hardcover")
        markdown = hardcover.to_markdown(hard)
        self.assertIn("Amazon.co.uk", markdown)
        self.assertNotIn("{", markdown)
        self.assertIn("- Series: The Sudoku Ladder, number 1", markdown)
        self.assertIn("- Images: Yes. AI-generated: the cover's ladder design", markdown)

    def test_bird_hardcover_listing(self):
        book, paper, hard = self.metas("birdwatcher")
        self.assertEqual(hardcover.problems(hard, paper), [])
        text = hard["description"]
        self.assertIn("fits a day bag.", text)
        self.assertNotIn("glove box", text)
        self.assertIn("The 90 puzzles are the same as in the paperback edition.", text)
        self.assertEqual(hard["price"]["royalty_per_copy_usd"], 3.10)
        # the bird book stands alone: no series line, no series field
        self.assertTrue(text.endswith("The 90 puzzles are the same as in the paperback edition."))
        self.assertNotIn("series", hard)
        self.assertNotIn("series_name", hard)
        markdown = hardcover.to_markdown(hard)
        self.assertIn("- Series: leave empty (this book stands alone, in no series)", markdown)
        self.assertIn("- Images: Yes. AI-generated: the cover's swallow design", markdown)

    def test_a_series_name_that_is_not_the_books_is_refused(self):
        book = books.load_book("sudoku-ladder")
        with self.assertRaises(ValueError):
            hardcover.build(book, {"puzzles": [{}] * 120}, {"pages": 164, "lesson_pages": 8,
                            "gutter_in": 0.75}, {"width_in": 1, "height_in": 1, "spine_in": 1},
                            "Test Author", "Some Other Series")

    def test_the_old_unordered_series_line_still_works(self):
        book, paper, _ = self.metas("birdwatcher")
        book = copy.deepcopy(book)
        book["hardcover"]["description_end"].append("One of the {series}.")
        data = {"puzzles": [{}] * 90, "habitats": [{}] * 8,
                "totals": {"puzzles": 90, "names_to_find": 1020, "different_birds": 415}}
        interior = {"pages": 120, "gutter_in": 0.625, "min_reader_text_pt": 16}
        cover = {"width_in": 14.034, "height_in": 10.4173, "spine_in": 0.4592,
                 "board_in": [6.1969, 9.2362], "wrap_in": 0.5906, "hinge_in": 0.3937}
        with self.assertRaises(ValueError):
            hardcover.build(book, data, interior, cover, "Test Author")
        hard = hardcover.build(book, data, interior, cover, "Test Author", SERIES)
        self.assertTrue(hard["description"].endswith("One of the %s." % SERIES))
        self.assertEqual(hardcover.problems(hard, paper), [])
        hard["description"] = hard["description"].replace("One of the", "Part of the")
        self.assertTrue(any("series line" in f for f in hardcover.problems(hard, paper)))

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
