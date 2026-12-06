import json
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from puzzlebooks import wordsearch as ws

HERE = os.path.dirname(os.path.abspath(__file__))
NAMES = [
    "Blue Jay", "Osprey", "Cactus Wren", "Snowy Owl", "Bald Eagle", "Wood Duck",
    "Barn Swallow", "Green Heron", "King Eider", "Red Knot", "Lark Bunting", "Fish Crow",
]


def read(grid, placement):
    return "".join(grid[r][c] for r, c in ws.word_cells(placement))


class HiddenForm(unittest.TestCase):
    def test_strips_spaces_hyphens_apostrophes(self):
        self.assertEqual(ws.hidden_form("Chuck-will's-widow"), "CHUCKWILLSWIDOW")
        self.assertEqual(ws.hidden_form("Blue Jay"), "BLUEJAY")

    def test_length_limits(self):
        with self.assertRaises(ValueError):
            ws.hidden_form("Emu")
        with self.assertRaises(ValueError):
            ws.hidden_form("Black-throated Blue Warbler")


class Grids(unittest.TestCase):
    def build(self, band, seed=11):
        words = [ws.hidden_form(n) for n in NAMES]
        return ws.make(words, random.Random(seed), band=band, blocklist=ws.load_blocklist())

    def test_every_word_placed_exactly_once(self):
        for band in (1, 2, 3):
            puzzle = self.build(band)
            grid = puzzle["grid"]
            self.assertEqual(len(grid), 15)
            self.assertTrue(all(len(row) == 15 and row.isalpha() and row.isupper() for row in grid))
            self.assertEqual(len(puzzle["placements"]), len(NAMES))
            for placement in puzzle["placements"]:
                self.assertEqual(read(grid, placement), placement["word"])
                self.assertEqual(len(ws.find_all(grid, placement["word"])), 1)

    def test_directions_respect_the_band(self):
        for band in (1, 2, 3):
            for seed in range(5):
                puzzle = self.build(band, seed)
                used = {p["direction"] for p in puzzle["placements"]}
                self.assertTrue(used <= set(ws.BANDS[band]))
                if band == 1:
                    self.assertEqual(puzzle["diagonal"], 0)
                    self.assertEqual(puzzle["backward"], 0)
                if band == 2:
                    self.assertGreaterEqual(puzzle["diagonal"], 1)
                    self.assertEqual(puzzle["backward"], 0)
                if band == 3:
                    self.assertGreaterEqual(puzzle["diagonal"], 1)
                    self.assertGreaterEqual(puzzle["backward"], 2)

    def test_same_seed_same_grid(self):
        self.assertEqual(self.build(3, 5)["grid"], self.build(3, 5)["grid"])
        self.assertNotEqual(self.build(3, 5)["grid"], self.build(3, 6)["grid"])

    def test_words_never_share_a_line(self):
        puzzle = self.build(3)
        seen = {}
        for placement in puzzle["placements"]:
            axis = ws.AXIS[placement["direction"]]
            for cell in ws.word_cells(placement):
                self.assertNotIn((cell, axis), seen)
                seen[(cell, axis)] = placement["word"]

    def test_word_inside_another_is_refused(self):
        with self.assertRaises(ValueError):
            ws.make(["REDKNOT", "KNOT", "OSPREY", "MALLARD"], random.Random(1))


class Checks(unittest.TestCase):
    def grid_with(self, rows):
        return [list(r) for r in rows]

    def test_find_all_reads_eight_directions(self):
        grid = ["CATX", "XAXX", "XXTX", "XXXX"]
        self.assertEqual(len(ws.find_all(grid, "CAT")), 2)  # across and diagonal
        self.assertEqual(len(ws.find_all(grid, "TAC")), 2)  # the same two, backwards

    def test_repeat_is_reported(self):
        grid = ["WRENX", "XXXXX", "XXXXX", "XXXXX", "NERWX"]
        placement = {"word": "WREN", "row": 0, "col": 0, "direction": "right"}
        kinds = [f[0] for f in ws.problems(grid, [placement])]
        self.assertEqual(kinds, ["repeat"])

    def test_offensive_word_outside_a_listed_word_is_reported(self):
        bad = ws.load_blocklist()
        self.assertIn("DICK", bad)
        grid = ["DICKCISSEL", "XXXXXXXXXX"] + ["XXXXXXXXXX"] * 8
        placement = {"word": "DICKCISSEL", "row": 0, "col": 0, "direction": "right"}
        self.assertEqual(ws.problems(grid, [placement], blocklist=bad), [])
        grid[1] = "XXXDICKXXX"
        faults = ws.problems(grid, [placement], blocklist=bad)
        self.assertEqual([(f[0], f[1]) for f in faults], [("offensive", "DICK")])

    def test_stray_book_word_is_reported(self):
        grid = ["OSPREYXX", "XXXXXXXX", "XSORAXXX"] + ["XXXXXXXX"] * 5
        placement = {"word": "OSPREY", "row": 0, "col": 0, "direction": "right"}
        faults = ws.problems(grid, [placement], other_words=["SORA", "OSPREY"])
        self.assertEqual([(f[0], f[1]) for f in faults], [("stray", "SORA")])

    def test_blocklist_file_is_encoded(self):
        path = os.path.join(HERE, "..", "puzzlebooks", "blocklist.rot13.txt")
        with open(path, encoding="ascii") as handle:
            raw = handle.read().lower()
        for word in ws.load_blocklist()[:10]:
            self.assertNotIn("\n" + word.lower() + "\n", raw)


class Deal(unittest.TestCase):
    def test_deck_rules(self):
        with open(os.path.join(HERE, "..", "books", "birds.json"), encoding="utf-8") as handle:
            birds = json.load(handle)
        for habitat in birds["habitats"]:
            names = habitat["birds"]
            lists = ws.deal(names, [12] * 9, random.Random(7))
            flat = [n for chosen in lists for n in chosen]
            for chosen in lists:
                self.assertEqual(len(set(chosen)), 12)
            for a, b in zip(lists, lists[1:]):
                self.assertFalse(set(a) & set(b))
            uses = [flat.count(n) for n in names]
            self.assertLessEqual(max(uses) - min(uses), 2)

    def test_long_names_are_spread(self):
        with open(os.path.join(HERE, "..", "books", "birds.json"), encoding="utf-8") as handle:
            birds = json.load(handle)
        names = birds["habitats"][3]["birds"]
        lists = ws.deal(names, [11] * 8, random.Random(3))
        long_counts = [sum(1 for n in chosen if len(ws.hidden_form(n)) >= 14) for chosen in lists]
        self.assertLessEqual(max(long_counts) - min(long_counts), 3)


class BirdList(unittest.TestCase):
    def test_list_is_clean(self):
        with open(os.path.join(HERE, "..", "books", "birds.json"), encoding="utf-8") as handle:
            birds = json.load(handle)
        seen = set()
        for habitat in birds["habitats"]:
            self.assertGreaterEqual(len(habitat["birds"]), 28)
            for name in habitat["birds"]:
                hidden = ws.hidden_form(name)
                self.assertNotIn(hidden, seen, name)
                seen.add(hidden)
                self.assertRegex(name, r"^[A-Z][A-Za-z' -]+$")
        self.assertGreaterEqual(len(seen), 400)


if __name__ == "__main__":
    unittest.main()
