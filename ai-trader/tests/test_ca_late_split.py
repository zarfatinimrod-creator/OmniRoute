"""Backlog 90, 91(a), 93.

90: a split the feed lists only AFTER its ex-date run must still be applied, exactly once. The old code kept one
date mark per position (ca_applied_through) and moved it forward on every run, so a split that was not listed yet
on the first run with upto >= ex-date was skipped for good: the share count stayed unsplit while the feed's prices
were divided by the ratio. A 4:1 split then reads as a 75% loss and the trailing stop (peak_close - 3 x ATR) fires
on a peak that is four times the price.
91(a): a dividend amount that is not a finite positive number must never reach cash.
93: the cash yield accrues per bar since the last mark, not once per mark call."""

import copy
import inspect
import json
import math
import unittest

import pandas as pd

from aitrader import cycle
from aitrader.broker import PaperBroker

EX = "2026-11-09"  # a Monday; the bar before it is 2026-11-06
NONE_YET = {"AAA": {"splits": [], "dividends": []}}
SPLIT = {"AAA": {"splits": [{"date": EX, "ratio": 4.0}], "dividends": []}}
RAW = {"AAA": {"2026-11-02": 100.0, "2026-11-03": 120.0, "2026-11-04": 110.0, "2026-11-05": 104.0, "2026-11-06": 104.0}}
# once the feed has the split: every close before the ex-date divided by 4, later closes are the traded prices
ADJ = {"AAA": {**{d: v / 4 for d, v in RAW["AAA"].items()}, EX: 26.0, "2026-11-10": 27.0}}


def held(weight=0.4, entry="2026-11-02", px=100.0, peak=120.0):
    """40 shares of AAA at 100, cash 6,000, peak close 120, last decision marked on the bar before the ex-date."""
    b = PaperBroker(10000, slippage_bps=0)
    b.rebalance({"AAA": weight}, {"AAA": px}, entry, band=0.0, min_trade_value=0)
    b.positions["AAA"]["peak_close"] = peak
    b.state["last_mark"] = "2026-11-06"
    return b


def ex_date_run_without_listing(b, close=26.0):
    """The ex-date run: the feed lists nothing yet, then the decision marks the post-split close."""
    assert b.apply_corporate_actions(NONE_YET, EX, closes=RAW) == []
    b.mark({"AAA": close}, EX)


def storable(b):
    json.dumps(b.state, allow_nan=False)  # nothing the state file cannot hold
    return b


