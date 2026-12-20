"""Backlog 95(c) and 95(e): a split reaches a position exactly once.

(c) ca_splits is keyed by ex-date, so a feed that moves an applied split to another ex-date made the moved listing
look new and split the position a second time: 40 shares at 100, 4:1, became 640 instead of 160 (invented shares
and money). The old date mark did the same when the move showed on the next run.
(e) A pending order that fills after an outage at an open dated before a split's ex-date, in a run whose feed
already lists the split, buys at the feed's adjusted open: its shares are post-split shares already. The next run
split them again (153 shares became 612 in the probe).

Where the closes decide (round 3: an anchor the position never applied), the tests give the closes that feed would
show: a feed that lists a split at a date adjusts every close before that date, so a moved listing leaves the real
split's drop in its closes at the real date, and a corrected early listing leaves none at the early date."""

import copy
import json
import math
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from aitrader import cycle
from aitrader.broker import PaperBroker
from golden_util import FIRST_BAR, frozen_env, load_panel
from test_ca_late_split import ADJ, EX, NONE_YET, RAW, SPLIT, ex_date_run_without_listing, held, storable
from test_core import cfg_for


def listing(*splits):
    """The feed's listing of AAA: (ex-date, ratio) pairs, no dividends."""
    return {"AAA": {"splits": [{"date": d, "ratio": r} for d, r in splits], "dividends": []}}


MOVED = listing(("2026-11-10", 4.0))  # the 4:1 of 2026-11-09, one day later
# the closes of that feed: every close before 11-10 divided by 4, the real post-split close of EX too, so the drop
# of the real split still shows at EX (26 -> 6.5)
MOVED_ADJ = {"AAA": {**{d: v / 4 for d, v in RAW["AAA"].items()}, EX: 6.5, "2026-11-10": 27.0}}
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


def bought_on_the_ex_date(feed=SPLIT):
    """Nothing held before EX; the ex-date run sees `feed`, buys 153 post-split shares at 26 and marks 26."""
    b = PaperBroker(10000, slippage_bps=0)
    b.state["last_mark"] = "2026-11-06"
    assert b.apply_corporate_actions(feed, EX, closes=ADJ) == []
    b.rebalance({"AAA": 0.4}, {"AAA": 26.0}, EX, band=0.0, min_trade_value=0)
    b.mark({"AAA": 26.0}, EX)
    return b


class MovedAfterAPostSplitEntry(unittest.TestCase):
    """95(c), round 2: a position that holds post-split shares from its entry (bought on or after the ex-date, also
    after an exit) is never split by a move of that split to a date after the entry. Round 1 kept the ratio only of
    the splits it applied, so nothing anchored the same-event rule for these (153 shares became 612)."""

    def assert_kept(self, b, qty=153, avg=26.0):
        p = finite(b).positions["AAA"]
        self.assertEqual((p["qty"], p["avg_cost"]), (qty, avg))

    def test_moved_after_an_entry_on_the_ex_date(self):
        b = bought_on_the_ex_date()
        self.assertEqual(b.apply_corporate_actions(SPLIT, "2026-11-10", closes=ADJ), [])
        b.mark({"AAA": 26.5}, "2026-11-10")
        notes = b.apply_corporate_actions(MOVED, "2026-11-11", closes=MOVED_ADJ)
        self.assert_kept(b)  # round 1 and the old code: 612
        self.assertEqual(b.cash, 10000 - 153 * 26.0)
        self.assertEqual(len(notes), 1)
        self.assertIn("not applied", notes[0])
        self.assertEqual(b.apply_corporate_actions(MOVED, "2026-11-12", closes=MOVED_ADJ), [])
        self.assert_kept(b)

    def test_moved_by_the_run_after_an_entry_on_the_ex_date(self):
        b = bought_on_the_ex_date()  # the next run's feed lists the split at 11-10 only: the fill's listing anchors it
        b.apply_corporate_actions(MOVED, "2026-11-10", closes=MOVED_ADJ)
        self.assert_kept(b)  # round 1 and the old code: 612

    def test_entry_after_the_ex_date_then_both_dates_listed(self):
        b = PaperBroker(10000, slippage_bps=0)  # bought by a run that had not fetched the listing of AAA
        b.rebalance({"AAA": 0.4}, {"AAA": 26.0}, "2026-11-11", band=0.0, min_trade_value=0)
        b.mark({"AAA": 26.0}, "2026-11-11")
        b.apply_corporate_actions(listing((EX, 4.0), ("2026-11-12", 4.0)), "2026-11-12")
        self.assert_kept(b)  # round 1 and the old code: 612

    def test_moved_after_an_exit_and_a_re_entry(self):
        b = applied_on_time()  # 160 at 25 from EX
        b.rebalance({}, {"AAA": 26.0}, "2026-11-10", band=0.0, min_trade_value=0)  # sold: 10,160 cash
        b.rebalance({"AAA": 0.4}, {"AAA": 26.0}, "2026-11-10", band=0.0, min_trade_value=0)  # bought back
        b.mark({"AAA": 26.0}, "2026-11-10")
        moved = {"AAA": {**MOVED_ADJ["AAA"], "2026-11-10": 6.5, "2026-11-11": 6.6, "2026-11-12": 26.8}}  # moved to 11-12
        b.apply_corporate_actions(listing(("2026-11-12", 4.0)), "2026-11-12", closes=moved)
        self.assert_kept(b, 156)  # round 1 and the old code: 624

    def test_a_genuine_second_split_after_a_post_split_entry(self):
        b = bought_on_the_ex_date()
        b.mark({"AAA": 30.0}, "2026-12-11")
        self.assertEqual(b.apply_corporate_actions(listing((EX, 4.0), (LATER, 4.0)), LATER), ["split AAA 4:1 on 2026-12-14"])
        self.assert_kept(b, 612, 6.5)


