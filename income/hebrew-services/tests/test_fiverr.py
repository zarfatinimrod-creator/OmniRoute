import copy
import json
import os
import unittest

import _path  # noqa: F401

from hebsvc import fiverr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RANGES = [(10, 15), (20, 25), (40, 50)]  # the brief's three price bands, USD


def load(name):
    with open(os.path.join(ROOT, "samples", "gigs", name), encoding="utf-8") as f:
        return json.load(f)


class GigTexts(unittest.TestCase):
    def test_both_gigs_within_limits(self):
        for name in ("subtitles.json", "translation.json"):
            g = load(name)
            self.assertEqual(fiverr.check_gig(g, RANGES), [], name)
            self.assertLessEqual(len(g["title"]), fiverr.TITLE_CARD)  # the whole title shows on the card
            self.assertLessEqual(len(g["description"]), fiverr.DESCRIPTION_MAX)
            self.assertIn(fiverr.AI_LINE, g["description"])
            self.assertEqual(len(g["images"]), 3)

    def test_checker_catches_problems(self):
        g = copy.deepcopy(load("translation.json"))
        g["title"] = "Translate & localize " + "x" * 80
        g["description"] = g["description"].replace(fiverr.AI_LINE, "") + " Email me at a@b.co"
        g["tags"] = g["tags"][:4]
        g["packages"][2]["price"] = 120
        g["packages"][0]["revisions"] = 0
        g["faq"].append({"q": "Why me?", "a": "Ten years of experience and great reviews."})
        g["extras"] = [{"name": "RTL fix for 1 .docx or .pptx, up to 10 pages", "price": 10, "days": 1}]
        problems = " | ".join(fiverr.check_gig(g, RANGES))
        for needle in ("start with 'I will", "max 80", "avoid: &", "AI line", "contact detail",
                       "4 tags", "outside $40-50", "at least 1 revision", "claim word",
                       "longer than 35", "needs a description"):
            self.assertIn(needle, problems)

    def test_title_longer_than_the_card(self):
        g = copy.deepcopy(load("translation.json"))
        g["title"] = "I will translate English to Hebrew for apps and documents"  # 57 characters
        self.assertIn("the card cuts it after 50", " | ".join(fiverr.check_gig(g, RANGES)))

    def test_word_count(self):
        self.assertEqual(fiverr.count_words("Before ?מה שלומך  After"), 4)
        self.assertEqual(fiverr.count_words("{{name}} - ok"), 2)


if __name__ == "__main__":
    unittest.main()
