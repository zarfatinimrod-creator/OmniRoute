import os
import shutil
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sfpatterns import tiles  # noqa: E402


def periodic(w, h):
    x = np.arange(w)[None, :]
    y = np.arange(h)[:, None]
    v = 128 + 100 * np.cos(2 * np.pi * 3 * x / w) * np.cos(2 * np.pi * 2 * y / h)
    return np.repeat(v[:, :, None], 3, axis=2).astype(np.uint8)


class Seam(unittest.TestCase):
    def test_periodic_image_passes(self):
        self.assertTrue(tiles.seam_ok(periodic(120, 80)))

    def test_broken_wrap_fails(self):
        x = np.arange(120)[None, :].repeat(80, axis=0)
        ramp = (x * 2).astype(np.uint8)  # smooth inside, a jump of 238 where it wraps
        img = np.repeat(ramp[:, :, None], 3, axis=2)
        self.assertFalse(tiles.seam_ok(img))
        stats = tiles.seam_stats(img)
        self.assertGreater(stats["x"][0], stats["x"][1])


class Previews(unittest.TestCase):
    def test_repeat_preview_is_exact_paste_of_reduced_tile(self):
        tile = Image.fromarray(periodic(12, 8))
        prev = tiles.repeat_preview(tile, 3, 2)
        self.assertEqual(prev.size, (18, 12))
        cell = np.array(tile.reduce(2))
        arr = np.array(prev)
        for i in range(3):
            for j in range(3):
                self.assertTrue((arr[j * 4 : (j + 1) * 4, i * 6 : (i + 1) * 6] == cell).all())
        # equals reducing the full repeat (no resampling across the joins)
        full = Image.new("RGB", (36, 24))
        for i in range(3):
            for j in range(3):
                full.paste(tile, (i * 12, j * 8))
        self.assertTrue((np.array(full.reduce(2)) == arr).all())

    def test_factor_must_divide(self):
        with self.assertRaises(ValueError):
            tiles.repeat_preview(Image.new("RGB", (10, 10)), 2, 3)


class Finish(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_print_png_is_rgb_srgb_150dpi_and_deterministic(self):
        src = os.path.join(self.tmp, "cap.png")
        Image.new("RGBA", (30, 20), (10, 20, 30, 255)).save(src)
        a, b = os.path.join(self.tmp, "a.png"), os.path.join(self.tmp, "b.png")
        tiles.finish_png(src, a)
        tiles.finish_png(src, b)
        with Image.open(a) as im:
            self.assertEqual(im.mode, "RGB")
            self.assertEqual(tuple(round(v) for v in im.info["dpi"]), (150, 150))
            self.assertIn("sRGB", tiles.icc_description(im.info["icc_profile"]))
        self.assertEqual(tiles.sha256(a), tiles.sha256(b))
        self.assertEqual(tiles.srgb_icc(), tiles.srgb_icc())


class Coverage(unittest.TestCase):
    def test_nearest_colour_shares(self):
        arr = np.zeros((10, 10, 3), dtype=np.uint8)
        arr[:, :] = (255, 255, 255)
        arr[:5, :] = (0, 0, 0)
        arr[0, 0] = (20, 20, 20)  # an antialiased pixel near black
        arr[9, 9] = (250, 0, 0)
        cv = tiles.coverage(arr, ["#ffffff", "#000000", "#ff0000"])
        self.assertAlmostEqual(cv["#000000"], 0.50)
        self.assertAlmostEqual(cv["#ff0000"], 0.01)
        self.assertAlmostEqual(cv["#ffffff"], 0.49)
        self.assertEqual(tiles.most_common(cv), "#000000")


if __name__ == "__main__":
    unittest.main()