REAL = "2026-11-10"  # the real ex-date of a split the feed first lists a day early, at EX


def early_then_corrected(ratio, pre, post):
    """The run of EX sees the split listed a day early (dated EX, real ex-date REAL), so the feed's price of EX is the
    real pre-split price `pre` (the feed takes EX for a post-split bar): 0.4 of 10,000 buys at it and EX is marked.
    The run of REAL sees the listing corrected, with the corrected feed's closes: every close before REAL is in the
    post-split basis (pre / ratio), so nothing moves at EX. Returns the broker, that run's notes and its closes."""
    b = PaperBroker(10000, slippage_bps=0)
    b.state["last_mark"] = "2026-11-06"
    early = {"AAA": {"2026-11-05": pre / ratio, "2026-11-06": pre / ratio, EX: pre}}
    assert b.apply_corporate_actions(listing((EX, ratio)), EX, closes=early, opens=early) == []
    b.rebalance({"AAA": 0.4}, {"AAA": pre}, EX, band=0.0, min_trade_value=0)
    b.mark({"AAA": pre}, EX)
    fixed = {"AAA": {"2026-11-05": pre / ratio, "2026-11-06": pre / ratio, EX: pre / ratio, REAL: post}}
    return b, b.apply_corporate_actions(listing((REAL, ratio)), REAL, closes=fixed, opens=fixed), fixed


class EarlyListingCorrected(unittest.TestCase):
    """95(c), round 3: the mirror of a moved split. The feed lists a split too early, dated on or before a purchase
    made at the real pre-split price, then corrects it to the real, later ex-date: the shares bought are pre-split
    and the corrected split is applied to them once. Round 2 took the early listing for an anchor and skipped the
    correction as the same split moved: forward 4:1 kept 38 shares instead of 152 (a false 75% loss and a false
    stop), reverse 1:10 kept 400 instead of 40 (about $36,000 invented on a $10,000 book). Base and round 1 split
    once."""

    def test_forward_four_to_one(self):
        b, notes, fixed = early_then_corrected(4.0, 104.0, 27.0)
        p = finite(b).positions["AAA"]
        self.assertEqual((p["qty"], p["avg_cost"]), (152, 26.0))  # round 2: 38
        self.assertEqual(b.cash, 10000 - 38 * 104.0)
        self.assertEqual(notes, ["split AAA 4:1 on 2026-11-10"])
        b.mark({"AAA": 27.0}, REAL)
        self.assertEqual(b.apply_corporate_actions(listing((REAL, 4.0)), "2026-11-11", closes=fixed), [])
        self.assertEqual(p["qty"], 152)

    def test_reverse_one_to_ten(self):
        b, notes, fixed = early_then_corrected(0.1, 10.0, 101.0)
        p = finite(b).positions["AAA"]
        self.assertEqual(p["qty"], 40)  # round 2: 400
        self.assertAlmostEqual(p["avg_cost"], 100.0)
        self.assertEqual(b.cash, 6000.0)
        self.assertEqual(notes, ["split AAA 0.1:1 on 2026-11-10"])
        b.mark({"AAA": 101.0}, REAL)
        self.assertEqual(b.apply_corporate_actions(listing((REAL, 0.1)), "2026-11-11", closes=fixed), [])
        self.assertEqual(p["qty"], 40)


