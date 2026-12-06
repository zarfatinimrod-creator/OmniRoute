"""Listing metadata: limits, banned words, the series line, price, and the puzzle-books pin."""
import copy
import unittest

import helpers  # noqa: F401  (puts the code folder on sys.path)

from ehs import SERIES, SUBTITLE, TITLE, meta
from ehs.meta import pbmeta


class PuzzleBooksPinTest(unittest.TestCase):
    """The shared values imported read-only from income/puzzle-books."""

    def test_constants(self):
        self.assertEqual(pbmeta.MAX_TITLE_AND_SUBTITLE, 199)
        self.assertEqual(pbmeta.MAX_DESCRIPTION, 4000)
        self.assertEqual(pbmeta.KEYWORDS, 7)
        self.assertEqual(pbmeta.MAX_KEYWORD, 50)
        self.assertEqual(pbmeta.BANNED_IN_DESCRIPTION,
                         ("http", "www.", "@", "bestsell", "best-sell", "free", "review"))
        self.assertEqual(pbmeta.BANNED_IN_KEYWORDS,
                         ("bestsell", "best sell", "free", "kindle", "amazon", "new", "sale"))

    def test_helpers(self):
        self.assertEqual(pbmeta.series_line_text({"name": SERIES, "number": 1}),
                         "Easy Hebrew Stories, Book 1.")
        with self.assertRaises(ValueError):
            pbmeta.fill("{missing}", {})


class ListingTest(unittest.TestCase):
    def setUp(self):
        self.m = meta.build(269, 85_000, "Pen Name")

    def test_clean_listing(self):
        self.assertEqual(meta.problems(self.m), [])
        self.assertLessEqual(len(TITLE) + len(SUBTITLE), 199)
        self.assertTrue(self.m["description"].endswith("Easy Hebrew Stories, Book 1."))
        self.assertIn("269 everyday words", self.m["description"])
        self.assertEqual(len(self.m["keywords"]), 7)

    def test_checked_sentence_only_when_checked(self):
        self.assertNotIn("native Hebrew speaker", self.m["description"])
        checked = meta.build(269, 85_000, "Pen Name", checked=True)
        self.assertIn("checked by a native Hebrew speaker", checked["description"])

    def test_problems_are_found(self):
        m = copy.deepcopy(self.m)
        m["description"] = "A free book. " + m["description"]
        m["keywords"] = m["keywords"][:6] + ["x" * 51]
        m["price"]["list_price_usd"] = 1.99
        found = " | ".join(meta.problems(m))
        for part in ("'free'", "keyword over 50", "price outside"):
            self.assertIn(part, found)
        m = copy.deepcopy(self.m)
        m["description"] += " More."
        m["keywords"] = m["keywords"][:6]
        found = " | ".join(meta.problems(m))
        self.assertIn("series line", found)
        self.assertIn("6 keywords", found)

    def test_price_and_delivery(self):
        p = self.m["price"]
        self.assertEqual(p["list_price_usd"], 4.99)
        self.assertEqual(p["band_70"], [2.99, 12.99])
        self.assertEqual(meta.delivery_cost(85_000), 0.01)
        self.assertEqual(meta.delivery_cost(1024 * 1024), 0.15)
        self.assertEqual(p["royalty_per_us_sale_usd"], round(0.7 * (4.99 - 0.01), 2))

    def test_markdown_holds_the_values(self):
        md = meta.to_markdown(self.m)
        for value in (TITLE, SUBTITLE, self.m["description"], "4.99 USD", "Pen Name"):
            self.assertIn(value, md)


if __name__ == "__main__":
    unittest.main()
