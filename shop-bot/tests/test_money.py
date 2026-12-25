"""Margin arithmetic: landed cost, Stage 2 fees, and the planned price."""
import unittest

from shopbot.config import load_config
from shopbot.money import margin, max_price_ils, planned_price_ils


class MoneyTest(unittest.TestCase):
    def test_margin_counts_landed_cost_and_fees(self):
        cfg = {"fees": {"shopify_gateway_fee": 0.02, "gateway_rate": 0.01, "gateway_fee_vat": 0.18}}
        # price 100 ILS, landed 10 USD at 3.3 = 33 ILS, fees 2.00 + 1.18 = 3.18
        self.assertEqual(round(margin(100.0, 10.0, 3.3, cfg), 4), round((100 - 33 - 3.18) / 100, 4))

    def test_planned_price_ends_in_9_and_meets_30_percent(self):
        cfg = load_config()
        p = planned_price_ils(8.0, 3.3, cfg)
        self.assertIsNotNone(p)
        self.assertEqual(p, int(p))
        self.assertEqual(int(p) % 10, 9)
        self.assertGreaterEqual(margin(p, 8.0, 3.3, cfg), 0.30)
        self.assertLessEqual(p, max_price_ils(8.0, 3.3, cfg))

    def test_planned_price_is_the_lowest_such_price(self):
        cfg = load_config()
        p = planned_price_ils(8.0, 3.3, cfg)
        self.assertLess(margin(p - 10, 8.0, 3.3, cfg), cfg["margin_min"])

    def test_max_price_is_2_5x_landed_in_ils(self):
        self.assertAlmostEqual(max_price_ils(8.0, 3.3, load_config()), 2.5 * 8.0 * 3.3)

    def test_no_price_when_30_percent_needs_more_than_2_5x(self):
        cfg = load_config()
        cfg = {**cfg, "fees": {**cfg["fees"], "gateway_rate": 0.60}}
        self.assertIsNone(planned_price_ils(8.0, 3.3, cfg))

    def test_cap_refuses_a_price_above_2_5x_even_when_30_percent_is_reachable(self):
        cfg = load_config()
        cfg = {**cfg, "fees": {**cfg["fees"], "gateway_rate": 0.25}}
        # landed 8 USD at 3.3 = 26.4 ILS; 30% is first reached at 69 ILS, above the cap of 66 ILS
        self.assertGreaterEqual(margin(69.0, 8.0, 3.3, cfg), cfg["margin_min"])
        self.assertGreater(69.0, max_price_ils(8.0, 3.3, cfg))
        self.assertIsNone(planned_price_ils(8.0, 3.3, cfg))


if __name__ == "__main__":
    unittest.main()