def early_then_both_listed(ratio, pre, post):
    """As early_then_corrected, but the run of REAL adds the real ex-date and keeps the early one. The feed divides
    every close before a listed date by its ratio: the closes before EX twice, the close of EX (pre-split) once, and
    REAL's post-split close not at all. Returns the broker, that run's notes and its closes."""
    b = PaperBroker(10000, slippage_bps=0)
    b.state["last_mark"] = "2026-11-06"
    early = {"AAA": {"2026-11-05": pre / ratio, "2026-11-06": pre / ratio, EX: pre}}
    assert b.apply_corporate_actions(listing((EX, ratio)), EX, closes=early, opens=early) == []
    b.rebalance({"AAA": 0.4}, {"AAA": pre}, EX, band=0.0, min_trade_value=0)
    b.mark({"AAA": pre}, EX)
    both = {"AAA": {"2026-11-05": pre / ratio ** 2, "2026-11-06": pre / ratio ** 2, EX: pre / ratio, REAL: post}}
    feed = listing((EX, ratio), (REAL, ratio))
    return b, b.apply_corporate_actions(feed, REAL, closes=both, opens=both), both


class EarlyListingKept(unittest.TestCase):
    """95(c), round 4: the feed lists a split too early, a purchase is made at the real pre-split price, and the feed
    then ADDS the real ex-date and keeps the early one. Round 3 took the early date for an anchor that the feed still
    lists and skipped the real date as a duplicate of it, with no look at the closes: forward 4:1 kept 38 shares
    instead of 152 (a false 75% loss and a false stop), reverse 1:10 kept 400 instead of 40 ($36,360 invented on a
    $10,000 book). Base and round 1 split once. The closes tell it from a genuine duplicate (DuplicateKept below):
    the early date over-adjusts them (the close before EX is divided twice, EX's own once), where a real split at a
    listed date leaves no move once its listing is taken back out."""

    def test_forward_four_to_one(self):
        b, notes, both = early_then_both_listed(4.0, 104.0, 27.0)
        p = finite(b).positions["AAA"]
        self.assertEqual((p["qty"], p["avg_cost"]), (152, 26.0))  # round 3: 38
        self.assertEqual(b.cash, 10000 - 38 * 104.0)
        self.assertEqual(notes, ["split AAA 4:1 on 2026-11-10"])
        b.mark({"AAA": 27.0}, REAL)
        self.assertEqual(b.apply_corporate_actions(listing((EX, 4.0), (REAL, 4.0)), "2026-11-11", closes=both), [])
        self.assertEqual(p["qty"], 152)

    def test_reverse_one_to_ten(self):
        b, notes, both = early_then_both_listed(0.1, 10.0, 101.0)
        p = finite(b).positions["AAA"]
        self.assertEqual(p["qty"], 40)  # round 3: 400
        self.assertAlmostEqual(p["avg_cost"], 100.0)
        self.assertEqual(b.cash, 6000.0)
        self.assertEqual(notes, ["split AAA 0.1:1 on 2026-11-10"])
        b.mark({"AAA": 101.0}, REAL)
        self.assertEqual(b.apply_corporate_actions(listing((EX, 0.1), (REAL, 0.1)), "2026-11-11", closes=both), [])
        self.assertEqual(p["qty"], 40)