class LateSplit(unittest.TestCase):
    def test_late_listed_split_is_applied_once(self):
        b = held()
        cash0 = b.cash
        ex_date_run_without_listing(b)
        p = b.positions["AAA"]
        self.assertEqual((p["qty"], p["peak_close"], p["last_price"]), (40, 120.0, 26.0))  # the false stop: 120 vs 26
        notes = b.apply_corporate_actions(SPLIT, "2026-11-10", closes=ADJ)
        self.assertEqual(len(notes), 1)
        self.assertIn("split AAA 4:1 on 2026-11-09", notes[0])
        self.assertEqual((p["qty"], p["avg_cost"], p["peak_close"]), (160, 25.0, 30.0))
        self.assertEqual(p["last_price"], 26.0)  # the mark wrote a post-split close: not divided again
        self.assertEqual(b.cash, cash0)  # 160 whole shares: no cash in lieu
        self.assertEqual(p["ca_qty"][-1][1], 160)  # an older dividend is restated per post-split share
        self.assertAlmostEqual(b.equity({"AAA": 26.0}), cash0 + 160 * 26.0)
        once = copy.deepcopy(storable(b).state)
        for upto in ("2026-11-10", "2026-11-11", "2026-11-18"):
            self.assertEqual(b.apply_corporate_actions(SPLIT, upto, closes=ADJ), [])
        once["positions"]["AAA"]["ca_applied_through"] = "2026-11-18"
        self.assertEqual(b.state, once)

    def test_late_split_listed_days_later(self):
        b = held()
        ex_date_run_without_listing(b)
        for day, px in (("2026-11-10", 27.0), ("2026-11-11", 26.5)):
            self.assertEqual(b.apply_corporate_actions(NONE_YET, day, closes=RAW), [])
            b.mark({"AAA": px}, day)
        self.assertEqual(len(b.apply_corporate_actions(SPLIT, "2026-11-12", closes=ADJ)), 1)
        p = b.positions["AAA"]
        self.assertEqual((p["qty"], p["avg_cost"], p["peak_close"], p["last_price"]), (160, 25.0, 30.0, 26.5))

    def test_a_peak_set_by_a_close_after_the_ex_date_is_kept(self):
        # the pre-split peak 120 is 30 after the split; the ex-date close 31 is above it and is not divided
        closes = {"AAA": dict(ADJ["AAA"], **{EX: 31.0})}
        b = held()
        ex_date_run_without_listing(b, close=31.0)
        b.apply_corporate_actions(SPLIT, "2026-11-10", closes=closes)
        self.assertEqual(b.positions["AAA"]["peak_close"], 31.0)

    def test_cash_in_lieu_is_paid_at_the_post_split_price(self):
        # 41 shares, 3:2 -> 61.5: 61 shares and half a share in cash, at the post-split price
        acts = {"AAA": {"splits": [{"date": EX, "ratio": 1.5}], "dividends": []}}
        on_time, late = held(0.41), held(0.41)
        on_time.apply_corporate_actions(acts, EX)  # last_price 100 is pre-split: 100 / 1.5 a share
        self.assertAlmostEqual(on_time.cash, 5900 + 0.5 * 100.0 / 1.5)
        ex_date_run_without_listing(late, close=70.0)  # last_price 70 is post-split already
        late.apply_corporate_actions(acts, "2026-11-10")
        self.assertAlmostEqual(late.cash, 5900 + 0.5 * 70.0)
        for b in (on_time, late):
            self.assertEqual(storable(b).positions["AAA"]["qty"], 61)
            self.assertAlmostEqual(b.positions["AAA"]["avg_cost"], 100.0 / 1.5)

    def test_shares_added_after_the_ex_date_are_not_split(self):
        # unsplit, the position looks 75% too small, so the pending rebalance buys 30 more at the post-split open
        b = held()
        assert b.apply_corporate_actions(NONE_YET, EX, closes=RAW) == []
        b.rebalance({"AAA": 0.25}, {"AAA": 25.0}, EX, band=0.0, min_trade_value=0)
        self.assertEqual(b.positions["AAA"]["qty"], 70)
        b.mark({"AAA": 26.0}, EX)
        b.apply_corporate_actions(SPLIT, "2026-11-10", closes=ADJ)
        p = b.positions["AAA"]
        self.assertEqual(p["qty"], 40 * 4 + 30)
        self.assertAlmostEqual(p["avg_cost"] * p["qty"], 40 * 100.0 + 30 * 25.0)  # the cost basis is kept
        self.assertEqual([q for _, q in p["ca_qty"]], [160, 190])
        self.assertEqual(b.apply_corporate_actions(SPLIT, "2026-11-11", closes=ADJ), [])
        self.assertEqual(p["qty"], 190)

    def test_shares_trimmed_after_the_ex_date_were_post_split_shares(self):
        # a sale between the ex-date and the listing sells real post-split shares: 40 * 4 - 10 = 150, not 30 * 4
        b = held()
        assert b.apply_corporate_actions(NONE_YET, EX, closes=RAW) == []
        b._fill("AAA", -10, 25.0, EX)
        b.mark({"AAA": 26.0}, EX)
        cash = b.cash
        b.apply_corporate_actions(SPLIT, "2026-11-10", closes=ADJ)
        p = storable(b).positions["AAA"]
        self.assertEqual((p["qty"], p["avg_cost"], p["peak_close"], p["last_price"]), (150, 25.0, 30.0, 26.0))
        self.assertEqual([q for _, q in p["ca_qty"]], [160, 150])
        self.assertEqual(b.cash, cash)  # whole shares: no cash in lieu
        self.assertAlmostEqual(b.equity({"AAA": 26.0}), 6000 + 10 * 25.0 + 150 * 26.0)
        self.assertEqual(b.apply_corporate_actions(SPLIT, "2026-11-11", closes=ADJ), [])
        self.assertEqual(p["qty"], 150)

    def test_a_three_for_two_split_after_a_trim(self):
        acts = {"AAA": {"splits": [{"date": EX, "ratio": 1.5}], "dividends": []}}
        b = held()
        b.apply_corporate_actions(NONE_YET, EX)
        b._fill("AAA", -10, 66.0, EX)
        b.mark({"AAA": 67.0}, EX)
        b.apply_corporate_actions(acts, "2026-11-10")
        self.assertEqual(b.positions["AAA"]["qty"], 40 * 1.5 - 10)
        self.assertAlmostEqual(b.positions["AAA"]["avg_cost"], 100.0 / 1.5)

    def test_a_reverse_split_after_a_trim_never_invents_shares(self):
        # 1:10 reverse: the 400 are really 40. Unsplit they look ten times too big, so the book sold 390 where only
        # 40 existed; the listing cannot leave a negative count, the position is closed
        acts = {"AAA": {"splits": [{"date": EX, "ratio": 0.1}], "dividends": []}}
        b = held(px=10.0, peak=12.0)
        b.apply_corporate_actions(NONE_YET, EX)
        b._fill("AAA", -390, 100.0, EX)
        b.mark({"AAA": 101.0}, EX)
        b.apply_corporate_actions(acts, "2026-11-10")
        self.assertNotIn("AAA", storable(b).positions)
        self.assertTrue(math.isfinite(b.cash))

    def test_two_splits_listed_late_together_divide_the_peak_once_each(self):
        # 4:1 on the 9th, 2:1 on the 11th, both listed on the 12th. The feed's closes are in the final basis, so
        # the close of the 10th (35) is the peak: the second split must not divide it again
        acts = {"AAA": {"splits": [{"date": EX, "ratio": 4.0}, {"date": "2026-11-11", "ratio": 2.0}], "dividends": []}}
        feed = {"AAA": {**{d: v / 8 for d, v in RAW["AAA"].items()}, EX: 13.0, "2026-11-10": 35.0, "2026-11-11": 31.0}}
        b = held()
        ex_date_run_without_listing(b)
        b.apply_corporate_actions(NONE_YET, "2026-11-10")
        b.mark({"AAA": 70.0}, "2026-11-10")
        b.apply_corporate_actions(NONE_YET, "2026-11-11")
        b.mark({"AAA": 31.0}, "2026-11-11")
        self.assertEqual(len(b.apply_corporate_actions(acts, "2026-11-12", closes=feed)), 2)
        p = storable(b).positions["AAA"]
        self.assertEqual((p["qty"], p["peak_close"], p["last_price"]), (320, 35.0, 31.0))

    def test_reverse_split_without_the_entry_bar_only_tightens_the_stop(self):
        # no entry bar in the feed: the cap cannot run, the peak stays old / ratio: too high, never too low
        acts = {"AAA": {"splits": [{"date": EX, "ratio": 0.1}], "dividends": []}}
        b = held(px=10.0, peak=12.0)
        b.apply_corporate_actions(NONE_YET, EX)
        b.mark({"AAA": 101.0}, EX)
        b.apply_corporate_actions(acts, "2026-11-10", closes={"AAA": {EX: 101.0}})
        self.assertGreaterEqual(storable(b).positions["AAA"]["peak_close"], 120.0)

    def test_reverse_split_listed_late_keeps_a_finite_true_peak(self):
        # 1:10 reverse: 10 -> 100. The mark after the ex-date raised the peak to a post-split close (101).
        acts = {"AAA": {"splits": [{"date": EX, "ratio": 0.1}], "dividends": []}}
        closes = {"AAA": {"2026-11-02": 100.0, "2026-11-03": 120.0, "2026-11-06": 104.0, EX: 101.0}}  # adjusted
        b = held(px=10.0, peak=12.0)
        b.apply_corporate_actions(NONE_YET, EX)
        b.mark({"AAA": 101.0}, EX)
        self.assertEqual(b.positions["AAA"]["peak_close"], 101.0)
        b.apply_corporate_actions(acts, "2026-11-10", closes=closes, opens={"AAA": {"2026-11-02": 100.0}})
        p = storable(b).positions["AAA"]
        self.assertEqual((p["qty"], p["last_price"]), (40, 101.0))
        self.assertAlmostEqual(p["avg_cost"], 100.0)
        self.assertAlmostEqual(p["peak_close"], 120.0)  # not 101 / 0.1 = 1,010: that stop would fire at once

    def test_on_time_split_is_unchanged(self):
        b = held()
        self.assertEqual(b.apply_corporate_actions(SPLIT, EX, closes=ADJ), ["split AAA 4:1 on 2026-11-09"])
        p = b.positions["AAA"]
        self.assertEqual((p["qty"], p["avg_cost"], p["peak_close"], p["last_price"]), (160, 25.0, 30.0, 25.0))
        self.assertEqual(b.apply_corporate_actions(SPLIT, "2026-11-10", closes=ADJ), [])
        self.assertEqual(p["qty"], 160)

    def test_two_late_splits_are_each_applied_once(self):
        acts = {"AAA": {"splits": [{"date": "2026-11-11", "ratio": 2.0}, {"date": EX, "ratio": 4.0}], "dividends": []}}
        b = held()
        ex_date_run_without_listing(b)
        self.assertEqual(len(b.apply_corporate_actions(acts, "2026-11-11")), 2)
        self.assertEqual(b.apply_corporate_actions(acts, "2026-11-12"), [])
        self.assertEqual(b.positions["AAA"]["qty"], 320)
        self.assertAlmostEqual(b.positions["AAA"]["avg_cost"], 12.5)


