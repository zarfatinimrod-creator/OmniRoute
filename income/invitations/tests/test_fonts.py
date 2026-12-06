import os
import unittest

from tests import _util  # noqa: F401
from invite import FONTS_DIR, fonts, templates

NIQQUD_SAMPLE = "אֲבִיגַיִל שׁוֹשַׁנָּה יְהוֹנָתָן"


class FontsTest(unittest.TestCase):
    def test_every_font_file_is_vendored_with_ofl(self):
        for key, (_family, files, _name) in fonts.FONTS.items():
            for rel, _w in files:
                self.assertTrue(os.path.isfile(fonts.font_path(rel)), rel)
                folder = os.path.join(FONTS_DIR, rel.split("/")[0])
                ofl = os.path.join(folder, "OFL.txt")
                self.assertTrue(os.path.isfile(ofl), folder)
                with open(ofl, encoding="utf-8", errors="replace") as fh:
                    self.assertIn("SIL OPEN FONT LICENSE", fh.read().upper())

    def test_no_unused_font_folders(self):
        used = {files[0][0].split("/")[0] for _f, files, _n in fonts.FONTS.values()}
        on_disk = {d for d in os.listdir(FONTS_DIR) if os.path.isdir(os.path.join(FONTS_DIR, d))}
        self.assertEqual(on_disk, used)

    def test_licence_rows_cover_all(self):
        self.assertEqual(len(fonts.licence_rows()), len(fonts.FONTS))

    def test_templates_use_registered_fonts(self):
        for t in templates.T.values():
            for key in t["fonts"].values():
                self.assertIn(key, fonts.FONTS)

    def test_niqqud_fallback_covers_niqqud(self):
        self.assertEqual(fonts.missing_chars(fonts.NIQQUD_FALLBACK, NIQQUD_SAMPLE), [])

    def test_hebrew_letters_and_digits_in_every_font(self):
        letters = "אבגדהוזחטיכלמנסעפצקרשתךםןףץ0123456789:.&"
        for key in fonts.FONTS:
            self.assertEqual(fonts.missing_chars(key, letters), [], key)


if __name__ == "__main__":
    unittest.main()
