"""Listing and buyer texts (spec sections 8 and 9, fix-round wording), and the stroke-order
texts against the stroke data."""
import math
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tracingfont import construct, texts  # noqa: E402
from tracingfont.geometry import point_at, unit  # noqa: E402

EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")


class Texts(unittest.TestCase):
    def test_hebrew_paragraph_wording(self):
        self.assertIn("אותיות בקו מקווקו לעקיבה", texts.HEBREW)
        self.assertNotIn("מנקודות", texts.HEBREW)  # reads as "with niqqud" beside "no niqqud"

    def test_stroke_line_does_not_promise_the_workbook(self):
        for text in (texts.DESCRIPTION, texts.payhip(), texts.gumroad()):
            self.assertIn("Each letter stroke starts at the top or at its right end.", text)
            self.assertNotIn("Step by Step", text)

    def test_free_sample_text_is_exact(self):
        self.assertIn("No Alef Bet Steps font files are included", texts.SAMPLE_DESCRIPTION)
        self.assertNotIn("No font files", texts.SAMPLE_DESCRIPTION)

    def test_listing_values(self):
        p, g = texts.payhip(), texts.gumroad()
        for text in (p, g):
            self.assertIn(texts.TITLE, text)
            self.assertIn("Tested in LibreOffice and in the Chrome browser engine", text)
        self.assertIn(texts.HEBREW.strip(), p)
        for phrase in texts.SEARCH_PHRASES:
            self.assertIn(phrase, p)

    def test_pointers_name_the_right_file_and_image(self):
        # The Alef-Bet chart is page 1 of the sample worksheets; the specimen has none.
        section = " ".join(texts.README.split("STROKE ORDER", 1)[1].split())
        self.assertNotIn("chart in the specimen", section)
        self.assertIn("the Alef-Bet chart on page 1 of the sample worksheets", section)
        # The free worksheet has no font, so its image is thumb.png, not the font-family
        # square that says "Also included: Dotted and Dotted Start".
        for listing in (texts.payhip(), texts.gumroad()):
            free = listing.split("product 2 (free)", 1)[1]
            self.assertIn("covers/thumb.png", free)
            self.assertNotIn("square-", free)
        for line in texts.OWNER_STEPS.splitlines():
            if "מוצר שני" in line:
                self.assertIn("`thumb.png`", line)
        # Only the left halves of the round bottoms of samekh and shin run left to right.
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(here, "README.md"), encoding="utf-8") as f:
            readme = " ".join(f.read().split())
        self.assertIn("the left halves of the round bottoms of ס and ש", readme)
        self.assertNotIn("bottoms of ט ס ש", readme)

    def test_no_emoji_or_exclamation(self):
        for text in (texts.LICENSE, texts.README, texts.DESCRIPTION, texts.HEBREW, texts.payhip(),
                     texts.gumroad(), texts.SAMPLE_DESCRIPTION):
            self.assertIsNone(EMOJI.search(text))
            self.assertNotIn("!", text)



def against_the_rule(data):
    """Letters with a part that runs left to right or upward: a straight horizontal or
    vertical piece of 20+ units, or a stroke-start arrow (first 60 units) within 30 degrees
    of rightward or pointing up. Slants (alef, ayin, tsadi) are not horizontal."""
    out = set()
    for ch, g in data["glyphs"].items():
        for s in g["strokes"]:
            s = [tuple(p) for p in s]
            u = unit(s[0], point_at(s, 60))
            if u[0] >= math.cos(math.radians(30)) or u[1] > 0.5:
                out.add(ch)
            for p, q in zip(s, s[1:]):
                dx, dy = q[0] - p[0], q[1] - p[1]
                if math.hypot(dx, dy) >= 20 and ((dx > 0 and abs(dy) <= 0.2 * dx)
                                                  or (dy > 0 and abs(dx) <= 0.2 * dy)):
                    out.add(ch)
    return out


class StrokeOrderTexts(unittest.TestCase):
    """Every text about stroke direction must match the strokes and arrows the fonts draw."""

    def setUp(self):
        self.data = construct.build()

    def test_every_letter_stroke_starts_at_the_top_or_the_right(self):
        for ch, g in self.data["glyphs"].items():
            for s in g["strokes"]:
                x, y = s[0]
                self.assertTrue(y >= max(p[1] for p in s) - 0.5 or x >= max(p[0] for p in s) - 0.5,
                                (ch, s[0]))

    def test_the_exceptions_are_named(self):
        found = against_the_rule(self.data)
        self.assertEqual(found, set("גוינןמךכספףקרטש"))
        section = texts.README.split("STROKE ORDER", 1)[1].split("LICENCE", 1)[0]
        rule = construct.RULES[2]
        for ch in found:
            name = self.data["glyphs"][ch]["name"]
            self.assertIn(name, section, ch)
            self.assertIn(name, rule, ch)
        self.assertNotIn("horizontal lines run right to left and", section)


if __name__ == "__main__":
    unittest.main()