class NeverSplit(unittest.TestCase):
    def test_entry_on_or_after_the_ex_date_is_never_split(self):
        for entry in (EX, "2026-11-10"):
            b = held(entry=entry, px=26.0, peak=26.0)
            b.state["last_mark"] = entry
            before = copy.deepcopy(b.state["positions"]["AAA"])
            for upto in ("2026-11-10", "2026-11-12"):  # listed on time or late: the shares are post-split already
                self.assertEqual(b.apply_corporate_actions(SPLIT, upto, closes=ADJ), [])
            p = b.positions["AAA"]
            self.assertEqual({k: p[k] for k in before}, before)

    def test_a_split_dated_after_upto_waits(self):
        b = held()
        self.assertEqual(b.apply_corporate_actions(SPLIT, "2026-11-06"), [])
        self.assertEqual(b.positions["AAA"]["qty"], 40)
        self.assertEqual(len(b.apply_corporate_actions(SPLIT, EX)), 1)
        self.assertEqual(b.positions["AAA"]["qty"], 160)

    def test_a_ratio_that_is_not_a_finite_positive_number_is_skipped(self):
        for bad in (float("nan"), float("inf"), -4.0, 0, "4", None, True):
            b = held()
            before = copy.deepcopy(b.state["positions"]["AAA"])
            notes = b.apply_corporate_actions({"AAA": {"splits": [{"date": EX, "ratio": bad}], "dividends": []}}, EX)
            self.assertEqual(len(notes), 1, bad)
            self.assertIn("skipped", notes[0])
            p = storable(b).positions["AAA"]
            self.assertEqual({k: p[k] for k in before}, before, bad)
            self.assertEqual(b.cash, 6000.0)
            self.assertEqual(len(b.apply_corporate_actions(SPLIT, "2026-11-10")), 1)  # the corrected listing applies
            self.assertEqual(p["qty"], 160)