class DuplicateKept(unittest.TestCase):
    """Guards for EarlyListingKept: a genuine split at the anchor's date that the feed lists a second time is still
    the same split, with the closes that feed would show and with none."""

    def test_a_duplicate_after_an_entry_on_the_ex_date(self):
        b = bought_on_the_ex_date()  # 153 post-split shares at 26; the real 4:1 is at EX
        dup = {"AAA": {**{d: v / 16 for d, v in RAW["AAA"].items()}, EX: 26.0 / 4, "2026-11-10": 27.0}}
        notes = b.apply_corporate_actions(listing((EX, 4.0), ("2026-11-10", 4.0)), "2026-11-10", closes=dup)
        p = finite(b).positions["AAA"]
        self.assertEqual((p["qty"], p["avg_cost"]), (153, 26.0))  # base: 612
        self.assertEqual(len(notes), 1)
        self.assertIn("not applied", notes[0])

    def test_a_duplicate_with_no_closes(self):
        b = bought_on_the_ex_date()
        b.apply_corporate_actions(listing((EX, 4.0), ("2026-11-10", 4.0)), "2026-11-10")
        self.assertEqual(finite(b).positions["AAA"]["qty"], 153)  # the round-2 skip: no closes, no evidence

    def test_another_split_listed_at_the_anchors_date(self):
        # truth fuzz seed 23 #1408, the shape of it: a real 2:1 at EX, bought on EX in the post-split basis, then the
        # feed moves the 2:1 to 11-10 and lists a 10:1 at EX. The anchor's date is still listed, but by the other
        # split: its own ratio must come back out of the closes, not the anchor's (the round-3 fix as proposed split
        # the 153 post-split shares again: 306)
        b = PaperBroker(10000, slippage_bps=0)
        b.state["last_mark"] = "2026-11-06"
        two = {"AAA": {"2026-11-05": 26.0, "2026-11-06": 26.0, EX: 26.0}}  # 52 / 2 before EX
        b.apply_corporate_actions(listing((EX, 2.0)), EX, closes=two, opens=two)
        b.rebalance({"AAA": 0.4}, {"AAA": 26.0}, EX, band=0.0, min_trade_value=0)
        b.mark({"AAA": 26.0}, EX)
        later = {"AAA": {"2026-11-05": 52.0 / 20, "2026-11-06": 52.0 / 20, EX: 26.0 / 2, "2026-11-10": 27.0}}
        b.apply_corporate_actions(listing((EX, 10.0), ("2026-11-10", 2.0)), "2026-11-10", closes=later)
        self.assertEqual(finite(b).positions["AAA"]["qty"], 153)

    def test_closes_after_upto_never_decide(self):
        # hard rule 7: the split code reads the closes up to upto only. A caller that passes a longer series (here a
        # bar after upto, and none from EX through upto) gets the state it gets with the series cut at upto
        def run(extra):
            b = PaperBroker(10000, slippage_bps=0)
            b.state["last_mark"] = "2026-11-06"
            early = {"AAA": {"2026-11-05": 26.0, "2026-11-06": 26.0, EX: 104.0}}
            b.apply_corporate_actions(listing((EX, 4.0)), EX, closes=early, opens=early)
            b.rebalance({"AAA": 0.4}, {"AAA": 104.0}, EX, band=0.0, min_trade_value=0)
            b.mark({"AAA": 104.0}, EX)
            cut = {"AAA": {"2026-11-05": 26.0, "2026-11-06": 26.0, **extra}}
            b.apply_corporate_actions(listing((REAL, 4.0)), REAL, closes=cut)
            return b.state

        self.assertEqual(run({"2026-11-11": 27.0}), run({}))


def two_listed_early(first, second, pre, mid, post):
    """Round 6, the shape of truth fuzz seed 73 #1916: a real split `first` at 11-09 and a real split `second` of
    another ratio at 11-14. Runs 11-06 to 11-10 list `first` early, at 11-06; the run of 11-11 also lists `second`
    early, at 11-09; from the run of 11-12 both are listed at their real dates. Each run's closes and opens are the
    real prices (pre before 11-09, mid to 11-13, post from 11-14) divided by the ratio of every split that run lists
    after the bar. 0.5 of 10,000 buys on 11-09 at the real price mid. Returns the broker and the notes of each run
    that had any."""
    days = [f"2026-11-{i:02d}" for i in range(2, 18)]
    real = {d: pre if d < "2026-11-09" else mid if d < "2026-11-14" else post for d in days}

    def listed(run):
        if run < "2026-11-11":
            return [("2026-11-06", first)]
        if run < "2026-11-12":
            return [("2026-11-09", second), ("2026-11-06", first)]
        return [("2026-11-14", second), ("2026-11-09", first)]

    b, notes = PaperBroker(10000, slippage_bps=0), {}
    for run in days[days.index("2026-11-06"):]:
        prices = {"AAA": {d: real[d] / math.prod(r for x, r in listed(run) if d < x <= run) for d in days if d <= run}}
        notes[run] = b.apply_corporate_actions(listing(*listed(run)), run, closes=prices, opens=prices)
        if run == "2026-11-09":
            b.rebalance({"AAA": 0.5}, {"AAA": prices["AAA"][run]}, run, band=0.0, min_trade_value=0)
        b.mark({"AAA": prices["AAA"][run]}, run)
    return b, {d: n for d, n in notes.items() if n}


