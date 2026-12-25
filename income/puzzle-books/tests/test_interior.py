import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import helpers  # noqa: E402
from puzzlebooks import books, kdp, layout, pdf_interior, pdfcheck  # noqa: E402

FONTS = layout.fonts_available()
INCH = layout.INCH


@unittest.skipUnless(FONTS, "Liberation fonts are not installed")
class SudokuInterior(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.book, cls.data = helpers.small_ladder()
        cls.path = os.path.join(cls.folder.name, "interior.pdf")
        cls.info = pdf_interior.build_sudoku(cls.book, cls.data, "Test Author", cls.path, year=2026)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_page_count_is_even_and_true(self):
        facts = pdfcheck.inspect(self.path)
        self.assertEqual(facts["pages"], self.info["pages"])
        self.assertEqual(self.info["pages"] % 2, 0)
        self.assertGreaterEqual(self.info["pages"], kdp.MIN_PAGES)

    def test_every_page_has_the_trim_size(self):
        facts = pdfcheck.inspect(self.path)
        self.assertTrue(facts["all_pages_same_size"])
        self.assertEqual(facts["page_sizes"], [(612.0, 792.0)])

    def test_print_ready(self):
        self.assertEqual(pdfcheck.problems(self.path, pages=self.info["pages"], size=(612, 792)), [])
        facts = pdfcheck.inspect(self.path)
        self.assertTrue(facts["fonts_embedded"])
        self.assertTrue(all("Liberation" in name for name in facts["fonts"]))
        self.assertEqual(facts["images"], 0)
        self.assertEqual(facts["rgb_operators"], [])

    def test_gutter_follows_page_count(self):
        self.assertEqual(self.info["gutter_in"], kdp.min_gutter(self.info["pages"]) + 0.25)

    def test_solutions_start_on_a_right_hand_page(self):
        self.assertEqual(self.info["solutions_page"] % 2, 1)
        self.assertLessEqual(len(self.info["blank_pages"]), pdf_interior.MAX_BLANKS)

    def test_same_input_same_bytes(self):
        again = os.path.join(self.folder.name, "again.pdf")
        pdf_interior.build_sudoku(self.book, self.data, "Test Author", again, year=2026)
        with open(self.path, "rb") as a, open(again, "rb") as b:
            self.assertEqual(a.read(), b.read())

    def test_printable_edition_in_two_paper_sizes(self):
        counts = []
        for name, size in (("letter", (612.0, 792.0)), ("a4", (595.276, 841.89))):
            path = os.path.join(self.folder.name, name + ".pdf")
            info = pdf_interior.build_sudoku(self.book, self.data, "Test Author", path,
                                             page_size=size, edition="printable", year=2026)
            self.assertEqual(pdfcheck.problems(path, pages=info["pages"], size=size, tolerance=1.0), [])
            self.assertEqual(info["gutter_in"], 0.5)
            counts.append(info["pages"])
        self.assertEqual(counts[0], counts[1])

    def test_every_lesson_has_a_true_worked_example(self):
        for rung in self.book["rungs"]:
            for lesson in rung["lessons"]:
                example = books.lesson_example(self.data, rung["level"], lesson["technique"])
                self.assertIsNotNone(example)
                self.assertEqual(example["step"]["t"], lesson["technique"])
                caption = pdf_interior.explain(example)
                self.assertNotIn("%", caption)
                self.assertIn(str(example["step"].get("place", (0, example["step"].get(
                    "digits", [0])[0]))[1]), caption)


class SafeArea(unittest.TestCase):
    @unittest.skipUnless(FONTS, "Liberation fonts are not installed")
    def test_text_in_the_margin_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            doc = layout.Document(os.path.join(folder, "x.pdf"), 432, 648,
                                  layout.book_margins(120, 0.625))
            page = doc.new_page()
            page.text(page.x0, page.y1 - 20, "inside", "Serif", 16)
            page.check()
            page.text(page.x0 - 10, page.y1 - 60, "sticks out into the margin", "Serif", 16)
            with self.assertRaises(layout.LayoutError):
                doc.save()

    @unittest.skipUnless(FONTS, "Liberation fonts are not installed")
    def test_upside_down_text_is_measured_too(self):
        with tempfile.TemporaryDirectory() as folder:
            doc = layout.Document(os.path.join(folder, "x.pdf"), 432, 648,
                                  layout.book_margins(120, 0.625))
            page = doc.new_page()
            page.text(page.x0 + 5, page.y0 + 40, "upside down", "Serif", 16, flip=True)
            with self.assertRaises(layout.LayoutError):
                page.check()

    def test_binding_side_alternates(self):
        margins = layout.book_margins(164, 0.75)
        left, right, top, bottom = margins(1)   # right-hand page: binding on the left
        self.assertEqual((left, right), (0.75 * INCH, 0.5 * INCH))
        left, right, top, bottom = margins(2)
        self.assertEqual((left, right), (0.5 * INCH, 0.75 * INCH))
        self.assertEqual((top, bottom), (0.5 * INCH, 0.5 * INCH))

    def test_blank_page_limit(self):
        items = [("a", None)] * 4 + [("solutions", None)] * 2
        planned = pdf_interior.plan_pages(list(items))
        self.assertEqual(len(planned) % 2, 0)
        odd = [("a", None)] * 3 + [("solutions", None)] * 2
        planned = pdf_interior.plan_pages(list(odd))
        self.assertEqual(planned.index(("solutions", None)) % 2, 0)
        self.assertLessEqual(sum(1 for kind, _ in planned if kind == "blank"), 2)


@unittest.skipUnless(FONTS, "Liberation fonts are not installed")
class SolvesWithLine(unittest.TestCase):
    """Fix round 2: on Book 1's pages too the line stops 30 pt short of the rung icon."""

    def page(self, solves_with, rungs=5):
        folder = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(folder, ignore_errors=True))
        doc = layout.Document(os.path.join(folder, "x.pdf"), 612, 792, layout.book_margins(164, 0.75))
        puzzle = {"number": 84, "rung": 5, "solves_with": solves_with, "hint": "Look at box 5.",
                  "givens": helpers.RUNG[5]}
        return pdf_interior.sudoku_puzzle_page(doc, puzzle, rungs=rungs)

    def test_both_lines_keep_clear_of_the_rung_icon(self):
        # the moves of Book 1's puzzles 84, 88 and 93, whose line ran under the icon
        moves = "singles, pointing, claiming, naked pair, hidden pair and naked triple"
        for rungs in (5, 10):
            page = self.page(moves, rungs)
            texts = [m for m in page.marks if m[0].startswith("text ")]
            first = next(k for k, m in enumerate(texts) if m[0].startswith("text 'Solves with"))
            lines = texts[first:first + 2]
            self.assertLess(lines[1][2], lines[0][2])  # the second line sits below the first
            for what, x0, y0, x1, y1 in lines:
                self.assertLessEqual(x1, page.x1 - 30 + 0.01, (rungs, what))

    def test_a_line_that_needs_three_rows_is_refused(self):
        with self.assertRaises(layout.LayoutError):
            self.page(", ".join(["naked singles, hidden singles, pointing and claiming"] * 4))


@unittest.skipUnless(FONTS, "Liberation fonts are not installed")
class WordSearchInterior(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.book, cls.data = helpers.small_birds()
        cls.path = os.path.join(cls.folder.name, "interior.pdf")
        cls.info = pdf_interior.build_wordsearch(cls.book, cls.data, "Test Author", cls.path,
                                                 year=2026)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_print_ready_at_six_by_nine(self):
        self.assertEqual(self.info["pages"] % 2, 0)
        self.assertEqual(pdfcheck.problems(self.path, pages=self.info["pages"], size=(432, 648)), [])

    def test_large_print_rule_holds(self):
        self.assertGreaterEqual(self.info["min_reader_text_pt"], 16)
        self.assertEqual(self.info["cell_in"], 0.32)

    def test_grids_are_fair(self):
        self.assertEqual(books.check_wordsearch(self.data, self.book), len(self.data["puzzles"]))

    def test_seed_decides_the_book(self):
        _, again = helpers.small_birds()
        self.assertEqual(again["puzzles"], self.data["puzzles"])
        _, other = helpers.small_birds(seed="another")
        self.assertNotEqual(other["puzzles"][0]["grid"], self.data["puzzles"][0]["grid"])


if __name__ == "__main__":
    unittest.main()