class SplitMigration(unittest.TestCase):
    """A position saved before ca_splits has only the date mark: nothing says which splits inside it were applied."""

    def old_format(self, mark):
        b = held()
        b.positions["AAA"].update({"ca_applied_through": mark, "ca_divs": [], "ca_div_since": mark,
                                   "ca_qty": [["2026-11-02", 40]]})
        return b

    def test_a_split_inside_the_old_mark_is_never_applied_again(self):
        # the old code applied it on time: 160 shares at 25. Applying it again would invent 480 shares.
        b = self.old_format("2026-11-10")
        b.positions["AAA"].update({"qty": 160, "avg_cost": 25.0, "peak_close": 30.0, "last_price": 26.0})
        b.positions["AAA"]["ca_qty"] = [["2026-11-02", 160]]
        b.state["last_mark"] = "2026-11-10"
        for upto in ("2026-11-10", "2026-11-11"):
            self.assertEqual(b.apply_corporate_actions(SPLIT, upto, closes=ADJ), [])
        p = b.positions["AAA"]
        self.assertEqual((p["qty"], p["avg_cost"], p["peak_close"]), (160, 25.0, 30.0))
        self.assertEqual((p["ca_splits"], p["ca_split_since"]), ([], "2026-11-10"))

    def test_a_split_after_the_old_mark_is_applied_once(self):
        b = self.old_format("2026-11-06")
        self.assertEqual(len(b.apply_corporate_actions(SPLIT, EX, closes=ADJ)), 1)
        self.assertEqual(b.apply_corporate_actions(SPLIT, "2026-11-10", closes=ADJ), [])
        self.assertEqual(b.positions["AAA"]["qty"], 160)


