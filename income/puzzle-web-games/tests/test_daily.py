"""The daily puzzle: seeded by the date only, one solution each day. The game reads it from the table
tools/gen_dailies.js writes at build time (js/dailies.js), so the test checks that table: 400 days,
the weekday sizes, one solution each (independent Python solver, with rows and columns rebuilt in
Python), the same puzzles as Q.daily(date), and no two days alike."""
import datetime
import json
import os
import re
import shutil
import tempfile
import unittest

import pysolver
from helpers import node_json, run, same_path

START = datetime.date(2026, 12, 6)
DAYS = 400
DATES = [(START + datetime.timedelta(days=i)).isoformat() for i in range(DAYS)]
SIZES = [7, 5, 5, 6, 6, 6, 7]  # Sunday..Saturday

CODE = "const dates = %s; console.log(JSON.stringify(dates.map((d) => Q.daily(d))));"


def load_table(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    m = re.search(r"var QPP_DAILIES = (\{.*\});\s*$", text, re.S)
    return json.loads(m.group(1))


def puzzle(entry):
    """The table entry [size, doors, marks, solution] as a full puzzle; rows and columns are
    counted here from the solution, apart from the JS code."""
    size, doors, marks, sol = entry
    rows, cols = [0] * size, [0] * size
    for cell in sol:
        rows[cell // size] += 1
        cols[cell % size] += 1
    return {"size": size, "doors": doors, "marks": marks, "solution": sol, "rows": rows, "cols": cols}


class DailyTableTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qpp-test-daily-")
        path = os.path.join(cls.tmp, "dailies.js")
        out = run(["node", "tools/gen_dailies.js", "--start", START.isoformat(), "--days", str(DAYS),
                   "--out", path], timeout=1200)
        cls.info = json.loads(out.stdout.strip().splitlines()[-1])
        cls.table = load_table(path)
        cls.puzzles = [puzzle(e) for e in cls.table["days"]]

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_one_entry_per_date_with_the_weekday_size(self):
        self.assertEqual(self.table["start"], START.isoformat())
        self.assertEqual(len(self.puzzles), DAYS)
        self.assertEqual(self.info["days"], DAYS)
        for d, p in zip(DATES, self.puzzles):
            sunday_first = (datetime.date.fromisoformat(d).weekday() + 1) % 7
            self.assertEqual(p["size"], SIZES[sunday_first], d)

    def test_every_daily_puzzle_has_exactly_one_solution(self):
        for d, p in zip(DATES, self.puzzles):
            count, sols, _ = pysolver.count_solutions(p, limit=2)
            self.assertEqual(count, 1, d)
            self.assertTrue(same_path(sols[0], p["solution"]), d)

    def test_table_matches_q_daily(self):
        sample = list(range(0, DAYS, 23)) + [DAYS - 1]
        live = node_json(CODE % json.dumps([DATES[i] for i in sample]))
        for i, q in zip(sample, live):
            p = self.puzzles[i]
            self.assertEqual(q["id"], "daily-" + DATES[i])
            for key in ("size", "doors", "rows", "cols", "marks", "solution"):
                self.assertEqual(q[key], p[key], "%s %s" % (DATES[i], key))

    def test_days_differ(self):
        keys = {json.dumps([p["doors"], p["rows"], p["cols"], p["marks"]]) for p in self.puzzles}
        self.assertEqual(len(keys), DAYS)


if __name__ == "__main__":
    unittest.main()
