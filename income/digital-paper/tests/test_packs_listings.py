"""The eight packs, their colours and their listing text against Creative Fabrica's product rules."""

import csv
import io
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import dpaper  # noqa: E402
from dpaper import colour, listings  # noqa: E402
from dpaper.packs import PACKS, by_id  # noqa: E402

import build  # noqa: E402


class PacksTest(unittest.TestCase):
    def test_eight_packs_of_six_colourways(self):
        self.assertEqual(len(PACKS), 8)
        self.assertEqual(len({p.pid for p in PACKS}), 8)
        self.assertEqual(len({p.generator for p in PACKS}), 8)
        self.assertEqual(len({p.stem for p in PACKS}), 8)
        for p in PACKS:
            self.assertEqual(len(p.colourways), 6, p.pid)
            self.assertEqual(len(set(p.colourway_names())), 6, p.pid)
            self.assertIn("background", p.roles, p.pid)

    def test_every_colourway_colours_every_group(self):
        for p in PACKS:
            for i in range(6):
                gc = p.group_colours(i)
                self.assertEqual(set(gc), set(p.roles), p.pid)
                for c in gc.values():
                    self.assertRegex(c, r"^#[0-9a-f]{6}$")

    def test_inks_stand_off_the_ground(self):
        for p in PACKS:
            self.assertGreaterEqual(min(build.min_ground_delta(p)), build.MIN_DELTA_E, p.pid)

    def test_colour_problems_catch_a_reused_colour(self):
        p = PACKS[0]
        reused = p.colourways[0][2]["ground"]
        self.assertTrue(build.colour_problems(p, {reused}))
        self.assertEqual(build.colour_problems(p, set()), [])

    def test_file_names_are_descriptive(self):
        for p in PACKS:
            for i in range(6):
                self.assertRegex(p.file_stem(i), r"^[A-Z][A-Za-z]*(_[A-Z][A-Za-z]*)+$")
        self.assertEqual(by_id("p1").file_stem(5), "Garden_Trellis_Dove_Grey")

    def test_repeats_meet_on_whole_pixels(self):
        for p in PACKS:
            nx, ny = p.repeats
            self.assertEqual(3600 % nx, 0)
            self.assertEqual(3600 % ny, 0)

    def test_mock_colours_are_rgb(self):
        for p in PACKS:
            accent, ink = build.mock_colours(p)
            self.assertEqual(len(accent), 3)
            darkest = min(p.colourways[0][2].values(), key=colour.luminance)
            self.assertEqual(ink, colour.rgb(darkest))


class ListingsTest(unittest.TestCase):
    def test_every_listing_is_clean(self):
        for p in PACKS:
            self.assertEqual(listings.listing_problems(p), [], p.pid)

    def test_names_carry_no_category_words(self):
        for bad in ("Floral Digital Paper", "Leaf Pattern", "Star Backgrounds", "Clover Bundle", "Sky Texture"):
            self.assertIsNotNone(listings.NAME_BANNED.search(bad), bad)
        for p in PACKS:
            self.assertIsNone(listings.NAME_BANNED.search(p.name), p.name)

    def test_description_lists_formats_size_dpi_seamless_and_ai_line(self):
        p = by_id("p6")
        p.notes["tile_px"] = (1800, 1200)
        d = listings.description_for(p)
        for part in ("6 JPG files, 3600 x 3600 px, 12 x 12 in at 300 DPI", "6 seamless PNG tiles, 1800 x 1200 px",
                     "repeats seamlessly", dpaper.HONEST_LINE):
            self.assertIn(part, d)
        self.assertIsNone(listings.TEXT_BANNED.search(d))
        p.notes.pop("tile_px")

    def test_banned_words_are_caught(self):
        for bad in ("Only $3", "free for commercial use", "hand-drawn", "visit www.example.com", "best seller"):
            self.assertIsNotNone(listings.TEXT_BANNED.search(bad), bad)

    def test_tags(self):
        for p in PACKS:
            tags = listings.tags_for(p)
            self.assertTrue(10 <= len(tags) <= 15, p.pid)
            self.assertEqual(len(tags), len(set(tags)))
            self.assertIn("seamless", tags)

    def test_csv_and_paste_sheet(self):
        zips = {p.pid: p.name.replace(" ", "_") + ".zip" for p in PACKS}
        prev = {p.pid: ["%s_%d.jpg" % (p.stem, n) for n in range(1, 5)] for p in PACKS}
        files = {p.pid: [p.file_stem(i) + ".jpg" for i in range(6)] for p in PACKS}
        rows = list(csv.reader(io.StringIO(listings.to_csv(PACKS, zips, prev, files))))
        self.assertEqual(rows[0], listings.CSV_HEADER)
        self.assertEqual(len(rows), 9)
        self.assertTrue(all(r[3] == "Backgrounds" for r in rows[1:]))
        sheet = listings.paste_sheet(PACKS, zips, prev, {p.pid: "day 1" for p in PACKS})
        self.assertEqual(sheet.count(dpaper.HONEST_LINE), 8)
        self.assertNotRegex(sheet, r"https?://")
        self.assertEqual(len(re.findall(r"^## ", sheet, re.M)), 8)


if __name__ == "__main__":
    unittest.main()