class SplitAndDividend(unittest.TestCase):
    """One split and one dividend, on time or late, in either order: the same cash, shares and peak."""
    F = 108.0 / 110.0  # $2 on the raw close 110 of 2026-11-04
    DIV_EX = "2026-11-05"

    def feed(self, split: bool, div: bool):
        """The feed as it stands with the split and/or the dividend processed (amounts and closes in one basis)."""
        r = 4.0 if split else 1.0
        f = self.F if div else 1.0
        closes = {d: v * (f if d < self.DIV_EX else 1.0) / (r if d < EX else 1.0)
                  for d, v in {**RAW["AAA"], EX: 26.0, "2026-11-10": 27.0}.items()}
        acts = {"splits": [{"date": EX, "ratio": 4.0}] if split else [],
                "dividends": [{"date": self.DIV_EX, "amount": 2.0 / r}] if div else []}
        return {"AAA": acts}, {"AAA": closes}

    def play(self, listed_from: dict):
        """Run the days 11-05..11-10: each run applies what the feed lists by then, then marks the day's close."""
        b = held()
        b.state["last_mark"] = "2026-11-04"
        for day, px in (("2026-11-05", 104.0), ("2026-11-06", 104.0), (EX, 26.0), ("2026-11-10", 27.0)):
            acts, closes = self.feed(day >= listed_from["split"], day >= listed_from["div"])
            b.apply_corporate_actions(acts, day, closes=closes)
            b.mark({"AAA": px}, day)
        self.assertEqual(b.apply_corporate_actions(*self.feed(True, True)[:1], "2026-11-10", closes=self.feed(True, True)[1]), [])
        return storable(b)

    def check(self, b):
        p = b.positions["AAA"]
        self.assertEqual(p["qty"], 160)
        self.assertAlmostEqual(b.cash, 6000 + 40 * 2.0 * 0.75)
        self.assertAlmostEqual(p["peak_close"], 120.0 * self.F / 4)
        self.assertAlmostEqual(p["avg_cost"], 25.0)
        self.assertEqual(p["last_price"], 27.0)

    def test_both_on_time(self):
        self.check(self.play({"split": EX, "div": self.DIV_EX}))

    def test_both_late_in_the_same_run(self):
        self.check(self.play({"split": "2026-11-10", "div": "2026-11-10"}))

    def test_dividend_on_time_split_late(self):
        self.check(self.play({"split": "2026-11-10", "div": self.DIV_EX}))

    def test_split_on_time_dividend_late(self):
        self.check(self.play({"split": EX, "div": "2026-11-10"}))

    def test_dividend_listed_before_the_split_both_late(self):
        self.check(self.play({"split": "2026-11-10", "div": EX}))

    def test_dividend_after_the_split_paid_before_the_split_is_listed(self):
        # $0.50 a post-split share, ex 2026-11-11. Listed on time; the split of 11-09 is listed only on 11-12.
        f2 = 26.5 / 27.0
        div = [{"date": "2026-11-11", "amount": 0.5}]
        unsplit = {"AAA": {**{d: v * f2 for d, v in RAW["AAA"].items()}, EX: 26.0 * f2, "2026-11-10": 26.5, "2026-11-11": 26.2}}
        full = {"AAA": {d: v / (4 if d < EX else 1) for d, v in unsplit["AAA"].items()}}
        b = held()
        ex_date_run_without_listing(b)
        b.mark({"AAA": 27.0}, "2026-11-10")
        b.apply_corporate_actions({"AAA": {"splits": [], "dividends": div}}, "2026-11-11", closes=unsplit)
        self.assertAlmostEqual(b.cash, 6000 + 40 * 0.5 * 0.75)  # paid on the unsplit count: 120 shares short
        b.mark({"AAA": 26.2}, "2026-11-11")
        acts = {"AAA": {"splits": SPLIT["AAA"]["splits"], "dividends": div}}
        b.apply_corporate_actions(acts, "2026-11-12", closes=full)
        p = storable(b).positions["AAA"]
        self.assertEqual((p["qty"], p["last_price"]), (160, 26.2))
        self.assertAlmostEqual(b.cash, 6000 + 160 * 0.5 * 0.75)
        self.assertAlmostEqual(p["peak_close"], 30.0 * f2)
        cash = b.cash
        self.assertEqual(b.apply_corporate_actions(acts, "2026-11-13", closes=full), [])
        self.assertEqual(b.cash, cash)


