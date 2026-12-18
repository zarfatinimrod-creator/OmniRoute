"""Hebrew runs: what a run may hold, and (with the pinned fonts) HarfBuzz shaping in visual
right-to-left order with marks that never advance."""
import unittest

import support
from hebbooks import crossrender, hebrew, hebtext


class RunRuleTests(unittest.TestCase):
    def test_letters_and_points_pass(self):
        self.assertEqual(hebrew.check_run("שָׁלוֹם"), "שָׁלוֹם")
        self.assertEqual(hebrew.consonants("שָׁלוֹם"), "שלום")

    def test_other_code_points_fail(self):
        for bad in ("shalom", "שלום!", "ש לום", "ב֑ר", "ָ"):
            with self.assertRaises(hebrew.HebrewError):
                hebrew.check_run(bad)

    def test_cantillation_is_stripped(self):
        self.assertEqual(hebrew.strip_cantillation("בְ֑ר"),
                         hebrew.nfd("בְר"))


class ShapingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fonts = support.fonts()

    def test_visual_order_is_right_to_left(self):
        glyphs = self.fonts["sans-400"].shape("שלום")
        self.assertEqual(len(glyphs), 4)
        clusters = [g.cluster for g in glyphs]
        self.assertEqual(clusters, sorted(clusters, reverse=True))   # last letter leftmost
        xs = [g.x for g in glyphs]
        self.assertEqual(xs, sorted(xs))

    def test_marks_do_not_advance(self):
        for name in ("sans-700", "serif-400", "serif-600"):
            glyphs = self.fonts[name].shape("שָׁלוֹם")
            marks = [g for g in glyphs if g.is_mark]
            self.assertTrue(marks, name)
            self.assertTrue(all(g.advance == 0 for g in marks), name)

    def test_shape_refuses_latin(self):
        with self.assertRaises(hebrew.HebrewError):
            self.fonts["sans-400"].shape("abc")

    def test_overlapping_contours_are_merged(self):
        # The variable fonts draw Alef as three overlapping strokes; the static instances
        # merge them, so an outlined trace letter shows no seams inside it.
        from fontTools.pens.recordingPen import RecordingPen
        for name in ("sans-700", "serif-400"):
            font = self.fonts[name]
            glyph = font.tt.getBestCmap()[ord("א")]
            pen = RecordingPen()
            font.glyphset[glyph].draw(pen)
            self.assertEqual(sum(op == "closePath" for op, _ in pen.value), 1, name)

    def test_alef_is_not_its_mirror(self):
        font = self.fonts["sans-700"]
        ink = crossrender.ours(font, "ב", px=200)
        self.assertGreater(ink.sum(), 1000)
        self.assertLess(crossrender.iou(ink, ink[:, ::-1], search=2), 0.9)
        self.assertGreater(crossrender.iou(ink, ink, search=0), 0.999)


if __name__ == "__main__":
    unittest.main()
