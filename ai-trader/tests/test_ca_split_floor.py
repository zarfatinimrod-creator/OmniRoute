"""Backlog 95(a): two splits of one name in one call, the first leaving a fractional share.

The ca_qty records kept the fraction (7 * 1.5 = 10.5 against 10 whole shares held), so the second split took the
"count changed" path and counted one share too many: 7 shares, 3:2 then 3:1, gave 31 instead of 30."""

import inspect
import unittest

from aitrader.broker import PaperBroker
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
        self.assertEqual([q for _, q in p["ca_qty"]], [31.5, 30, 30])  # exact before an ex-date, whole from it
        self.assertEqual(b.apply_corporate_actions(TWO, "2026-11-12"), [])
        self.assertEqual(p["qty"], 30)

    def test_late(self):
        b = seven()
        late_runs(b, ((EX, 70.0), ("2026-11-10", 69.0), (EX2, 23.0)))
        self.assertEqual(len(b.apply_corporate_actions(TWO, "2026-11-12")), 2)
        p = storable(b).positions["AAA"]
        self.assertEqual(p["qty"], 30)
        self.assertAlmostEqual(b.cash, 9300 + 0.5 * 23.0)  # 95(b): paid at last_price, already in the final basis
        self.assertEqual([q for _, q in p["ca_qty"]], [31.5, 30, 30])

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
        self.assertEqual([q for _, q in p["ca_qty"]], [31.5, 45, 45])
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


class PreExDividend(unittest.TestCase):
    """95(a) round 2: a dividend with an ex-date before a fractional split's. The 7 shares held then are 10.5
    post-split shares and the feed restates the dividend per post-split share ($0.75 -> $0.50), so one paid after
    the split is applied pays on 10.5 (7 x 0.75 = 10.5 x 0.50). Round 1 floored that record to 10: 3.75."""
    DIV_EX = "2026-11-05"
    NET = 10.5 * 0.5 * (1 - inspect.signature(PaperBroker.apply_corporate_actions).parameters["withholding"].default)

    def cash(self, split_from, div_from):
        """Runs 11-05..11-10, each applying what the feed lists by then and marking the close: the dividend cash."""
        b = seven()
        b.state["last_mark"] = "2026-11-04"
        for day, px in ((self.DIV_EX, 99.0), ("2026-11-06", 99.0), (EX, 66.0), ("2026-11-10", 67.0)):
            split = day >= split_from
            div = [{"date": self.DIV_EX, "amount": 0.5 if split else 0.75}] if day >= div_from else []
            b.apply_corporate_actions({"AAA": {"splits": ONE["AAA"]["splits"] if split else [], "dividends": div}}, day)
            b.mark({"AAA": px}, day)
        self.assertEqual(storable(b).positions["AAA"]["qty"], 10)
        return b.cash - 9300 - 0.5 * 66.0  # less the half share in cash: at 99 / 1.5 on time, at 66 late

    def test_paid_after_the_split_is_applied(self):
        self.assertAlmostEqual(self.NET, 3.9375)
        self.assertAlmostEqual(self.cash(EX, EX), self.NET)  # both first applied in one call
        self.assertAlmostEqual(self.cash(EX, "2026-11-10"), self.NET)  # the dividend listed one run after the split

    def test_on_time_or_late_in_either_order_the_same_cash(self):
        on_time = self.cash(EX, self.DIV_EX)
        self.assertAlmostEqual(on_time, self.NET)
        for late in ((EX, EX), (EX, "2026-11-10"), ("2026-11-10", self.DIV_EX), ("2026-11-10", EX),
                     ("2026-11-10", "2026-11-10")):
            self.assertAlmostEqual(self.cash(*late), on_time, msg=late)


if __name__ == "__main__":
    unittest.main()
