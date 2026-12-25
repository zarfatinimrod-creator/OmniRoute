"""Bargeway shipped levels (spec 5.3-5.4, acceptance check 2).

The reachable-state sets are computed once (about 30 s for all 72 levels) and shared by the tests.
"""

import random
import unittest

import bw_pysolver
import w2util

DATA = w2util.levels("bargeway")
LEVELS = DATA["levels"]
_CACHE = {}


def analysed(L):
    """(Basin, reachable set, distance to the goal per state) for one level, cached."""
    if L["id"] not in _CACHE:
        B = bw_pysolver.Basin(L)
        R = B.reachable(cap=150000)
        _CACHE[L["id"]] = (B, R, B.distances(R))
    return _CACHE[L["id"]]


def canonical(L):
    """The same key for a basin and its turned and mirrored copies (independent of engine.js)."""
    n = L["n"]
    B = bw_pysolver.Basin(L)
    side, lane = L["gate"]
    gate = {0: (-1, lane), 1: (lane, n), 2: (n, lane), 3: (lane, -1)}[side]
    m = n - 1
    tfs = [lambda r, c: (r, c), lambda r, c: (c, m - r), lambda r, c: (m - r, m - c), lambda r, c: (m - c, r),
           lambda r, c: (r, m - c), lambda r, c: (m - r, c), lambda r, c: (c, r), lambda r, c: (m - c, m - r)]
    best = None
    for tf in tfs:
        cell = lambda x: tf(*divmod(x, n))  # noqa: E731
        pieces = []
        for i, a in enumerate(L["start"]):
            pieces.append(((L["pieces"][i][0], i == 0), tuple(sorted(cell(x) for x in B.cells(i, a)))))
        key = repr((n, tf(*gate), cell(L["winch"]) if L["winch"] >= 0 else None,
                    sorted(cell(x) for x in L["posts"]), sorted(pieces)))
        best = key if best is None or key < best else best
    return best


class BargewayLevels(unittest.TestCase):
    def test_count_and_chapters(self):
        self.assertEqual(len(LEVELS), 72)
        self.assertEqual([c["name"] for c in DATA["chapters"]],
                         ["Harbour", "Busy basin", "Ferries", "Winch", "Long haul", "Night shift"])
        self.assertEqual([c["count"] for c in DATA["chapters"]], [12] * 6)

    def test_par_states_and_stored_solution(self):
        for L in LEVELS:
            with self.subTest(level=L["id"]):
                B, R, dist = analysed(L)
                self.assertLessEqual(len(R), 150000)
                self.assertEqual(len(R), L["states"], "reachable-state count differs from the engine's")
                self.assertEqual(dist.get(B.start), L["par"], "par differs from an independent BFS")
                self.assertEqual(B.solve()[0], L["par"])
                self.assertEqual(len(L["sol"]), L["par"])
                s = B.start
                for mv in L["sol"]:
                    s = B.apply(s, tuple(mv))
                    self.assertIsNotNone(s, "illegal move in the stored solution")
                self.assertTrue(B.is_goal(s))
                self.assertFalse(B.is_goal(B.start))
                if L["winch"] >= 0:
                    self.assertNotEqual(L["winch"] // L["n"] if L["gate"][0] % 2 else L["winch"] % L["n"],
                                        L["gate"][1], "winch on the gold lane")

    def test_no_duplicate_or_mirrored_level(self):
        keys = [canonical(L) for L in LEVELS]
        self.assertEqual(len(set(keys)), len(keys))
        js = w2util.probe({"op": "bw-canon", "levels": LEVELS})
        self.assertEqual(len(set(js)), len(js))

    def test_ramp(self):
        chs = w2util.chapters(DATA)
        bands = [(1, 7), (8, 14), (10, 18), (12, 22), (16, 28), (22, 40)]
        means = []
        for ci, ch in enumerate(chs):
            pars = [L["par"] for L in ch]
            self.assertEqual(pars, sorted(pars), "par falls inside chapter %d" % (ci + 1))
            lo, hi = bands[ci]
            self.assertTrue(all(lo <= p <= hi for p in pars), "chapter %d par outside %s: %s" % (ci + 1, bands[ci], pars))
            means.append(sum(pars) / len(pars))
            if ci >= 1:
                self.assertTrue(all(len({mv[0] for mv in L["sol"]}) >= 3 for L in ch))
        self.assertIn(chs[0][0]["par"], (1, 2))
        self.assertTrue(all(means[i] < means[i + 1] for i in range(5)), means)
        self.assertTrue(all(L["n"] in (5, 6) and not L["posts"] and L["winch"] < 0 for L in chs[0]))
        self.assertTrue(all(L["posts"] for L in chs[1]))
        self.assertTrue(all(any(p[0] == "f" for p in L["pieces"]) for L in chs[2]))
        self.assertTrue(all(L["winch"] >= 0 for L in chs[3]))
        self.assertTrue(all(L["n"] == 7 for L in chs[4] + chs[5]))

    def test_js_hint_lowers_distance_by_one(self):
        """From the start and from 20 random reachable states per level (seeded)."""
        items, expect = [], []
        for L in LEVELS:
            B, R, dist = analysed(L)
            rng = random.Random("hint:%d" % L["id"])
            pool = sorted(s for s in R if dist.get(s, 0) > 0)
            for s in [B.start] + rng.sample(pool, min(20, len(pool))):
                items.append({"level": L, "anchors": list(s)})
                expect.append((L, s))
        moves = w2util.probe({"op": "bw-hint", "items": items}, timeout=3600)
        for (L, s), mv in zip(expect, moves):
            B, _R, dist = analysed(L)
            with self.subTest(level=L["id"], state=s):
                self.assertIsNotNone(mv)
                t = B.apply(s, tuple(mv))
                self.assertIsNotNone(t, "hint move is illegal")
                self.assertEqual(dist[t], dist[s] - 1)


if __name__ == "__main__":
    unittest.main()
