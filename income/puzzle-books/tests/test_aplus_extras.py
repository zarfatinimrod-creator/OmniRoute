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

    def test_module_five_follows_the_series_ruling(self):
        # Book 1 names its place in the one ordered series; the bird book stands alone and
        # tells about itself; no module names the old unordered series
        sudoku = sudoku_project()["modules"][4]
        self.assertEqual((sudoku["type"], sudoku["headline"]),
                         (aplus.TEXT, "Book One of The Sudoku Ladder"))
        self.assertNotIn("image", sudoku)
        bird = books.load_book("birdwatcher")
        data = {"puzzles": [{}] * 90, "habitats": [{}] * 8,
                "totals": {"puzzles": 90, "names_to_find": 1020, "different_birds": 415}}
        module = aplus.project(bird, data, {}, SERIES, "unused", extras.compare_chart(
            [(bird, data, {})]))["modules"][4]
        self.assertEqual(module, dict(bird["aplus"]["text"], type=aplus.TEXT))
        self.assertNotIn(SERIES, str(module))
        self.assertEqual(aplus.text_problems(module["body"], aplus.CAPS["text_body"], "m5"), [])
        texts = extras.series_texts("", "Some Pen Name", ["The Sudoku Ladder"], 415)
        self.assertEqual(aplus.project(books.load_book("sudoku-ladder"), {"puzzles": [{}] * 120},
                                       {"lesson_pages": 8}, texts["name"], texts["aplus_body"],
                                       {"columns": [], "rows": []},
                                       texts["aplus_headline"])["modules"][4]["body"],
                         texts["aplus_body"])
        # a book with neither keeps the old unordered form
        plain = copy.deepcopy(bird)
        del plain["aplus"]["text"]
        module = aplus.series_module(plain, SERIES, "A plain description.")
        self.assertEqual(module["headline"], "Part of the %s" % SERIES)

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
        return extras.series_texts("", "Some Pen Name", ["The Sudoku Ladder"], 415)

    def test_texts_pass_the_rules(self):
        texts = self.texts()
        self.assertEqual(extras.series_problems(texts), [])
        self.assertTrue(texts["biography"].startswith("Some Pen Name is the pen name"))
        self.assertLessEqual(len(texts["description"]), 1000)
        self.assertLessEqual(len(texts["biography"]), 1000)
        # fix round 2: one ordered series of the two sudoku books; the others stand alone
        self.assertTrue(texts["ordered"])
        self.assertEqual(texts["name"], "The Sudoku Ladder")
        self.assertEqual([(b["number"], b["title"]) for b in texts["books"]],
                         [(1, "The Sudoku Ladder"), (2, "The Sudoku Ladder, Book 2")])
        self.assertEqual([b["title"] for b in texts["standalone"]],
                         ["Birdwatcher's Word Search", "Garden Nonograms"])
        self.assertNotIn("paperback_description_line", texts)
        self.assertNotIn("Birdwatcher", texts["description"])
        self.assertIn("Read them in order.", texts["description"])
        self.assertEqual(aplus.text_problems(texts["aplus_body"], aplus.CAPS["text_body"], "a+"), [])

    def test_a_series_name_that_is_not_the_ruled_one_is_refused(self):
        with self.assertRaises(ValueError):
            extras.series_texts("Some Other Series", "X", ["The Sudoku Ladder"], 415)
        self.assertEqual(extras.series_texts("The Sudoku Ladder", "X", [], 415)["name"],
                         "The Sudoku Ladder")

    def test_series_markdown_lists_the_books_in_order(self):
        text = extras.series_markdown(self.texts(), "Some Pen Name")
        self.assertIn("- Reading order: ordered", text)
        self.assertLess(text.index("  1. The Sudoku Ladder\n"), text.index("  2. The Sudoku Ladder, Book 2"))
        self.assertIn("Not in any series (leave Series empty): Birdwatcher's Word Search, Garden "
                      "Nonograms", text)
        self.assertNotIn("Add this line", text)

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
        texts = extras.series_texts("", "Some Pen Name", ["The Sudoku Ladder"], 415)
        editions = {}
        for slug, pages in (("sudoku-ladder", 164), ("birdwatcher", 120)):
            book = books.load_book(slug)
            meta = {"title": book["title"], "subtitle": book["subtitle"], "author": "Some Pen Name",
                    "language": "English", "description": "A description.",
                    "keywords": book["keywords"], "categories": book["categories"],
                    "print": {"pages": pages, "trim_in": book["hardcover"]["trim_in"],
                              "cover_finish": "Matte", "cover_size_in": [14.0, 10.4]},
                    "ai_disclosure": {"text": "Yes. AI-generated: the text was drafted with an AI "
                                              "assistant and then edited.",
                                      "images": book["ai_images"]}}
            if "series" in book:
                meta["series"] = dict(book["series"])
                meta["description"] += "\n\nThe Sudoku Ladder, Book 1."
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
        # the series step: one ordered series, its books by number, the bird book outside it
        self.assertIn("## ד. עמוד סדרה: The Sudoku Ladder", text)
        self.assertIn("ordered", text)
        self.assertIn("- מספר 1:\n\n```text\nThe Sudoku Ladder\n```", text)
        self.assertIn("- מספר 2:\n\n```text\nThe Sudoku Ladder, Book 2\n```", text)
        self.assertIn("לא להוסיף לשום סדרה: Birdwatcher's Word Search, Garden Nonograms", text)
        # a series page set up from an earlier page is emptied before the new one is saved
        # (a blank line first, or Markdown runs steps 6 to 9 into the paragraph above them)
        self.assertIn("באותו מספר.\n\n6. אם יצרת לפי דף קודם עמוד סדרה אחר (בלי סדר, עם שני"
                      " הספרים): להוציא ממנו את כל הספרים. את העמוד הריק אפשר למחוק.\n7. לא"
                      " להוסיף לשום סדרה:", text)
        self.assertIn("Series: The Sudoku Ladder, מספר 1.", text)
        self.assertIn("Series: להשאיר ריק. הספר הזה עומד לבד, בלי סדרה.", text)
        self.assertNotIn("unordered", text)
        # both books, once in the new-book form and once in the update of a book already there
        self.assertEqual(text.count("Texts Yes, Images Yes, Translations No"), 4)
        self.assertNotIn("Images No", text)
        self.assertIn("The cover's swallow design was laid out by an AI assistant", text)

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


    def test_the_addendum_sends_the_owner_to_the_paperbacks_page(self):
        # not to an earlier handover page, whose files and answers are out of date
        loaded, table, texts, projects = self.fake()
        projects["sudoku-ladder"] = copy.deepcopy(projects["sudoku-ladder"])
        compare = next(m for m in projects["sudoku-ladder"]["modules"] if m["type"] == aplus.COMPARE)
        compare["add_after_live"] = ["The Sudoku Ladder, Book 2"]
        with tempfile.TemporaryDirectory() as parent:
            v2 = os.path.join(parent, "v2")
            text = handover.addendum(os.path.join(v2, "hard"), os.path.join(v2, "paper"), loaded, table,
                                     texts, projects)
        self.assertNotIn("דף המסירה הראשון", text)
        intro = text[:text.index("\n## א.")]
        self.assertIn("`v2/paper/handover-he.md`", intro)
        series = text[text.index("\n## ד."):text.index("\n## ה.")]
        self.assertIn("לפי `v2/paper/handover-he.md`", series)
        self.assertIn("אחרי ש-The Sudoku Ladder, Book 2 חי ב-Amazon", text)

    def addendum_in(self, parent):
        loaded, table, texts, projects = self.fake()
        out = os.path.join(parent, "v2", "hard")
        text = handover.addendum(out, os.path.join(parent, "v2", "paper"), loaded, table, texts,
                                 projects)
        return text, out, (loaded, table, texts, projects)

    def test_every_file_is_named_with_the_folder_above_the_delivery_folder(self):
        # an earlier delivery folder of the same name (hard/, from hard.zip) holds old files
        with tempfile.TemporaryDirectory() as parent:
            text, out, parts = self.addendum_in(parent)
            self.assertEqual(handover.check(text, *parts, out=out), [])
            for path in ("v2/hard/sudoku-ladder-hardcover/interior.pdf",
                         "v2/hard/birdwatcher-hardcover/cover.pdf",
                         "v2/hard/aplus/sudoku-ladder/m1-overlay-1940x600.png",
                         "v2/hard/aplus/compare/sudoku-ladder-300x600.png"):
                self.assertIn("```text\n%s\n```" % path, text)
            self.assertIn("את התיקייה `v2/hard` (או קובץ zip שלה)", text)
            self.assertEqual(handover.bare_paths(text, out), [])
            # a bare path is a fault, wherever it stands
            bad = text.replace("v2/hard/sudoku-ladder-hardcover/interior.pdf",
                               "hard/sudoku-ladder-hardcover/interior.pdf", 1)
            self.assertTrue([p for p in handover.check(bad, *parts, out=out) if "v2/" in p])
            self.assertEqual(len(handover.bare_paths(bad, out)), 1)
            self.assertEqual(handover.bare_paths("see `my-hard/x.pdf` and `v2/hard/x.pdf`", out), [])

    def test_the_addendum_replaces_the_earlier_hardcover_folder(self):
        with tempfile.TemporaryDirectory() as parent:
            text, _, _ = self.addendum_in(parent)
        intro = text[:text.index("\n## א.")]
        self.assertIn("התוספת הזו מחליפה את דף המסירה ואת התוספת הקודמים של הכריכות הקשות:"
                      " התיקייה `hard` שקיבלת קודם לבד, לא בתוך `v2` (מהקובץ `hard.zip`).", intro)
        self.assertIn("לא מעלים ממנה שום קובץ ולא מעתיקים ממנה שום ערך", intro)

    def test_a_hardcover_already_on_the_bookshelf_is_updated(self):
        with tempfile.TemporaryDirectory() as parent:
            text, _, (loaded, _, _, _) = self.addendum_in(parent)
        sudoku = text[text.index("\n## א."):text.index("\n## ב.")]
        birds = text[text.index("\n## ב."):text.index("\n## ג.")]
        for section, slug in ((sudoku, "sudoku-ladder"), (birds, "birdwatcher")):
            self.assertIn("לא יוצרים ספר חדש", section[:400])
            update = section[section.index("**עדכון של ספר קיים**"):]
            self.assertIn("2. `Edit hardcover content`. ב-Manuscript להעלות את הקובץ:\n\n```text\n"
                          "v2/hard/%s-hardcover/interior.pdf\n```" % slug, update)
            self.assertIn("ב-Book cover להעלות את הקובץ:\n\n```text\nv2/hard/%s-hardcover/cover.pdf"
                          % slug, update)
            self.assertIn("Texts Yes, Images Yes, Translations No", update)
            self.assertIn("3. `Edit hardcover details`: למחוק את כל הטקסט שב-Description", update)
            last = loaded[slug]["hard"]["description"].strip().split("\n")[-1]
            self.assertIn("```text\n%s\n```" % last, update)
            self.assertIn("`Publish Your Hardcover Book`. בלי הלחיצה הזו", update)
        self.assertIn("Series: The Sudoku Ladder, מספר 1 (", sudoku[sudoku.index("**עדכון"):])
        self.assertIn("אם בשדה כבר סדרה אחרת מדף קודם: להחליף אותה בזו",
                      sudoku[sudoku.index("**עדכון"):])
        bird_update = birds[birds.index("**עדכון"):]
        self.assertNotIn("The Sudoku Ladder, מספר", bird_update)
        self.assertIn("Series: ריק, הספר עומד לבד.", bird_update)


