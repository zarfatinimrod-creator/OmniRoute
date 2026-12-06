"""A+ Content (rule check, pictures), the series and author texts, the price file and
the Hebrew addendum. No network; pictures need poppler (pdftoppm, pdftotext)."""
import copy
import importlib.util
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import helpers  # noqa: E402
from puzzlebooks import aplus, books, extras, handover, kdp, layout, pdf_interior  # noqa: E402
from puzzlebooks import wordsearch as ws  # noqa: E402

FONTS = layout.fonts_available()
POPPLER = all(shutil.which(tool) for tool in ("pdftoppm", "pdftotext"))
SERIES = "Test Series Books"


def luminance(rgb):
    """WCAG relative luminance of an sRGB colour (0-255 channels)."""
    def channel(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (channel(v) for v in rgb[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def sudoku_project():
    book = books.load_book("sudoku-ladder")
    data = {"puzzles": [{}] * 120}
    interior = {"lesson_pages": 8}
    chart = extras.compare_chart([(book, data, interior)])
    return aplus.project(book, data, interior, SERIES, "A plain description of the series.", chart)


class RuleCheck(unittest.TestCase):
    def test_the_real_texts_pass(self):
        project = sudoku_project()
        self.assertEqual(aplus.problems(project), [])
        self.assertEqual(len(project["modules"]), 5)
        self.assertEqual(project["modules"][1]["blocks"][0]["body"][:6], "Eight ")
        bird = books.load_book("birdwatcher")
        data = {"puzzles": [{}] * 90, "habitats": [{}] * 8,
                "totals": {"puzzles": 90, "names_to_find": 1020, "different_birds": 415}}
        chart = extras.compare_chart([(bird, data, {})])
        project = aplus.project(bird, data, {}, SERIES, "A plain description.", chart)
        self.assertEqual(aplus.problems(project), [])
        self.assertEqual(project["modules"][2]["headline"], "Eight Habitats, 415 Birds")

    def refused(self, text, cap=200):
        return aplus.text_problems(text, cap, "test")

    def test_each_banned_case_is_refused(self):
        for text in ("The latest puzzles", "Now in print", "A new book", "On sale", "Free hints",
                     "A bonus page", "Cheap fun", "An affordable book", "Buy it", "Best puzzles",
                     "A bestseller", "Top-rated puzzles", "We guarantee it", "Read the reviews",
                     "A Christmas gift", "Holiday fun", "Visit http://x", "See www", "Mail a@b",
                     "Shop at x.com", "#1 book", "Only $5", "Not yet solved"):
            self.assertTrue(self.refused(text), text)

    def test_digits_under_ten_and_capitals_are_refused(self):
        self.assertTrue(self.refused("Solve 5 puzzles"))
        self.assertTrue(self.refused("A LARGE book"))
        self.assertEqual(self.refused("Solve 120 puzzles on a 15 by 15 grid with 1,020 names"), [])

    def test_lengths_are_capped(self):
        self.assertTrue(self.refused("x" * 61, aplus.CAPS["headline"]))
        self.assertEqual(self.refused("x" * 60, aplus.CAPS["headline"]), [])
        project = sudoku_project()
        project["modules"][1]["blocks"][0]["alt"] = "a" * 101
        self.assertTrue(aplus.problems(project))

    def test_more_than_five_modules_is_refused(self):
        project = sudoku_project()
        project["modules"].append(copy.deepcopy(project["modules"][-1]))
        self.assertTrue(any("modules" in fault for fault in aplus.problems(project)))

    def test_a_crop_edge_through_a_word_is_found(self):
        words = [(10.0, 10.0, 40.0, 20.0, "word")]
        self.assertEqual(aplus.cut_words(words, (0, 0, 100, 100)), [])
        self.assertEqual(aplus.cut_words(words, (50, 0, 100, 100)), [])
        self.assertEqual(len(aplus.cut_words(words, (20, 0, 100, 100))), 1)

    def test_number_words(self):
        self.assertEqual(aplus.number_word(8, True), "Eight")
        self.assertEqual(aplus.number_word(12), "12")

    def test_module_names_are_kdps_labels(self):
        # the owner looks for these exact words in the A+ manager's menu
        self.assertEqual([m["type"] for m in sudoku_project()["modules"]],
                         ["Standard Image & Text Overlay", "Standard Three Images and Text",
                          "Standard Single Left Image", "Comparison Chart", "Standard Text Module"])

    def test_the_spare_banner_and_its_alt_text(self):
        first = sudoku_project()["modules"][0]
        self.assertEqual(first["image_spare"], "m1-overlay-alt-1940x600.png")
        self.assertNotIn("puzzle", first["alt_spare"].lower())
        project = sudoku_project()
        project["modules"][0]["alt_spare"] = "a" * 101
        self.assertTrue(any("spare alt" in f for f in aplus.problems(project)))

    def test_every_table_row_has_as_many_cells_as_its_header(self):
        lines = aplus.to_markdown(sudoku_project(), {}, "this folder").splitlines()
        tables, current = [], []
        for line in lines + [""]:
            if line.startswith("|"):
                current.append(line)
            elif current:
                tables.append(current)
                current = []
        self.assertTrue(tables)
        for table in tables:
            self.assertEqual({row.count("|") for row in table}, {table[0].count("|")}, table[:2])
        separator = tables[0][1]
        self.assertRegex(separator, r"^\|(---\|)+$")


@unittest.skipUnless(FONTS and POPPLER, "fonts or poppler missing")
class Pictures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.book, cls.data = helpers.small_ladder()
        paper = os.path.join(cls.folder.name, "paper")
        os.makedirs(paper)
        interior = pdf_interior.build_sudoku(cls.book, cls.data, "Test Author",
                                             os.path.join(paper, "interior.pdf"), year=2026)
        cls.facts = aplus.build_images(cls.book, cls.data, paper, {"interior": interior},
                                       os.path.join(cls.folder.name, "aplus"))
        cls.bird_book, cls.bird_data = helpers.small_birds()

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_sizes_mode_bytes_and_text(self):
        self.assertEqual(len(self.facts), 6)  # five module pictures and the spare banner
        for name, about in self.facts.items():
            path = os.path.join(self.folder.name, "aplus", name)
            self.assertEqual(aplus.image_problems(path, about["size"]), [], name)
            self.assertEqual(about["problems"], [], name)
            if name == aplus.OVERLAY_SPARE:
                self.assertIsNone(about["min_text_px"])
            else:
                self.assertGreaterEqual(about["min_text_px"], aplus.MIN_TEXT_PX, name)
            self.assertLess(about["bytes"], aplus.MAX_BYTES)

    def test_the_spare_banners_draw_no_text(self):
        # KDP's module page: no text in an overlay background image
        from reportlab.pdfgen import canvas

        calls = []

        def record(name):
            def note(self, *args, **kwargs):
                calls.append((name, args[2] if len(args) > 2 else None))
            return note

        for book, data, draw in ((self.book, self.data, aplus.overlay_ladder),
                                 (self.bird_book, self.bird_data, aplus.overlay_birds)):
            for plain in (False, True):
                calls.clear()
                with mock.patch.object(canvas.Canvas, "drawString", record("drawString")), \
                        mock.patch.object(canvas.Canvas, "drawCentredString", record("centred")), \
                        mock.patch.object(canvas.Canvas, "drawRightString", record("right")):
                    image, about = draw(book, data, plain=plain)
                self.assertEqual(image.size, aplus.SIZES["overlay"])
                if plain:
                    self.assertEqual(calls, [], draw.__name__)
                    self.assertIsNone(about["min_text_px"])
                else:
                    self.assertTrue(calls, draw.__name__)

    def test_the_lattice_starts_on_its_own_line(self):
        image, about = aplus.overlay_ladder(self.book, self.data)
        start = about["art_from_x_px"]
        ground = image.getpixel((start - 20, 5))
        # just right of the 45% line, every row of the edge column is lattice, not ground:
        # a vertical line runs down the edge instead of lines ending in mid-air
        edge = [image.getpixel((start, y)) for y in range(0, 600, 7)]
        self.assertTrue(all(px != ground for px in edge))

    def test_crops_come_from_the_real_pages(self):
        crops = [about for about in self.facts.values() if about["kind"].startswith("crop")]
        self.assertEqual(len(crops), 3)
        for about in crops:
            self.assertGreater(about["words"], 3)
            self.assertGreaterEqual(about["px_per_pt"], 1.5)

    def test_a_wrong_size_is_reported(self):
        path = os.path.join(self.folder.name, "aplus", "m3-left-600x600.png")
        self.assertTrue(aplus.image_problems(path, (300, 600)))

    def test_bird_drawings(self):
        for draw in (aplus.overlay_birds, aplus.habitat_chart):
            image, about = draw(self.bird_book, self.bird_data)
            self.assertEqual(image.mode, "RGB")
            self.assertGreaterEqual(about["min_text_px"], aplus.MIN_TEXT_PX)
        image, about = aplus.habitat_chart(self.bird_book, self.bird_data)
        self.assertEqual(sum(about["birds_per_section"]), len(
            {n for p in self.bird_data["puzzles"] for n in p["names"]}))

    def test_habitat_card_text_reads_at_four_and_a_half_to_one(self):
        image, about = aplus.habitat_chart(self.bird_book, self.bird_data)
        w, h = image.size
        margin, gap, cols = 14, 10, 2
        rows = (about["cards"] + 1) // 2
        cw, ch = (w - 2 * margin - gap) / cols, (h - 2 * margin - (rows - 1) * gap) / rows
        for k in range(about["cards"]):
            x0 = margin + (k % cols) * (cw + gap)
            top = margin + (k // cols) * (ch + gap)
            card = image.getpixel((int(x0 + 4), int(top + ch / 2)))
            for y0, y1 in ((top + 8, top + 70), (top + ch - 45, top + ch - 4)):  # title, counts
                strip = [image.getpixel((x, y)) for x in range(int(x0 + 8), int(x0 + cw - 8))
                         for y in range(int(y0), int(y1))]
                best = max(contrast(px, card) for px in strip)
                self.assertGreaterEqual(best, 4.5, "card %d, rows %d-%d" % (k, y0, y1))

    def test_the_solution_window_holds_whole_names(self):
        last = [p for p in self.bird_data["puzzles"]
                if p["band"] == max(q["band"] for q in self.bird_data["puzzles"])]
        p, r0, c0, span = aplus.solution_window(last, self.bird_book["grid_size"])
        self.assertEqual(span, 9)
        window = {(r, c) for r in range(r0, r0 + span) for c in range(c0, c0 + span)}
        whole = [q for q in p["placements"] if set(ws.word_cells(q)) <= window]
        self.assertGreaterEqual(len(whole), 2)
        self.assertTrue(0 <= r0 <= 15 - span and 0 <= c0 <= 15 - span)

    def test_the_solution_grid_is_found_from_its_letters(self):
        grid = ["ABC", "DEF", "GHI"]
        cell, left, top = 10.0, 100.0, 50.0
        words = [(left + c * cell + 3, top + r * cell + 2, left + c * cell + 7, top + r * cell + 8,
                  grid[r][c]) for r in range(3) for c in range(3)]
        self.assertEqual(aplus.solution_grid(words, grid, left, cell, (0, 0, 999, 999)),
                         (left, top, cell))
        words[4] = words[4][:4] + ("Z",)
        with self.assertRaises(aplus.AplusError):
            aplus.solution_grid(words, grid, left, cell, (0, 0, 999, 999))


class SeriesAndBiography(unittest.TestCase):
    def texts(self):
        return extras.series_texts(SERIES, "Some Pen Name", ["The Sudoku Ladder",
                                                             "Birdwatcher's Word Search"], 415)

    def test_texts_pass_the_rules(self):
        texts = self.texts()
        self.assertEqual(extras.series_problems(texts), [])
        self.assertIn("415 birds", texts["description"])
        self.assertTrue(texts["biography"].startswith("Some Pen Name is the pen name"))
        self.assertLessEqual(len(texts["description"]), 1000)
        self.assertLessEqual(len(texts["biography"]), 1000)
        self.assertFalse(texts["ordered"])

    def test_a_biography_about_a_person_is_refused(self):
        texts = self.texts()
        for bad in ("I write puzzles.", "She lives in Ohio.", "After ten years of work.",
                    "An award winner.", "A sudoku expert.", "See www.example.org"):
            changed = dict(texts, biography=texts["biography"] + " " + bad)
            self.assertTrue(extras.series_problems(changed), bad)
        self.assertTrue(extras.series_problems(dict(texts, biography="Puzzle books.")))

    def test_the_description_must_name_the_books(self):
        with self.assertRaises(ValueError):
            extras.series_texts(SERIES, "X", ["Another Title"], 415)


class PriceFile(unittest.TestCase):
    def test_four_editions(self):
        sudoku, birds = books.load_book("sudoku-ladder"), books.load_book("birdwatcher")
        table = extras.prices({("sudoku-ladder", "paperback"): (sudoku, 164),
                               ("sudoku-ladder", "hardcover"): (sudoku, 164),
                               ("birdwatcher", "paperback"): (birds, 120),
                               ("birdwatcher", "hardcover"): (birds, 120)})
        self.assertEqual(len(table["editions"]), 4)
        for entry in table["editions"]:
            self.assertEqual(entry["problems"], [])
            markets = {row["marketplace"] for row in entry["rows"]}
            if entry["binding"] == "hardcover":
                self.assertFalse(markets & {"JP", "AU", "CA"})
                self.assertIn("amazon_ca", entry)
            else:
                self.assertTrue({"JP", "AU", "CA"} <= markets)
                self.assertEqual(entry["expanded_distribution"]["decision"], "Off")
        ed = table["editions"][0]["expanded_distribution"]
        self.assertEqual(ed["paperback_royalty_if_on_usd"], 0.61)
        self.assertIn("|", extras.prices_markdown(table))


class Addendum(unittest.TestCase):
    def fake(self):
        loaded, projects = {}, {}
        texts = extras.series_texts(SERIES, "Some Pen Name", ["The Sudoku Ladder",
                                                              "Birdwatcher's Word Search"], 415)
        editions = {}
        for slug, pages in (("sudoku-ladder", 164), ("birdwatcher", 120)):
            book = books.load_book(slug)
            meta = {"title": book["title"], "subtitle": book["subtitle"], "author": "Some Pen Name",
                    "language": "English", "description": "A description.\n\nOne of the %s." % SERIES,
                    "keywords": book["keywords"], "categories": book["categories"],
                    "print": {"pages": pages, "trim_in": book["hardcover"]["trim_in"],
                              "cover_finish": "Matte", "cover_size_in": [14.0, 10.4]},
                    "ai_disclosure": {"text": "Yes. AI-generated: the text was drafted with an AI "
                                              "assistant and then edited."}}
            loaded[slug] = {"book": book, "paper": dict(meta), "hard": meta}
            editions[(slug, "paperback")] = (book, pages)
            editions[(slug, "hardcover")] = (book, pages)
            projects[slug] = sudoku_project() if slug == "sudoku-ladder" else dict(
                sudoku_project(), title=book["title"])
        table = extras.prices(editions)
        return loaded, table, texts, projects

    def test_sections_in_order_and_every_value_present(self):
        loaded, table, texts, projects = self.fake()
        with tempfile.TemporaryDirectory() as out:
            text = handover.addendum(out, out, loaded, table, texts, projects)
        positions = [text.index("\n## %s. " % letter) for letter in "אבגדהוז"]
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(handover.check(text, loaded, table, texts, projects), [])
        self.assertIn("| Amazon.co.jp | JPY | 1650 |", text)
        self.assertIn("| Amazon.se | SEK | 199 |", text)

    def test_files_are_named_inside_the_delivery_folder(self):
        # the owner works from his phone or his own computer: no path of the build machine
        loaded, table, texts, projects = self.fake()
        with tempfile.TemporaryDirectory() as parent:
            out = os.path.join(parent, "delivery")
            text = handover.addendum(out, out, loaded, table, texts, projects)
        self.assertNotIn(parent, text)
        self.assertIn("delivery/sudoku-ladder-hardcover/interior.pdf", text)
        self.assertIn("delivery/birdwatcher-hardcover/cover.pdf", text)
        self.assertIn("delivery/aplus/sudoku-ladder/m1-overlay-alt-1940x600.png", text)
        self.assertIn("delivery/aplus/compare/sudoku-ladder-300x600.png", text)
        self.assertFalse([line for line in text.splitlines() if line.startswith("/")])
        self.assertIn("Large print: לסמן רק אם KDP מציג את התיבה, בדיוק כמו בכריכה הרכה.", text)

    def test_a_lost_value_is_found(self):
        loaded, table, texts, projects = self.fake()
        with tempfile.TemporaryDirectory() as out:
            text = handover.addendum(out, out, loaded, table, texts, projects)
        self.assertTrue(handover.check(text.replace(texts["biography"], "x"), loaded, table, texts,
                                       projects))


class CommandLine(unittest.TestCase):
    def load(self):
        path = os.path.join(os.path.dirname(__file__), "..", "build.py")
        spec = importlib.util.spec_from_file_location("build_cli_hc", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_hardcover_needs_a_paperback_folder_outside_the_repository(self):
        cli = self.load()
        here = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        root = cli.repository_root(here)
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(SystemExit):
                cli.main(["--book", "birdwatcher", "--edition", "hardcover", "--out", folder,
                          "--series", SERIES])
            with self.assertRaises(SystemExit):
                cli.main(["--book", "birdwatcher", "--edition", "hardcover", "--out", folder,
                          "--from", os.path.join(root, "x"), "--series", SERIES])
            with self.assertRaises(SystemExit):
                cli.main(["--extras", "--out", os.path.join(folder, "pb", "out"),
                          "--from", os.path.join(folder, "pb"), "--series", SERIES])

    def test_hardcover_needs_a_series(self):
        cli = self.load()
        with tempfile.TemporaryDirectory() as folder:
            os.makedirs(os.path.join(folder, "pb"))
            with self.assertRaises(SystemExit):
                cli.main(["--book", "birdwatcher", "--edition", "hardcover",
                          "--out", os.path.join(folder, "out"), "--from", os.path.join(folder, "pb")])


if __name__ == "__main__":
    unittest.main()
