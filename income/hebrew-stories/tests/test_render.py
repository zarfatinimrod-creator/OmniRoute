"""Cover numbers, review rows, and the font cut (the font test needs $EHS_DATA, the font
cache with the pinned files; it is skipped otherwise and never downloads)."""
import os
import unittest

from helpers import fixture_book

from ehs import SUBTITLE, cover, fonts, preview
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

    def test_subtitle_matches_the_listing(self):
        lines = cover.subtitle_lines()
        self.assertEqual(lines, ["12 short stories with vowel points,",
                                 "glossaries, questions and translations"])
        self.assertEqual(" ".join(lines).lower(), SUBTITLE.lower())

    @unittest.skipUnless(os.path.exists(cover.SERIF_BOLD), "Liberation fonts not installed")
    def test_subtitle_fits(self):
        nums = cover.checks()
        self.assertLessEqual(nums["subtitle_max_width_px"], nums["text_width_limit_px"])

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


def tiny_font():
    """A minimal TrueType font named like the instancer leaves the Noto instances."""
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder([".notdef"])
    fb.setupCharacterMap({})
    fb.setupGlyf({".notdef": TTGlyphPen(None).glyph()})
    fb.setupHorizontalMetrics({".notdef": (500, 0)})
    fb.setupHorizontalHeader()
    fb.setupNameTable({"familyName": "Noto Serif Hebrew", "styleName": "Regular",
                       "uniqueFontIdentifier": "2.004;GOOG;NotoSerifHebrew-Regular",
                       "fullName": "Noto Serif Hebrew Regular",
                       "psName": "NotoSerifHebrew-Regular"})
    fb.setupOS2(fsSelection=0xC0)
    fb.setupPost()
    return fb.font


class StyleNamesTest(unittest.TestCase):
    def test_only_700_says_bold(self):
        regular, bold = tiny_font(), tiny_font()
        fonts.set_style(regular, 400)
        fonts.set_style(bold, 700)
        self.assertEqual(regular["name"].getDebugName(6), "NotoSerifHebrew-Regular")
        self.assertEqual(bold["name"].getDebugName(6), "NotoSerifHebrew-Bold")
        self.assertEqual(bold["name"].getDebugName(2), "Bold")
        self.assertEqual(bold["name"].getDebugName(4), "Noto Serif Hebrew Bold")
        self.assertEqual(bold["OS/2"].fsSelection & 0x60, 0x20)        # bold, not regular
        self.assertEqual(bold["head"].macStyle & 1, 1)
        self.assertEqual(regular["OS/2"].fsSelection & 0x60, 0x40)
        self.assertEqual(regular["head"].macStyle & 1, 0)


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
        bold = TTFont(io.BytesIO(fonts.static_subset(paths[fonts.VF], 700)))
        self.assertNotEqual(font["name"].getDebugName(6), bold["name"].getDebugName(6))
        self.assertFalse(font["OS/2"].fsSelection & 0x20 or font["head"].macStyle & 1)
        self.assertTrue(bold["OS/2"].fsSelection & 0x20 and bold["head"].macStyle & 1)


if __name__ == "__main__":
    unittest.main()
