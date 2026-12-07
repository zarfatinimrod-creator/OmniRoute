import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from designcat.glyphs import DIGITS, digit_lines, text_lines, text_width  # noqa: E402


class GlyphTest(unittest.TestCase):
    def test_every_digit_has_strokes_inside_its_box(self):
        for d in DIGITS:
            lines, width = text_lines(d, 0, 0, 100, digit_only=True)
            self.assertTrue(lines, d)
            for line in lines:
                for x, y in line:
                    self.assertTrue(-1 <= x <= width + 1 and -3 <= y <= 103, (d, x, y))

    def test_product_art_refuses_letters(self):
        with self.assertRaises(ValueError):
            text_lines("12a", 0, 0, 10, digit_only=True)
        with self.assertRaises(ValueError):
            digit_lines("1 2", 0, 0, 10)

    def test_digits_centre_on_the_point(self):
        lines = digit_lines("34", 500, 500, 100)
        xs = [x for line in lines for x, _ in line]
        ys = [y for line in lines for _, y in line]
        self.assertAlmostEqual((min(xs) + max(xs)) / 2, 500, delta=8)
        self.assertAlmostEqual((min(ys) + max(ys)) / 2, 500, delta=8)

    def test_width_grows_with_text(self):
        self.assertLess(text_width("1", 50), text_width("11", 50))

    def test_contact_sheet_letters_exist(self):
        lines, _ = text_lines("qg01-weave.svg", 0, 0, 20)
        self.assertTrue(lines)


if __name__ == "__main__":
    unittest.main()
