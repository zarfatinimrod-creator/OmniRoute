"""Backlog 95(a): two splits of one name in one call, the first leaving a fractional share.

The ca_qty records kept the fraction (7 * 1.5 = 10.5 against 10 whole shares held), so the second split took the
"count changed" path and counted one share too many: 7 shares, 3:2 then 3:1, gave 31 instead of 30."""

import unittest

from test_ca_late_split import EX, NONE_YET, ex_date_run_without_listing, held, storable

EX2 = "2026-11-11"
TWO = {"AAA": {"splits": [{"date": EX, "ratio": 1.5}, {"date": EX2, "ratio": 3.0}], "dividends": []}}
ONE = {"AAA": {"splits": [{"date": EX, "ratio": 1.5}], "dividends": []}}


def seven():
    """7 shares of AAA at 100, cash 9,300, last decision marked on the bar before the first ex-date."""
    b = held(0.07)
    assert (b.positions["AAA"]["qty"], b.cash) == (7, 9300.0)
    return b


def late_runs(b, closes):
    """Runs that list nothing and mark each day's close, through the second ex-date."""
    for day, px in closes:
        b.apply_corporate_actions(NONE_YET, day)
        b.mark({"AAA": px}, day)


class TwoSplitsOneCall(unittest.TestCase):
    def test_on_time(self):
        b = seven()
        self.assertEqual(len(b.apply_corporate_actions(TWO, EX2)), 2)
        p = storable(b).positions["AAA"]
        self.assertEqual(p["qty"], 30)  # 7 * 1.5 = 10.5 -> 10 and half a share in cash; 10 * 3 = 30
        self.assertAlmostEqual(b.cash, 9300 + 0.5 * 100.0 / 1.5)
        self.assertAlmostEqual(p["avg_cost"], 100.0 / 4.5)
        self.assertEqual([q for _, q in p["ca_qty"]], [30])
        self.assertEqual(b.apply_corporate_actions(TWO, "2026-11-12"), [])
        self.assertEqual(p["qty"], 30)

    def test_late(self):
        b = seven()
        late_runs(b, ((EX, 70.0), ("2026-11-10", 69.0), (EX2, 23.0)))
        self.assertEqual(len(b.apply_corporate_actions(TWO, "2026-11-12")), 2)
        p = storable(b).positions["AAA"]
        self.assertEqual(p["qty"], 30)
        self.assertAlmostEqual(b.cash, 9300 + 0.5 * 23.0)  # 95(b): paid at last_price, already in the final basis
        self.assertEqual([q for _, q in p["ca_qty"]], [30])

    def test_a_fill_between_the_splits_keeps_its_count(self):
        # 5 shares bought at the post-3:2 price on the first ex-date: 10 + 5 = 15, then 3:1 -> 45 (the old code 46)
        b = seven()
        b.apply_corporate_actions(NONE_YET, EX)
        b._fill("AAA", 5, 66.0, EX)
        b.mark({"AAA": 67.0}, EX)
        late_runs(b, (("2026-11-10", 68.0), (EX2, 23.0)))
        b.apply_corporate_actions(TWO, "2026-11-12")
        p = storable(b).positions["AAA"]
        self.assertEqual(p["qty"], 45)
        self.assertEqual([q for _, q in p["ca_qty"]], [30, 45])
        self.assertAlmostEqual(b.cash, 9300 - 5 * 66.0 + 0.5 * 23.0)


class OneFractionalSplit(unittest.TestCase):
    def test_unchanged(self):
        on_time, late = seven(), seven()
        on_time.apply_corporate_actions(ONE, EX)
        self.assertAlmostEqual(on_time.cash, 9300 + 0.5 * 100.0 / 1.5)
        ex_date_run_without_listing(late, close=70.0)
        late.apply_corporate_actions(ONE, "2026-11-10")
        self.assertAlmostEqual(late.cash, 9300 + 0.5 * 70.0)
        for b in (on_time, late):
            p = storable(b).positions["AAA"]
            self.assertEqual(p["qty"], 10)
            self.assertAlmostEqual(p["avg_cost"], 100.0 / 1.5)

    def test_a_dividend_paid_before_the_split_was_listed_is_topped_up_to_whole_shares(self):
        # $0.50 a post-split share, ex 11-10, paid on the unsplit 7; the split listed on 11-11 owes 10 - 7 = 3 more
        div = [{"date": "2026-11-10", "amount": 0.5}]
        b = seven()
        ex_date_run_without_listing(b, close=70.0)
        b.apply_corporate_actions({"AAA": {"splits": [], "dividends": div}}, "2026-11-10")
        b.mark({"AAA": 71.0}, "2026-11-10")
        b.apply_corporate_actions({"AAA": {"splits": ONE["AAA"]["splits"], "dividends": div}}, EX2)
        self.assertEqual(storable(b).positions["AAA"]["qty"], 10)
        self.assertAlmostEqual(b.cash, 9300 + 10 * 0.5 * 0.75 + 0.5 * 71.0)


if __name__ == "__main__":
    unittest.main()
