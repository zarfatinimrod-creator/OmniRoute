import itertools
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from puzzlebooks import books, nonogram as ng, pdf_interior, registry  # noqa: E402

U, E, F = ng.UNKNOWN, ng.EMPTY, ng.FILLED

# small public test pictures (never pictures of the book)
CROSS = [".#.", "###", ".#."]
STAIRS = ["#....", "##...", "###..", "####.", "#####"]


def brute_force(clue, line):
    """Every filling of the line that matches the clue and the known squares."""
    out = []
    for bits in itertools.product((0, 1), repeat=len(line)):
        if ng.line_clue(bits) == list(clue) and all(k in (U, b) for k, b in zip(line, bits)):
            out.append(bits)
    return out


def random_lines(seed, count):
    rng = random.Random(seed)
    for _ in range(count):
        n = rng.randint(1, 10)
        truth = [F if rng.random() < 0.55 else E for _ in range(n)]
        line = [v if rng.random() < 0.35 else U for v in truth]
        yield ng.line_clue(truth), line


class Clues(unittest.TestCase):
    def test_runs_of_shaded_squares(self):
        self.assertEqual(ng.line_clue([1, 1, 0, 1, 0, 0, 1, 1, 1]), [2, 1, 3])
        self.assertEqual(ng.line_clue([0, 0, 0]), [])
        rows, cols = ng.clues(ng.parse(STAIRS))
        self.assertEqual(rows, [[1], [2], [3], [4], [5]])
        self.assertEqual(cols, [[5], [4], [3], [2], [1]])

    def test_bad_pictures_are_refused(self):
        with self.assertRaises(ValueError):
            ng.parse(["#x", ".."])
        with self.assertRaises(ValueError):
            ng.parse(["##", "#"])


class LineRules(unittest.TestCase):
    """The three rules against a brute-force enumerator on every line up to ten squares."""

    def test_rules_against_brute_force(self):
        checked = 0
        for clue, line in random_lines("rules", 4000):
            fillings = brute_force(clue, line)
            forced = [fillings[0][i] if all(f[i] == fillings[0][i] for f in fillings) else None
                      for i in range(len(line))]
            want = [line[i] if line[i] != U else (U if forced[i] is None else forced[i])
                    for i in range(len(line))]
            full = ng.rule_f(clue, line)
            self.assertEqual(full, want, (clue, line))  # F decides exactly the forced squares
            for rule in (ng.rule_s, ng.rule_b):
                out = rule(clue, line)
                for i in range(len(line)):
                    if out[i] != line[i]:  # S and B may decide less, never differently
                        self.assertEqual(out[i], want[i], (rule.__name__, clue, line))
            simple, basic = ng.rule_s(clue, line), ng.rule_b(clue, line)
            for i in range(len(line)):
                if basic[i] != line[i]:
                    self.assertEqual(simple[i], basic[i])  # B never decides what S does not
            checked += 1
        self.assertEqual(checked, 4000)

    def test_impossible_line_is_a_contradiction(self):
        with self.assertRaises(ng.Contradiction):
            ng.rule_f([3], [U, E, U, E])
        with self.assertRaises(ng.Contradiction):
            ng.rule_s([1], [F, U, F])

    def test_overlap_on_an_empty_line(self):
        self.assertEqual(ng.rule_b([7], [U] * 10), [U, U, U, F, F, F, F, U, U, U])
        self.assertEqual(ng.rule_b([4, 5], [U] * 10), [F] * 4 + [E] + [F] * 5)
        self.assertEqual(ng.rule_b([], [U] * 4), [E] * 4)

    def test_shaded_squares_pull_only_in_rule_s(self):
        line = [U, U, U, U, U, U, F, U, U, U]
        self.assertEqual(ng.rule_b([3], line), line)          # B ignores the shaded square
        self.assertEqual(ng.rule_s([3], line), [E, E, E, E, U, U, F, U, U, E])

    def test_placements(self):
        self.assertEqual(ng.leftmost([2, 1], [U] * 6), [0, 3])
        self.assertEqual(ng.rightmost([2, 1], [U] * 6), [2, 5])
        self.assertEqual(ng.leftmost([2], [E, U, E, U, U]), [3])