class OtherRatioAtAStaleAnchor(unittest.TestCase):
    """95(c), round 6: an early listing of `second` at 11-09, a date on or before the purchase, leaves an anchor of
    its ratio there. Once the feed corrects it, 11-09 lists `first`, and its real move is nearer the stale anchor's
    ratio than 0, so round 5 read the anchor as shown and skipped the real `second` at 11-14 as the same split moved.
    The other ratio the feed lists between the two closes is another explanation of that move, and it explains it
    better. Base splits once."""

    def test_reverse_one_to_ten_then_one_to_two(self):
        b, notes = two_listed_early(0.1, 0.5, 100.0, 1000.0, 2000.0)  # 5 shares at 1000
        p = finite(b).positions["AAA"]
        self.assertEqual(p["qty"], 2)  # round 5: 5, about $5,000 invented on a $10,000 book
        self.assertEqual(b.cash, 6000.0)  # the half share paid in lieu at 2000
        self.assertEqual(notes, {"2026-11-14": ["split AAA 0.5:1 on 2026-11-14"]})

    def test_forward_ten_to_one_then_two_to_one(self):
        b, notes = two_listed_early(10.0, 2.0, 100.0, 10.0, 5.0)  # 500 shares at 10
        p = finite(b).positions["AAA"]
        self.assertEqual((p["qty"], p["avg_cost"]), (1000, 5.0))  # round 5: 500, a false 50% loss and a false stop
        self.assertEqual(b.cash, 5000.0)
        self.assertEqual(notes, {"2026-11-14": ["split AAA 2:1 on 2026-11-14"]})


def other_listed_elsewhere(first, second, pre, mid, post):
    """Round 7: the shape of two_listed_early, but when `second` is corrected the feed still lists `first` at a
    wrong date (11-05), so no other ratio is listed between the closes of the stale anchor at 11-09. `first` is
    corrected to its real date only on the run of 11-16."""
    days = [f"2026-11-{i:02d}" for i in range(2, 18)]
    real = {d: pre if d < "2026-11-09" else mid if d < "2026-11-14" else post for d in days}

    def listed(run):
        if run < "2026-11-12":
            return [("2026-11-09", second), ("2026-11-05", first)]
        if run < "2026-11-16":
            return [("2026-11-14", second), ("2026-11-05", first)]
        return [("2026-11-14", second), ("2026-11-09", first)]

    b, notes = PaperBroker(10000, slippage_bps=0), {}
    for run in days[days.index("2026-11-06"):]:
        prices = {"AAA": {d: real[d] / math.prod(r for x, r in listed(run) if d < x <= run) for d in days if d <= run}}
        notes[run] = b.apply_corporate_actions(listing(*listed(run)), run, closes=prices, opens=prices)
        if run == "2026-11-09":
            b.rebalance({"AAA": 0.5}, {"AAA": prices["AAA"][run]}, run, band=0.0, min_trade_value=0)
        b.mark({"AAA": prices["AAA"][run]}, run)
    return b, {d: n for d, n in notes.items() if n}


class OtherRatioListedElsewhere(unittest.TestCase):
    """95(c), round 7: the real 1:10 at the stale anchor's date is listed at another date when the real 1:2 is
    matched. It is still another explanation of the move there; round 6 kept the 5 shares (about $5,000 invented)."""

    def test_reverse(self):
        b, notes = other_listed_elsewhere(0.1, 0.5, 100.0, 1000.0, 2000.0)
        self.assertEqual(finite(b).positions["AAA"]["qty"], 2)
        self.assertEqual(b.cash, 6000.0)
        self.assertEqual(notes, {"2026-11-14": ["split AAA 0.5:1 on 2026-11-14"]})

    def test_forward(self):
        b, notes = other_listed_elsewhere(10.0, 2.0, 100.0, 10.0, 5.0)
        p = finite(b).positions["AAA"]
        self.assertEqual((p["qty"], p["avg_cost"]), (1000, 5.0))
        self.assertEqual(b.cash, 5000.0)
        self.assertEqual(notes, {"2026-11-14": ["split AAA 2:1 on 2026-11-14"]})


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
OPENS = {"AAA": {OUTAGE_FILL: ADJ["AAA"][OUTAGE_FILL]}}  # the feed's open of the fill date, adjusted: 104 / 4