def paperback_metas(author="Some Pen Name"):
    from puzzlebooks import metadata

    sudoku, birds = books.load_book("sudoku-ladder"), books.load_book("birdwatcher")
    return {
        "sudoku-ladder": metadata.build(
            sudoku, {"puzzles": [{}] * 120},
            {"pages": 164, "lesson_pages": 8, "gutter_in": 0.75, "min_reader_text_pt": 16},
            {"width_in": 17.6193, "height_in": 11.25, "spine_in": 0.3693}, author),
        "birdwatcher": metadata.build(
            birds, {"puzzles": [{}] * 90, "habitats": [{}] * 8,
                    "totals": {"puzzles": 90, "names_to_find": 1020, "different_birds": 415}},
            {"pages": 120, "gutter_in": 0.625, "min_reader_text_pt": 16},
            {"width_in": 12.5202, "height_in": 9.25, "spine_in": 0.2702}, author),
    }


def write_paperbacks(folder, metas):
    for slug, meta in metas.items():
        os.makedirs(os.path.join(folder, slug, "previews"))
        extras.write_json(os.path.join(folder, slug, "metadata.json"), meta)
        for name in ("cover.png", "page-006.png"):
            with open(os.path.join(folder, slug, "previews", name), "wb") as handle:
                handle.write(b"png")


