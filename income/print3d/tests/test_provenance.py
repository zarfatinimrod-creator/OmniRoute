"""C11: Hebrew geometry comes only from strokes.json; no font file is opened by geometry code."""
import builtins
import hashlib
import io
import os
import unittest
from unittest import mock

from _paths import ROOT  # noqa: F401
from print3d import strokes

FONT_EXT = (".ttf", ".otf", ".woff", ".woff2", ".ttc", ".pfb")


class Provenance(unittest.TestCase):
    def test_geometry_opens_no_font(self):
        opened = []
        real_open, real_io_open, real_os_open = builtins.open, io.open, os.open

        def spy(file, *a, **k):
            opened.append(str(file))
            return real_open(file, *a, **k)

        def spy_os(path, *a, **k):
            opened.append(str(path))
            return real_os_open(path, *a, **k)

        strokes._cache.clear()
        with mock.patch("builtins.open", spy), mock.patch("io.open", spy), \
                mock.patch("os.open", spy_os):
            from print3d.designs import cutter, dreidel, giftbox, mezuzah, tiles, tzedakah
            for ch in strokes.ORDER:
                strokes.letter_shape(ch, 70, 14)
            strokes.word_shape("פורים שמח", 13, 2.4)
            cutter.make("ם", "M")
            tiles.tile("ש", magnet=True)
            dreidel.make("abroad")
            mezuzah.body(7)
            giftbox.lid_part()
            tzedakah.make_all()
        self.assertTrue(any(p.endswith("strokes.json") for p in opened), opened)
        self.assertEqual([p for p in opened if p.lower().endswith(FONT_EXT)], [])
        del real_io_open

    def test_hash_is_the_file_hash(self):
        with open(strokes.strokes_path(), "rb") as fh:
            self.assertEqual(strokes.sha256(), hashlib.sha256(fh.read()).hexdigest())

    def test_strokes_file_is_the_clean_room_one(self):
        data = strokes.load()
        self.assertEqual(len(strokes.ORDER), 27)
        self.assertNotIn("font", data if isinstance(data, dict) else {})
        prov = os.path.join(os.path.dirname(strokes.strokes_path()), "PROVENANCE.md")
        self.assertTrue(os.path.exists(prov))


if __name__ == "__main__":
    unittest.main()
