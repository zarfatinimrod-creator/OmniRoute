"""Hebrew: every string pointed, final forms in place; shaping, when the fonts are here."""
import unittest

from helpers import ROOT, font_folder  # noqa: F401

from abooks import book as bookmod
from abooks import hebrew


class SpellingTest(unittest.TestCase):
    def test_every_string_of_both_books(self):
        for slug in bookmod.SLUGS:
            book = bookmod.load(slug)
            for e in bookmod.every_hebrew_string(book):
                self.assertEqual(hebrew.spelling_problems(e["hebrew"]), [], e)
                self.assertTrue(e["english"] and e["translit"], e)

    def test_rules_catch_mistakes(self):
        self.assertTrue(hebrew.spelling_problems("שָׁלוֹמ"))
        self.assertTrue(hebrew.spelling_problems("םַיִם"))
        self.assertTrue(hebrew.spelling_problems("שלום"))
        self.assertEqual(hebrew.spelling_problems("שָׁלוֹם"), [])

    def test_orders(self):
        h = bookmod.load("passover")["hebrew"]
        steps = [s["translit"] for s in h["seder_steps_in_order"]]
        self.assertEqual(len(steps), 15)
        self.assertEqual(steps[0], "Kadesh")
        self.assertEqual(steps[-1], "Nirtzah")
        cards = h["seder_order_page_cards"]
        self.assertEqual([s for s in steps if s in cards], cards)
        self.assertEqual(len(h["purim_story_cards_in_order"]), 6)
        self.assertEqual(len(h["purim_mitzvot"]), 4)

    def test_no_divine_names(self):
        from abooks import checks
        for slug in bookmod.SLUGS:
            for e in bookmod.every_hebrew_string(bookmod.load(slug)):
                bare = "".join(ch for ch in e["hebrew"] if ch in hebrew.LETTERS or ch == " ")
                for name in checks.DIVINE:
                    self.assertNotIn(name, bare.split(), e)


needs_fonts = unittest.skipIf(font_folder() is None,
                              "fonts absent: set ACTIVITY_FONT_DIR to run")


@needs_fonts
class ShapingTest(unittest.TestCase):
    def test_right_to_left_outlines(self):
        from abooks import fonts
        paths = fonts.verify(font_folder())
        shaper = hebrew.Shaper(paths["NotoSansHebrew-Variable.ttf"], 400)
        word = "מַצָּה"            # matzah
        ops = shaper.outline(word, 40, 300, 100, "right")
        x0, y0, x1, y1 = hebrew.bbox(ops)
        self.assertLessEqual(x1, 300.5)
        self.assertGreater(x1 - x0, 40)
        self.assertGreater(shaper.width(word, 40), shaper.width(word, 20))
        bold = hebrew.Shaper(paths["NotoSansHebrew-Variable.ttf"], 700)
        self.assertNotEqual(bold.outline(word, 40, 300, 100, "right"), ops)


if __name__ == "__main__":
    unittest.main()
