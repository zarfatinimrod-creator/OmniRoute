import importlib.util
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import helpers  # noqa: E402
from puzzlebooks import books, kdp, layout, pdf_cover, pdfcheck, registry  # noqa: E402

FONTS = layout.fonts_available()
INCH = layout.INCH


class Geometry(unittest.TestCase):
    def test_cover_size_follows_the_kdp_formula(self):
        book = books.load_book("sudoku-ladder")
        g = pdf_cover.geometry(book, 164)
        self.assertAlmostEqual(g["width"], 1268.59, delta=0.01)
        self.assertEqual(g["height"], 810.0)
        self.assertAlmostEqual(g["spine"] / INCH, 0.3693, places=4)
        book = books.load_book("birdwatcher")
        g = pdf_cover.geometry(book, 120)
        self.assertAlmostEqual(g["width"], 901.46, delta=0.01)
        self.assertEqual(g["height"], 666.0)

    def test_barcode_zones_sit_in_the_lower_corners_of_the_back(self):
        book = books.load_book("birdwatcher")
        g = pdf_cover.geometry(book, 120)
        left, right = g["barcode_zones"]
        self.assertAlmostEqual(left[0], g["back_x"] + 0.25 * INCH)
        self.assertAlmostEqual(right[2], g["spine_x"] - 0.25 * INCH)
        for zone in (left, right):
            self.assertAlmostEqual(zone[2] - zone[0], 2.5 * INCH)
            self.assertAlmostEqual(zone[3] - zone[1], 1.6 * INCH)
            self.assertGreaterEqual(zone[2] - zone[0], kdp.BARCODE_BOX_IN[0] * INCH)
            self.assertGreaterEqual(zone[3] - zone[1], kdp.BARCODE_BOX_IN[1] * INCH)


@unittest.skipUnless(FONTS, "Liberation fonts are not installed")
class CoverFiles(unittest.TestCase):
    def build(self, book, data, pages):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = os.path.join(folder.name, "cover.pdf")
        return path, pdf_cover.build(book, data, "Test Author", pages, path)

    def test_sudoku_cover(self):
        book, data = helpers.small_ladder(2, 1)
        path, info = self.build(book, data, 164)
        self.assertEqual(pdfcheck.problems(path, pages=1, size=(1268.59, 810.0)), [])
        facts = pdfcheck.inspect(path)
        self.assertEqual(facts["images"], 0)
        self.assertEqual(facts["rgb_operators"], [])
        self.assertIn("k", facts["colour_operators"])
        self.assertGreaterEqual(info["spine_text"]["clearance_in"], 0.0625)

    def test_bird_cover(self):
        book, data = helpers.small_birds(per_habitat=1)
        path, info = self.build(book, data, 120)
        self.assertEqual(pdfcheck.problems(path, pages=1, size=(901.46, 666.0)), [])
        self.assertGreaterEqual(info["spine_text"]["clearance_in"], 0.0625 + 0.009)
        self.assertLessEqual(info["spine_text"]["font_size"], 9.0)

    def test_thin_book_gets_no_spine_text(self):
        book, data = helpers.small_ladder(2, 1)
        path, info = self.build(book, data, 60)
        self.assertIsNone(info["spine_text"])

    def test_text_in_a_barcode_zone_is_refused(self):
        layout.register_fonts()
        book = books.load_book("birdwatcher")
        g = pdf_cover.geometry(book, 120)
        with tempfile.TemporaryDirectory() as folder:
            c = layout.new_canvas(os.path.join(folder, "x.pdf"), g["width"], g["height"])
            panel = pdf_cover.Panel(c, g["back_x"], g["y"], g["trim_w"], g["trim_h"], "back")
            panel.text(g["back_x"] + 60, g["y"] + 300, "fine up here", "Sans", 12,
                       pdf_cover.PALETTES["birds"]["paper"])
            panel.check(0.25 * INCH, g["barcode_zones"])
            panel.text(g["back_x"] + 60, g["y"] + 60, "on the barcode", "Sans", 12,
                       pdf_cover.PALETTES["birds"]["paper"])
            with self.assertRaises(pdf_cover.CoverError):
                panel.check(0.25 * INCH, g["barcode_zones"])

    def test_text_near_the_trim_is_refused(self):
        layout.register_fonts()
        book = books.load_book("birdwatcher")
        g = pdf_cover.geometry(book, 120)
        with tempfile.TemporaryDirectory() as folder:
            c = layout.new_canvas(os.path.join(folder, "x.pdf"), g["width"], g["height"])
            panel = pdf_cover.Panel(c, g["front_x"], g["y"], g["trim_w"], g["trim_h"], "front")
            panel.text(g["front_x"] + 5, g["y"] + 300, "too close", "Sans", 12,
                       pdf_cover.PALETTES["birds"]["paper"])
            with self.assertRaises(pdf_cover.CoverError):
                panel.check(0.25 * INCH)


