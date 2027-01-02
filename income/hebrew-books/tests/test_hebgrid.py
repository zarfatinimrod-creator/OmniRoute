"""Word-search grids: placement, final forms, right-to-left direction, exactly once."""
import unittest

import support  # noqa: F401
from hebbooks import hebgrid, hebrew

WORDS = ["מלך", "שמים", "ארץ", "דבר", "בית", "יום"]
FORBIDDEN = ["יהוה", "אלהים", "עיר", "שנה", "אמר"]
FILLER = {ch: 1.0 for ch in hebrew.LETTERS + hebrew.FINALS}


def read(grid, placement):
    cells = hebgrid.cells_of(placement["row"], placement["col"], placement["dir"],
                             len(placement["word"]))
    return "".join(grid[r][c] for r, c in cells)


class GridTests(unittest.TestCase):
    def test_band_a_grid_is_fair(self):
        grid, placements, _ = hebgrid.make(WORDS, 9, "A", FILLER, FORBIDDEN, seed=3)
        self.assertEqual(hebgrid.problems(grid, placements, "A", FORBIDDEN), [])
        self.assertEqual(sorted(p["word"] for p in placements), sorted(WORDS))
        for p in placements:
            self.assertEqual(read(grid, p), p["word"])
            self.assertIn(p["dir"], ("L", "D"))
            self.assertEqual(len(hebgrid.distinct_hits(grid, p["word"])), 1)
        for word in FORBIDDEN:
            self.assertEqual(hebgrid.occurrences(grid, word), [])

    def test_every_band_keeps_its_directions(self):
        for band, seed in (("B", 5), ("C", 8)):
            grid, placements, _ = hebgrid.make(WORDS, 10, band, FILLER, FORBIDDEN, seed=seed)
            self.assertEqual(hebgrid.problems(grid, placements, band, FORBIDDEN), [])
            for p in placements:
                self.assertIn(p["dir"], hebgrid.BANDS[band])

    def test_forward_means_right_to_left(self):
        self.assertEqual(hebgrid.DIRS["L"], (0, -1))
        grid, placements, _ = hebgrid.make(WORDS, 9, "A", FILLER, FORBIDDEN, seed=11)
        across = [p for p in placements if p["dir"] == "L"]
        self.assertTrue(across)
        for p in across:
            row = grid[p["row"]]
            # the first letter sits in the higher column; reversing the row (reading it
            # from the right) shows the word in its own order
            self.assertIn(p["word"], "".join(reversed(row)))
            end = hebgrid.cells_of(p["row"], p["col"], "L", len(p["word"]))[-1]
            self.assertLess(end[1], p["col"])

    def test_filler_share(self):
        grid, placements, _ = hebgrid.make(WORDS, 9, "A", FILLER, FORBIDDEN, seed=3)
        used = set()
        for p in placements:
            used |= set(hebgrid.cells_of(p["row"], p["col"], p["dir"], len(p["word"])))
        self.assertGreaterEqual(1 - len(used) / 81.0, hebgrid.MIN_FILLER)

    def test_same_seed_same_grid(self):
        a = hebgrid.make(WORDS, 9, "A", FILLER, FORBIDDEN, seed=21)[0]
        b = hebgrid.make(WORDS, 9, "A", FILLER, FORBIDDEN, seed=21)[0]
        self.assertEqual(a, b)


class FairnessFaultTests(unittest.TestCase):
    def grid(self, rows):
        return [list(r) for r in rows]

    def test_word_found_twice_is_a_fault(self):
        g = self.grid(["ךלמאב", "גדהוז", "ךלמחט", "יכנסע", "פצקרש"])
        placed = [{"word": "מלך", "row": 0, "col": 2, "dir": "L"}]
        self.assertIn("מלך found 2 times", hebgrid.problems(g, placed, "A", []))

    def test_wrong_band_direction_is_a_fault(self):
        g = self.grid(["אבגדה", "וזחטי", "מלךכנ", "סעפצק", "רשתאב"])
        placed = [{"word": "מלך", "row": 2, "col": 0, "dir": "R"}]
        faults = hebgrid.problems(g, placed, "A", [])
        self.assertTrue(any("not allowed in band A" in f for f in faults), faults)

    def test_palindrome_counts_once(self):
        g = self.grid(["אבגדה", "וזחטי", "כנסעפ", "צקרשת", "ששששש"])
        hits = hebgrid.distinct_hits(g, "שש")
        self.assertEqual(len([h for h in hits if len(h[0]) == 2]), len(hits))
        g2 = self.grid(["אבגדה", "ותזתי", "כנסעפ", "צקרשך", "מלגדה"])
        self.assertEqual(len(hebgrid.distinct_hits(g2, "תזת")), 1)

    def test_accidental_word_is_a_fault_but_inside_a_word_is_not(self):
        g = self.grid(["םינבא", "גדהוז", "חטיכל", "רעמשס", "פצקתש"])
        placed = [{"word": "בנים", "row": 0, "col": 3, "dir": "L"}]
        # בן is not here; בני sits inside בנים and is allowed there
        self.assertEqual(hebgrid.problems(g, placed, "A", ["בני"]), [])
        # שמע reads right to left in row 3 (columns 3, 2, 1), outside any placed word
        self.assertIn("שמע appears by accident", hebgrid.problems(g, placed, "A", ["שמע"]))


class FinalFormTests(unittest.TestCase):
    def test_final_form_rule(self):
        self.assertTrue(hebrew.final_form_ok("מלך"))
        self.assertTrue(hebrew.final_form_ok("שלום"[:-1] + "ם"))
        self.assertFalse(hebrew.final_form_ok("שלומ"))     # base mem at the end
        self.assertFalse(hebrew.final_form_ok("ךלמ"))      # final kaf before the end
        self.assertFalse(hebrew.final_form_ok(""))

    def test_grid_refuses_bad_forms(self):
        for bad in ("שלומ", "ךלמ", "ab c", "אב"):
            with self.assertRaises(hebgrid.GridError):
                hebgrid.make([bad, "מלך"], 8, "A", FILLER, [], seed=1)

    def test_finals_stay_in_the_grid(self):
        grid, placements, _ = hebgrid.make(WORDS, 9, "A", FILLER, FORBIDDEN, seed=3)
        letters = {ch for row in grid for ch in row}
        self.assertLessEqual(letters, hebrew.ALL_CONSONANTS)
        for p in placements:
            if p["word"][-1] in hebrew.FINALS:
                self.assertEqual(read(grid, p)[-1], p["word"][-1])


if __name__ == "__main__":
    unittest.main()
