"""Game text and store text: no emoji, no exclamation marks, no hype words, honest numbers,
and the store pages carry every field the stores ask for."""
import os
import re
import unittest

import pysolver
from helpers import GAME, LEVELS_JS, ROOT

import checks  # noqa: E402  (helpers put tools/ on sys.path)

STORE = os.path.join(ROOT, "store")


def read(name):
    return checks.read_text(os.path.join(STORE, name))


class TextTest(unittest.TestCase):
    def test_game_text(self):
        self.assertEqual(checks.check_game_text(GAME), [])

    def test_store_templates(self):
        self.assertEqual(checks.check_store_dir(STORE), [])

    def test_itch_game_page_fields(self):
        md = read("itch-game-page.md")
        for head in ("Title", "Short description or tagline", "Settings", "Tags", "Description"):
            self.assertTrue(checks.section(md, head), head)
        self.assertEqual(checks.section(md, "Title"), "Margin Line")
        self.assertEqual(len(checks.tag_list(md)), 10)
        settings = checks.section(md, "Settings")
        self.assertIn("$0 or donate", settings)
        self.assertRegex(settings, r"suggested donation \d+\.\d\d USD")
        self.assertIn("AI generation disclosure", settings)

    def test_portal_pages_fields(self):
        cg = read("crazygames.md")
        gd = read("gamedistribution.md")
        for md in (cg, gd):
            self.assertTrue(checks.section(md, "Description"))
            self.assertTrue(checks.tag_list(md))
        self.assertLessEqual(len(checks.tag_list(gd)), 5)
        self.assertTrue(checks.section(gd, "Instructions"))

    def test_pdf_page_matches_the_book(self):
        md = read("itch-pdf-page.md")
        for head in ("Title", "Short description or tagline", "Settings", "Tags", "Description"):
            self.assertTrue(checks.section(md, head), head)
        desc = checks.section(md, "Description")
        self.assertIn("120 sudoku", desc)
        self.assertIn("163 pages", desc)
        self.assertIn("paperback", desc)
        # The page itself tells the seller to drop the paperback line until it is on sale.
        self.assertIn("Remove it until then", checks.section(md, "Settings"))

    def test_every_build_command_names_the_brand(self):
        # Without --brand the build writes the default publisher into the game, so a written-down build
        # command that leaves it out makes a zip with the wrong copyright holder. The store texts are
        # followed later, for a zip that must match the ones already uploaded, so they also pin the
        # daily table's first day.
        found = {}
        for path in [os.path.join(ROOT, "README.md")] + sorted(
                os.path.join(STORE, f) for f in os.listdir(STORE) if f.endswith(".md")):
            text = checks.read_text(path).replace("\\\n", " ")
            cmds = [ln for ln in text.splitlines() if re.search(r"tools/build\.py\b.*--out\b", ln)]
            found[os.path.basename(path)] = cmds
            for cmd in cmds:
                self.assertIn("--brand", cmd, path)
                if path.startswith(STORE):
                    self.assertIn("--daily-start", cmd, path)
        self.assertTrue(found["README.md"])
        self.assertTrue(found["gamedistribution.md"])

    def test_numbers_in_the_game_page_are_filled_from_the_levels(self):
        data = pysolver.load_levels(LEVELS_JS)
        md = read("itch-game-page.md")
        self.assertIn("{{LEVELS}} levels in {{CHAPTER_WORD}} chapters", md)
        self.assertEqual(len(data["levels"]), 72)
        self.assertEqual(checks.number_word(len(data["chapters"])), "six")
        self.assertFalse(re.search(r"\b\d{3,} levels\b", md))


if __name__ == "__main__":
    unittest.main()
