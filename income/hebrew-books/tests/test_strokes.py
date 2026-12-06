"""Stroke data: one entry per print letter, numbered strokes, the direction rule, and (with
the pinned font) every stroke inside its glyph."""
import unittest

import support
from hebbooks import hebrew, strokes


class SquareFont:
    """Stands in for a font: every letter is one 1000-unit square."""

    def outline(self, letter):
        return [[(0, 0), (1000, 0), (1000, 1000), (0, 1000)]]


class StrokeTableTests(unittest.TestCase):
    def setUp(self):
        self.table = strokes.load()

    def test_all_27_forms(self):
        self.assertEqual(set(self.table["letters"]), set(hebrew.LETTERS + hebrew.FINALS))

    def test_numbered_and_in_font_units(self):
        for letter, entry in self.table["letters"].items():
            numbers = [s["n"] for s in entry["strokes"]]
            self.assertEqual(numbers, list(range(1, len(numbers) + 1)), letter)
            for s in entry["strokes"]:
                self.assertGreaterEqual(len(s["points"]), 2, letter)
                for x, y in s["points"]:
                    self.assertTrue(-200 <= x <= 1200 and -400 <= y <= 1000, (letter, x, y))

    def test_exceptions_have_reasons(self):
        for letter, entry in self.table["letters"].items():
            for n, why in entry.get("exceptions", {}).items():
                self.assertTrue(why.strip(), (letter, n))


class DirectionRuleTests(unittest.TestCase):
    def check(self, points):
        entry = {"strokes": [{"n": 1, "points": points}]}
        return strokes.check_letter("x", entry, SquareFont())[0]

    def test_right_to_left_and_downward_pass(self):
        self.assertEqual([f for f in self.check([[900, 900], [100, 900], [100, 100]])
                          if "runs" in f], [])

    def test_left_to_right_is_caught(self):
        self.assertTrue(any("runs left to right" in f
                            for f in self.check([[100, 500], [900, 500]])))

    def test_upward_is_caught(self):
        self.assertTrue(any("runs upward" in f for f in self.check([[500, 100], [500, 900]])))

    def test_stroke_outside_the_glyph_is_caught(self):
        self.assertTrue(any("inside the glyph" in f
                            for f in self.check([[3000, 500], [2000, 500]])))

    def test_bad_numbering_is_caught(self):
        entry = {"strokes": [{"n": 2, "points": [[900, 900], [100, 900]]}]}
        self.assertTrue(any("numbered" in f
                            for f in strokes.check_letter("x", entry, SquareFont())[0]))


class FontStrokeTests(unittest.TestCase):
    def test_every_stroke_against_the_pinned_font(self):
        font = support.fonts()["sans-700"]
        faults, stats = strokes.check_all(font)
        self.assertEqual(faults, [])
        self.assertEqual(len(stats), 27)
        self.assertGreaterEqual(min(s["inside_min"] for s in stats.values()), strokes.INSIDE_MIN)
        self.assertGreaterEqual(min(s["covered"] for s in stats.values()), strokes.COVER_MIN)


if __name__ == "__main__":
    unittest.main()
