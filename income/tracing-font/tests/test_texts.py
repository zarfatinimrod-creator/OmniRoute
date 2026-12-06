"""Listing and buyer texts (spec sections 8 and 9, fix-round wording)."""
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tracingfont import texts  # noqa: E402

EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")


class Texts(unittest.TestCase):
    def test_hebrew_paragraph_wording(self):
        self.assertIn("אותיות שבנויות מנקודות לאורך מסלול העיפרון", texts.HEBREW)
        self.assertNotIn("אותיות מנקודות", texts.HEBREW)

    def test_stroke_line_does_not_promise_the_workbook(self):
        for text in (texts.DESCRIPTION, texts.payhip(), texts.gumroad()):
            self.assertIn("Strokes start at the top or the right.", text)
            self.assertNotIn("Step by Step", text)

    def test_listing_values(self):
        p, g = texts.payhip(), texts.gumroad()
        for text in (p, g):
            self.assertIn(texts.TITLE, text)
            self.assertIn("Tested in LibreOffice and in the Chrome browser engine", text)
        self.assertIn(texts.HEBREW.strip(), p)
        for phrase in texts.SEARCH_PHRASES:
            self.assertIn(phrase, p)

    def test_no_emoji_or_exclamation(self):
        for text in (texts.LICENSE, texts.README, texts.DESCRIPTION, texts.HEBREW, texts.payhip(),
                     texts.gumroad(), texts.SAMPLE_DESCRIPTION):
            self.assertIsNone(EMOJI.search(text))
            self.assertNotIn("!", text)


if __name__ == "__main__":
    unittest.main()
