"""The KDP listing: field rules, no year anywhere, and the money at 112 pages."""
import re
import unittest

from helpers import ROOT  # noqa: F401

from abooks import book as bookmod
from abooks import checks, metadata

COUNTS = {"pages": 112, "mazes": 18, "hidden": 8, "wordsearch": 12, "themes": 4,
          "dots": 12, "dots_min": 13, "dots_max": 48, "coloring": 16}


class ListingTest(unittest.TestCase):
    def test_both_books_follow_the_rules(self):
        for slug in bookmod.SLUGS:
            book = bookmod.load(slug)
            meta = metadata.build(book, dict(COUNTS), "A. Writer")
            self.assertEqual(metadata.listing_problems(meta, "%s\n%s" % (book["title"], "x")), [])
            self.assertEqual(len(meta["keywords"]), 7)
            self.assertEqual(len(meta["categories"]), 3)
            md = metadata.metadata_md(meta)
            self.assertEqual(checks.no_dates({"md": md, "blurb": book["back_blurb"]}), [], slug)
            self.assertNotIn("God", md)
            for n in ("18", "12", "8"):
                self.assertIn(n, meta["description"])

    def test_money_at_112_pages(self):
        meta = metadata.build(bookmod.load("passover"), dict(COUNTS), "A. Writer")
        m = meta["money"]
        self.assertEqual(m["list_price_usd"], 9.99)
        self.assertAlmostEqual(m["printing_cost_usd"], 2.90, places=2)
        self.assertEqual(m["royalty_usd"], 3.09)
        self.assertEqual(m["after_10pct_withholding_usd"], 2.78)
        self.assertIn("Royalty per copy: 3.09 USD", metadata.metadata_md(meta))

    def test_rules_catch_faults(self):
        meta = metadata.build(bookmod.load("purim"), dict(COUNTS), "A. Writer")
        kw = meta["keywords"]
        bad = dict(meta, keywords=kw[:5] + [kw[0], "best purim book"],
                   description=meta["description"] + " Visit www.example.com, 5 stars.")
        faults = " ".join(metadata.listing_problems(bad, "another title"))
        for word in ("7 distinct", "banned", "URL", "review", "title"):
            self.assertIn(word, faults)

    def test_ai_answers_disclose(self):
        for approved in (False, True):
            answers = metadata.ai_answers(approved)
            self.assertEqual(answers["used_ai"], "Yes")
            self.assertTrue(re.search(r"entire", answers["images"], re.I))

    def test_hebrew_check_claimed_only_when_approved(self):
        book = bookmod.load("passover")
        proof = metadata.build(book, dict(COUNTS), "A. Writer")
        self.assertFalse(proof["hebrew_checked"])
        md = metadata.metadata_md(proof)
        self.assertNotIn("checked by a native Hebrew speaker", md)
        self.assertIn("NOT YET CHECKED - do not submit", md)
        self.assertIn("NOT YET CHECKED", proof["ai_content"]["translations"])
        final = metadata.build(book, dict(COUNTS), "A. Writer", approved=True)
        self.assertIn("checked by a native Hebrew speaker", final["ai_content"]["translations"])
        self.assertNotIn("NOT YET CHECKED", metadata.metadata_md(final))


class ChecksTest(unittest.TestCase):
    def test_dates_and_blocklist(self):
        self.assertTrue(checks.no_dates({"a": "made in 2027"}))
        self.assertTrue(checks.no_dates({"a": "every Sunday"}))
        self.assertEqual(checks.no_dates({"a": "112 pages, 18 mazes"}), [])
        book = bookmod.load("passover")
        self.assertTrue(checks.respect({"a": "thank God"}, [], book))
        self.assertTrue(checks.respect({"a": "an Easter bunny"}, [], book))
        self.assertEqual(checks.respect({"a": "matzah and a frog"}, [], book), [])

    def test_regions(self):
        import numpy as np
        white = np.ones((40, 40), bool)
        white[10, 5:30] = white[20, 5:30] = False      # a closed 9 x 19 box
        white[10:21, 5] = white[10:21, 29] = False
        sizes = checks._regions(white)
        self.assertEqual(sizes, [9 * 23])


if __name__ == "__main__":
    unittest.main()
