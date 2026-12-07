"""Rootlace shipped levels (spec 4.3-4.4, acceptance check 1)."""

import unittest

import rl_pysolver
import w2util

DATA = w2util.levels("rootlace")
LEVELS = DATA["levels"]


def fixed(L, i):
    return L["k"][i] in "OX" or i in L["pins"]


class RootlaceLevels(unittest.TestCase):
    def test_count_and_chapters(self):
        self.assertEqual(len(LEVELS), 72)
        self.assertEqual([c["name"] for c in DATA["chapters"]],
                         ["Sprout", "Seedling", "Pebble path", "Two seeds", "Stone bridges", "Old garden"])
        self.assertEqual([c["count"] for c in DATA["chapters"]], [12] * 6)
        self.assertEqual([L["id"] for L in LEVELS], list(range(1, 73)))

    def test_independent_solver_finds_exactly_the_stored_solution(self):
        for L in LEVELS:
            with self.subTest(level=L["id"]):
                sols = rl_pysolver.solve(L, limit=2)
                self.assertEqual(len(sols), 1)
                self.assertEqual(list(sols[0]), L["sol"])
                # unique answer and start differs from it: the start cannot be solved
                self.assertNotEqual(L["start"], L["sol"])

    def test_js_check_wrong_squares_and_pins(self):
        res = w2util.probe({"op": "rl-check", "levels": LEVELS})
        for L, r in zip(LEVELS, res):
            with self.subTest(level=L["id"]):
                self.assertTrue(r["sol"], "check() rejects the stored solution")
                self.assertFalse(r["start"], "start is already solved")
                n = L["w"] * L["h"]
                wrong = sum(1 for i in range(n) if not fixed(L, i) and L["start"][i] != L["sol"][i])
                turnable = sum(1 for i in range(n) if not fixed(L, i))
                self.assertEqual((r["wrong"], r["turnable"]), (wrong, turnable))
                if L["id"] == 1:
                    self.assertEqual(wrong, 3)
                elif L["id"] == 2:
                    self.assertEqual(wrong, 5)
                elif L["id"] >= 4:
                    self.assertGreaterEqual(wrong, 0.6 * turnable)
                self.assertLessEqual(len(L["pins"]), 0.15 * n)
                for i in range(n):  # a start turn is a turn of the answer's piece
                    self.assertIn(L["start"][i], rl_pysolver.turns(L["sol"][i]))

    def test_colours(self):
        for L in LEVELS:
            with self.subTest(level=L["id"]):
                seeds = [i for i, k in enumerate(L["k"]) if k == "S"]
                cols = {L["c"][i] for i in seeds}
                self.assertEqual(len(cols), len(seeds), "two seeds share a colour")
                for i, ch in enumerate(L["c"]):
                    if ch != ".":
                        self.assertIn(ch, cols, "a bud colour without its seed")

    def test_ramp(self):
        chs = w2util.chapters(DATA)
        size = lambda L: (L["w"], L["h"])  # noqa: E731
        self.assertTrue(all(size(L) == (4, 4) and L["k"].count("S") == 1 for L in chs[0]))
        self.assertTrue(all(size(L) == (5, 5) and L["k"].count("S") == 1 for L in chs[1]))
        self.assertTrue(all(size(L) in ((5, 6), (6, 5), (6, 6)) and 2 <= L["k"].count("O") <= 5 for L in chs[2]))
        self.assertTrue(all(size(L) == (6, 6) and L["k"].count("S") == 2 for L in chs[3]))
        self.assertTrue(all(size(L) == (6, 7) and 1 <= L["k"].count("X") <= 3 for L in chs[4]))
        self.assertTrue(all(size(L) == (7, 7) for L in chs[5]))
        means = []
        for ch in chs:
            grades = [L["grade"] for L in ch]
            self.assertEqual(grades, sorted(grades), "grade falls inside a chapter")
            means.append(sum(grades) / len(grades))
        self.assertEqual(means, sorted(means))
        self.assertEqual(len(set(means)), len(means), "chapter means must rise")


if __name__ == "__main__":
    unittest.main()
