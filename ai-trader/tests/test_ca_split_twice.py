"""Backlog 95(c) and 95(e): a split reaches a position exactly once.

(c) ca_splits is keyed by ex-date, so a feed that moves an applied split to another ex-date made the moved listing
look new and split the position a second time: 40 shares at 100, 4:1, became 640 instead of 160 (invented shares
and money). The old date mark did the same when the move showed on the next run.
(e) A pending order that fills after an outage at an open dated before a split's ex-date, in a run whose feed
already lists the split, buys at the feed's adjusted open: its shares are post-split shares already. The next run
split them again (153 shares became 612 in the probe)."""

import copy
import json
import math
import tempfile
import unittest
from pathlib import Path

from aitrader import cycle
from aitrader.broker import PaperBroker
from golden_util import FIRST_BAR, frozen_env, load_panel
from test_ca_late_split import ADJ, EX, NONE_YET, SPLIT, ex_date_run_without_listing, held, storable
from test_core import cfg_for


def listing(*splits):
    """The feed's listing of AAA: (ex-date, ratio) pairs, no dividends."""
    return {"AAA": {"splits": [{"date": d, "ratio": r} for d, r in splits], "dividends": []}}


MOVED = listing(("2026-11-10", 4.0))  # the 4:1 of 2026-11-09, one day later
LATER = "2026-12-14"  # five weeks after EX


def applied_on_time():
    """40 shares at 100, the 4:1 of EX applied on time (160 at 25), then the ex-date decision marks 26."""
    b = held()
    assert b.apply_corporate_actions(SPLIT, EX, closes=ADJ) == ["split AAA 4:1 on 2026-11-09"]
    b.mark({"AAA": 26.0}, EX)
    return b


def finite(b):
    """No NaN or inf anywhere money or a stop is computed, and the state file can hold it."""
    storable(b)
    assert math.isfinite(b.cash), b.cash
    for p in b.positions.values():
        for k in ("qty", "avg_cost", "peak_close", "last_price"):
            assert math.isfinite(p[k]), (k, p[k])
    return b


class MovedSplit(unittest.TestCase):
    """95(c): the same split listed again at another ex-date is the same event, never a second split."""

    def assert_160(self, b, last_price=26.0):
        p = finite(b).positions["AAA"]
        self.assertEqual((p["qty"], p["avg_cost"], p["peak_close"], p["last_price"]), (160, 25.0, 30.0, last_price))
        self.assertEqual(b.cash, 6000.0)

    def test_moved_one_day_after_an_on_time_split(self):
        b = applied_on_time()
        notes = b.apply_corporate_actions(MOVED, "2026-11-10", closes=ADJ)
        self.assert_160(b)  # the old code: 640 shares
        self.assertEqual(len(notes), 1)
        self.assertIn("2026-11-10", notes[0])
        self.assertIn("not applied", notes[0])
        once = copy.deepcopy(b.state)
        for upto in ("2026-11-10", "2026-11-11", "2026-11-18"):  # recorded: the moved listing is quiet from now on
            self.assertEqual(b.apply_corporate_actions(MOVED, upto, closes=ADJ), [])
        once["positions"]["AAA"]["ca_applied_through"] = "2026-11-18"
        self.assertEqual(b.state, once)

    def test_moved_by_some_days_either_way(self):
        for moved in ("2026-11-06", "2026-11-10", "2026-11-12", "2026-11-16"):
            b = applied_on_time()
            b.apply_corporate_actions(listing((moved, 4.0)), "2026-11-16", closes=ADJ)
            self.assertEqual(finite(b).positions["AAA"]["qty"], 160, moved)
            self.assertEqual(b.cash, 6000.0, moved)

    def test_moved_after_a_late_split(self):
        b = held()
        ex_date_run_without_listing(b)
        b.apply_corporate_actions(SPLIT, "2026-11-10", closes=ADJ)
        b.mark({"AAA": 27.0}, "2026-11-10")
        b.apply_corporate_actions(MOVED, "2026-11-11", closes=ADJ)
        self.assert_160(b, last_price=27.0)  # the old code: 640 shares

    def test_listed_at_both_dates(self):
        both = listing((EX, 4.0), ("2026-11-10", 4.0))
        first_sight = held()
        first_sight.apply_corporate_actions(both, "2026-11-10", closes=ADJ)  # the old code: 640 shares
        self.assert_160(first_sight, last_price=25.0)
        after = applied_on_time()
        after.apply_corporate_actions(both, "2026-11-10", closes=ADJ)
        self.assert_160(after)

    def test_a_moved_reverse_split(self):
        rev, rev_moved = listing((EX, 0.1)), listing(("2026-11-10", 0.1))
        b = held(px=10.0, peak=12.0)  # 400 shares at 10
        b.apply_corporate_actions(rev, EX)
        b.mark({"AAA": 101.0}, EX)
        b.apply_corporate_actions(rev_moved, "2026-11-10")
        p = finite(b).positions["AAA"]
        self.assertEqual(p["qty"], 40)  # the old code: 4
        self.assertAlmostEqual(p["avg_cost"], 100.0)
        self.assertEqual(b.cash, 6000.0)