class BadDividendAmount(unittest.TestCase):
    """Backlog 91(a): the amount goes into cash, so it must be a finite positive number."""
    GOOD = {"AAA": {"splits": [], "dividends": [{"date": "2026-11-05", "amount": 2.0}]}}
    CLOSES = {"AAA": {"2026-11-03": 120.0 * 108 / 110, "2026-11-04": 108.0, "2026-11-05": 104.0}}

    def test_a_bad_amount_never_reaches_cash_and_a_good_listing_pays_once(self):
        for bad in (float("nan"), float("inf"), float("-inf"), -1.0, 0, "2.0", None, True):
            b = held()
            b.state["last_mark"] = "2026-11-04"
            acts = {"AAA": {"splits": [], "dividends": [{"date": "2026-11-05", "amount": bad}]}}
            for upto in ("2026-11-05", "2026-11-06"):
                notes = b.apply_corporate_actions(acts, upto, closes=self.CLOSES)
                self.assertEqual(len(notes), 1, bad)
                self.assertIn("skipped", notes[0])
            p = storable(b).positions["AAA"]
            self.assertEqual((b.cash, p["peak_close"], p["ca_divs"]), (6000.0, 120.0, []), bad)
            self.assertEqual(len(b.apply_corporate_actions(self.GOOD, "2026-11-06", closes=self.CLOSES)), 1)
            self.assertEqual(b.apply_corporate_actions(self.GOOD, "2026-11-09", closes=self.CLOSES), [])
            self.assertAlmostEqual(b.cash, 6000 + 40 * 2.0 * 0.75)
            self.assertAlmostEqual(p["peak_close"], 120.0 * 108 / 110)
            self.assertTrue(math.isfinite(b.cash))

    def test_a_bad_amount_does_not_block_another_dividend(self):
        b = held()
        b.state["last_mark"] = "2026-11-04"
        acts = {"AAA": {"splits": [], "dividends": self.GOOD["AAA"]["dividends"] + [{"date": "2026-11-06", "amount": float("nan")}]}}
        b.apply_corporate_actions(acts, "2026-11-06", closes=self.CLOSES)
        self.assertAlmostEqual(storable(b).cash, 6000 + 40 * 2.0 * 0.75)
        self.assertEqual(b.positions["AAA"]["ca_divs"], ["2026-11-05"])


class MarkAccrual(unittest.TestCase):
    """Backlog 93: the yield of a bar no run marked is accrued by the next mark."""
    Y, DAYS = 0.035, 252

    def cash_after(self, *args):
        b = PaperBroker(10000)
        b.mark({}, "2026-12-04", self.Y, self.DAYS, *args)
        return b.cash

    def test_a_gap_of_three_bars_accrues_three_periods(self):
        self.assertEqual(self.cash_after(3), 10000 * (1 + self.Y) ** (3 / self.DAYS))
        self.assertGreater(self.cash_after(3), self.cash_after(1))

    def test_the_default_is_one_period_exactly_as_before(self):
        legacy = 10000.0
        legacy *= (1 + self.Y) ** (1 / self.DAYS)  # the old line: the backtest marks every bar and must not move
        self.assertEqual(self.cash_after(), legacy)
        self.assertEqual(self.cash_after(1), legacy)

    def test_zero_periods_accrue_nothing(self):
        self.assertEqual(self.cash_after(0), 10000.0)

    def test_the_cycle_counts_the_panel_bars_since_the_last_mark(self):
        nyse = pd.DatetimeIndex(["2026-11-30", "2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04"])  # cut at the decision bar
        self.assertEqual(cycle._bars_since_mark(nyse, "2026-12-01"), 3)  # the outage: 12-02, 12-03 and 12-04
        self.assertEqual(cycle._bars_since_mark(nyse, "2026-12-03"), 1)
        self.assertEqual(cycle._bars_since_mark(nyse, "2026-12-04"), 0)  # a repeat mark of the same bar
        self.assertEqual(cycle._bars_since_mark(nyse, None), 0)  # the first mark
        self.assertEqual(cycle._bars_since_mark(nyse[:3], "2026-12-01"), 1)  # no bar after the decision bar counts
        utc = pd.date_range("2026-11-30", "2026-12-06")  # crypto: every UTC day is a bar, the weekend too
        self.assertEqual(cycle._bars_since_mark(utc, "2026-12-01"), 5)
        self.assertEqual(cycle._bars_since_mark(nyse, "2026-11-27"), 5)  # the Friday before: a weekend is no bar

    def test_both_books_are_marked_with_the_bar_count(self):
        src = inspect.getsource(cycle._decide)
        for book in ("m", "shadow"):
            self.assertIn(f'{book}.mark(px, ds, y, periods_per_year(cfg), _bars_since_mark(close.index, {book}.state.get("last_mark")))', src)


if __name__ == "__main__":
    unittest.main()
