import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from designcat import puzzles as Z  # noqa: E402


def sudoku_valid(grid):
    rows = [grid[r * 9:(r + 1) * 9] for r in range(9)]
    cols = [grid[c::9] for c in range(9)]
    boxes = [[grid[(br + r) * 9 + bc + c] for r in range(3) for c in range(3)] for br in (0, 3, 6) for bc in (0, 3, 6)]
    return all(sorted(u) == list("123456789") for u in rows + cols + boxes)


def sudoku_count(grid, limit=2):
    """Number of solutions of an 81-char grid, stopping at `limit`."""
    cells = list(grid)
    cands = Z.sudoku_candidates("".join(cells))
    if not cands:
        return 1
    i = min(cands, key=lambda k: len(cands[k]))
    total = 0
    for d in cands[i]:
        cells[i] = str(d)
        total += sudoku_count("".join(cells), limit - total)
        if total >= limit:
            break
    return total


class SudokuTest(unittest.TestCase):
    def test_puzzle_has_one_solution_matching_givens(self):
        givens, solution = Z.sudoku_puzzle("unit-test")
        self.assertTrue(sudoku_valid(solution))
        self.assertTrue(all(g in ("0", s) for g, s in zip(givens, solution)))
        self.assertEqual(sudoku_count(givens), 1)

    def test_in_progress_entries_and_marks_are_honest(self):
        data = Z.sudoku_in_progress("unit-test-2", random.Random(4), entered=14, marked=10)
        state = list(data["givens"])
        for i, d in data["entries"].items():
            self.assertEqual(data["givens"][int(i)], "0")
            self.assertEqual(str(d), data["solution"][int(i)])
            state[int(i)] = str(d)
        cands = Z.sudoku_candidates("".join(state))
        for i, marks in data["marks"].items():
            self.assertEqual(marks, cands[int(i)])
            self.assertIn(int(data["solution"][int(i)]), marks)


class MazeTest(unittest.TestCase):
    def test_mazes_are_perfect_with_a_valid_path(self):
        for name, m in (
            ("circular", Z.circular_maze(random.Random(1), rings=10, base=6)),
            ("hex", Z.hex_maze(random.Random(2), 14, 13)),
            ("heart", Z.heart_maze(random.Random(3))),
        ):
            with self.subTest(name):
                rec = Z.maze_record(m)
                self.assertEqual(Z.check_maze_record(rec), [])

    def test_checker_catches_an_extra_passage(self):
        rec = Z.maze_record(Z.hex_maze(random.Random(5), 6, 5))
        a, b = rec["cells"][0], rec["cells"][1]
        rec["passages"].append([a, b] if [a, b] not in rec["passages"] else [rec["cells"][2], rec["cells"][3]])
        self.assertTrue(Z.check_maze_record(rec))

    def test_hex_neighbours_are_mutual(self):
        for r in range(6):
            for c in range(6):
                for nr, nc in Z.hex_neighbours(r, c):
                    self.assertIn((r, c), Z.hex_neighbours(nr, nc))


class CrosswordTest(unittest.TestCase):
    def test_grid_rules(self):
        rows = Z.crossword_grid(random.Random(7))
        self.assertEqual(len(rows), 15)
        self.assertEqual(Z.crossword_problems(rows), [])
        blacks = sum(r.count("#") for r in rows)
        self.assertTrue(34 <= blacks <= 42, blacks)

    def test_checker_catches_two_letter_words(self):
        rows = ["." * 5, "." * 5, "..#..", "." * 5, "." * 5]
        self.assertIn("word shorter than 3", Z.crossword_problems(rows))

    def test_numbering(self):
        # (0, 1) starts no word: the run below it is one cell long
        rows = ["...", ".#.", "..."]
        self.assertEqual(Z.crossword_numbers(rows), {(0, 0): 1, (0, 2): 2, (2, 0): 3})


class SmallPuzzleTest(unittest.TestCase):
    def test_magic_squares(self):
        self.assertEqual(Z.magic_problems(Z.magic_square_4(random.Random(8))), [])
        self.assertEqual(Z.magic_problems(Z.magic_square_3(random.Random(9))), [])
        self.assertTrue(Z.magic_problems([1, 2, 3, 4, 5, 6, 7, 8, 9]))

    def test_tangram_sets(self):
        self.assertEqual(Z.tangram_problems(Z.TANGRAM), [])
        self.assertEqual(Z.tangram_problems(Z.TANGRAM_SWAN), [])
        broken = dict(Z.TANGRAM)
        broken["square"] = [(3, 1), (4, 2), (3, 3), (2, 2.5)]
        self.assertTrue(Z.tangram_problems(broken))

    def test_dots_and_boxes_owners_match_sides(self):
        rec = Z.dots_and_boxes(random.Random(10), n=7, moves=62)
        self.assertEqual(Z.dots_problems(rec), [])
        rec["boxes"].append([0, 0, 1]) if not any(b[:2] == [0, 0] for b in rec["boxes"]) else rec["boxes"].pop()
        self.assertTrue(Z.dots_problems(rec))

    def test_nonogram_pictures_solve_uniquely(self):
        for pic in (Z.TEACUP, Z.CAT):
            grid, rows, cols = Z.nonogram_data(pic)
            self.assertEqual(Z.nonogram_problems(pic, rows, cols), [])
            self.assertEqual(len(rows), 15)
            self.assertEqual(len(cols), 15)

    def test_partial_nonogram_never_contradicts_the_picture(self):
        grid, _, _ = Z.nonogram_data(Z.CAT)
        state = Z.nonogram_partial(Z.CAT, 0.5)
        known = 0
        for r, row in enumerate(state):
            for c, v in enumerate(row):
                if v != -1:
                    known += 1
                    self.assertEqual(v, grid[r][c])
        self.assertGreater(known, 0.4 * 225)
        self.assertLess(known, 225)


if __name__ == "__main__":
    unittest.main()
