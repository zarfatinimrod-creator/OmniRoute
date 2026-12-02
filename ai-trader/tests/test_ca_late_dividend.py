"""Backlog 89: a dividend the feed lists only AFTER its ex-date must still be applied, exactly once.

The feed (Yahoo chart events) adds a dividend, and back-adjusts its closes, hours or days after the ex-date open
run. The old code kept one date mark per position (ca_applied_through) and moved it forward on every run, so a
dividend that was not listed yet on the first run with upto >= ex-date was skipped for good: no cash, and no
peak_close scaling. JNJ, 2026-11-24, $1.34: the peak stayed 285.75, and on 2026-12-01 the stop
285.75 - 3 x 6.189 = 267.18 fired above the close 265.81; the adjusted peak 284.33 gives 265.76 and no stop."""

import copy
import math
import unittest

from aitrader.broker import PaperBroker

ATR, MULT, CLOSE_1201 = 6.189, 3, 265.81
EX, DIV, F = "2026-11-24", 1.34, 268.71 / 270.05  # the feed's factor: adjusted / raw close of the bar before the ex-date
NONE_YET = {"JNJ": {"splits": [], "dividends": []}}
LISTED = {"JNJ": {"splits": [], "dividends": [{"date": EX, "amount": DIV}]}}
RAW = {"JNJ": {"2026-11-09": 278.0, "2026-11-20": 285.75, "2026-11-23": 270.05, "2026-11-24": 269.0}}
# the same bars once the feed has adjusted: every close before the ex-date times F, later closes unchanged
ADJ = {"JNJ": {"2026-11-09": 278.0 * F, "2026-11-20": 285.75 * F, "2026-11-23": 268.71, "2026-11-24": 269.0,
               "2026-11-30": 270.96, "2026-12-01": CLOSE_1201}}


def jnj(peak=285.75, sym="JNJ", px=278.0):
    b = PaperBroker(10000, slippage_bps=0)
    b.rebalance({sym: 0.39}, {sym: px}, "2026-11-09", band=0.0, min_trade_value=0)
    b.positions[sym]["peak_close"] = peak
    return b


def late(b, closes=ADJ, upto="2026-12-01", marked="2026-11-30"):
    """The ex-date open run sees no dividend yet; a later run sees it listed and the closes adjusted."""
    b.state["last_mark"] = "2026-11-23"
    assert b.apply_corporate_actions(NONE_YET, EX, closes=RAW) == []
    b.state["last_mark"] = marked
    return b.apply_corporate_actions(LISTED, upto, closes=closes)


def stopped(b):
    return CLOSE_1201 < b.positions["JNJ"]["peak_close"] - MULT * ATR  # strategy.build_targets, the stop line


