import os
import sys
import unittest
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bookstores import money  # noqa: E402


class LuluTest(unittest.TestCase):
    def test_spine_and_cover_match_the_spec_table(self):
        # spec table 4.1: pages -> spine in, cover in
        rows = [((8.5, 11), 164, 0.4294, 17.6794), ((6, 9), 120, 0.3303, 12.5803),
                ((8.5, 11), 142, 0.3798, 17.6298), ((8.5, 11), 128, 0.3483, 17.5983)]
        for trim, pages, spine, width in rows:
            self.assertAlmostEqual(float(money.lulu_spine_in(pages)), spine, places=4)
            w, h = money.lulu_cover_in(trim[0], trim[1], pages)
            self.assertAlmostEqual(float(w), width, places=4)
            self.assertEqual(float(h), trim[1] + 0.25)

    def test_cost_estimate_fits_lulus_examples(self):
        self.assertEqual(money.lulu_cost_estimate(6, 9, 100), Decimal("4.11"))
        self.assertEqual(money.lulu_cost_estimate(6, 9, 200), Decimal("5.54"))
        self.assertEqual(money.lulu_cost_estimate(8.5, 11, 100), Decimal("5.48"))

    def test_costs_and_revenue_of_the_spec_table(self):
        rows = [((8.5, 11), 164, "14.99", "6.76", "6.58"), ((6, 9), 120, "10.99", "4.40", "5.27"),
                ((8.5, 11), 142, "13.99", "6.32", "6.14"), ((8.5, 11), 128, "13.99", "6.04", "6.36")]
        for trim, pages, price, cost, revenue in rows:
            c = money.lulu_cost_estimate(trim[0], trim[1], pages)
            self.assertEqual(c, Decimal(cost))
            self.assertTrue(money.lulu_price_ok(price, c))
            self.assertEqual(money.lulu_revenue(price, c), Decimal(revenue))

    def test_price_below_twice_cost_is_refused(self):
        with self.assertRaises(ValueError):
            money.lulu_row("x", (8.5, 11), 164, "12.99")

    def test_next_99(self):
        self.assertEqual(money.next_99_at_least("13.52"), Decimal("13.99"))
        self.assertEqual(money.next_99_at_least("13.99"), Decimal("13.99"))
        self.assertEqual(money.next_99_at_least("14.00"), Decimal("14.99"))
        self.assertEqual(money.next_99_at_least("8.80"), Decimal("8.99"))

    def test_unknown_trim_is_refused(self):
        with self.assertRaises(ValueError):
            money.lulu_cost_estimate(5, 8, 100)


class DigitalTest(unittest.TestCase):
    def test_spec_table_4_4(self):
        table = {  # price: itch, gumroad direct, discover, payhip
            "4.99": ("4.05", "3.55", "3.49", "4.74"),
            "3.99": ("3.18", "2.68", "2.79", "3.79"),
            "12.99": ("11.01", "10.51", "9.09", "12.34"),
        }
        for price, (itch, direct, discover, payhip) in table.items():
            self.assertEqual(money.itch_net(price), Decimal(itch))
            self.assertEqual(money.gumroad_direct_net(price), Decimal(direct))
            self.assertEqual(money.gumroad_discover_net(price), Decimal(discover))
            self.assertEqual(money.payhip_net(price), Decimal(payhip))

    def test_free_product_nets_zero_not_a_loss(self):
        self.assertEqual(money.itch_net(0), Decimal("0.00"))
        self.assertEqual(money.gumroad_direct_net(0), Decimal("0.00"))


if __name__ == "__main__":
    unittest.main()
