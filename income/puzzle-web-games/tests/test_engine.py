"""The JS engine (run through Node): rule checker, solver, generator, hints and the seeded RNG."""
import unittest

import pysolver
from helpers import node_json, same_path


class CheckerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Level 4 is the first level with marks; level 40 is a 6x6 one.
        cls.r = node_json(r"""
const out = {};
for (const id of [1, 4, 40]) {
  const p = L.levels[id - 1];
  const sol = Q.pathSegments(p.solution);
  const n = p.size, N = n * n;
  const onPath = new Set(p.solution);
  const off = [...Array(N).keys()].filter((c) => !onPath.has(c));
  // an extra piece between two squares off the line, if two such squares touch
  let extra = null;
  for (const a of off) for (const b of off) if (a < b && Q.dirBetween(n, a, b) >= 0 && !extra) extra = [a, b];
  const r = {
    solved: Q.check(p, sol).solved,
    reversed: Q.check(p, sol.map((s) => [s[1], s[0]]).reverse()).solved,
    empty: Q.check(p, []),
    missingLast: Q.check(p, sol.slice(0, -1)),
    missingMiddle: Q.check(p, sol.filter((_, i) => i !== Math.floor(sol.length / 2))),
    duplicate: Q.check(p, sol.concat([sol[0]])),
    notAdjacent: Q.check(p, sol.concat([[0, N - 1]])),
    outside: Q.check(p, sol.concat([[N, N + 1]])),
    extra: extra ? Q.check(p, sol.concat([extra])) : null
  };
  for (const k of Object.keys(r)) if (r[k] && typeof r[k] === 'object') r[k] = { solved: r[k].solved, reason: r[k].reason };
  out[id] = r;
}
// A mark that disagrees with the drawn line: flip the kind of level 4's first mark.
const p4 = JSON.parse(JSON.stringify(L.levels[3]));
p4.marks[0][2] = p4.marks[0][2] === 't' ? 's' : 't';
const m = Q.check(p4, Q.pathSegments(p4.solution));
out.flipped = { solved: m.solved, reason: m.reason, states: m.marks.map((x) => x.state) };
console.log(JSON.stringify(out));
""")

    def test_accepts_the_solution_both_ways(self):
        for id_ in ("1", "4", "40"):
            self.assertTrue(self.r[id_]["solved"], id_)
            self.assertTrue(self.r[id_]["reversed"], id_)

    def test_rejects_broken_boards(self):
        for id_ in ("1", "4", "40"):
            r = self.r[id_]
            for case in ("empty", "missingLast", "missingMiddle", "duplicate", "notAdjacent", "outside"):
                self.assertFalse(r[case]["solved"], "%s %s" % (id_, case))
            self.assertEqual(r["duplicate"]["reason"], "bad-segment")
            self.assertEqual(r["notAdjacent"]["reason"], "bad-segment")
            self.assertEqual(r["outside"]["reason"], "bad-segment")
            if r["extra"] is not None:
                self.assertFalse(r["extra"]["solved"], id_)

    def test_rejects_a_contradicted_mark(self):
        f = self.r["flipped"]
        self.assertFalse(f["solved"])
        self.assertEqual(f["reason"], "marks")
        self.assertIn("bad", f["states"])


class SolverAndGeneratorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = node_json(r"""
const made = [];
for (const [size, seed] of [[4, 't4a'], [4, 't4b'], [5, 't5a'], [5, 't5b'], [6, 't6a'], [6, 't6b']]) {
  const p = Q.generate({ seed: 'unit:' + seed, size, maxGrade: 0 });
  const again = Q.generate({ seed: 'unit:' + seed, size, maxGrade: 0 });
  const c = Q.countSolutions(p, 2, 400000);
  made.push({ p, same: JSON.stringify(p) === JSON.stringify(again), count: c.count, over: c.overBudget,
              solved: Q.check(p, Q.pathSegments(p.solution)).solved });
}
// The same puzzles with every mark removed: both solvers must agree on the count (1 or 2).
const stripped = made.map((m) => {
  const p = Object.assign({}, m.p, { marks: [] });
  return { p, count: Q.countSolutions(p, 2, 2000000).count };
});
const r = new Q.Rng('unit-rng');
const seq = [r.next(), r.next(), r.int(1000), r.int(1000)];
console.log(JSON.stringify({ made, stripped, seq, hash: Q.fnv1a('margin line') }));
""")

    def test_generated_puzzles_are_unique_and_solved(self):
        for m in self.r["made"]:
            self.assertTrue(m["same"], "generate() is not deterministic")
            self.assertEqual(m["count"], 1)
            self.assertFalse(m["over"])
            self.assertTrue(m["solved"])
            count, sols, _ = pysolver.count_solutions(m["p"], limit=2)
            self.assertEqual(count, 1, "the Python solver finds another solution")
            self.assertTrue(same_path(sols[0], m["p"]["solution"]))

    def test_both_solvers_agree_without_marks(self):
        for s in self.r["stripped"]:
            count, _, _ = pysolver.count_solutions(s["p"], limit=2)
            self.assertEqual(count, s["count"], s["p"].get("seed"))

    def test_rng_is_the_same_in_a_second_process(self):
        again = node_json("const r = new Q.Rng('unit-rng'); console.log(JSON.stringify("
                          "{seq: [r.next(), r.next(), r.int(1000), r.int(1000)], hash: Q.fnv1a('margin line')}));")
        self.assertEqual(again["seq"], self.r["seq"])
        self.assertEqual(again["hash"], self.r["hash"])
        self.assertTrue(all(0 <= x < 1 for x in self.r["seq"][:2]))


class HintTest(unittest.TestCase):
    def test_hints(self):
        r = node_json(r"""
const p = L.levels[9];
const sol = Q.pathSegments(p.solution);
const onPath = new Set(p.solution);
const n = p.size;
let wrong = null;
for (let a = 0; a < n * n && !wrong; a++) for (let d = 0; d < 4; d++) {
  const b = Q.neighbor(n, a, d);
  if (b >= 0 && !sol.some((s) => Q.segKey(s[0], s[1]) === Q.segKey(a, b))) { wrong = [a, b]; break; }
}
console.log(JSON.stringify({
  first: Q.nextHint(p, []), sol0: sol[0],
  wrong: Q.nextHint(p, sol.slice(0, 2).concat([wrong])), wrongSeg: wrong,
  done: Q.nextHint(p, sol)
}));
""")
        self.assertEqual(r["first"]["type"], "add")
        self.assertEqual(sorted(r["first"]["seg"]), sorted(r["sol0"]))
        self.assertEqual(r["wrong"]["type"], "remove")
        self.assertEqual(sorted(r["wrong"]["seg"]), sorted(r["wrongSeg"]))
        self.assertIsNone(r["done"])


if __name__ == "__main__":
    unittest.main()
