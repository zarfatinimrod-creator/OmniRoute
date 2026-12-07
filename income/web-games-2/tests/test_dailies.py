"""Daily tables (spec 4.4 and 5.4, acceptance check 3).

By default a sample: 14 consecutive days from 2026-12-07 (two of each weekday). With W2_FULL=1 the
whole table: W2_DAILY_DAYS days (default 400) from W2_DAILY_START (default 2026-12-07). Node vs
Chromium parity and the out-of-table message are checked by the browser test (test_build.py).
"""

import datetime
import os
import tempfile
import unittest

import bw_pysolver
import rl_pysolver
import w2util

START = os.environ.get("W2_DAILY_START", "2026-12-07")
DAYS = int(os.environ.get("W2_DAILY_DAYS", "400")) if w2util.FULL else 14
# Python weekday(): Monday = 0
RL_SIZE = {0: (5, 5), 1: (5, 5), 2: (6, 6), 3: (6, 6), 4: (6, 6), 5: (6, 7), 6: (6, 7)}
BW_PAR = {0: (8, 12), 1: (10, 14), 2: (12, 16), 3: (13, 18), 4: (14, 20), 5: (16, 22), 6: (18, 26)}


def dates(start, days):
    d0 = datetime.date.fromisoformat(start)
    return [(d0 + datetime.timedelta(days=i)).isoformat() for i in range(days)]


def rootlace_entry_problems(date, entry):
    L = w2util.rl_entry_to_level(entry)
    out = []
    sols = rl_pysolver.solve(L, limit=2)
    if len(sols) != 1 or list(sols[0]) != L["sol"]:
        out.append("%s: %d solutions or not the stored one" % (date, len(sols)))
    n = L["w"] * L["h"]
    fixed = lambda i: L["k"][i] in "OX" or i in L["pins"]  # noqa: E731
    turnable = sum(1 for i in range(n) if not fixed(i))
    wrong = sum(1 for i in range(n) if not fixed(i) and L["start"][i] != L["sol"][i])
    if wrong < 0.6 * turnable:
        out.append("%s: only %d of %d squares start wrong" % (date, wrong, turnable))
    if len(L["pins"]) > 0.15 * n:
        out.append("%s: %d pins" % (date, len(L["pins"])))
    wd = datetime.date.fromisoformat(date).weekday()
    if (L["w"], L["h"]) != RL_SIZE[wd]:
        out.append("%s: size %dx%d" % (date, L["w"], L["h"]))
    if wd >= 5 and L["k"].count("S") != 2:
        out.append("%s: weekend garden without two seeds" % date)
    return out


def bargeway_entry_problems(date, entry):
    L = w2util.bw_entry_to_level(entry)
    B = bw_pysolver.Basin(L)
    out = []
    par, seen = B.solve(cap=150000)
    if par != L["par"] or len(L["sol"]) != par:
        out.append("%s: par %s, stored %s" % (date, par, L["par"]))
    s = B.start
    for mv in L["sol"]:
        s = B.apply(s, tuple(mv)) if s is not None else None
    if s is None or not B.is_goal(s):
        out.append("%s: stored solution does not reach the gate" % date)
    lo, hi = BW_PAR[datetime.date.fromisoformat(date).weekday()]
    if not lo <= L["par"] <= hi:
        out.append("%s: par %d outside %d-%d" % (date, L["par"], lo, hi))
    return out


def check_table(test, game, table, start, days):
    test.assertEqual(table["start"], start)
    test.assertEqual(len(table["days"]), days)
    fn = rootlace_entry_problems if game == "rootlace" else bargeway_entry_problems
    problems = []
    for d, e in zip(dates(start, days), table["days"]):
        problems += fn(d, e)
    test.assertEqual(problems, [])
    if game == "rootlace":
        res = w2util.probe({"op": "rl-check", "levels": [w2util.rl_entry_to_level(e) for e in table["days"]]})
        test.assertTrue(all(r["sol"] and not r["start"] for r in res), "JS check() disagrees")


class Dailies(unittest.TestCase):
    def table(self, game):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "dailies.js")
            w2util.node("tools/gen_dailies.js", ["--game", game, "--start", START, "--days", str(DAYS), "--out", out])
            return w2util.checks.load_dailies(out)

    def test_rootlace_table(self):
        check_table(self, "rootlace", self.table("rootlace"), START, DAYS)

    def test_bargeway_table(self):
        check_table(self, "bargeway", self.table("bargeway"), START, DAYS)

    def test_same_date_same_puzzle(self):
        for game in ("rootlace", "bargeway"):
            a = w2util.probe({"op": "daily", "game": game, "dates": ["2027-02-14"]})
            b = w2util.probe({"op": "daily", "game": game, "dates": ["2027-02-14"]})
            self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