class PaperbackPage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.paper = os.path.join(self.tmp.name, "v2", "paper")
        self.metas = paperback_metas()
        write_paperbacks(self.paper, self.metas)

    def tearDown(self):
        self.tmp.cleanup()

    def test_every_value_from_the_files_with_the_rebuilt_folder_in_each_path(self):
        text = handover.paperback_page(self.paper)
        self.assertEqual(handover.paperback_check(text, self.paper), [])
        self.assertNotIn(self.tmp.name, text)
        self.assertFalse([line for line in text.splitlines() if line.startswith("/")])
        self.assertIn("```text\nv2/paper/sudoku-ladder/interior.pdf\n```", text)
        self.assertIn("```text\nv2/paper/birdwatcher/cover.pdf\n```", text)
        self.assertIn("v2/paper/sudoku-ladder/previews/page-006.png", text)
        # both books answer Images: Yes, with the note of their own metadata
        self.assertEqual(text.count("Texts: Yes. Images: Yes. Translations: No."), 2)
        self.assertIn("The cover's ladder design was laid out by an AI assistant", text)
        self.assertIn("The cover's swallow design was laid out by an AI assistant", text)
        # the series: Book 1 joins The Sudoku Ladder as number 1, the bird book stands alone
        self.assertIn("Series: הסדרה הזו, מספר 1.", text)
        self.assertIn("```text\nThe Sudoku Ladder\n```", text)
        self.assertIn("Series: להשאיר ריק. הספר הזה עומד לבד, בלי סדרה. אם הוא כבר משויך לסדרה"
                      " מדף קודם: להסיר אותו ממנה.", text)
        self.assertTrue(self.metas["sudoku-ladder"]["description"].endswith("The Sudoku Ladder, Book 1."))
        self.assertIn("First name = Some Pen, Last name = Name", text)
        # a book already on the Bookshelf is updated, never created again
        self.assertEqual(text.count("**עדכון של ספר קיים**"), 2)
        self.assertIn("2. `Edit paperback content`. ב-Manuscript להעלות את הקובץ:\n\n```text\n"
                      "v2/paper/sudoku-ladder/interior.pdf\n```", text)
        self.assertIn("השורה האחרונה של ה-Description החדש:\n\n```text\nThe Sudoku Ladder, Book 1.\n```",
                      text)
        # the series name stands right under the Series line, never under Edition
        self.assertIn("ב-Bookshelf):\n\n```text\nThe Sudoku Ladder\n```\n\nEdition number: להשאיר ריק.",
                      text)
        self.assertIn("| Amazon.co.jp | JPY | 1650 |", text)
        self.assertNotIn("Images: No", text)

    def test_a_lost_value_is_found(self):
        text = handover.paperback_page(self.paper)
        meta = self.metas["birdwatcher"]
        self.assertTrue(handover.paperback_check(text.replace(meta["description"], "x"), self.paper))

    def test_the_page_must_be_there_and_current(self):
        self.assertIn("has no handover-he.md", handover.page_problem(self.paper))
        handover.write_paperback_page(self.paper)
        self.assertIsNone(handover.page_problem(self.paper))
        meta = dict(self.metas["sudoku-ladder"], description="Another description.")
        extras.write_json(os.path.join(self.paper, "sudoku-ladder", "metadata.json"), meta)
        self.assertIn("out of date", handover.page_problem(self.paper))

    def test_a_paperback_built_at_another_price_is_refused(self):
        meta = copy.deepcopy(self.metas["birdwatcher"])
        meta["price"]["list_price_usd"] = 8.99
        with self.assertRaises(ValueError):
            handover.paperback_page(self.paper, {"birdwatcher": meta})

    def test_the_command_line_writes_it(self):
        CommandLine().load().main(["--handover", "--out", self.paper])
        with open(os.path.join(self.paper, handover.PAGE), encoding="utf-8") as handle:
            self.assertEqual(handle.read(), handover.paperback_page(self.paper))

    def test_extras_stop_while_the_page_is_missing(self):
        hard = os.path.join(self.tmp.name, "v2", "hard")
        for slug in extras.SLUGS:
            series = books.load_book(slug).get("series")
            meta = {"author": "Some Pen Name", "series": series, "print": {"format": "Paperback"}}
            for path in (os.path.join(self.paper, slug), os.path.join(hard, slug + "-hardcover")):
                os.makedirs(path, exist_ok=True)
                extras.write_json(os.path.join(path, "metadata.json"), meta)
            for name in ("build-info.json", "puzzles.json"):
                extras.write_json(os.path.join(self.paper, slug, name), {})
        with self.assertRaises(SystemExit) as stop:
            extras.build(self.paper, hard, "Some Pen Name", log=lambda text: None)
        self.assertIn("--handover", str(stop.exception))
        self.assertFalse(os.path.exists(os.path.join(hard, "prices.json")))


