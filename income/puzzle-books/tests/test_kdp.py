import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from puzzlebooks import kdp


class PrintingCost(unittest.TestCase):
    def test_per_page_rates(self):
        self.assertAlmostEqual(kdp.printing_cost(164, 8.5, 11), 3.788, places=6)
        self.assertAlmostEqual(kdp.printing_cost(120, 6, 9), 2.44, places=6)

    def test_flat_rates_below_110_pages(self):
        self.assertEqual(kdp.printing_cost(100, 6, 9), 2.30)
        self.assertEqual(kdp.printing_cost(100, 8.5, 11), 2.84)
        self.assertEqual(kdp.printing_cost(108, 6, 9), 2.30)
        self.assertAlmostEqual(kdp.printing_cost(110, 6, 9), 2.32, places=6)

    def test_trim_class(self):
        self.assertTrue(kdp.is_large_trim(8.5, 11))
        self.assertFalse(kdp.is_large_trim(6, 9))
        self.assertTrue(kdp.is_large_trim(6.14, 9.21))


class Royalty(unittest.TestCase):
    def test_sixty_percent_tier(self):
        self.assertEqual(round(kdp.royalty(10.99, 164, 8.5, 11), 2), 2.81)
        self.assertEqual(round(kdp.royalty(9.99, 120, 6, 9), 2), 3.55)

    def test_fifty_percent_at_998(self):
        self.assertEqual(kdp.royalty_rate(9.98), 0.5)
        self.assertEqual(kdp.royalty_rate(9.99), 0.6)
        self.assertAlmostEqual(kdp.royalty(9.98, 120, 6, 9), 0.5 * 9.98 - 2.44, places=6)

    def test_min_list_price(self):
        self.assertEqual(kdp.min_list_price(164, 8.5, 11), 7.58)
        self.assertEqual(kdp.min_list_price(120, 6, 9), 4.88)

    def test_withholding(self):
        net = kdp.royalty(10.99, 164, 8.5, 11)
        self.assertEqual(round(kdp.after_withholding(net), 2), 2.53)
        net_b = kdp.royalty(9.99, 120, 6, 9)
        self.assertEqual(round(kdp.after_withholding(net_b), 2), 3.20)

    def test_price_report_is_consistent(self):
        rep = kdp.price_report(10.99, 164, 8.5, 11)
        self.assertEqual(rep["royalty_per_copy_usd"], 2.81)
        self.assertEqual(rep["printing_cost_usd"], 3.788)
        self.assertEqual(rep["trim_class"], "large")
        self.assertGreater(rep["list_price_usd"], rep["min_list_price_usd"])


class CoverAndMargins(unittest.TestCase):
    def test_spine(self):
        self.assertEqual(round(kdp.spine_width(164), 4), 0.3693)
        self.assertEqual(round(kdp.spine_width(120), 4), 0.2702)
        self.assertTrue(kdp.spine_text_allowed(79))
        self.assertFalse(kdp.spine_text_allowed(78))

    def test_cover_size(self):
        w, h = kdp.cover_size(8.5, 11, 164)
        self.assertEqual(round(w, 4), 17.6193)
        self.assertEqual(h, 11.25)
        w, h = kdp.cover_size(6, 9, 120)
        self.assertEqual(round(w, 4), 12.5202)
        self.assertEqual(h, 9.25)

    def test_min_gutter(self):
        self.assertEqual(kdp.min_gutter(24), 0.375)
        self.assertEqual(kdp.min_gutter(150), 0.375)
        self.assertEqual(kdp.min_gutter(151), 0.5)
        self.assertEqual(kdp.min_gutter(300), 0.5)
        self.assertEqual(kdp.min_gutter(301), 0.625)

    def test_page_count_rules(self):
        kdp.check_page_count(164, 8.5, 11)
        with self.assertRaises(ValueError):
            kdp.check_page_count(163, 8.5, 11)
        with self.assertRaises(ValueError):
            kdp.check_page_count(22, 6, 9)
        with self.assertRaises(ValueError):
            kdp.check_page_count(592, 8.5, 11)


if __name__ == "__main__":
    unittest.main()
