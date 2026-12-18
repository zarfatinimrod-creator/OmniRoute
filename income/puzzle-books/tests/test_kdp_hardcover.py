"""Hardcover and per-marketplace KDP arithmetic, against the numbers read from KDP's
help pages and its public cover calculator on 2026-12-06."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from puzzlebooks import books, kdp  # noqa: E402

HC = "hardcover"


class HardcoverCost(unittest.TestCase):
    def test_per_page_rates_us(self):
        self.assertAlmostEqual(kdp.printing_cost(164, 8.25, 11, binding=HC), 8.438, places=6)
        self.assertAlmostEqual(kdp.printing_cost(120, 6, 9, binding=HC), 7.09, places=6)

    def test_flat_rate_up_to_108_pages(self):
        self.assertEqual(kdp.printing_cost(100, 6, 9, binding=HC), 6.80)
        self.assertEqual(kdp.printing_cost(108, 8.25, 11, binding=HC), 7.49)
        # KDP's own example: 5.65 + 300 x 0.012 = 9.25
        self.assertAlmostEqual(kdp.printing_cost(300, 6, 9, binding=HC), 9.25, places=6)

    def test_other_marketplaces(self):
        self.assertAlmostEqual(kdp.printing_cost(164, 8.25, 11, HC, "UK"), 6.118, places=6)
        self.assertAlmostEqual(kdp.printing_cost(164, 8.25, 11, HC, "DE"), 7.274, places=6)
        self.assertAlmostEqual(kdp.printing_cost(164, 8.25, 11, HC, "PL"), 32.64, places=6)
        self.assertAlmostEqual(kdp.printing_cost(164, 8.25, 11, HC, "SE"), 77.846, places=6)
        self.assertAlmostEqual(kdp.printing_cost(120, 6, 9, HC, "SE"), 64.57, places=6)

    def test_no_hardcover_in_japan_or_australia(self):
        for market in ("JP", "AU"):
            with self.assertRaises(ValueError):
                kdp.printing_cost(164, 8.25, 11, HC, market)


class PaperbackMarketplaces(unittest.TestCase):
    def test_us_numbers_do_not_move(self):
        self.assertAlmostEqual(kdp.printing_cost(164, 8.5, 11), 3.788, places=6)
        self.assertEqual(kdp.min_list_price(164, 8.5, 11), 7.58)
        self.assertEqual(kdp.min_list_price(120, 6, 9), 4.88)

    def test_costs(self):
        self.assertAlmostEqual(kdp.printing_cost(164, 8.5, 11, marketplace="UK"), 2.818, places=6)
        self.assertAlmostEqual(kdp.printing_cost(164, 8.5, 11, marketplace="FR"), 3.374, places=6)
        self.assertAlmostEqual(kdp.printing_cost(164, 8.5, 11, marketplace="CA"), 4.704, places=6)
        self.assertAlmostEqual(kdp.printing_cost(164, 8.5, 11, marketplace="AU"), 6.848, places=6)
        self.assertAlmostEqual(kdp.printing_cost(164, 8.5, 11, marketplace="JP"), 698, places=6)
        self.assertAlmostEqual(kdp.printing_cost(120, 6, 9, marketplace="JP"), 446, places=6)
        self.assertEqual(kdp.printing_cost(100, 6, 9, marketplace="AU"), 4.74)

    def test_japan_minimum_in_whole_yen(self):
        self.assertEqual(kdp.min_list_price(164, 8.5, 11, marketplace="JP"), 1164)
        self.assertEqual(kdp.min_list_price(120, 6, 9, marketplace="JP"), 892)


class Thresholds(unittest.TestCase):
    def test_sek_threshold_differs_for_hardcover(self):
        self.assertEqual(kdp.royalty_rate(99, binding=HC, marketplace="SE"), 0.6)
        self.assertEqual(kdp.royalty_rate(98, binding=HC, marketplace="SE"), 0.5)
        self.assertEqual(kdp.royalty_rate(110, marketplace="SE"), 0.6)
        self.assertEqual(kdp.royalty_rate(109, marketplace="SE"), 0.5)

    def test_prices_inside_a_gap_are_refused(self):
        for price, binding, market in ((39.5, "paperback", "PL"), (109.5, "paperback", "SE"),
                                       (98.5, HC, "SE"), (999.5, "paperback", "JP")):
            with self.assertRaises(ValueError, msg=(price, market)):
                kdp.royalty_rate(price, binding=binding, marketplace=market)

    def test_minimum_list_prices(self):
        self.assertEqual(kdp.min_list_price(164, 8.25, 11, binding=HC), 14.07)
        self.assertEqual(kdp.min_list_price(120, 6, 9, binding=HC), 11.82)
        self.assertEqual(kdp.min_list_price(164, 8.25, 11, HC, "PL"), 54.40)
        self.assertEqual(kdp.min_list_price(164, 8.25, 11, HC, "UK"), 10.20)
        self.assertEqual(kdp.min_list_price(164, 8.25, 11, HC, "SE"), 129.75)
        self.assertEqual(kdp.min_list_price(120, 6, 9, HC, "SE"), 107.62)

    def test_a_minimum_never_lands_in_a_gap(self):
        # cost 20 PLN: 40.00 at 50% is above the 50% ceiling of 39, so the 60% rule
        # applies and the minimum is the 60% floor of 40, not 33.34
        self.assertEqual(kdp._minimum(20.0, "PLN", "paperback"), 40.0)
        self.assertEqual(kdp._minimum(19.0, "PLN", "paperback"), 38.0)


class HardcoverGeometry(unittest.TestCase):
    # spine widths from KDP's cover calculator (case laminate, white paper)
    SAMPLES = {76: 0.360, 100: 0.414, 108: 0.432, 110: 0.437, 120: 0.459, 164: 0.558,
               166: 0.563, 200: 0.639, 300: 0.865, 550: 1.428}

    def test_spine_samples(self):
        for pages, spine in self.SAMPLES.items():
            self.assertAlmostEqual(kdp.hc_spine_width(pages), spine, delta=0.0006, msg=pages)
        self.assertAlmostEqual(kdp.hc_spine_width(120, paper="cream"), 0.489, delta=0.0006)

    def test_full_cover_sizes(self):
        g = kdp.hc_cover_geometry(8.25, 11, 164)
        self.assertAlmostEqual(g["width"], 18.6331, places=4)
        self.assertAlmostEqual(g["height"], 12.4173, places=4)
        self.assertAlmostEqual(g["board_w"], 8.447, delta=0.0005)
        self.assertAlmostEqual(g["board_h"], 11.236, delta=0.0005)
        g = kdp.hc_cover_geometry(6, 9, 120)
        self.assertAlmostEqual(g["width"], 14.0340, places=4)
        self.assertAlmostEqual(g["height"], 10.4173, places=4)
        self.assertAlmostEqual(g["spine_safe"], 0.334, delta=0.0006)
        self.assertAlmostEqual(g["wrap"], 0.591, delta=0.0005)
        self.assertAlmostEqual(g["hinge"], 0.394, delta=0.0005)

    def test_parts_add_up(self):
        g = kdp.hc_cover_geometry(6, 9, 120)
        self.assertAlmostEqual(g["front_x1"], g["width"] - g["wrap"])
        self.assertAlmostEqual(g["spine_x1"] - g["spine_x0"], g["spine"])
        self.assertAlmostEqual(g["back_x1"], g["spine_x0"])
        self.assertAlmostEqual(g["front_x0"], g["spine_x1"])
        # the safe areas keep 0.635 in from each board edge and 0.55 in from each fold
        x0, y0, x1, y1 = g["front_safe"]
        self.assertAlmostEqual(x0, g["spine_x1"] + 0.55)
        self.assertAlmostEqual(x1, g["front_x1"] - 0.635)
        self.assertAlmostEqual(y0, g["wrap"] + 0.635)
        self.assertAlmostEqual(y1, g["height"] - g["wrap"] - 0.635)
        # the barcode zone starts at the hinge line and is wide and tall enough for the box
        zone = g["barcode_zones"][0]
        self.assertAlmostEqual(zone[2], g["spine_x0"] - g["hinge"])
        self.assertGreaterEqual(zone[2] - zone[0], 2.0 + 0.25)
        self.assertGreaterEqual(zone[3], 0.76 + 1.2)

    def test_page_count_rules(self):
        kdp.check_page_count(164, 8.25, 11, binding=HC)
        kdp.check_page_count(76, 6, 9, binding=HC)
        for pages, trim in ((74, (6, 9)), (552, (6, 9)), (121, (6, 9)), (164, (8.5, 11))):
            with self.assertRaises(ValueError, msg=(pages, trim)):
                kdp.check_page_count(pages, trim[0], trim[1], binding=HC)


class PriceTable(unittest.TestCase):
    def rows(self, slug, pages, binding):
        book = books.load_book(slug)
        return {row["marketplace"]: row for row in kdp.price_table(book, pages, binding)}

    def test_sudoku_hardcover(self):
        rows = self.rows("sudoku-ladder", 164, HC)
        self.assertEqual(rows["US"]["royalty"], 3.56)
        self.assertEqual(rows["US"]["min_list_price"], 14.07)
        self.assertEqual(rows["UK"]["royalty"], 3.48)
        self.assertEqual(rows["DE"]["royalty"], 4.12)
        self.assertEqual(rows["SE"]["royalty"], 41.55)
        self.assertNotIn("JP", rows)
        self.assertNotIn("AU", rows)
        self.assertNotIn("CA", rows)  # Amazon.ca gets the hardcover through Amazon.com

    def test_bird_paperback(self):
        rows = self.rows("birdwatcher", 120, "paperback")
        self.assertEqual(rows["US"]["royalty"], 3.55)
        self.assertEqual(rows["JP"]["royalty"], 454)
        self.assertEqual(rows["SE"]["list_price"], 110)
        self.assertEqual(rows["SE"]["royalty_rate"], 0.6)
        self.assertEqual(len(rows), 14)

    def test_every_row_is_sound(self):
        for slug, pages in (("sudoku-ladder", 164), ("birdwatcher", 120)):
            for binding in ("paperback", HC):
                table = kdp.price_table(books.load_book(slug), pages, binding)
                self.assertEqual(kdp.price_problems(table), [], (slug, binding))
                for row in table:
                    self.assertGreaterEqual(row["list_price"], row["min_list_price"])
                    self.assertEqual(row["royalty_rate"], 0.6)
                    expected = round(row["royalty_rate"] * row["list_price"] - row["printing_cost"],
                                     0 if row["currency"] == "JPY" else 2)
                    self.assertAlmostEqual(row["royalty"], expected, places=6)

    def test_a_price_below_the_minimum_is_reported(self):
        book = books.load_book("sudoku-ladder")
        table = kdp.price_table(book, 164, HC)
        table[0] = dict(table[0], list_price=12.0)
        self.assertTrue(kdp.price_problems(table))

    def test_us_list_price_matches_the_paperback_field(self):
        for slug in ("sudoku-ladder", "birdwatcher"):
            book = books.load_book(slug)
            self.assertEqual(book["list_prices"]["paperback"]["US"], book["price_usd"])


if __name__ == "__main__":
    unittest.main()