class ComparisonChart(unittest.TestCase):
    def test_a_book_of_the_series_missing_from_the_chart_is_named(self):
        texts = extras.series_texts("", "Some Pen Name", ["The Sudoku Ladder"], 415)
        sudoku, birds = books.load_book("sudoku-ladder"), books.load_book("birdwatcher")
        chart = extras.compare_chart([(sudoku, {"puzzles": [{}] * 120}, {"lesson_pages": 8})])
        self.assertEqual(extras.missing_from_chart(sudoku, texts, chart), ["The Sudoku Ladder, Book 2"])
        self.assertEqual(extras.missing_from_chart(birds, texts, chart), [])
        project = sudoku_project()
        project["modules"][3]["add_after_live"] = ["The Sudoku Ladder, Book 2"]
        sheet = aplus.to_markdown(project, {}, "this folder")
        self.assertIn("When The Sudoku Ladder, Book 2 is live on Amazon: send Claude its paperback"
                      " ASIN.", sheet)
        self.assertEqual(aplus.problems(project), [])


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

    def test_hardcover_without_a_paperback_folder_stops(self):
        # --series is optional since fix round 2; the paperback folder is not
        cli = self.load()
        with tempfile.TemporaryDirectory() as folder:
            os.makedirs(os.path.join(folder, "pb"))
            with self.assertRaises(SystemExit):
                cli.main(["--book", "birdwatcher", "--edition", "hardcover",
                          "--out", os.path.join(folder, "out"), "--from", os.path.join(folder, "pb")])


if __name__ == "__main__":
    unittest.main()
