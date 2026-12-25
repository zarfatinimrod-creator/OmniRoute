import random
import unittest

from helpers import ROOT  # noqa: F401  (puts the project on sys.path)
from abooks import maze


class MaskTest(unittest.TestCase):
    def test_masks_are_connected_and_sized(self):
        self.assertEqual(len(maze.rect_mask(5, 6)), 30)
        for cells in (maze.circle_mask(7), maze.circle_mask(11), maze.triangle_mask(7, 6),
                      maze.triangle_mask(13, 11), maze.party_mask(9, 6), maze.party_mask(13, 8)):
            self.assertTrue(maze.connected(cells))
            self.assertGreater(len(cells), 15)

    def test_circle_is_round(self):
        cells = maze.circle_mask(9)
        self.assertNotIn((0, 0), cells)
        self.assertIn((4, 4), cells)
        self.assertIn((0, 4), cells)

    def test_triangle_points_up(self):
        cells = maze.triangle_mask(7, 6)
        top = [c for r, c in cells if r == 0]
        bottom = [c for r, c in cells if r == 5]
        self.assertLess(len(top), len(bottom))
        self.assertEqual(sorted(top), [3])


class GenerateTest(unittest.TestCase):
    def check_perfect(self, cells, seed):
        passages = maze.generate(cells, random.Random(seed))
        self.assertEqual(len(passages), len(cells) - 1)
        self.assertTrue(maze.spanning(cells, passages))
        for edge in passages:
            a, b = tuple(edge)
            self.assertIn(a, cells)
            self.assertIn(b, cells)
            self.assertEqual(abs(a[0] - b[0]) + abs(a[1] - b[1]), 1)

    def test_perfect_on_every_shape(self):
        for seed in range(5):
            self.check_perfect(maze.rect_mask(10, 13), seed)
            self.check_perfect(maze.circle_mask(11), seed)
            self.check_perfect(maze.triangle_mask(13, 11), seed)
            self.check_perfect(maze.party_mask(13, 8), seed)

    def test_same_seed_same_maze(self):
        cells = maze.rect_mask(8, 9)
        self.assertEqual(maze.generate(cells, random.Random(4)),
                         maze.generate(cells, random.Random(4)))
        self.assertNotEqual(maze.generate(cells, random.Random(4)),
                            maze.generate(cells, random.Random(5)))


class MakeTest(unittest.TestCase):
    def test_make_meets_every_rule(self):
        cases = [(maze.rect_mask(5, 6), "left", "right"),
                 (maze.circle_mask(8), "top", "bottom"),
                 (maze.triangle_mask(9, 8), "bottom", "top"),
                 (maze.party_mask(11, 7), "top", "bottom")]
        for seed in range(4):
            for cells, a, b in cases:
                m = maze.make(cells, random.Random(seed), a, b)
                self.assertEqual(maze.problems(m), [])
                path = [tuple(p) for p in m["solution"]]
                self.assertEqual(path[0], tuple(m["start"]))
                self.assertEqual(path[-1], tuple(m["finish"]))
                self.assertEqual(len(set(path)), len(path))           # a simple path
                manhattan = abs(path[0][0] - path[-1][0]) + abs(path[0][1] - path[-1][1])
                self.assertGreaterEqual(len(path) - 1, 1.5 * manhattan)

    def test_ends_open_to_the_outside(self):
        m = maze.make(maze.circle_mask(9), random.Random(1), "top", "bottom")
        cells = {tuple(c) for c in m["cells"]}
        r, c = m["start"]
        self.assertFalse(any(rr < r and cc == c for rr, cc in cells))
        r, c = m["finish"]
        self.assertFalse(any(rr > r and cc == c for rr, cc in cells))

    def test_solution_is_the_only_path(self):
        """Adding any one passage makes a loop: problems() must then complain."""
        m = maze.make(maze.rect_mask(6, 7), random.Random(2), "left", "right")
        cells = {tuple(c) for c in m["cells"]}
        have = {tuple(sorted((tuple(p[:2]), tuple(p[2:])))) for p in m["passages"]}
        extra = None
        for r, c in sorted(cells):
            for nb in ((r, c + 1), (r + 1, c)):
                if nb in cells and tuple(sorted(((r, c), nb))) not in have:
                    extra = [r, c, nb[0], nb[1]]
                    break
            if extra:
                break
        broken = dict(m, passages=m["passages"] + [extra])
        self.assertTrue(any("perfect" in p for p in maze.problems(broken)))

    def test_problems_catches_a_wrong_solution(self):
        m = maze.make(maze.rect_mask(6, 7), random.Random(3), "left", "right")
        bad = dict(m, solution=m["solution"][:-1])
        self.assertTrue(maze.problems(bad))

    def test_walls_leave_two_openings(self):
        m = maze.make(maze.rect_mask(5, 6), random.Random(0), "left", "right")
        walls = maze.walls(m)
        cells = len(m["cells"])
        # a perfect maze on a full 5 x 6 grid: every unit edge is a wall except the
        # cells - 1 passages and the two openings
        all_edges = 5 * 7 + 6 * 6
        self.assertEqual(len(walls), all_edges - (cells - 1) - 2)

    def test_fingerprint_differs(self):
        a = maze.make(maze.rect_mask(6, 7), random.Random(1), "left", "right")
        b = maze.make(maze.rect_mask(6, 7), random.Random(2), "left", "right")
        self.assertNotEqual(maze.fingerprint(a), maze.fingerprint(b))


if __name__ == "__main__":
    unittest.main()
