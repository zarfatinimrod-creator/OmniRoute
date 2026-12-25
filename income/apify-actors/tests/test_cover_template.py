"""KDP Cover Template & Spine Width Calculator: numbers, rejections, files, charging."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest

import helpers
from helpers import needs_pdftoppm
from common import cover
from common import kdp_rules as rules
from puzzlebooks import kdp, pdf_cover

_, core, main = helpers.cover_actor()
OPTS = {"numbersOnly": False, "pngDpi": 300, "marketplaces": ["US"]}
PRICES = {"cover-template": 0.02, "print-quote": 0.002}
GUIDE_LABEL = re.compile(
    r"^(BACK COVER|FRONT COVER|trim [\d.]+ x [\d.]+ in|board [\d.]+ x [\d.]+ in"
    r"|wrap or bleed: cut off or folded away|trim line, spine folds|text safe area"
    r"|spine text area|barcode area: keep clear|SPINE [\d.]+ in"
    r"|No spine text: KDP needs at least 79 pages|keep clear \(barcode\)|hinge)$")


def row(**book):
    book.setdefault("binding", "paperback")
    book.setdefault("paper", "white")
    return core.book_row(1, book, OPTS)


class PaperbackNumbers(unittest.TestCase):
    def test_the_two_reference_sizes(self):
        r = row(trim="6x9", pages=120)
        self.assertAlmostEqual(r["coverWidthIn"], 12.52024, places=6)
        self.assertAlmostEqual(r["coverHeightIn"], 9.25, places=6)
        r = row(trim="8.5x11", pages=164)
        self.assertAlmostEqual(r["coverWidthIn"], 17.619328, places=6)
        self.assertAlmostEqual(r["coverHeightIn"], 11.25, places=6)

    def test_spine_and_width_for_every_paper(self):
        for paper, per_page in rules.SPINE_PER_PAGE.items():
            low, high = rules.page_range("paperback", 6, 9, paper)
            for pages in (24, 79, 120, 828):
                with self.subTest(paper=paper, pages=pages):
                    r = row(trim="6x9", pages=pages, paper=paper)
                    if not low <= pages <= high:
                        self.assertIsNotNone(r["error"])
                        continue
                    self.assertIsNone(r["error"])
                    used = pages + pages % 2
                    self.assertEqual(r["pagesUsed"], used)
                    self.assertAlmostEqual(r["spineWidthIn"], used * per_page, places=6)
                    self.assertAlmostEqual(r["coverWidthIn"], 0.25 + 12 + used * per_page, places=6)
                    self.assertEqual(r["spineTextAllowed"], pages >= 79)
                    self.assertEqual(r["insideMarginMinIn"], kdp.min_gutter(pages))

    def test_white_matches_puzzlebooks(self):
        for pages in (24, 100, 500):
            w, h = kdp.cover_size(6, 9, pages)
            r = row(trim="6x9", pages=pages)
            self.assertAlmostEqual(r["coverWidthIn"], w, places=6)
            self.assertAlmostEqual(r["coverHeightIn"], h, places=6)

    def test_trim_table_matches_kdp_page(self):
        self.assertEqual(rules.PAPERBACK_TRIMS[(6.0, 9.0)], (828, 776, 600, 828))
        self.assertEqual(rules.PAPERBACK_TRIMS[(8.5, 11.0)], (590, 550, 600, 590))
        self.assertEqual(rules.PAPERBACK_TRIMS[(8.27, 11.69)], (780, 730, None, 590))
        self.assertEqual(len(rules.PAPERBACK_TRIMS), 16)

    def test_odd_pages_rounded_up_with_a_note(self):
        r = row(trim="6x9", pages=121)
        self.assertEqual(r["pagesUsed"], 122)
        self.assertTrue(any("122" in n for n in r["notes"]))

    def test_colour_has_no_black_ink_cost(self):
        r = row(trim="6x9", pages=120, paper="premium-color")
        self.assertIsNone(r["error"])
        self.assertIsNone(r["printingCostUsd"])

    def test_royalty_when_a_price_is_given(self):
        r = row(trim="6x9", pages=120, listPriceUsd=9.99)
        self.assertAlmostEqual(r["royaltyUsd"], kdp.royalty(9.99, 120, 6, 9), places=2)

    def test_pixels_follow_the_dpi(self):
        for dpi in (150, 300):
            r = core.book_row(1, {"trim": "6x9", "pages": 120}, dict(OPTS, pngDpi=dpi))
            self.assertEqual(r["coverWidthPx"], int(r["coverWidthIn"] * dpi + 0.5))
            self.assertEqual(r["coverHeightPx"], int(r["coverHeightIn"] * dpi + 0.5))


class HardcoverNumbers(unittest.TestCase):
    # the same vectors as income/puzzle-books/tests/test_kdp_hardcover.py
    SPINES = {76: 0.360, 100: 0.414, 108: 0.432, 110: 0.437, 120: 0.459, 164: 0.558,
              166: 0.563, 200: 0.639, 300: 0.865, 550: 1.428}

    def test_spine_vectors(self):
        for pages, spine in self.SPINES.items():
            r = row(trim="6x9", pages=pages, binding="hardcover")
            self.assertAlmostEqual(r["spineWidthIn"], spine, places=3, msg=pages)
        r = row(trim="6x9", pages=120, binding="hardcover", paper="cream")
        self.assertAlmostEqual(r["spineWidthIn"], 0.489, places=3)

    def test_cover_vectors(self):
        r = row(trim="8.25x11", pages=164, binding="hardcover")
        self.assertAlmostEqual(r["coverWidthIn"], 18.6331, places=4)
        self.assertAlmostEqual(r["coverHeightIn"], 12.4173, places=4)
        self.assertAlmostEqual(r["boardWidthIn"], 8.447, places=3)
        self.assertAlmostEqual(r["boardHeightIn"], 11.236, places=3)
        r = row(trim="6x9", pages=120, binding="hardcover")
        self.assertAlmostEqual(r["coverWidthIn"], 14.0340, places=4)
        self.assertAlmostEqual(r["coverHeightIn"], 10.4173, places=4)
        self.assertAlmostEqual(r["wrapIn"], 0.591, places=3)
        self.assertAlmostEqual(r["hingeIn"], 0.394, places=3)
        self.assertIsNone(r["bleedIn"])


class Rejections(unittest.TestCase):
    def test_bad_books_give_error_rows(self):
        bad = [dict(trim="6x10", pages=120), dict(trim="6x9", pages=22),
               dict(trim="6x9", pages=830), dict(trim="6x9", pages=60, paper="standard-color"),
               dict(trim="8.27x11.69", pages=100, paper="standard-color"),
               dict(trim="6x9", pages=120, binding="hardcover", paper="premium-color"),
               dict(trim="8.5x11", pages=120, binding="hardcover"),
               dict(trim="6x9", pages=70, binding="hardcover"),
               dict(trim="6x9", pages=120, binding="spiral"),
               dict(trim="6x9", pages="many"), dict(trim="6x9", pages=120, listPriceUsd=-1),
               dict(trim="6x9", pages=120, label="x" * 81)]
        for book in bad:
            with self.subTest(book=book):
                r = row(**book)
                self.assertIsInstance(r["error"], str)
                self.assertNotIn("templatePdfKey", r)

    def test_trim_spellings(self):
        for text in ("6x9", "6 x 9", "6 x 9 in", "6×9", "6.00x9.00"):
            self.assertEqual(rules.parse_trim(text, "paperback"), (6.0, 9.0), text)

    def test_run_wide_input_errors(self):
        for raw in ({}, {"books": []}, {"books": [{}] * 101}, {"books": [{}], "pngDpi": 200},
                    {"books": [{}], "marketplaces": ["XX"]}, {"books": [{}], "numbersOnly": "yes"}):
            with self.subTest(raw=raw), self.assertRaises(core.InputError):
                core.options(raw)

    def test_nulls_mean_defaults(self):
        opts = core.options({"books": [{}], "pngDpi": None, "marketplaces": None,
                             "numbersOnly": None})
        self.assertEqual((opts["pngDpi"], opts["marketplaces"], opts["numbersOnly"]),
                         (300, ["US"], False))

    def test_png_dpi_as_the_console_sends_it(self):
        for value, dpi in (("300", 300), ("150", 150), (150, 150), (300, 300)):
            self.assertEqual(core.options({"books": [{}], "pngDpi": value})["pngDpi"], dpi)
        for value in ("200", "", "high", 200, True):
            with self.subTest(value=value), self.assertRaises(core.InputError):
                core.options({"books": [{}], "pngDpi": value})


class TemplateFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.actor = helpers.run(main, {"books": [
            {"label": "My Secret Title", "trim": "6x9", "pages": 120, "paper": "white"},
            {"trim": "6x9", "pages": 200, "binding": "hardcover"},
            {"trim": "7x7", "pages": 100},
            {"trim": "8.5x11", "pages": 24, "paper": "cream"}]}, PRICES)

    def test_pdf_page_is_the_cover_size(self):
        for r in self.actor.dataset:
            if r["error"]:
                continue
            boxes = helpers.media_box(self.actor.store[r["templatePdfKey"]])
            self.assertEqual(len(boxes), 1)
            self.assertAlmostEqual(boxes[0][0], r["coverWidthIn"] * 72, delta=0.5)
            self.assertAlmostEqual(boxes[0][1], r["coverHeightIn"] * 72, delta=0.5)

    def test_png_pixels(self):
        for r in self.actor.dataset:
            if not r["error"]:
                size = helpers.png_size(self.actor.store[r["templatePngKey"]])
                self.assertEqual(size, (r["coverWidthPx"], r["coverHeightPx"]))

    def test_the_label_is_never_drawn(self):
        pdf = self.actor.store[self.actor.dataset[0]["templatePdfKey"]]
        self.assertNotIn(b"Secret", pdf)
        self.assertEqual(self.actor.dataset[0]["templatePdfKey"],
                         "001-my-secret-title-template.pdf")

    def test_only_guide_labels_inside_the_trim(self):
        for args in (("paperback", 6, 9, 120, "white"), ("paperback", 6, 9, 24, "white"),
                     ("hardcover", 8.25, 11, 164, "cream"), ("paperback", 8.5, 11, 590, "white")):
            g = cover.geometry(*args)
            x0, y0, x1, y1 = g["content"]
            for op in cover.text_ops(cover.guide_ops(g)):
                if x0 < op[1] < x1 and y0 < op[2] < y1:
                    self.assertRegex(op[3], GUIDE_LABEL, args)
                    self.assertLessEqual(op[4], 14)

    def test_readme_barcode_numbers_match_the_geometry(self):
        with open(os.path.join(helpers.COVER_DIR, "README.md"), encoding="utf-8") as handle:
            text = " ".join(handle.read().split())
        paper = re.search(r"a conservative ([\d.]+) x ([\d.]+) in box, ([\d.]+) in from the "
                          r"bottom trim and from the spine", text)
        hard = re.search(r"On a hardcover the zone is ([\d.]+) x ([\d.]+) in, from the bottom "
                         r"edge of the board up, beside the hinge \(([\d.]+) in from the spine "
                         r"fold\)", text)
        self.assertTrue(paper and hard)
        for args in (("paperback", 6, 9, 120, "white"), ("paperback", 8.5, 11, 164, "cream")):
            g = cover.geometry(*args)
            x0, y0, x1, y1 = g["barcode"]
            w, h, off = map(float, paper.groups())
            self.assertAlmostEqual(x1 - x0, w, places=3)
            self.assertAlmostEqual(y1 - y0, h, places=3)
            self.assertAlmostEqual(y0 - g["content"][1], off, places=3)  # bottom trim
            self.assertAlmostEqual(g["spine"][0] - x1, off, places=3)
        for args in (("hardcover", 6, 9, 200, "white"), ("hardcover", 8.25, 11, 76, "white")):
            g = cover.geometry(*args)
            x0, y0, x1, y1 = g["barcode"]
            w, h, hinge = map(float, hard.groups())
            self.assertAlmostEqual(x1 - x0, w, places=2)
            self.assertAlmostEqual(y1 - y0, h, places=2)
            self.assertAlmostEqual(y0, g["content"][1], places=6)  # the board's bottom edge
            self.assertAlmostEqual(g["spine"][0] - x1, hinge, places=3)

    def test_barcode_zone_is_the_puzzlebooks_one(self):
        g = cover.geometry("paperback", 6, 9, 120, "white")
        # KDP prints it at the lower right of the back cover: pdf_cover's zone beside the spine
        theirs = pdf_cover.geometry({"trim_in": (6, 9)}, 120)["barcode_zones"][1]
        self.assertEqual([round(v, 6) for v in g["barcode"]],
                         [round(v / 72.0, 6) for v in theirs])

    def test_files_are_saved_before_each_charge(self):
        calls = self.actor.calls
        charges = [i for i, c in enumerate(calls) if c[0] == "charge"]
        self.assertEqual(len(charges), 3)  # the 7x7 book is an error row
        for i in charges:
            before = [c[1] for c in calls[:i] if c[0] == "set_value"]
            self.assertTrue(any(k.endswith(".pdf") for k in before))
            self.assertEqual(calls[i - 1][0], "push_data")
        self.assertEqual(self.actor.charged("cover-template"), 3)
        self.assertIn("7x7", self.actor.store["OUTPUT"][2]["error"])

    def test_error_rows_are_not_charged(self):
        self.assertEqual(sum(1 for r in self.actor.dataset if r["error"]), 1)
        self.assertEqual(self.actor.charged(), 3)


def ink_columns(path):
    """(first, last, centre) x of the ink in a PNG: alpha above 0, or anything darker
    than white in an opaque image."""
    from PIL import Image

    with Image.open(path) as image:
        if image.mode == "RGBA":
            mask = image.getchannel("A").point(lambda v: 255 if v else 0)
        else:
            mask = image.convert("L").point(lambda v: 255 if v < 250 else 0)
        x0, _, x1, _ = mask.getbbox()
        width, height = mask.size
        weights = [mask.crop((x, 0, x + 1, height)).histogram()[255] for x in range(x0, x1)]
    centre = x0 + sum(i * w for i, w in enumerate(weights)) / float(sum(weights)) + 0.5
    return x0, x1, centre


class RotatedLabels(unittest.TestCase):
    """The upright labels (SPINE x in, hinge) sit in the PNG where the PDF puts them."""

    BOOKS = (("paperback", 6, 9, 120, "white"), ("paperback", 6, 9, 88, "white"),
             ("hardcover", 6, 9, 200, "white"))

    def labels(self, g):
        return [op for op in cover.text_ops(cover.guide_ops(g)) if op[7] == 90]

    def test_png_label_is_centred_where_it_is_meant_to_be(self):
        folder = tempfile.mkdtemp()
        try:
            for args in self.BOOKS:
                g = cover.geometry(*args)
                for op in self.labels(g):
                    with self.subTest(book=args, label=op[3]):
                        path = os.path.join(folder, "label.png")
                        cover.write_png([op], g, path, 300)
                        _, last, centre = ink_columns(path)
                        if op[3] == "hinge":
                            rect = next(r for r in g["hinges"] if r[0] < op[1] < r[2])
                            middle = (rect[0] + rect[2]) / 2.0
                        else:
                            middle = (g["spine"][0] + g["spine"][2]) / 2.0
                        self.assertAlmostEqual(centre, middle * 300, delta=3)
                        if op[3].startswith("SPINE"):  # no descenders: the ink ends at the baseline
                            self.assertAlmostEqual(last, op[1] * 300, delta=3)
        finally:
            shutil.rmtree(folder)

    @needs_pdftoppm
    def test_png_label_matches_the_pdf_label(self):
        folder = tempfile.mkdtemp()
        try:
            for args in self.BOOKS:
                g = cover.geometry(*args)
                for op in self.labels(g):
                    with self.subTest(book=args, label=op[3]):
                        png = os.path.join(folder, "label.png")
                        pdf = os.path.join(folder, "label.pdf")
                        cover.write_png([op], g, png, 300)
                        cover.write_pdf([op], g, pdf)
                        subprocess.run(["pdftoppm", "-r", "300", "-png", "-singlefile", pdf,
                                        os.path.join(folder, "pdf")], check=True)
                        self.assertAlmostEqual(ink_columns(png)[2],
                                               ink_columns(os.path.join(folder, "pdf.png"))[2],
                                               delta=3)
        finally:
            shutil.rmtree(folder)


class NumbersOnlyAndLimits(unittest.TestCase):
    def test_print_quote_writes_no_files(self):
        actor = helpers.run(main, {"books": [{"trim": "6x9", "pages": 120}] * 3,
                                   "numbersOnly": True}, PRICES)
        self.assertEqual(sorted(actor.store), ["OUTPUT"])
        self.assertEqual(actor.charged("print-quote"), 3)
        self.assertEqual(actor.charged("cover-template"), 0)
        self.assertIsNone(actor.dataset[0]["templatePdfKey"])

    def test_stops_cleanly_at_the_spending_limit(self):
        actor = helpers.run(main, {"books": [{"trim": "6x9", "pages": 120}] * 5}, PRICES, 0.05)
        self.assertEqual(actor.charged("cover-template"), 2)
        self.assertEqual(len(actor.dataset), 2)
        self.assertIn("stopped before book 3", actor.status[-1])
        self.assertIsNone(actor.failed)

    def test_input_error_fails_without_charge(self):
        actor = helpers.run(main, {"books": "6x9"}, PRICES)
        self.assertIn("books", actor.failed)
        self.assertEqual(actor.charged(), 0)

    def test_not_pay_per_event_charges_nothing(self):
        actor = helpers.run(main, {"books": [{"trim": "6x9", "pages": 120}]})
        self.assertEqual(actor.charged(), 0)
        self.assertEqual(len(actor.dataset), 1)

    def test_status_message_counts_read_right(self):
        one = helpers.run(main, {"books": [{"trim": "6x9", "pages": 120}, {"trim": "7x7"}]}, PRICES)
        self.assertTrue(one.status[-1].startswith(
            "1 cover template, 1 book with an error (not charged)"), one.status[-1])
        two = helpers.run(main, {"books": [{"trim": "6x9", "pages": 120}] * 2,
                                 "numbersOnly": True}, PRICES)
        self.assertTrue(two.status[-1].startswith(
            "2 numbers-only rows, 0 books with errors"), two.status[-1])


if __name__ == "__main__":
    unittest.main()
