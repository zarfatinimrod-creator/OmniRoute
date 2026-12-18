"""Lulu cover geometry and spine text, the output-folder guard, product selection, and
the read-back of puzzles from page characters that the verify step relies on."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bookstores import config, lulu, money, run, verify  # noqa: E402

INCH = 72.0


class CoverTest(unittest.TestCase):
    def test_geometry_follows_the_money_formula(self):
        for trim, pages in (((6, 9), 120), ((8.5, 11), 164)):
            g = lulu.geometry(trim, pages)
            w, h = money.lulu_cover_in(trim[0], trim[1], pages)
            self.assertAlmostEqual(g["width"], float(w) * INCH)
            self.assertAlmostEqual(g["height"], float(h) * INCH)
            self.assertAlmostEqual(g["front_x"] + g["trim_w"] + g["bleed"], g["width"])
            self.assertAlmostEqual(g["front_safe"][0] - g["front_x"], 0.5 * INCH)
            self.assertAlmostEqual(g["back_x"] + g["trim_w"] - g["back_safe"][2], 0.5 * INCH)

    def test_spine_text_keeps_its_clearance(self):
        title, author = (-0.22, 0.70), (-0.21, 0.73)
        for pages in range(81, 400, 7):
            spine = float(money.lulu_spine_in(pages)) * INCH
            plan = lulu.spine_plan(spine, title, author)
            if plan is None:
                continue
            self.assertGreaterEqual(plan["clearance_in"], lulu.SPINE_CLEARANCE_IN + lulu.SPINE_PAD_IN - 1e-4)
            self.assertLessEqual(plan["size"], lulu.SPINE_MAX_PT)
            self.assertGreaterEqual(plan["size"], lulu.SPINE_MIN_PT)

    def test_spine_text_is_dropped_when_it_would_be_tiny(self):
        self.assertIsNone(lulu.spine_plan(0.30 * INCH, (-0.22, 0.70), (-0.21, 0.73)))

    def test_each_string_is_centred_on_its_own_ink(self):
        plan = lulu.spine_plan(1.0 * INCH, (-0.2, 0.7), (0.0, 0.5))
        self.assertEqual(plan["size"], 12.0)
        self.assertAlmostEqual(plan["title_shift"], -0.25 * 12)
        self.assertAlmostEqual(plan["author_shift"], -0.25 * 12 * lulu.AUTHOR_SCALE)


class OutputFolderTest(unittest.TestCase):
    def test_refuses_a_folder_inside_the_repository(self):
        with self.assertRaises(SystemExit):
            run.check_out_dir(os.path.join(run.HERE, "out"))
        root = run.repository_root(run.HERE)
        if root:
            with self.assertRaises(SystemExit):
                run.check_out_dir(os.path.join(root, "anything", "out"))

    def test_accepts_a_folder_elsewhere(self):
        with tempfile.TemporaryDirectory() as folder:
            run.check_out_dir(os.path.join(folder, "out"))


class BundlePictureTest(unittest.TestCase):
    def test_four_covers_fill_each_store_size(self):
        from PIL import Image

        from bookstores import images

        covers = [Image.new("RGB", (400, 518), colour) for colour in
                  ((23, 46, 83), (40, 91, 47), (111, 16, 40), (183, 73, 41))]
        for size in ((630, 500), (1280, 720), (600, 600), (1200, 1200)):
            im = images.covers_grid(size, covers, None, None)
            self.assertEqual(im.size, size)
            seen = {im.getpixel((x, y)) for x in range(0, size[0], 7) for y in range(0, size[1], 7)}
            for colour in ((23, 46, 83), (40, 91, 47), (111, 16, 40), (183, 73, 41)):
                self.assertIn(colour, seen, size)  # every cover is on the picture


class OwnerNotesTest(unittest.TestCase):
    def test_notes_inside_the_repository_are_refused(self):
        with self.assertRaises(SystemExit):
            run.read_owner_notes(os.path.join(run.HERE, "README.md"))

    def test_notes_are_read_line_by_line(self):
        self.assertIsNone(run.read_owner_notes(None))
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "notes.txt")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("one\n\n  two  \n")
            self.assertEqual(run.read_owner_notes(path), ["one", "two"])
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("\n")
            with self.assertRaises(SystemExit):
                run.read_owner_notes(path)


class RepositoryTest(unittest.TestCase):
    def test_the_owner_words_are_searched_for(self):
        terms = verify.repository_terms("Pen Name Puzzles", "Freedonia", "Other Name")
        for word in ("pen name puzzles", "pen name", "other name", "freedonia"):
            self.assertIn(word, terms)
        # the words are split here so that this folder passes its own search
        words = ["".join(parts) for parts in (("עו", "סק פטור"), ("שי", "רות"), ("Mili", "tary"),
                                              ("ar", "my"), ("Isr", "ael"), ("ישר", "אל"))]
        with tempfile.TemporaryDirectory() as folder:
            for index, word in enumerate(words + ["by Pen Name Puzzles"]):
                with open(os.path.join(folder, "f%d.py" % index), "w", encoding="utf-8") as handle:
                    handle.write("x = %r\n" % word)
            hits, _ = verify.repository_hits(folder, terms)
            self.assertEqual(len({h.split(":")[0] for h in hits}), 7, hits)

    def test_this_folder_holds_none_of_them(self):
        hits, binaries = verify.repository_hits(run.HERE, verify.repository_terms())
        self.assertEqual((hits, binaries), ([], []))


class SelectionTest(unittest.TestCase):
    def test_wave_one(self):
        slugs = run.wanted_books(1, False)
        self.assertEqual(slugs, ["sudoku-ladder", "birdwatcher"])
        self.assertEqual(run.wanted_products(1, slugs),
                         ["sudoku-ladder-printable", "birdwatcher-printable", "sampler"])

    def test_garden_waits_for_the_naming_check_and_the_bundle_for_all_books(self):
        slugs = run.wanted_books(2, False)
        self.assertNotIn("garden-nonograms", slugs)
        self.assertNotIn("library-bundle", run.wanted_products(2, slugs))
        slugs = run.wanted_books(2, True)
        self.assertEqual(set(slugs), set(config.BOOKS))
        self.assertIn("library-bundle", run.wanted_products(2, slugs))


def char(text, x, top, size=30):
    return {"text": text, "x0": x, "x1": x + size * 0.55, "top": top, "size": size,
            "fontname": "AAAAAA+LiberationSans-Bold"}


class ReadBackTest(unittest.TestCase):
    givens = ("000080504004532967600700000183274009940000023200963481"
              "000006005561427300709010000")

    def page(self, givens, pitch=40.0):
        chars = []
        for i, ch in enumerate(givens):
            if ch != "0":
                r, c = divmod(i, 9)
                chars.append(char(ch, 100 + c * pitch, 150 + r * pitch))
        chars.append(char("1", 300, 700, size=8))  # a small page number in the same font
        return chars

    def test_sudoku_read_back(self):
        self.assertTrue(verify.sudoku_matches(self.page(self.givens), self.givens))
        moved = self.givens[:-1] + "1"
        self.assertFalse(verify.sudoku_matches(self.page(self.givens), moved))
        self.assertFalse(verify.sudoku_matches(self.page(moved), self.givens))

    def test_word_search_read_back(self):
        grid = ["ABC", "DEF", "GHI"]
        chars = [char(ch, 100 + c * 25, 200 + r * 25, size=17) for r, row in enumerate(grid)
                 for c, ch in enumerate(row)]
        self.assertTrue(verify.wordsearch_matches(chars, grid))
        self.assertFalse(verify.wordsearch_matches(chars, ["ABC", "DEF", "GHJ"]))


if __name__ == "__main__":
    unittest.main()
