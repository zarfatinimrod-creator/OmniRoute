"""Cover numbers, review rows, and the font cut (the font test needs $EHS_DATA, the font
cache with the pinned files; it is skipped otherwise and never downloads)."""
import os
import unittest

from helpers import fixture_book

from ehs import cover, fonts, preview
from ehs.text import nfc


class CoverTest(unittest.TestCase):
    def test_contrast(self):
        self.assertAlmostEqual(cover.contrast((255, 255, 255), (0, 0, 0)), 21.0, places=2)
        self.assertAlmostEqual(cover.contrast((10, 20, 30), (10, 20, 30)), 1.0)

    @unittest.skipUnless(os.path.exists(cover.SERIF_BOLD), "Liberation fonts not installed")
    def test_drawing_parameters(self):
        nums = cover.checks()
        self.assertGreaterEqual(nums["title_cap_height_px"], 120)
        self.assertGreaterEqual(nums["subtitle_size_px"], 55)
        self.assertGreaterEqual(nums["min_contrast"], 7.0)
        self.assertEqual((cover.W, cover.H, cover.DPI), (1600, 2560, 300))

    def test_iou(self):
        import numpy as np
        a = np.zeros((20, 20), bool)
        a[5:10, 5:10] = True
        self.assertAlmostEqual(cover.iou(a, a), 1.0)
        self.assertLess(cover.iou(a, np.zeros((20, 20), bool)), 0.01)


class ReviewRowsTest(unittest.TestCase):
    def test_rows_cover_story_and_list_forms(self):
        rows = preview.word_rows(fixture_book())
        forms = [r["form"] for r in rows]
        self.assertEqual(len(forms), len(set(forms)))
        self.assertEqual(forms[0], nfc("סוּס"))                 # the title comes first
        by_form = {r["form"]: r for r in rows}
        self.assertEqual(by_form[nfc("סוּס")]["count"], 2)
        self.assertEqual(by_form[nfc("לִרְאוֹת")]["first_story"], "list")
        self.assertEqual(by_form[nfc("תַּפּוּחַ")]["override"], "yes")
        self.assertTrue(all(r["english"] and r["translit"] for r in rows))

    def test_csv_has_bom_and_header(self):
        text = preview.words_csv(preview.word_rows(fixture_book()))
        self.assertTrue(text.startswith("﻿form,lemma,translit,override,english,count,"
                                        "first_story,ok_or_fix\n"))


@unittest.skipUnless(os.environ.get("EHS_DATA"), "set EHS_DATA to the font cache to run")
class FontTest(unittest.TestCase):
    def test_instances_are_deterministic_and_cover_hebrew(self):
        from fontTools.ttLib import TTFont
        import io
        paths = fonts.ensure(os.environ["EHS_DATA"], fetch=False)
        a = fonts.static_subset(paths[fonts.VF], 400)
        self.assertEqual(a, fonts.static_subset(paths[fonts.VF], 400))
        font = TTFont(io.BytesIO(a))
        cmap = font.getBestCmap()
        for code in list(range(0x05D0, 0x05EB)) + list(range(0x05B0, 0x05BD)) + [0x05C1, 0x05C2]:
            self.assertIn(code, cmap, hex(code))
        self.assertIn("GPOS", font)
        self.assertNotIn("fvar", font)


if __name__ == "__main__":
    unittest.main()
