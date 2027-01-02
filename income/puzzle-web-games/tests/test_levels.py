"""The shipped level set: every level has exactly one solution (independent Python solver), the JS
checker accepts it, the ramp rises, and tools/gen_levels.js rebuilds levels.js byte for byte."""
import json
import os
import re
import shutil
import tempfile
import unittest

import pysolver
from helpers import GAME, LEVELS_JS, ROOT, node_json, run, same_path


class LevelSetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = pysolver.load_levels(LEVELS_JS)
        cls.levels = cls.data["levels"]

    def test_count_and_chapters(self):
        self.assertGreaterEqual(len(self.levels), 60)
        self.assertEqual(len(self.levels), 72)
        self.assertEqual([lv["id"] for lv in self.levels], list(range(1, 73)))
        chapters = self.data["chapters"]
        self.assertEqual([c["name"] for c in chapters], ["6H", "4H", "2H", "HB", "2B", "4B"])
        first = 1
        for ci, c in enumerate(chapters):
            self.assertEqual(c["first"], first)
            for lv in self.levels[first - 1:first - 1 + c["count"]]:
                self.assertEqual(lv["chapter"], ci)
            first += c["count"]
        self.assertEqual(first - 1, len(self.levels))

    def test_every_level_has_exactly_one_solution(self):
        for lv in self.levels:
            count, sols, _ = pysolver.count_solutions(lv, limit=2)
            self.assertEqual(count, 1, "level %d" % lv["id"])
            self.assertTrue(same_path(sols[0], lv["solution"]), "level %d" % lv["id"])

    def test_js_checker_accepts_every_stored_solution(self):
        r = node_json("console.log(JSON.stringify(L.levels.map((p) => "
                      "Q.check(p, Q.pathSegments(p.solution)).solved)));")
        self.assertEqual(r, [True] * len(self.levels))

    def test_levels_are_distinct(self):
        keys = {json.dumps([lv["size"], lv["doors"], lv["rows"], lv["cols"], sorted(lv["marks"])])
                for lv in self.levels}
        self.assertEqual(len(keys), len(self.levels))

    def test_ramp(self):
        sizes = [lv["size"] for lv in self.levels]
        self.assertEqual(sizes, sorted(sizes), "board size goes down somewhere")
        self.assertEqual(sizes[0], 4)
        self.assertEqual(sizes[-1], 7)
        means = []
        for c in self.data["chapters"]:
            grades = [lv["grade"] for lv in self.levels[c["first"] - 1:c["first"] - 1 + c["count"]]]
            self.assertEqual(grades, sorted(grades), "grade goes down inside " + c["name"])
            means.append(sum(grades) / len(grades))
        for a, b in zip(means, means[1:]):
            self.assertLess(a, b, "chapter means do not rise: %s" % means)
        # The first three levels teach the line and the counts; level 4 brings in the marks.
        self.assertEqual([len(lv["marks"]) for lv in self.levels[:3]], [0, 0, 0])
        self.assertGreater(len(self.levels[3]["marks"]), 0)
        # Every grade comes from the rule solver; 1000 and above would mean it got stuck.
        self.assertTrue(all(0 < lv["grade"] < 1000 for lv in self.levels))


class CoverPuzzleTest(unittest.TestCase):
    def test_cover_shows_a_puzzle_that_is_not_a_level(self):
        # The covers draw a solved board; it must not give away the answer to a shipped level.
        with open(os.path.join(GAME, "js", "ui.js"), encoding="utf-8") as f:
            seed = re.search(r"var COVER_SEED = '([^']+)';", f.read()).group(1)
        p = node_json("console.log(JSON.stringify(Q.generate({ seed: %s, size: 6, maxGrade: 999 })));"
                      % json.dumps(seed))
        self.assertIsNotNone(p)
        count, _, _ = pysolver.count_solutions(p, limit=2)
        self.assertEqual(count, 1)
        for lv in pysolver.load_levels(LEVELS_JS)["levels"]:
            self.assertFalse(lv["size"] == p["size"] and same_path(lv["solution"], p["solution"]),
                             "cover shows the solution of level %d" % lv["id"])


class RegenerationTest(unittest.TestCase):
    def test_gen_levels_reproduces_levels_js(self):
        tmp = tempfile.mkdtemp(prefix="qpp-test-")
        try:
            out = os.path.join(tmp, "levels.js")
            run(["node", "tools/gen_levels.js", "--out", out], timeout=900)
            with open(out, "rb") as a, open(LEVELS_JS, "rb") as b:
                self.assertEqual(a.read(), b.read(), "gen_levels.js output differs from game/js/levels.js")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        self.assertTrue(os.path.isdir(ROOT))


if __name__ == "__main__":
    unittest.main()
