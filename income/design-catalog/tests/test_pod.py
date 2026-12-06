"""TeePublic art: line weight floor, graphite plus at most one accent, no words (only digit
glyphs from the stroke alphabet, and only where the design is about numbers), and valid
puzzle data behind every puzzle design."""
import os
import random
import re
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from designcat import puzzles as Z  # noqa: E402
from designcat import registry  # noqa: E402
from designcat.palettes import TP_ACCENTS, TP_INK  # noqa: E402
from designcat.sets import tp  # noqa: E402

FORBIDDEN = re.compile(r"<(text|tspan|image|foreignObject|font|use|style|script)\b")
NUMBER_DESIGNS = {"TP01", "TP03", "TP06", "TP07", "TP17"}


class PodArtTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        registry.load_all()
        cls.arts, cls.digit_text = {}, {}
        real = tp.digit_lines
        for spec in registry.pod_specs():
            seen = []

            def spy(text, *a, **k):
                seen.append(text)
                return real(text, *a, **k)

            with mock.patch.object(tp, "digit_lines", spy):
                cls.arts[spec.fid] = spec.fn(random.Random("unit-test:%s" % spec.fid))
            cls.digit_text[spec.fid] = seen

    def test_strokes_hold_the_floor(self):
        for fid, art in self.arts.items():
            ms = art.doc.min_stroke
            self.assertTrue(ms is None or ms >= tp.MIN_STROKE, (fid, ms))

    def test_graphite_plus_one_accent(self):
        accents = {c.lower() for c in TP_ACCENTS.values()}
        for fid, art in self.arts.items():
            extra = art.doc.colours - {TP_INK.lower()}
            self.assertLessEqual(len(extra), 1, fid)
            self.assertTrue(extra <= accents, fid)
            self.assertEqual(TP_ACCENTS[art.notes["accent"]].lower(), next(iter(extra)), fid)

    def test_no_words_in_the_art(self):
        for fid, art in self.arts.items():
            self.assertIsNone(FORBIDDEN.search(art.doc.to_string()), fid)
            for text in self.digit_text[fid]:
                self.assertTrue(text.isdigit(), (fid, text))
            if self.digit_text[fid]:
                self.assertIn(fid, NUMBER_DESIGNS)

    def test_transparent_artboard(self):
        for fid, art in self.arts.items():
            self.assertEqual((art.doc.width, art.doc.height), (5000, 5500))
            self.assertNotIn('id="background"', art.doc.to_string(), fid)

    def test_puzzle_data(self):
        p = self.arts["TP01"].puzzle
        self.assertEqual(sorted(p["solution"][:9]), list("123456789"))
        self.assertTrue(all(g in ("0", s) for g, s in zip(p["givens"], p["solution"])))
        self.assertEqual(Z.check_maze_record(self.arts["TP02"].puzzle), [])
        p = self.arts["TP03"].puzzle
        self.assertEqual(Z.nonogram_problems(p["picture"], p["rows"], p["cols"]), [])
        pieces = {k: [tuple(pt) for pt in v] for k, v in self.arts["TP04"].puzzle["pieces"].items()}
        self.assertEqual(Z.tangram_problems(pieces), [])
        self.assertEqual(Z.magic_problems(self.arts["TP06"].puzzle["square"]), [])


if __name__ == "__main__":
    unittest.main()