class Solver(unittest.TestCase):
    def test_two_solution_picture_is_rejected(self):
        twins = ["#.", ".#"]
        self.assertIsNone(ng.grade(twins))
        count, _ = ng.count_solutions(*ng.clues(ng.parse(twins)))
        self.assertEqual(count, 2)

    def test_line_solvable_picture_has_exactly_one_solution(self):
        for rows in (CROSS, STAIRS):
            grade = ng.grade(rows)
            self.assertIsNotNone(grade)
            count, solution = ng.count_solutions(grade["row_clues"], grade["col_clues"])
            self.assertEqual(count, 1)
            self.assertEqual(solution, ng.parse(rows))

    def test_demo_pictures_are_line_solvable(self):
        book = books.load_book("garden-nonograms")
        demo = books.load_demo(book)
        self.assertLessEqual(len(demo), 10)
        self.assertEqual(sorted(d["role"] for d in demo), ["back", "cover", "howto"])
        for d in demo:
            grade = ng.grade(d["rows"])
            self.assertIsNotNone(grade, d["name"])
            self.assertEqual(ng.count_solutions(grade["row_clues"], grade["col_clues"])[0], 1)

    def test_levels_follow_size_and_rule(self):
        # a 10 x 10 picture that rule B finishes alone is level 1
        stairs10 = ["#" * k + "." * (10 - k) for k in range(1, 11)]
        grade = ng.grade(stairs10)
        self.assertTrue(grade["basic_only"])
        self.assertEqual(grade["level"], 1)
        self.assertEqual(ng.LEVELS[(15, False)], 3)
        self.assertEqual(ng.LEVELS[(20, False)], 5)
        self.assertNotIn((10, False), ng.LEVELS)

    def test_a_picture_that_needs_rule_s(self):
        # the cover tulip: rule B stalls, rule S finishes it
        book = books.load_book("garden-nonograms")
        cover = next(d for d in books.load_demo(book) if d["role"] == "cover")
        grade = ng.grade(cover["rows"])
        self.assertFalse(grade["basic_only"])
        self.assertEqual(grade["level"], 3)
        stalled, _, _ = ng.solve(grade["row_clues"], grade["col_clues"], rules=("B",))
        self.assertFalse(ng.finished(stalled))

    def test_hint_names_the_line_the_first_sweep_shades_most(self):
        grade = ng.grade(STAIRS)
        self.assertEqual(grade["start"], {"line": "row", "number": 5, "shaded": 5, "decided": 5})
        self.assertIn("row 5", books.nonogram_hint(grade))


class Fingerprints(unittest.TestCase):
    def test_turns_and_mirrors_do_not_hide_a_copy(self):
        mirrored = [row[::-1] for row in STAIRS]
        turned = ["".join(r) for r in zip(*STAIRS[::-1])]
        self.assertEqual(ng.fingerprint(STAIRS), ng.fingerprint(mirrored))
        self.assertEqual(ng.fingerprint(STAIRS), ng.fingerprint(turned))
        self.assertNotEqual(ng.fingerprint(STAIRS), ng.fingerprint(CROSS))

    def test_registry_refuses_a_mirrored_picture_in_another_book(self):
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "registry.json")
            registry.record(path, "book-a", [ng.fingerprint(STAIRS)])
            with self.assertRaises(registry.DuplicateError):
                registry.record(path, "book-b", [ng.fingerprint([r[::-1] for r in STAIRS])])


class Layout(unittest.TestCase):
    def test_digit_width_matches_the_font(self):
        from puzzlebooks import layout

        if not layout.fonts_available():
            self.skipTest("Liberation fonts are not installed")
        layout.register_fonts()
        for digit in "0123456789":
            self.assertAlmostEqual(layout.text_width(digit, "Sans-Bold", 16),
                                   pdf_interior.DIGIT_EM * 16, places=2)

    def test_twenty_by_twenty_with_ten_blocks_in_a_row_does_not_fit(self):
        crowded = ["#." * 10] + ["#" * 20] + ["." * 20] * 18
        rows, cols = ng.clues(ng.parse(crowded))
        self.assertEqual(rows[0], [1] * 10)
        self.assertFalse(pdf_interior.nonogram_fits(rows, cols))
        plain = ["#" * 20] + ["." * 20] * 19
        self.assertTrue(pdf_interior.nonogram_fits(*ng.clues(ng.parse(plain))))

    def test_generator_rejects_pictures_that_do_not_fit_or_repeat(self):
        crowded = {"name": "crowded", "rows": ["#." * 10] + ["#" * 20] * 19}
        twins = {"name": "twins", "rows": ["#.", ".#"]}
        usable, rejected = books.grade_pictures(
            [crowded, twins, {"name": "stairs", "rows": STAIRS},
             {"name": "copy", "rows": [r[::-1] for r in STAIRS]}],
            fits=lambda g: pdf_interior.nonogram_fits(g["row_clues"], g["col_clues"]))
        self.assertEqual(usable, [])  # 5 x 5 has no level; the rest are rejected for cause
        self.assertIn("twins", rejected["needs more than one line at a time"])
        self.assertIn("stairs", rejected["size and rules match no level"])
        self.assertIn("crowded", rejected["clues do not fit the page at 16 pt"])


if __name__ == "__main__":
    unittest.main()