class Registry(unittest.TestCase):
    def test_refuses_a_puzzle_already_in_another_book(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "registry.json")
            self.assertEqual(registry.record(path, "book-one", ["a", "b", "c"]), 3)
            registry.record(path, "book-two", ["d", "e"])
            with self.assertRaises(registry.DuplicateError):
                registry.record(path, "book-three", ["x", "b"])
            self.assertNotIn("book-three", registry.load(path)["books"])

    def test_rebuilding_a_book_replaces_its_entries(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "registry.json")
            registry.record(path, "book-one", ["a", "b"])
            registry.record(path, "book-one", ["a", "z"])
            self.assertEqual(registry.load(path)["books"]["book-one"], ["a", "z"])

    def test_refuses_a_repeat_inside_one_book(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(registry.DuplicateError):
                registry.record(os.path.join(folder, "registry.json"), "book", ["a", "a"])

    def test_ladder_fingerprints_cover_solution_and_puzzle(self):
        book, data = helpers.small_ladder(2, 1)
        marks = books.ladder_hashes(data)
        self.assertEqual(len(marks), 2 * len(data["puzzles"]))
        self.assertEqual(len(set(marks)), len(marks))
        self.assertEqual(books.check_ladder(data), len(data["puzzles"]))


class Generation(unittest.TestCase):
    def test_worker_count_does_not_change_the_puzzles(self):
        rung = {"level": 1, "count": 4, "clues": [38, 42]}
        one = books.pick_rung("unit-seed", rung, set(), None, batch=8)
        import multiprocessing
        pool = multiprocessing.Pool(2)
        try:
            two = books.pick_rung("unit-seed", rung, set(), pool, batch=32)
        finally:
            pool.terminate()
            pool.join()
        self.assertEqual([p["givens"] for p in one], [p["givens"] for p in two])
        other = books.pick_rung("other-seed", rung, set(), None, batch=8)
        self.assertNotEqual([p["givens"] for p in one], [p["givens"] for p in other])

    def test_quota_keeps_room_for_the_taught_technique(self):
        rung = {"level": 3, "count": 4, "clues": [24, 81], "quota": {"naked_pair": 2}}
        chosen = books.pick_rung("unit-seed", rung, set(), None, batch=64)
        self.assertEqual(len(chosen), 4)
        self.assertGreaterEqual(sum(1 for p in chosen if "naked_pair" in p["techniques"]), 2)
        self.assertEqual([p["score"] for p in chosen], sorted(p["score"] for p in chosen))

    def test_hints_name_a_real_first_move(self):
        book, data = helpers.small_ladder(2, 1)
        for p in data["puzzles"]:
            self.assertTrue(p["hint"].startswith("Hint: "))
            self.assertNotIn("%", p["hint"])
            if p["rung"] >= 3:
                self.assertIn("look for", p["hint"])


class CommandLine(unittest.TestCase):
    def load(self):
        path = os.path.join(os.path.dirname(__file__), "..", "build.py")
        spec = importlib.util.spec_from_file_location("build_cli", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_output_inside_the_project_is_refused(self):
        cli = self.load()
        inside = os.path.join(os.path.dirname(__file__), "..", "out")
        with self.assertRaises(SystemExit):
            cli.main(["--book", "birdwatcher", "--out", inside, "--seed", "1"])
        self.assertFalse(os.path.exists(inside))

    def test_seed_is_required(self):
        cli = self.load()
        saved = os.environ.pop("PUZZLE_SEED", None)
        try:
            with tempfile.TemporaryDirectory() as folder:
                with self.assertRaises(SystemExit):
                    cli.main(["--book", "birdwatcher", "--out", folder])
        finally:
            if saved is not None:
                os.environ["PUZZLE_SEED"] = saved


if __name__ == "__main__":
    unittest.main()