class SecondSplit(unittest.TestCase):
    """Guards: what the same-event rule must leave alone."""

    def test_a_genuine_second_split_of_the_same_ratio_weeks_later(self):
        twice = listing((EX, 4.0), (LATER, 4.0))
        b = applied_on_time()
        b.mark({"AAA": 30.0}, "2026-12-11")
        self.assertEqual(b.apply_corporate_actions(twice, LATER), ["split AAA 4:1 on 2026-12-14"])
        p = finite(b).positions["AAA"]
        self.assertEqual((p["qty"], p["avg_cost"], p["last_price"]), (640, 6.25, 7.5))
        self.assertEqual(b.apply_corporate_actions(twice, "2026-12-15"), [])
        self.assertEqual(p["qty"], 640)

    def test_both_listed_for_the_first_time_in_one_call(self):
        b = held()
        self.assertEqual(len(b.apply_corporate_actions(listing((EX, 4.0), (LATER, 4.0)), LATER)), 2)
        self.assertEqual(finite(b).positions["AAA"]["qty"], 640)

    def test_a_genuine_second_split_after_the_first_was_moved(self):
        b = applied_on_time()
        b.apply_corporate_actions(MOVED, "2026-11-10")
        b.mark({"AAA": 30.0}, "2026-12-11")
        b.apply_corporate_actions(listing(("2026-11-10", 4.0), (LATER, 4.0)), LATER)
        self.assertEqual(finite(b).positions["AAA"]["qty"], 640)

    def test_a_different_ratio_a_day_later_is_another_split(self):
        b = applied_on_time()
        b.apply_corporate_actions(listing((EX, 4.0), ("2026-11-10", 2.0)), "2026-11-10")
        self.assertEqual(finite(b).positions["AAA"]["qty"], 320)

    def test_on_time_and_late_splits_are_unchanged(self):
        on_time = held()
        self.assertEqual(on_time.apply_corporate_actions(SPLIT, EX, closes=ADJ), ["split AAA 4:1 on 2026-11-09"])
        late = held()
        ex_date_run_without_listing(late)
        self.assertEqual(late.apply_corporate_actions(SPLIT, "2026-11-10", closes=ADJ),
                         ["split AAA 4:1 on 2026-11-09 (listed late)"])
        for b, last in ((on_time, 25.0), (late, 26.0)):
            p = finite(b).positions["AAA"]
            self.assertEqual((p["qty"], p["avg_cost"], p["peak_close"], p["last_price"]), (160, 25.0, 30.0, last))
            self.assertEqual(b.cash, 6000.0)
            self.assertEqual(b.apply_corporate_actions(SPLIT, "2026-11-11", closes=ADJ), [])
            self.assertEqual(p["qty"], 160)


OUTAGE_FILL = "2026-11-05"  # the open the pending order of 2026-11-04 fills at: before EX


def outage_fill(feed, px):
    """The order decided on 11-04 waits through an outage; the run of 11-12 applies `feed` (nothing is held yet),
    then fills the order at the 11-05 open `px` and marks 27."""
    b = PaperBroker(10000, slippage_bps=0)
    b.state["last_mark"] = "2026-11-04"
    assert b.apply_corporate_actions(feed, "2026-11-12", closes=ADJ) == []
    b.rebalance({"AAA": 0.4}, {"AAA": px}, OUTAGE_FILL, band=0.0, min_trade_value=0)
    b.mark({"AAA": 27.0}, "2026-11-12")
    return b