class LateDividend(unittest.TestCase):
    def test_late_listed_dividend_is_applied_once(self):
        b = jnj()
        qty, cash0 = b.positions["JNJ"]["qty"], b.cash
        self.assertTrue(stopped(b))  # the defect: 285.75 - 18.57 = 267.18 > 265.81
        notes = late(b)
        self.assertAlmostEqual(b.cash - cash0, qty * DIV * 0.75)
        self.assertAlmostEqual(b.positions["JNJ"]["peak_close"], 284.33, delta=0.01)
        self.assertFalse(stopped(b))
        self.assertEqual(len(notes), 1)
        self.assertIn("dividend JNJ 1.34/sh", notes[0])
        once = copy.deepcopy(b.state)
        for upto in ("2026-12-01", "2026-12-02", "2026-12-09"):
            self.assertEqual(b.apply_corporate_actions(LISTED, upto, closes=ADJ), [])
        once["positions"]["JNJ"]["ca_applied_through"] = "2026-12-09"
        self.assertEqual(b.state, once)

    def test_on_time_dividend_is_still_applied_once(self):
        b = jnj()
        qty, cash0 = b.positions["JNJ"]["qty"], b.cash
        b.state["last_mark"] = "2026-11-23"
        self.assertEqual(len(b.apply_corporate_actions(LISTED, EX, closes=ADJ)), 1)
        self.assertEqual(b.apply_corporate_actions(LISTED, "2026-12-01", closes=ADJ), [])
        self.assertAlmostEqual(b.cash - cash0, qty * DIV * 0.75)
        self.assertAlmostEqual(b.positions["JNJ"]["peak_close"], 285.75 * F)

    def test_peak_set_by_a_close_after_the_ex_date_is_kept(self):
        # the peak was raised by a raw close after the ex-date; adjustment does not move such a close
        closes = {"JNJ": dict(ADJ["JNJ"], **{"2026-11-27": 286.4})}
        b = jnj()
        cash0 = b.cash
        b.state["last_mark"] = "2026-11-23"
        b.apply_corporate_actions(NONE_YET, EX, closes=RAW)
        b.positions["JNJ"]["peak_close"] = 286.4  # mark() on 11-27
        b.state["last_mark"] = "2026-11-30"
        b.apply_corporate_actions(LISTED, "2026-12-01", closes=closes)
        self.assertEqual(b.positions["JNJ"]["peak_close"], 286.4)
        self.assertGreater(b.cash, cash0)

    def test_todays_unfinished_bar_never_sets_the_peak(self):
        # upto is the bar being traded: its "close" is a live price, and no decision has marked it yet
        closes = {"JNJ": dict(ADJ["JNJ"], **{"2026-12-01": 285.0})}
        b = jnj()
        late(b, closes)
        self.assertAlmostEqual(b.positions["JNJ"]["peak_close"], 285.75 * F)

    def test_a_late_application_never_raises_the_peak(self):
        closes = {"JNJ": dict(ADJ["JNJ"], **{"2026-11-30": 300.0})}  # a close the decisions never saw (revised)
        b = jnj()
        late(b, closes)
        self.assertEqual(b.positions["JNJ"]["peak_close"], 285.75)

    def test_bad_closes_never_make_the_peak_non_finite(self):
        for bad in (float("nan"), float("inf"), None, "x"):
            b = jnj()
            late(b, {"JNJ": dict(ADJ["JNJ"], **{"2026-11-30": bad})})
            self.assertAlmostEqual(b.positions["JNJ"]["peak_close"], 285.75 * F)
            self.assertTrue(math.isfinite(b.positions["JNJ"]["peak_close"]))

    def test_cash_is_for_the_shares_held_before_the_ex_date(self):
        b = jnj()
        qty, cash0 = b.positions["JNJ"]["qty"], b.cash
        b.state["last_mark"] = "2026-11-23"
        b.apply_corporate_actions(NONE_YET, EX, closes=RAW)
        b.positions["JNJ"]["qty"] = qty + 9  # bought at the ex-date open, after the corporate-action step
        b.state["last_mark"] = "2026-11-30"
        b.apply_corporate_actions(LISTED, "2026-12-01", closes=ADJ)
        self.assertAlmostEqual(b.cash - cash0, qty * DIV * 0.75)

    def test_no_dividend_for_shares_bought_on_the_ex_date(self):
        b = PaperBroker(10000, slippage_bps=0)
        b.rebalance({"JNJ": 0.39}, {"JNJ": 269.0}, EX, band=0.0, min_trade_value=0)
        cash0, peak = b.cash, b.positions["JNJ"]["peak_close"]
        self.assertEqual(b.apply_corporate_actions(LISTED, "2026-12-01", closes=ADJ, opens={"JNJ": {EX: 269.0}}), [])
        self.assertEqual((b.cash, b.positions["JNJ"]["peak_close"]), (cash0, peak))

    def test_an_older_late_dividend_under_a_newer_applied_one(self):
        # 12-01 ($1.00) is applied on time; 11-24 is listed only afterwards. The feed's close before 11-24 carries
        # both factors, so the newer one is divided out even though it is not applied again.
        f2 = 269.96 / 270.96
        both = {"JNJ": {"splits": [], "dividends": [{"date": EX, "amount": DIV}, {"date": "2026-12-01", "amount": 1.0}]}}
        only_new = {"JNJ": {"splits": [], "dividends": [{"date": "2026-12-01", "amount": 1.0}]}}
        closes = {"JNJ": {"2026-11-20": 285.75 * F * f2, "2026-11-23": 268.71 * f2, "2026-11-24": 269.0 * f2,
                          "2026-11-30": 269.96, "2026-12-01": 265.0}}
        b = jnj()
        qty, cash0 = b.positions["JNJ"]["qty"], b.cash
        b.state["last_mark"] = "2026-11-30"
        self.assertEqual(len(b.apply_corporate_actions(only_new, "2026-12-01", closes=closes)), 1)
        self.assertAlmostEqual(b.positions["JNJ"]["peak_close"], 285.75 * f2)
        self.assertEqual(len(b.apply_corporate_actions(both, "2026-12-02", closes=closes)), 1)
        self.assertAlmostEqual(b.positions["JNJ"]["peak_close"], 285.75 * F * f2, places=6)
        self.assertAlmostEqual(b.cash - cash0, qty * (DIV + 1.0) * 0.75)
        self.assertEqual(b.apply_corporate_actions(both, "2026-12-03", closes=closes), [])

    def test_split_still_applies_once_and_scales_the_entitlement(self):
        acts = {"JNJ": {"splits": [{"date": "2026-11-25", "ratio": 2}], "dividends": []}}
        b = jnj()
        qty = b.positions["JNJ"]["qty"]
        b.state["last_mark"] = "2026-11-23"
        b.apply_corporate_actions(NONE_YET, EX, closes=RAW)
        self.assertEqual(b.apply_corporate_actions(acts, "2026-11-25"), ["split JNJ 2:1 on 2026-11-25"])
        self.assertEqual(b.apply_corporate_actions(acts, "2026-11-27"), [])
        p = b.positions["JNJ"]
        self.assertEqual((p["qty"], p["peak_close"]), (2 * qty, 285.75 / 2))
        cash0 = b.cash  # the feed restates an older dividend per post-split share: 0.67 x twice the shares
        late_div = {"JNJ": {"splits": acts["JNJ"]["splits"], "dividends": [{"date": EX, "amount": DIV / 2}]}}
        b.apply_corporate_actions(late_div, "2026-12-01")
        self.assertAlmostEqual(b.cash - cash0, qty * DIV * 0.75)


