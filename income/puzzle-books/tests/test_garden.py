"""Garden Nonograms: listing, page plan and pages, built from the public demo
pictures and small test pictures (the book's picture library is private)."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from puzzlebooks import books, layout, metadata, nonogram as ng, pdf_interior, pdfcheck  # noqa: E402

FONTS = layout.fonts_available()
STAIRS10 = ["#" * k + "." * (10 - k) for k in range(1, 11)]


def entry(number, level, name, rows):
    return books.nonogram_entry(number, {"name": name, "rows": rows}, ng.grade(rows))


def small_data():
    book = books.load_book("garden-nonograms")
    demo = books.load_demo(book)
    data = books.generate_nonograms(dict(book, levels=[]), "public-test", [], demo)
    cover = next(d for d in demo if d["role"] == "cover")
    data["puzzles"] = [entry(1, 1, "Stairs", STAIRS10), entry(2, 3, "Tulip", cover["rows"])]
    data["levels"] = [{"level": 1}, {"level": 3}]
    return book, data


def garden_meta(pages=128):
    book = books.load_book("garden-nonograms")
    data = {"puzzles": [{"size": 10}] * 20 + [{"size": 15}] * 40 + [{"size": 20}] * 40}
    interior = {"pages": pages, "lesson_pages": 5, "gutter_in": 0.625, "min_reader_text_pt": 16}
    cover = {"width_in": 17.5383, "height_in": 11.25, "spine_in": 0.2883}
    return book, metadata.build(book, data, interior, cover, "Test Author")


class Listing(unittest.TestCase):
    def test_listing_rules_and_money(self):
        book, meta = garden_meta()
        self.assertEqual(metadata.problems(meta), [])
        self.assertEqual(metadata.banned_in_book(book), [])
        self.assertEqual(meta["counts"]["levels"], 5)
        self.assertEqual(meta["counts"]["grid_sizes"], [10, 15, 20])
        self.assertIn("5 levels of 20", meta["description"])
        self.assertIn("128 pages", meta["description"])
        self.assertLess(len(meta["title"]) + len(meta["subtitle"]) + 1, 200)
        self.assertEqual(meta["price"]["printing_cost_usd"], 3.176)
        self.assertEqual(meta["price"]["royalty_per_copy_usd"], 2.82)
        self.assertEqual(meta["price"]["min_list_price_usd"], 6.36)  # 3.176 / 0.50, rounded up
        self.assertEqual(meta["print"]["large_print"], "Yes")
        self.assertNotIn("series", meta)
        self.assertIn("- Series, edition: leave empty", metadata.to_markdown(meta))

    def test_pictures_designed_by_ai_are_declared(self):
        book, meta = garden_meta()
        self.assertTrue(meta["ai_disclosure"]["images"].startswith("Yes"))
        self.assertTrue(meta["ai_disclosure"]["text"].startswith("Yes"))
        self.assertIn("line-solving rules", meta["ai_disclosure"]["why"])
        self.assertNotIn("only the text qualifies", meta["ai_disclosure"]["why"])
        self.assertIn("Images: Yes", metadata.to_markdown(meta))


class Picking(unittest.TestCase):
    def test_a_subject_repeats_only_when_the_level_runs_out_of_new_ones(self):
        # full-width bands: 10 x 10 ones are level 1, 15 x 15 ones level 2
        def band(size, h):
            return ["#" * size] * h + ["." * size] * (size - h)
        pictures = [{"name": "Pot", "rows": band(10, 1)}, {"name": "Hoe", "rows": band(10, 2)},
                    {"name": "Pot", "rows": band(15, 1)}, {"name": "Rake", "rows": band(15, 2)}]
        for seed in map(str, range(20)):
            book = {"levels": [{"level": 1, "count": 1}, {"level": 2, "count": 1}]}
            names = [p["name"] for p in books.generate_nonograms(book, seed, pictures, [])["puzzles"]]
            self.assertEqual(len(set(names)), 2, names)  # a new subject while one is left
            book["levels"][1]["count"] = 2  # level 2 must now take both, so a repeat is allowed
            self.assertEqual(len(books.generate_nonograms(book, seed, pictures, [])["puzzles"]), 3)


class LessonChoice(unittest.TestCase):
    def test_early_lessons_never_show_a_shaded_square_outside_the_blocks(self):
        U, F = ng.UNKNOWN, ng.FILLED

        def blind(clue, n):
            return {"left": ng.leftmost(clue, [U] * n), "right": ng.rightmost(clue, [U] * n)}

        stray = {"clue": [3], "before": [U] * 6 + [F] + [U] * 3}  # pushed left, 7 is uncovered
        inside = {"clue": [7], "before": [U] * 4 + [F] + [U] * 5}  # both pushes cover 5
        self.assertFalse(books._covered(stray, blind([3], 10)))
        self.assertTrue(books._covered(inside, blind([7], 10)))


class PagePlan(unittest.TestCase):
    def test_hundred_puzzles_make_the_planned_book(self):
        levels = [{"level": n} for n in range(1, 6)]
        puzzles = [{"number": n + 1, "level": 1 + n // 20} for n in range(100)]
        items = pdf_interior.nonogram_items({"levels": levels, "puzzles": puzzles})
        kinds = [k for k, _ in items]
        self.assertEqual(len(items), 128)
        self.assertEqual(kinds[:4], ["title", "copyright", "contents", "howto"])
        self.assertEqual(kinds.index("solutions") + 1, 111)
        self.assertEqual(kinds.count("solutions"), 17)
        self.assertEqual(kinds.count("lesson"), 5)
        self.assertEqual(kinds.count("blank"), 0)
        self.assertEqual(kinds[-1], "notes")


@unittest.skipUnless(FONTS, "Liberation fonts are not installed")
class Pages(unittest.TestCase):
    def test_pages_stay_in_the_safe_area_and_print_clean(self):
        book, data = small_data()
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "pages.pdf")
            doc = layout.Document(path, 612, 792, layout.book_margins(128, 0.625))
            pdf_interior.title_page_nonogram(doc, book, data, "Test Author")
            pdf_interior.howto_page_nonogram(doc, book, data)
            for puzzle in data["puzzles"]:
                pdf_interior.nonogram_puzzle_page(doc, puzzle)
            pdf_interior.nonogram_puzzle_page(doc, dict(entry(3, 4, "Big", ["#" * 20] * 20), size=20))
            example = books.nonogram_lesson_example(data, 3, "pull")
            self.assertIsNotNone(example)
            self.assertEqual(example["rule"], "S")
            self.assertNotEqual(example["left"], example["right"])
            level = next(l for l in book["levels"] if l["level"] == 3)
            pdf_interior.nonogram_lesson_page(doc, level, example, (41, 60))
            pdf_interior.nonogram_solution_page(doc, data["puzzles"])
            pages = doc.save()
            self.assertEqual(pdfcheck.problems(path, pages=pages, size=(612, 792)), [])

    def test_caption_matches_the_line(self):
        book, data = small_data()
        example = books.nonogram_lesson_example(data, 3, "pull")
        caption = pdf_interior.nonogram_caption(example)
        self.assertIn("clue %s" % " ".join(map(str, example["clue"])), caption)
        self.assertIn("shaded square already found", caption)
        for i in example["new"]:
            self.assertIn(str(i + 1), caption)

    def test_solutions_sheet_has_no_names(self):
        book, data = small_data()
        with tempfile.TemporaryDirectory() as folder:
            path = pdf_interior.solutions_sheet(data, os.path.join(folder, "sheet.pdf"))
            self.assertEqual(pdfcheck.problems(path, pages=1), [])
            import shutil
            import subprocess
            if shutil.which("pdftotext"):
                text = subprocess.run(["pdftotext", path, "-"], capture_output=True, text=True).stdout
                self.assertEqual(text.split(), ["1", "2"])


class ReviewFixes(unittest.TestCase):
    """Fix round after the review: padded pictures, repeated subjects, captions, clues."""

    def band(self, size, h):
        return ["#" * size] * h + ["." * size] * (size - h)

    def test_padded_pictures_are_left_out(self):
        tall, short = self.band(10, 8), self.band(10, 7)  # 2 and 3 empty rows
        self.assertEqual((books.empty_lines(tall), books.empty_lines(short)), (2, 3))
        pictures = [{"name": "Tall", "rows": tall}, {"name": "Short", "rows": short}]
        usable, rejected = books.grade_pictures(pictures, max_empty={10: 2})
        self.assertEqual([p["name"] for p, _ in usable], ["Tall"])
        self.assertEqual(rejected, {"too many empty rows and columns": ["Short"]})
        book = {"levels": [{"level": 1, "count": 1}], "max_empty_lines": {"10": 2}}
        data = books.generate_nonograms(book, "seed", pictures, [])
        self.assertEqual([p["name"] for p in data["puzzles"]], ["Tall"])
        self.assertEqual(data["max_empty_lines"], {"10": 2})
        books.check_nonograms(data)
        data["max_empty_lines"] = {"10": 1}
        with self.assertRaises(AssertionError):
            books.check_nonograms(data)

    def test_a_subject_never_repeats_inside_a_level(self):
        pictures = [{"name": "Pot", "rows": self.band(10, 9)}, {"name": "Pot", "rows": self.band(10, 8)}]
        book = {"levels": [{"level": 1, "count": 2}]}
        with self.assertRaises(ValueError):
            books.generate_nonograms(book, "seed", pictures, [])
        pictures[1]["name"] = "Hoe"
        data = books.generate_nonograms(book, "seed", pictures, [])
        books.check_nonograms(data)
        data["puzzles"][1]["name"] = data["puzzles"][0]["name"]
        with self.assertRaises(AssertionError):
            books.check_nonograms(data)

    def test_caption_names_dots_only_when_the_line_has_some(self):
        U, F, E = ng.UNKNOWN, ng.FILLED, ng.EMPTY

        def example(before):
            left, right = ng.leftmost([3], before), ng.rightmost([3], before)
            after = list(before)
            after[2] = F
            return {"puzzle": 1, "line": ("row", 1), "clue": [3], "rule": "B", "left": left,
                    "right": right, "before": before, "after": after, "new": [2]}
        plain = pdf_interior.nonogram_caption(example([U] * 5))
        dotted = pdf_interior.nonogram_caption(example([U] * 5 + [E]))
        self.assertNotIn("dots", plain.split("New:")[0])
        self.assertIn("Both positions keep off the dots.", dotted)

    def test_howto_page_tells_the_steps_it_does_not_draw(self):
        book, data = small_data()
        frames = pdf_interior.nonogram_frames(data["demo"]["howto"])
        rest = pdf_interior.howto_rest(frames[5:])
        self.assertTrue(rest.startswith("Then ") and rest.endswith("and the grid is solved."), rest)
        for _, _, step in frames[5:]:
            self.assertIn("%s %d (" % tuple(step["line"]), rest)
            shaded = [i + 1 for i in step["new"] if step["after"][i] == ng.FILLED]
            if shaded:
                self.assertIn(str(shaded[-1]), rest)
        self.assertEqual(pdf_interior.howto_rest([]), "")

    @unittest.skipUnless(FONTS, "Liberation fonts are not installed")
    def test_two_digit_column_clues_keep_apart(self):
        rows = ["#" * 20] * 20  # every column clue is 20
        row_clues, col_clues = ng.clues(ng.parse(rows))
        cell = pdf_interior.NONO_CELL[20]
        with tempfile.TemporaryDirectory() as folder:
            doc = layout.Document(os.path.join(folder, "c.pdf"), 612, 792,
                                  layout.book_margins(128, 0.625))
            page = doc.new_page()
            gx, gtop = page.x0 + 60, page.y1 - 80
            pdf_interior.nono_clues(page, gx, gtop, cell, row_clues, col_clues)
            boxes = [m for m in page.marks if m[0].startswith("text") and m[2] >= gtop]
            self.assertEqual(len(boxes), 20)
            for _, x0, _, x1, _ in boxes:
                self.assertLessEqual(x1 - x0, cell - 3.0)
            doc.save()


class _Drawn:
    """A stand-in page that records what nono_line draws."""

    def __init__(self):
        self.rects, self.circles = [], []
        self.c = self

    def rect(self, x, y, w, h, stroke=0.75, fill_gray=None, **kw):
        self.rects.append((x, y, w, h, fill_gray))

    def circle(self, x, y, r, stroke=0.75, fill_gray=None, **kw):
        self.circles.append((x, y, r, fill_gray))

    def line(self, *a, **kw):
        pass

    def text(self, *a, **kw):
        pass

    def mark(self, *a, **kw):
        pass

    def beginPath(self):
        return self

    def moveTo(self, *a):
        pass

    lineTo = moveTo

    def close(self):
        pass

    def setFillGray(self, *a):
        pass

    def drawPath(self, *a, **kw):
        pass


class LessonMarks(unittest.TestCase):
    """Fix round 2: a black dot means an empty square on every row of a lesson diagram."""

    def test_pushed_row_draws_shaded_squares_as_dark_fill_and_dots_only_for_empty(self):
        U, F, E = ng.UNKNOWN, ng.FILLED, ng.EMPTY
        cell = 20.0
        page = _Drawn()
        pdf_interior.nono_line(page, 0.0, 100.0, cell, [F, U, E, U, F], blocks=[(0, 1), (3, 4)])
        centres = sorted(round(x / cell - 0.5) for x, _, _, _ in page.circles)
        self.assertEqual(centres, [2])  # the one empty square
        self.assertTrue(all(g == 0.0 for *_, g in page.circles))  # black, as on every row
        dark = [(x, w) for x, y, w, h, g in page.rects if g == 0.0 and w < cell - 4 and w == h]
        self.assertEqual(sorted(int(x // cell) for x, _ in dark), [0, 4])
        grey = [r for r in page.rects if r[4] == 0.62]
        self.assertEqual(len(grey), 2)  # both pushed blocks still show
        for x, w in dark:  # each dark square sits inside its grey block
            self.assertTrue(any(gx < x and x + w < gx + gw for gx, _, gw, _, _ in grey))

    def test_rule_s_caption_names_the_dark_squares(self):
        book, data = small_data()
        example = books.nonogram_lesson_example(data, 3, "pull")
        caption = pdf_interior.nonogram_caption(example)
        self.assertIn("(the dark squares)", caption)
        self.assertNotIn("black dots", caption)
        for level in book["levels"]:
            for paragraph in level["lesson"]["paragraphs"]:
                self.assertNotIn("black dot", paragraph)


if __name__ == "__main__":
    unittest.main()