class OutageFill(unittest.TestCase):
    """95(e): a position born in a run that lists the split holds post-split shares already."""

    def test_a_fill_before_the_ex_date_in_a_run_that_lists_the_split(self):
        b = outage_fill(SPLIT, 26.0)  # the feed's adjusted open: 104 / 4
        p = b.positions["AAA"]
        self.assertEqual(p["qty"], 153)
        for upto in ("2026-11-13", "2026-11-16"):
            self.assertEqual(b.apply_corporate_actions(SPLIT, upto, closes=ADJ), [])
            self.assertEqual((p["qty"], p["avg_cost"]), (153, 26.0))  # the old code: 612
        self.assertEqual(finite(b).cash, 10000 - 153 * 26.0)

    def test_a_split_listed_only_after_the_fill_is_applied_once(self):
        b = outage_fill(NONE_YET, 104.0)  # the feed had no split yet: a raw open, pre-split shares
        self.assertEqual(b.positions["AAA"]["qty"], 38)
        self.assertEqual(b.apply_corporate_actions(SPLIT, "2026-11-13"), ["split AAA 4:1 on 2026-11-09 (listed late)"])
        self.assertEqual(b.apply_corporate_actions(SPLIT, "2026-11-16"), [])
        p = finite(b).positions["AAA"]
        self.assertEqual((p["qty"], p["avg_cost"]), (152, 26.0))

    def test_a_fill_on_the_ex_date_is_never_split(self):
        b = PaperBroker(10000, slippage_bps=0)
        b.apply_corporate_actions(SPLIT, "2026-11-12")
        b.rebalance({"AAA": 0.4}, {"AAA": 26.0}, EX, band=0.0, min_trade_value=0)
        b.mark({"AAA": 27.0}, "2026-11-12")
        self.assertEqual(b.apply_corporate_actions(SPLIT, "2026-11-13"), [])
        self.assertEqual(finite(b).positions["AAA"]["qty"], 153)

    def test_a_born_position_whose_split_the_feed_then_moves(self):
        b = outage_fill(SPLIT, 26.0)
        b.apply_corporate_actions(MOVED, "2026-11-13", closes=ADJ)
        self.assertEqual(finite(b).positions["AAA"]["qty"], 153)  # 95(c) and (e) together: never 612

    def test_the_cycle_gives_the_fill_the_listing_of_the_names_it_buys(self):
        # run_cycle fetched the corporate actions of held names only, so a name the pending order buys never saw
        # the listing at its birth: decide, an outage of two bars, then the run that fills at the first open
        full = load_panel()
        cfg = cfg_for(full)
        cfg["risk"]["min_score"] = -1.0  # something trades on synthetic data
        idx = full["close"].index
        fill_day, ex, nxt = (str(idx[FIRST_BAR + i].date()) for i in (0, 1, 3))
        split = {"splits": [{"date": ex, "ratio": 4.0}], "dividends": []}

        def run(n):
            cycle.load_market = lambda c, rng="10y", age=0.1: {k: v.iloc[:n] for k, v in full.items()}
            cycle.run_cycle()

        with tempfile.TemporaryDirectory() as tmp, frozen_env(tmp, None):
            cycle.load_config = lambda: cfg
            run(FIRST_BAR)  # the decision; its order waits for the next open
            cycle.corporate_actions = lambda sym: split  # by the run after the outage the feed lists a split in every name
            run(FIRST_BAR + 3)  # fills at the open of FIRST_BAR, dated before the ex-date of FIRST_BAR + 1
            books = {f: json.loads(Path(tmp, f).read_text()) for f in ("portfolio.json", "shadow_portfolio.json")}
        for name, state in books.items():
            born = {s: p["qty"] for s, p in state["positions"].items() if p["entry_date"] == fill_day}
            self.assertTrue(born, name)
            b = PaperBroker(10000, state=state)  # the next run
            self.assertEqual(b.apply_corporate_actions({s: split for s in born}, nxt), [], name)
            self.assertEqual({s: finite(b).positions[s]["qty"] for s in born}, born, name)


if __name__ == "__main__":
    unittest.main()