class Migration(unittest.TestCase):
    """Positions saved before the fix have only the date mark. Nothing says which of their dividends were paid."""
    KO = {"KO": {"splits": [], "dividends": [{"date": "2026-12-01", "amount": 0.53}]}}
    KF = 95.41 / 95.94
    CLOSES = {"KO": {"2026-11-09": 97.0 * KF, "2026-11-18": 99.48 * KF, "2026-11-30": 95.41, "2026-12-01": 93.98,
                     "2026-12-02": 95.02}}
    OPENS = {"KO": {"2026-11-09": 96.5 * KF}}

    def ko(self, peak):
        b = jnj(peak, "KO", 96.5)
        b.positions["KO"]["ca_applied_through"] = "2026-12-02"  # the old code already walked past the ex-date
        b.state["last_mark"] = "2026-12-01"
        return b

    def test_no_second_cash_but_the_unscaled_peak_is_repaired(self):
        b = self.ko(99.48)
        cash0 = b.cash
        notes = b.apply_corporate_actions(self.KO, "2026-12-02", closes=self.CLOSES, opens=self.OPENS)
        self.assertEqual(b.cash, cash0)
        self.assertAlmostEqual(b.positions["KO"]["peak_close"], 98.93, delta=0.005)
        self.assertEqual(len(notes), 1)
        self.assertIn("peak_close 99.48 -> 98.93", notes[0])
        once = copy.deepcopy(b.state)
        self.assertEqual(b.apply_corporate_actions(self.KO, "2026-12-02", closes=self.CLOSES, opens=self.OPENS), [])
        self.assertEqual(b.state, once)

    def test_a_peak_already_in_the_feed_basis_is_not_touched(self):
        for peak in (99.48 * self.KF, 98.9304, 93.0):  # scaled at the time, corrected by hand, below the feed's max
            b = self.ko(peak)
            cash0 = b.cash
            self.assertEqual(b.apply_corporate_actions(self.KO, "2026-12-02", closes=self.CLOSES, opens=self.OPENS), [])
            self.assertLessEqual(b.positions["KO"]["peak_close"], peak)
            self.assertAlmostEqual(b.positions["KO"]["peak_close"], peak, delta=0.0002)
            self.assertEqual(b.cash, cash0)

    def test_repair_needs_the_entry_bar_and_never_goes_non_finite(self):
        for closes, opens in ((self.CLOSES, None), (self.CLOSES, {"KO": {}}), (self.CLOSES, {"KO": {"2026-11-09": float("nan")}}),
                              (None, self.OPENS), ({"KO": {"2026-11-30": 95.41}}, self.OPENS)):
            b = self.ko(99.48)
            b.apply_corporate_actions(self.KO, "2026-12-02", closes=closes, opens=opens)
            self.assertEqual(b.positions["KO"]["peak_close"], 99.48)
            # and it is tried again once the bars are there
            b.apply_corporate_actions(self.KO, "2026-12-02", closes=self.CLOSES, opens=self.OPENS)
            self.assertAlmostEqual(b.positions["KO"]["peak_close"], 98.93, delta=0.005)
        b = self.ko(99.48)
        bad = {"KO": dict(self.CLOSES["KO"], **{"2026-11-20": float("nan"), "2026-11-23": float("inf")})}
        b.apply_corporate_actions(self.KO, "2026-12-02", closes=bad, opens=self.OPENS)
        self.assertAlmostEqual(b.positions["KO"]["peak_close"], 98.93, delta=0.005)

    def test_the_unfinished_bar_does_not_hold_the_repair_back(self):
        closes = {"KO": dict(self.CLOSES["KO"], **{"2026-12-02": 99.2})}  # a live price, not a marked close
        b = self.ko(99.48)
        b.apply_corporate_actions(self.KO, "2026-12-02", closes=closes, opens=self.OPENS)
        self.assertAlmostEqual(b.positions["KO"]["peak_close"], 98.93, delta=0.005)

    def test_an_old_dividend_listed_after_the_migration_repairs_the_peak_without_cash(self):
        raw = {"KO": {"2026-11-09": 97.0, "2026-11-18": 99.48, "2026-11-30": 95.94, "2026-12-01": 93.98}}
        b = self.ko(99.48)
        cash0 = b.cash
        none = {"KO": {"splits": [], "dividends": []}}
        self.assertEqual(b.apply_corporate_actions(none, "2026-12-02", closes=raw, opens={"KO": {"2026-11-09": 96.5}}), [])
        self.assertEqual(b.positions["KO"]["peak_close"], 99.48)
        self.assertEqual(len(b.apply_corporate_actions(self.KO, "2026-12-03", closes=self.CLOSES, opens=self.OPENS)), 1)
        self.assertAlmostEqual(b.positions["KO"]["peak_close"], 98.93, delta=0.005)
        self.assertEqual(b.cash, cash0)

    def test_a_dividend_after_the_old_mark_is_paid_in_full(self):
        nxt = {"KO": {"splits": [], "dividends": self.KO["KO"]["dividends"] + [{"date": "2026-12-03", "amount": 0.53}]}}
        b = self.ko(99.48 * self.KF)
        qty, cash0 = b.positions["KO"]["qty"], b.cash
        b.apply_corporate_actions(self.KO, "2026-12-03", closes=self.CLOSES, opens=self.OPENS)  # 12-03 not listed yet
        b.apply_corporate_actions(nxt, "2026-12-04", closes=self.CLOSES, opens=self.OPENS)
        self.assertAlmostEqual(b.cash - cash0, qty * 0.53 * 0.75)


if __name__ == "__main__":
    unittest.main()
