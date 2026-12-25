import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from puzzlebooks import grader, sudoku

# Fixed puzzles, one per rung, made once with public test seeds (not the seeds of
# any published book). The grader must keep giving them the same rung.
RUNG = {
    1: "069054008100906070704008396007580100006207900005043700693800401070405009500390620",
    2: "070058903052943607000000050000500001049201870100007000080000000304895760905370080",
    3: "001000090600003010040092800030200040700406008050008020005980070060700001070000500",
    4: "009020800000900750700000192090004600000259000004700010962000003075008000008040900",
    5: "018000000000540080900600007000050320600000005097020000300002001050078000000000640",
}
# One solution, but beyond pairs, triples and wings: a person would have to guess.
NEEDS_GUESSING = "000100005050009320093000000000060001800400050000700098010208000600001003000070200"


def independent_solutions(grid, limit=2):
    """A third, deliberately naive solver used only to check the other two."""
    grid = list(grid)

    def ok(i, d):
        r, c = divmod(i, 9)
        for k in range(9):
            if grid[r * 9 + k] == d or grid[k * 9 + c] == d:
                return False
        br, bc = r - r % 3, c - c % 3
        return all(grid[(br + a) * 9 + bc + b] != d for a in range(3) for b in range(3))

    found = []

    def go():
        if len(found) >= limit:
            return
        best, options = -1, None
        for i in range(81):
            if grid[i] == 0:
                opts = [d for d in range(1, 10) if ok(i, d)]
                if options is None or len(opts) < len(options):
                    best, options = i, opts
                    if len(opts) <= 1:
                        break
        if best < 0:
            found.append(list(grid))
            return
        for d in options:
            grid[best] = d
            go()
            grid[best] = 0

    go()
    return found


class Counter(unittest.TestCase):
    def test_full_grid_has_one_solution(self):
        full = sudoku.random_solution(random.Random(3))
        self.assertTrue(sudoku.is_valid_solution(full))
        self.assertEqual(sudoku.count_solutions(full), 1)

    def test_empty_grid_has_many(self):
        self.assertEqual(sudoku.count_solutions([0] * 81, 2), 2)
        self.assertEqual(sudoku.count_solutions([0] * 81, 5), 5)

    def test_two_solutions_detected(self):
        full = sudoku.random_solution(random.Random(4))
        # blank two digits everywhere: at least two ways to put them back
        twin = [0 if d in (1, 2) else d for d in full]
        self.assertEqual(sudoku.count_solutions(twin, 2), 2)
        self.assertIsNone(sudoku.solve(twin))

    def test_clash_in_givens(self):
        grid = [0] * 81
        grid[0] = grid[1] = 5
        self.assertEqual(sudoku.count_solutions(grid), 0)

    def test_agrees_with_naive_solver(self):
        for text in list(RUNG.values()) + [NEEDS_GUESSING]:
            grid = sudoku.from_string(text)
            naive = independent_solutions(grid)
            self.assertEqual(len(naive), 1)
            self.assertEqual(sudoku.count_solutions(grid), 1)
            self.assertEqual(sudoku.solve(grid), naive[0])


class Generator(unittest.TestCase):
    def test_generated_puzzles_are_unique_and_valid(self):
        made = 0
        for level, low, high in ((1, 38, 42), (2, 32, 36), (3, 24, 81)):
            for k in range(60):
                puzzle = sudoku.make_puzzle("unit:%d:%d" % (level, k), level, low, high)
                if puzzle is None:
                    continue
                made += 1
                givens = sudoku.from_string(puzzle["givens"])
                solution = sudoku.from_string(puzzle["solution"])
                self.assertTrue(sudoku.is_valid_solution(solution))
                self.assertEqual(len(independent_solutions(givens)), 1)
                self.assertEqual(independent_solutions(givens)[0], solution)
                self.assertTrue(all(g in (0, s) for g, s in zip(givens, solution)))
                self.assertEqual(puzzle["level"], level)
                self.assertTrue(low <= puzzle["clues"] <= high)
                break
        self.assertEqual(made, 3)

    def test_same_seed_same_puzzle(self):
        a = sudoku.make_puzzle("unit:repeat", 1, 38, 42)
        b = sudoku.make_puzzle("unit:repeat", 1, 38, 42)
        self.assertEqual(a["givens"], b["givens"])

    def test_givens_are_rotationally_symmetric(self):
        puzzle = sudoku.make_puzzle("unit:repeat", 1, 38, 42)
        g = puzzle["givens"]
        self.assertTrue(all((g[i] == "0") == (g[80 - i] == "0") for i in range(81)))


class Canonical(unittest.TestCase):
    def test_rotation_and_renaming_do_not_hide_a_copy(self):
        full = sudoku.random_solution(random.Random(9))
        rotated = [full[i] for i in sudoku.SYMMETRIES[1]]
        swap = {d: (d % 9) + 1 for d in range(1, 10)}
        renamed = [swap[d] for d in rotated]
        self.assertEqual(sudoku.canonical(full), sudoku.canonical(rotated))
        self.assertEqual(sudoku.fingerprint(full), sudoku.fingerprint(renamed))

    def test_different_grids_differ(self):
        a = sudoku.random_solution(random.Random(1))
        b = sudoku.random_solution(random.Random(2))
        self.assertNotEqual(sudoku.fingerprint(a), sudoku.fingerprint(b))


class Grader(unittest.TestCase):
    def test_known_puzzles_keep_their_rung(self):
        for level, text in RUNG.items():
            result = grader.grade(sudoku.from_string(text))
            self.assertIsNotNone(result)
            self.assertEqual(result["level"], level)
            self.assertEqual(result["solution"], sudoku.solve(sudoku.from_string(text)))

    def test_lower_rules_get_stuck(self):
        for level, text in RUNG.items():
            grid = sudoku.from_string(text)
            self.assertTrue(grader.solvable(grid, level))
            if level > 1:
                self.assertFalse(grader.solvable(grid, level - 1))

    def test_puzzle_needing_guessing_is_rejected(self):
        grid = sudoku.from_string(NEEDS_GUESSING)
        self.assertEqual(sudoku.count_solutions(grid), 1)
        self.assertIsNone(grader.grade(grid))
        self.assertFalse(grader.solvable(grid))

    def test_every_step_is_true(self):
        """No step may place a wrong digit or remove the right candidate."""
        for text in RUNG.values():
            grid = sudoku.from_string(text)
            solution = sudoku.solve(grid)
            for step in grader.grade(grid)["steps"]:
                if step.get("place"):
                    cell, digit = step["place"]
                    self.assertEqual(solution[cell], digit)
                for cell, digit in step.get("elim", ()):
                    self.assertNotEqual(solution[cell], digit)

    def test_score_is_sum_of_weights(self):
        result = grader.grade(sudoku.from_string(RUNG[3]))
        self.assertEqual(result["score"], sum(grader.WEIGHT[s["t"]] for s in result["steps"]))
        self.assertIn("pointing", result["techniques"])

    def test_broken_puzzle_is_rejected(self):
        grid = sudoku.from_string(RUNG[1])
        empty = grid.index(0)
        row = empty // 9 * 9
        clash = next(grid[i] for i in range(row, row + 9) if grid[i])
        grid[empty] = clash
        self.assertIsNone(grader.grade(grid))


if __name__ == "__main__":
    unittest.main()