def outage_fill(feed, px, opens=None):
    """The order decided on 11-04 waits through an outage; the run of 11-12 applies `feed` (nothing is held yet),
    then fills the order at the 11-05 open `px` and marks 27."""
    b = PaperBroker(10000, slippage_bps=0)
    b.state["last_mark"] = "2026-11-04"
    assert b.apply_corporate_actions(feed, "2026-11-12", closes=ADJ, opens=opens) == []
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

    def test_a_fill_at_the_adjusted_open_with_the_feed_open_given(self):
        b = outage_fill(SPLIT, 26.0, OPENS)  # the fill price is the feed's own open: post-split shares
        self.assertEqual(b.apply_corporate_actions(SPLIT, "2026-11-13", closes=ADJ, opens=OPENS), [])
        self.assertEqual(finite(b).positions["AAA"]["qty"], 153)

    def test_a_fill_at_a_raw_open_is_split_once(self):
        # the daily feed lists the split (its open of 11-05 is 26) while the 1-minute bar the fill used still has the
        # raw 104: 38 pre-split shares. Round 1 recorded the split as done on them: a 75% false loss and a false stop
        b = outage_fill(SPLIT, 104.0, OPENS)
        self.assertEqual(b.positions["AAA"]["qty"], 38)
        self.assertEqual(b.apply_corporate_actions(SPLIT, "2026-11-13", closes=ADJ, opens=OPENS),
                         ["split AAA 4:1 on 2026-11-09 (listed late)"])
        self.assertEqual(b.apply_corporate_actions(SPLIT, "2026-11-16", closes=ADJ, opens=OPENS), [])
        p = finite(b).positions["AAA"]
        self.assertEqual((p["qty"], p["avg_cost"]), (152, 26.0))
        b.apply_corporate_actions(MOVED, "2026-11-17", closes=ADJ, opens=OPENS)  # and a move after it: still once
        self.assertEqual(p["qty"], 152)

    def test_a_fill_at_a_raw_open_without_the_feed_open_is_split_once(self):
        # the feed has no open for the fill date: its close of that date (26) is the basis instead, as for the fill
        # price itself (1-minute open > daily open > close). Round 2 counted the fill as adjusted: 38, never split
        b = outage_fill(SPLIT, 104.0, {"AAA": {}})
        self.assertEqual(b.apply_corporate_actions(SPLIT, "2026-11-13", closes=ADJ),
                         ["split AAA 4:1 on 2026-11-09 (listed late)"])
        p = finite(b).positions["AAA"]
        self.assertEqual((p["qty"], p["avg_cost"]), (152, 26.0))
        adjusted = outage_fill(SPLIT, 26.0, {"AAA": {}})  # and the feed's own price is still post-split shares
        self.assertEqual(adjusted.apply_corporate_actions(SPLIT, "2026-11-13", closes=ADJ), [])
        self.assertEqual(finite(adjusted).positions["AAA"]["qty"], 153)

    def test_a_born_position_whose_split_the_feed_then_moves(self):
        b = outage_fill(SPLIT, 26.0)
        b.apply_corporate_actions(MOVED, "2026-11-13", closes=ADJ)
        self.assertEqual(finite(b).positions["AAA"]["qty"], 153)  # 95(c) and (e) together: never 612

    def outage_cycle(self, one_minute):
        """Decide, an outage of two bars, then the run that fills at the first open, whose feed lists a 4:1 split in
        every name dated the bar after the fill. one_minute(full) -> the official_opens stand-in. Returns the born
        positions of each book after the next run applied the same listing, and that run's notes."""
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
            cycle.official_opens = one_minute(full)
            run(FIRST_BAR)  # the decision; its order waits for the next open
            cycle.corporate_actions = lambda sym: split  # by the run after the outage the feed lists a split in every name
            run(FIRST_BAR + 3)  # fills at the open of FIRST_BAR, dated before the ex-date of FIRST_BAR + 1
            books = {f: json.loads(Path(tmp, f).read_text()) for f in ("portfolio.json", "shadow_portfolio.json")}
        out = {}
        for name, state in books.items():
            born = {s: p["qty"] for s, p in state["positions"].items() if p["entry_date"] == fill_day}
            self.assertTrue(born, name)
            b = PaperBroker(10000, state=state)  # the next run
            notes = b.apply_corporate_actions({s: split for s in born}, nxt)
            out[name] = born, {s: finite(b).positions[s]["qty"] for s in born}, notes
        return out

    def test_the_cycle_gives_the_fill_the_listing_of_the_names_it_buys(self):
        # run_cycle fetched the corporate actions of held names only, so a name the pending order buys never saw
        # the listing at its birth. No 1-minute bar: the fill is at the feed's daily open, post-split already
        for name, (born, after, notes) in self.outage_cycle(lambda full: lambda syms, day: {}).items():
            self.assertEqual((after, notes), (born, []), name)

    def test_a_cycle_fill_at_a_raw_one_minute_open_is_split_once(self):
        # the 1-minute bars still have the raw (pre-split) opens: four times the feed's adjusted daily open
        def raw(full):
            return lambda syms, day: {s: 4 * float(full["open"].loc[day, s]) for s in syms
                                      if s in full["open"].columns and full["open"].loc[day, s] > 0}

        for name, (born, after, notes) in self.outage_cycle(raw).items():
            self.assertEqual(after, {s: 4 * q for s, q in born.items()}, name)  # round 1: never split, a 75% false loss
            self.assertEqual(len(notes), len(born), name)


