"""Pins the puzzle-books values this project relies on (read-only import). If the sibling
project changes one of them, this test says so before a cover or price goes wrong."""
import unittest

import support  # noqa: F401
from hebbooks.pb import kdp, pdf_cover


class PuzzleBooksPins(unittest.TestCase):
    def test_spine_and_cover(self):
        self.assertAlmostEqual(kdp.spine_width(120), 0.27024, places=6)
        self.assertAlmostEqual(kdp.spine_width(134), 0.301768, places=6)
        w, h = kdp.cover_size(8.5, 11, 120)
        self.assertAlmostEqual(w, 17.52024, places=5)
        self.assertAlmostEqual(h, 11.25, places=5)
        w, h = kdp.cover_size(6, 9, 134)
        self.assertAlmostEqual(w, 12.551768, places=5)
        self.assertAlmostEqual(h, 9.25, places=5)

    def test_constants(self):
        self.assertEqual(kdp.BLEED_IN, 0.125)
        self.assertEqual(kdp.SPINE_IN_PER_PAGE, 0.002252)
        self.assertEqual(kdp.SPINE_TEXT_CLEARANCE_IN, 0.0625)
        self.assertEqual(kdp.COVER_TEXT_INSET_IN, 0.125)
        self.assertEqual(kdp.MAX_PAGES[(6.0, 9.0)], 828)
        self.assertEqual(kdp.MAX_PAGES[(8.5, 11.0)], 590)
        self.assertTrue(kdp.spine_text_allowed(79))
        self.assertFalse(kdp.spine_text_allowed(78))

    def test_costs_and_royalties(self):
        self.assertAlmostEqual(kdp.printing_cost(120, 8.5, 11), 3.04, places=3)
        self.assertAlmostEqual(kdp.printing_cost(134, 6, 9), 2.608, places=3)
        self.assertAlmostEqual(kdp.royalty(11.99, 120, 8.5, 11), 4.154, places=3)
        self.assertAlmostEqual(kdp.royalty(10.99, 134, 6, 9), 3.986, places=3)

    def test_barcode_zone(self):
        self.assertEqual(tuple(pdf_cover.BARCODE_ZONE_IN), (2.5, 1.6))
        zones = pdf_cover.geometry({"trim_in": (8.5, 11)}, 120)["barcode_zones"]
        x0, y0, x1, y1 = zones[1]
        self.assertAlmostEqual(x1, (0.125 + 8.5 - 0.25) * 72, places=3)
        self.assertAlmostEqual(y0, (0.125 + 0.25) * 72, places=3)
        self.assertAlmostEqual(x1 - x0, 2.5 * 72, places=3)
        self.assertAlmostEqual(y1 - y0, 1.6 * 72, places=3)


if __name__ == "__main__":
    unittest.main()
