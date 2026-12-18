import random
import unittest

from helpers import ROOT  # noqa: F401

from abooks import book as bookmod
from abooks import words


class WordSearchTest(unittest.TestCase):
    def check_book(self, slug, seed):
        book = bookmod.load(slug)
        puzzles = words.build(book, random.Random(seed))
        self.assertEqual(len(puzzles), 12)
        every = bookmod.all_words(book)
        for p in puzzles:
            self.assertEqual(words.problems(p, every), [], p["words"])
            size, count = words.LEVELS[p["level"]]
            self.assertEqual(len(p["words"]), count)
            self.assertEqual(len(set(p["words"])), count)
            self.assertTrue(all(len(w) <= size for w in p["words"]))
            self.assertTrue(all(pl["direction"] in ("right", "down") for pl in p["placements"]))
        self.assertEqual([p["level"] for p in puzzles], [1] * 4 + [2] * 4 + [3] * 4)
        return puzzles

    def test_passover(self):
        puzzles = self.check_book("passover", 7)
        used = {w for p in puzzles for w in p["words"]}
        self.assertGreaterEqual(len(used), 20)

    def test_purim_has_four_distinct_theme_puzzles(self):
        puzzles = self.check_book("purim", 7)
        themes = [p for p in puzzles if p["kind"] == "theme"]
        self.assertEqual(len(themes), 4)
        self.assertEqual(len({p["label"] for p in themes}), 4)
        self.assertEqual(len({tuple(sorted(p["words"])) for p in themes}), 4)
        for a in themes:                       # no two theme lists are near copies
            for b in themes:
                if a is not b:
                    self.assertLessEqual(len(set(a["words"]) & set(b["words"])), 1)
        self.assertIn("ESTHER", themes[0]["words"])
        self.assertIn("MORDECHAI", themes[0]["words"])
        labels = [p["label"] for p in puzzles]
        self.assertEqual(len(set(labels)), 12)
        self.assertIn("Word Search 8", labels)

    def test_problems_catch_a_diagonal(self):
        book = bookmod.load("passover")
        p = words.build(book, random.Random(3))[0]
        bad = dict(p, placements=[dict(p["placements"][0], direction="down-right")]
                   + p["placements"][1:])
        self.assertTrue(words.problems(bad, bookmod.all_words(book)))

    def test_deal_spreads_words(self):
        lists = words.deal(["APPLE", "BREAD", "CHAIR", "DOORS", "EAGLE", "FROGS", "GRAPE", "HOUSE",
                            "IGLOO", "JELLY", "KITES", "LEMON"],
                           [{"level": 1}] * 4, random.Random(1))
        counts = {}
        for chosen in lists:
            for w in chosen:
                counts[w] = counts.get(w, 0) + 1
        self.assertLessEqual(max(counts.values()) - min(counts.values()), 1)


if __name__ == "__main__":
    unittest.main()