def two_at_one_date(ratios, px=50.0):
    """Round 5, the shape of truth fuzz seed 53 #1754: a 2:1 that happened before the outage (the real price of the
    fill date is 50) and a real 1:10 at EX, both listed at EX by the run after the outage. That feed divides every
    close and open before EX by both ratios (50 / 0.2 = 250); EX and later are real (500, 505). The order of 11-04
    fills at `px` on OUTAGE_FILL, then 11-12 is marked. Returns the broker after the fill and that feed's prices."""
    feed = listing(*((EX, r) for r in ratios))
    pre = 50.0 / math.prod(ratios)
    prices = {"AAA": {"2026-11-04": pre, OUTAGE_FILL: pre, "2026-11-06": pre, EX: 500.0, "2026-11-10": 505.0,
                      "2026-11-12": 505.0}}
    b = PaperBroker(10000, slippage_bps=0)
    b.state["last_mark"] = "2026-11-04"
    assert b.apply_corporate_actions(feed, "2026-11-12", closes=prices, opens=prices) == []
    b.rebalance({"AAA": 0.4}, {"AAA": px}, OUTAGE_FILL, band=0.0, min_trade_value=0)
    b.mark({"AAA": 505.0}, "2026-11-12")
    return b, feed, prices


class TwoSplitsAtOneDate(unittest.TestCase):
    """95(e), round 5: the raw-open guard of a fill multiplies EVERY split listed after the fill date, two at one
    date included. Round 4 kept the listing by date, so a 1:10 then a 2:1 at one ex-date gave the guard 2:1 only:
    the raw (pre-split) 1-minute open read as adjusted, the 80 shares were recorded as post-split and never split
    (truth: 8; about $36,000 invented on a $10,000 book). Base splits them."""

    def test_a_raw_fill_under_two_splits_at_one_date_is_split(self):
        b, feed, prices = two_at_one_date((0.1, 2.0))
        p = b.positions["AAA"]
        self.assertEqual((p["qty"], p.get("ca_splits", [])), (80, []))  # 4,000 at the raw 50: pre-split shares
        self.assertEqual(b.apply_corporate_actions(feed, "2026-11-13", closes=prices, opens=prices),
                         ["split AAA 0.1:1 on 2026-11-09 (listed late)"])
        p = finite(b).positions["AAA"]
        self.assertEqual(p["qty"], 8)  # round 4: 80
        self.assertAlmostEqual(p["avg_cost"], 500.0)
        self.assertEqual(b.cash, 6000.0)
        self.assertEqual(b.apply_corporate_actions(feed, "2026-11-16", closes=prices, opens=prices), [])
        self.assertEqual(p["qty"], 8)

    def test_either_listing_order_reads_the_fill_the_same(self):
        # the guard is the product of the ratios, so the order of two listings at one date cannot change it. Which
        # of the two the next run then applies does follow that order: ca_splits is keyed by date, so the second
        # split listed at one date is never applied (base too; reversed here: 160 shares where the truth is 8)
        for ratios in ((0.1, 2.0), (2.0, 0.1)):
            raw, _, _ = two_at_one_date(ratios)
            p = raw.positions["AAA"]
            self.assertEqual((p["qty"], p.get("ca_splits", [])), (80, []), ratios)  # no split recorded as done
            adjusted, feed, prices = two_at_one_date(ratios, px=250.0)  # the feed's own open: read as adjusted
            self.assertEqual(adjusted.apply_corporate_actions(feed, "2026-11-13", closes=prices, opens=prices), [])
            self.assertEqual(finite(adjusted).positions["AAA"]["qty"], 16, ratios)


