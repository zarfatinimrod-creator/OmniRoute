"""Colour maths, the group recolour, the seam rule and the file finish. No network, no browser."""

import os
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dpaper import colour, tiles  # noqa: E402

SVG = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<svg xmlns="http://www.w3.org/2000/svg" width="4800" height="3200" viewBox="0 0 4800 3200">\n'
    '<g id="background"><path d="M0 0H4800V3200H0Z" fill="#111111"/></g>\n'
    '<g id="lines"><path d="M0 0L10 10" stroke="#222222" fill="none"/><path d="M5 5" fill="#333333"/></g>\n'
    "</svg>\n"
)


class ColourTest(unittest.TestCase):
    def test_contrast_and_delta(self):
        self.assertAlmostEqual(colour.contrast("#000000", "#ffffff"), 21.0, places=3)
        self.assertEqual(colour.delta_e("#abcdef", "#abcdef"), 0)
        self.assertGreater(colour.delta_e("#000000", "#ffffff"), 99)

    def test_recolour_replaces_every_hex_in_each_group(self):
        out = colour.recolour_groups(SVG, {"background": "#f5efe2", "lines": "#5b7560"})
        self.assertEqual(colour.colours_in(out), {"#f5efe2", "#5b7560"})
        self.assertEqual(colour.svg_groups(out), ["background", "lines"])

    def test_recolour_refuses_unknown_and_missing_groups(self):
        with self.assertRaises(ValueError):
            colour.recolour_groups(SVG, {"background": "#ffffff"})
        with self.assertRaises(ValueError):
            colour.recolour_groups(SVG, {"background": "#ffffff", "lines": "#000000", "extra": "#123456"})
        with self.assertRaises(ValueError):
            colour.recolour_groups(SVG, {"background": "#ffffff", "lines": "red"})

    def test_recolour_refuses_colours_outside_groups_and_nesting(self):
        outside = SVG.replace("</svg>", '<path d="M1 1" fill="#444444"/></svg>')
        with self.assertRaises(ValueError):
            colour.recolour_groups(outside, {"background": "#ffffff", "lines": "#000000"})
        nested = SVG.replace('<g id="lines">', '<g id="lines"><g>')
        with self.assertRaises(ValueError):
            colour.recolour_groups(nested, {"background": "#ffffff", "lines": "#000000"})


class TilesTest(unittest.TestCase):
    def periodic(self, w, h, period):
        x = np.arange(w)
        y = np.arange(h)
        # peaks at the edges, like a drawn tile whose join falls between motifs
        v = 127 + 120 * np.cos(2 * np.pi * x[None, :] / period) * np.cos(2 * np.pi * y[:, None] / period)
        return np.repeat(v[:, :, None], 3, axis=2).astype(np.uint8)

    def test_seamless_array_passes(self):
        img = self.periodic(400, 400, 100)
        self.assertTrue(tiles.seam_ok(img))
        two = np.array(tiles.tiled(Image.fromarray(img), 2, 2))
        self.assertTrue(tiles.seam_ok(two, [400], [400]))

    def test_broken_wrap_fails(self):
        img = self.periodic(400, 400, 100)
        img[:, :200] = 255 - img[:, :200]  # a hard edge at the wrap join and in the middle
        self.assertFalse(tiles.seam_ok(img))

    def test_broken_inner_join_fails(self):
        img = self.periodic(400, 300, 100)
        img[:, 200:] = np.roll(img[:, 200:], 37, axis=0)  # the second copy shifted
        self.assertFalse(tiles.seam_ok(img, joins_x=[200]))

    def test_joins_need_whole_pixels(self):
        self.assertEqual(tiles.joins(3600, 3), [1200, 2400])
        self.assertEqual(tiles.joins(3600, 1), [])
        with self.assertRaises(ValueError):
            tiles.joins(3600, 7)

    def test_repeat_svg_and_tile_size(self):
        rep = tiles.repeat_svg(SVG, 2, 3)
        self.assertIn('viewBox="0 0 9600 9600"', rep)
        self.assertEqual(rep.count("<use "), 6)
        self.assertEqual(tiles.svg_size(rep), (9600.0, 9600.0))
        self.assertEqual(tiles.repeat_svg(SVG, 1, 1), SVG)
        self.assertEqual(tiles.tile_px(SVG), (1800, 1200))
        square = SVG.replace("4800 3200", "4000 4000")
        self.assertEqual(tiles.tile_px(square), (1800, 1800))

    def test_jpg_and_png_carry_300_dpi_and_srgb(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "src.png")
            Image.fromarray(self.periodic(120, 120, 60)).save(src)
            jpg = tiles.save_jpg(src, os.path.join(d, "a.jpg"))
            png = tiles.save_png(src, os.path.join(d, "a.png"))
            for path, fmt in ((jpg, "JPEG"), (png, "PNG")):
                with Image.open(path) as im:
                    self.assertEqual(im.format, fmt)
                    self.assertEqual(tuple(round(v) for v in im.info["dpi"]), (300, 300))
                    self.assertIn("sRGB", tiles.icc_description(im.info["icc_profile"]))
            again = tiles.save_jpg(src, os.path.join(d, "b.jpg"))
            self.assertEqual(tiles.sha256(jpg), tiles.sha256(again))

    def test_coverage_sums_to_one(self):
        img = np.zeros((10, 10, 3), dtype=np.uint8)
        img[:, 5:] = 250
        cov = tiles.coverage(img, ["#000000", "#ffffff"])
        self.assertAlmostEqual(cov["#000000"], 0.5)
        self.assertAlmostEqual(sum(cov.values()), 1.0)


if __name__ == "__main__":
    unittest.main()
