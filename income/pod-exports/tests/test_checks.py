import os
import tempfile
import unittest

from _kit import podexports  # noqa: F401
from PIL import Image

from podexports import checks


class Checks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def path(self, name):
        return os.path.join(self.tmp, name)

    def test_dpi_round_trip_reads_at_least_300(self):
        p = self.path("a.png")
        checks.save_png_dpi(Image.new("RGB", (20, 10), "white"), p, 300)
        dpi = checks.png_dpi(p)
        self.assertGreaterEqual(min(dpi), 300)
        self.assertLess(max(dpi), 300.1)

    def test_alpha_values(self):
        im = Image.new("RGBA", (4, 4), (0, 0, 0, 0))
        im.putpixel((1, 1), (10, 10, 10, 255))
        p = self.path("b.png")
        im.save(p)
        self.assertEqual(checks.alpha_values(p), [0, 255])
        im.putpixel((2, 2), (10, 10, 10, 128))
        im.save(p)
        self.assertEqual(checks.alpha_values(p), [0, 128, 255])

    def test_clear_margin_measures_each_side(self):
        im = Image.new("RGB", (100, 80), (1, 2, 3))
        for x in range(30, 61):
            for y in range(10, 41):
                im.putpixel((x, y), (200, 0, 0))
        p = self.path("c.png")
        im.save(p)
        self.assertEqual(checks.clear_margin(p, "#010203"), {"left": 30, "top": 10, "right": 39, "bottom": 39})

    def test_low_contrast_share(self):
        im = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
        for x in range(10):
            im.putpixel((x, 0), (20, 20, 20, 255))
        p = self.path("d.png")
        im.save(p)
        self.assertEqual(checks.low_contrast_share(p, "#111111"), 1.0)
        self.assertEqual(checks.low_contrast_share(p, "#ffffff"), 0.0)

    def test_ink_groups_merge_edge_shades(self):
        im = Image.new("RGBA", (100, 10), (0, 0, 0, 0))
        for x in range(60):
            im.putpixel((x, 0), (47, 47, 47, 255))
        for x in range(60, 70):
            im.putpixel((x, 0), (45, 46, 47, 255))
        for x in range(70, 100):
            im.putpixel((x, 0), (200, 85, 61, 255))
        p = self.path("e.png")
        im.save(p)
        inks = checks.ink_groups(p)
        self.assertEqual([(h, round(s, 2)) for h, s, _l in inks], [("#2f2f2f", 0.7), ("#c8553d", 0.3)])

    def test_switch_off_dark_garments_for_dark_line_art(self):
        from podexports import spreadshirt

        im = Image.new("RGBA", (100, 10), (0, 0, 0, 0))
        for x in range(70):
            im.putpixel((x, 0), (47, 47, 47, 255))
        for x in range(70, 100):
            im.putpixel((x, 0), (79, 134, 184, 255))
        p = self.path("f.png")
        im.save(p)
        off, keep = spreadshirt.switch_off(p)
        off, keep = dict(off), dict(keep)
        for dark in ("Black", "Navy", "Charcoal", "Burgundy", "Royal Blue"):
            self.assertIn(dark, off)
        for light in ("White", "Natural", "Light Pink"):
            self.assertIn(light, keep)
        self.assertIn("Turquoise", off)  # the blue fill melts into it
        self.assertEqual(len(off) + len(keep), len(spreadshirt.GARMENTS))

    def test_distance_is_symmetric_and_zero_for_same(self):
        from designcat import maskhash

        a = maskhash.from_hex("f" * 256)
        b = maskhash.from_hex("0" * 256)
        self.assertEqual(checks.distance(a, a), 0)
        self.assertEqual(checks.distance(a, b), checks.distance(b, a))


if __name__ == "__main__":
    unittest.main()