class AbsurdCloses(unittest.TestCase):
    """_shows_split reads the feed's closes with math.log. A close that is not a finite positive number, or two
    finite closes whose quotient under- or overflows, raised (ValueError: math domain error, or ZeroDivisionError)
    and stopped the cycle. Such a close counts as missing, and such a pair as no evidence, as with a missing close."""

    def test_shows_split_falls_back_as_with_a_missing_close(self):
        good = {"2026-11-05": 104.0, EX: 26.0}
        for bad in ({"2026-11-06": 0.0}, {"2026-11-06": -104.0}, {EX: 0.0}, {EX: -26.0}):
            closes = {**good, **bad}
            usable = {d: v for d, v in closes.items() if v > 0}
            for ratio in (4.0, 0.25):
                self.assertEqual(PaperBroker._shows_split(closes, EX, ratio, [], EX),
                                 PaperBroker._shows_split(usable, EX, ratio, [], EX), (bad, ratio))
        for pair in ((1e-300, 1e300), (1e300, 1e-300)):  # each close finite and positive, their quotient is not
            closes = {"2026-11-06": pair[0], EX: pair[1]}
            self.assertTrue(PaperBroker._shows_split(closes, EX, 4.0, [], EX), pair)
            self.assertTrue(PaperBroker._shows_split(closes, EX, 4.0, [(EX, 2.0)], EX), pair)  # a ratio in between

    def test_absurd_closes_never_stop_the_split_code(self):
        # the cycle's path: an anchor the position never applied is read from the closes. With these the move of
        # 11-06 -> EX underflows to 0: round 4 raised ValueError here. Now it reads as with no closes (153)
        b = bought_on_the_ex_date()
        absurd = {"AAA": {"2026-11-06": 1e-300, EX: 1e300, "2026-11-10": 1e300}}
        notes = b.apply_corporate_actions(listing((EX, 4.0), ("2026-11-10", 4.0)), "2026-11-10", closes=absurd)
        self.assertEqual(finite(b).positions["AAA"]["qty"], 153)
        none = bought_on_the_ex_date()
        self.assertEqual(none.apply_corporate_actions(listing((EX, 4.0), ("2026-11-10", 4.0)), "2026-11-10"), notes)


class AbsurdFillPrice(unittest.TestCase):
    """The raw-open guard of a fill (95e) compares math.log(px / feed) and math.log(px / raw). A fill price so far
    below the feed's open that one quotient underflows to 0 raised ValueError (math domain error) and stopped the
    cycle. Such a quotient is no evidence: the fill reads as with no feed price of the fill date (adjusted)."""

    def test_an_underflowing_quotient_reads_as_no_feed_price(self):
        for open_, px in ((1e200, 1e-200), (2e123, 1e-200)):  # px / feed is 0; px / feed is 5e-324, px / raw 0
            born = {}
            for opens in ({"AAA": {OUTAGE_FILL: open_}}, {}):
                b = PaperBroker(10000, slippage_bps=0)
                b.state["last_mark"] = "2026-11-04"
                b.apply_corporate_actions(SPLIT, "2026-11-12", opens=opens)
                b.rebalance({"AAA": 0.4}, {"AAA": px}, OUTAGE_FILL, band=0.0, min_trade_value=0)
                born[bool(opens)] = b.positions["AAA"]
            self.assertEqual(born[True], born[False], open_)
            self.assertEqual(born[True]["ca_splits"], [EX])


class Window(unittest.TestCase):
    def test_the_cycle_passes_the_window_from_config(self):
        # hard rule 5: same_split_days is an assumption, so run_cycle reads it from the market block of config.json
        full = load_panel()
        cfg = cfg_for(full)
        cfg["market"]["same_split_days"] = 3
        seen, real = [], PaperBroker.apply_corporate_actions

        def spy(broker, *a, **k):
            seen.append(k.get("same_split_days"))
            return real(broker, *a, **k)

        with tempfile.TemporaryDirectory() as tmp, frozen_env(tmp, None), \
                mock.patch.object(PaperBroker, "apply_corporate_actions", spy):
            cycle.load_config = lambda: cfg
            cycle.load_market = lambda c, rng="10y", age=0.1: {k: v.iloc[:FIRST_BAR] for k, v in full.items()}
            cycle.run_cycle()
        self.assertEqual(seen, [3, 3])  # the main and the shadow book

    def test_a_window_of_zero_days_applies_a_moved_split(self):
        b = applied_on_time()  # the window is what decides: with none, the moved listing is another split
        b.apply_corporate_actions(MOVED, "2026-11-10", closes=ADJ, same_split_days=0)
        self.assertEqual(finite(b).positions["AAA"]["qty"], 640)


if __name__ == "__main__":
    unittest.main()
