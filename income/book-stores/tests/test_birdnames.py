"""The bird-name comparison with an AOS checklist CSV (a small made-up file; no network)."""
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bookstores import birdnames  # noqa: E402

CSV = ("id,rank,common_name,status_accidental,status_extinct,status_hawaiian\n"
       "1,species,Steller's Jay,,,\n"
       "2,species,Bewick's Wren,,,\n"
       "3,species,Labrador Duck,,1,\n"
       "4,subspecies,Gray Jay,,,\n")


class BirdNamesTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.csv = os.path.join(self.dir, "checklist.csv")
        with open(self.csv, "w", encoding="utf-8") as handle:
            handle.write(CSV)
        os.makedirs(os.path.join(self.dir, "birdwatcher"))

    def tearDown(self):
        shutil.rmtree(self.dir)

    def write_puzzles(self, *groups):
        with open(os.path.join(self.dir, "birdwatcher", "puzzles.json"), "w", encoding="utf-8") as handle:
            json.dump({"puzzles": [{"names": list(g)} for g in groups]}, handle)

    def test_names_on_the_checklist_pass(self):
        self.write_puzzles(["Steller's Jay"], ["Bewick's Wren", "Steller's Jay"])
        self.assertTrue(birdnames.main(self.csv, self.dir))

    def test_a_missing_flagged_or_subspecies_name_fails(self):
        official = birdnames.checklist(self.csv)
        problems = birdnames.compare(["Gray Jay", "Labrador Duck", "Steller's Jay", "Canada Jay"], official)
        self.assertEqual(problems, [("Gray Jay", "not on the checklist"), ("Labrador Duck", "extinct"),
                                    ("Canada Jay", "not on the checklist")])
        self.write_puzzles(["Canada Jay"])
        self.assertFalse(birdnames.main(self.csv, self.dir))


if __name__ == "__main__":
    unittest.main()
