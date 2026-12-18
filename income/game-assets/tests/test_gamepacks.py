"""Unit tests (no network, small sizes). Run: python3 -m unittest discover -s tests"""

import os
import re
import sys
import tempfile
import unittest
import warnings

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import build  # noqa: E402
from gamepacks import audio_io as aio  # noqa: E402
from gamepacks import docs, texbuild, texmaps as tm  # noqa: E402
from gamepacks import noise as nz  # noqa: E402
from gamepacks import sfx_recipes as sr  # noqa: E402
from gamepacks import tex_recipes as tr  # noqa: E402
from gamepacks import voronoi as vo  # noqa: E402

warnings.simplefilter("ignore", DeprecationWarning)


def edge_vs_interior(a):
    """Mean |first - last| column difference vs mean neighbouring-column difference."""
    edge = np.abs(a[:, 0] - a[:, -1]).mean()
    inner = np.abs(np.diff(a, axis=1)).mean()
    return edge / inner


class TestTiling(unittest.TestCase):
    def test_spectral_noise_wraps(self):
        rng = np.random.default_rng(1)
        n = nz.spectral(128, rng, beta=2.0, fmin=1, fmax=20)
        self.assertLess(edge_vs_interior(n), 1.3)
        self.assertLess(edge_vs_interior(n.T), 1.3)

    def test_voronoi_wraps(self):
        rng = np.random.default_rng(2)
        lay = vo.jittered(128, 6, rng)
        f1 = lay["f1"]
        self.assertLess(edge_vs_interior(f1), 1.3)
        self.assertLess(edge_vs_interior(f1.T), 1.3)
        # a cell touching the left edge continues on the right edge
        self.assertGreater((lay["id"][:, 0] == lay["id"][:, -1]).mean(), 0.8)

    def test_calm_origin_moves_a_joint_off_the_border(self):
        a = np.zeros((64, 64), dtype=np.uint8)
        a[:, :32] = 200  # hard steps at columns 31/32 and on the border 63/0
        a = a + (np.arange(64)[None, :] % 3).astype(np.uint8)
        b = a.astype(float)
        self.assertGreater(np.abs(b[:, 0] - b[:, -1]).mean(), 1.25 * np.abs(np.diff(b, axis=1)).mean() + 0.5)
        dy, dx = tm.calm_origin({"m": a})
        b = tm.roll_maps({"m": a}, dy, dx)["m"].astype(float)
        self.assertLessEqual(np.abs(b[:, 0] - b[:, -1]).mean(), 1.25 * np.abs(np.diff(b, axis=1)).mean() + 0.5)
        self.assertEqual(sorted(np.unique(b).tolist()), sorted(np.unique(a).tolist()))  # same content

    def test_recipe_tiles_at_small_size(self):
        fn, strength, _ = tr.recipe("sbr", "cobblestone")
        maps = tm.build_maps(fn(256, np.random.default_rng(3)), strength, 256)
        a = maps["basecolor"].astype(float)
        self.assertLess(np.abs(a[:, 0] - a[:, -1]).mean(), 1.25 * np.abs(np.diff(a, axis=1)).mean() + 0.5)


class TestMaps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rng = np.random.default_rng(4)
        S = 128
        h = nz.spectral(S, rng, 2.0, 2, 30)
        alb = np.stack([nz.normalize(nz.spectral(S, rng, 2.0, 2, 30))] * 3, axis=-1)
        rough = nz.normalize(nz.spectral(S, rng, 2.0, 2, 30))
        metal = (rough > 0.5).astype(float)
        cls.maps = tm.build_maps(tr.finish(h, alb, rough, metal, metal > 0.5), 6.0, S)

    def test_normals_unit_and_dx(self):
        v = self.maps["normal_gl"].astype(float) / 255 * 2 - 1
        ln = np.sqrt((v ** 2).sum(-1))
        self.assertGreater((np.abs(ln - 1) <= 0.04).mean(), 0.99)
        self.assertGreaterEqual(self.maps["normal_gl"][..., 2].min(), 128)
        gl, dx = self.maps["normal_gl"], self.maps["normal_dx"]
        self.assertTrue(np.array_equal(dx[..., 1], 255 - gl[..., 1]))
        self.assertTrue(np.array_equal(dx[..., [0, 2]], gl[..., [0, 2]]))

    def test_height_16bit_round_trip(self):
        h = self.maps["height"]
        self.assertEqual(h.dtype, np.uint16)
        back, mode = tm.load_png(tm.png_bytes(tm.to_image("height", h)))
        self.assertEqual(mode, "I;16")
        self.assertTrue(np.array_equal(back, h))

    def test_orm_and_metallic_smoothness_channels(self):
        m = self.maps
        self.assertTrue(np.array_equal(m["orm"][..., 0], m["ao"]))
        self.assertTrue(np.array_equal(m["orm"][..., 1], m["roughness"]))
        self.assertTrue(np.array_equal(m["orm"][..., 2], m["metallic"]))
        self.assertTrue(np.array_equal(m["metallic_smoothness"][..., 0], m["metallic"]))
        self.assertTrue(np.array_equal(m["metallic_smoothness"][..., 3], 255 - m["roughness"]))

    def test_half_size_is_box_average(self):
        small = tm.downsample_maps(self.maps)
        for name in ("basecolor", "roughness", "ao", "orm"):
            a = self.maps[name].astype(float)
            box = (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) / 4
            self.assertLessEqual(np.abs(box - small[name]).max(), 0.5 + 1e-9, name)
        v = small["normal_gl"].astype(float) / 255 * 2 - 1
        self.assertGreater((np.abs(np.sqrt((v ** 2).sum(-1)) - 1) <= 0.04).mean(), 0.99)

    def test_map_file_names(self):
        self.assertEqual(texbuild.map_filename("sbr", "cobblestone", "1k", "normal_gl"),
                         "sbr_cobblestone_1k_normal_gl.png")
        for pack in tr.PACKS.values():
            for slug, *_ in pack["materials"]:
                self.assertRegex(slug, r"^[a-z0-9]+(_[a-z0-9]+)*$")


class TestAudio(unittest.TestCase):
    def test_wav24_round_trip(self):
        rng = np.random.default_rng(5)
        x = np.clip(rng.standard_normal((4800, 2)) * 0.3, -1, 1)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.wav")
            aio.write_wav24(p, x)
            y, rate, ch, sw = aio.read_wav(p)
        self.assertEqual((rate, ch, sw), (48000, 2, 3))
        self.assertLess(np.abs(y - x).max(), 1.5 / 8388608)

    def test_master_never_exceeds_minus_one(self):
        rng = np.random.default_rng(6)
        t = np.arange(4800) / 48000
        clicky = np.sin(2 * np.pi * 3000 * t) * np.exp(-t / 0.004) * 5 + 0.01 * rng.standard_normal(4800)
        for target in (-10.0, -21.0):
            y = aio.master(clicky, target)
            self.assertLessEqual(aio.db(np.abs(y).max()), -1.0)
            self.assertLessEqual(aio.db(aio.oversample_peak(y)), -1.0)

    def test_master_lead_in_within_5ms(self):
        t = np.arange(48000) / 48000
        slow = np.sin(2 * np.pi * 440 * t) * np.minimum(t / 0.4, 1.0) * np.exp(-np.maximum(t - 0.4, 0) / 0.2)
        a = np.abs(aio.as2d(aio.master(slow, -18.0))).max(axis=1)
        self.assertLess(a[0], 1e-3)
        self.assertLessEqual(int(np.nonzero(a > 10 ** (-40 / 20))[0][0]), int(0.005 * 48000))

    def test_limiter_ceiling(self):
        rng = np.random.default_rng(7)
        x = rng.standard_normal(9600)
        y = aio.limit(x, 0.5)
        self.assertLessEqual(np.abs(y).max(), 0.5 + 1e-12)

    def test_dc_removal(self):
        x = np.sin(np.linspace(0, 40 * np.pi, 9600)) * 0.5 + 0.2
        y = aio.remove_dc(x)
        self.assertLessEqual(abs(float(y.mean())), 1e-3)

    def test_fade_ends_silent(self):
        x = np.ones(4800) * 0.8
        y = aio.fades(x)
        lim = 10 ** (-60 / 20)
        self.assertLess(np.abs(y[-int(0.002 * 48000):]).max(), lim)
        self.assertLess(abs(y[0, 0]), lim)

    def test_sound_names(self):
        stems = [sr.file_stem(c, n, v) for c, n, v, *_ in sr.SOUNDS]
        self.assertEqual(len(stems), 100)
        self.assertEqual(len(set(stems)), 100)
        for s, (c, *_rest) in zip(stems, sr.SOUNDS):
            self.assertRegex(s, rf"^sfx_{c}_[a-z0-9_]+_\d{{2}}$")


class TestTextsAndGuards(unittest.TestCase):
    def test_readme_has_licence_and_disclosure(self):
        txt = docs.pack_readme("sbr", "x.zip")
        self.assertIn(docs.DISCLOSURE_CORE, txt)
        self.assertIn(docs.LICENSE_SUMMARY, txt)
        self.assertNotIn(docs.REVIEW_SENTENCE, txt)
        self.assertIn(docs.REVIEW_SENTENCE, docs.pack_readme("sbr", "x.zip", reviewed=True))
        rows = [{"file": "sfx_ui_tick_01", "category": "ui", "description": "Tick"}]
        self.assertIn(docs.DISCLOSURE_CORE, docs.sfx_readme(rows))
        lic = docs.licence_text("Pack T")
        self.assertTrue(lic.startswith("Royalty-free licence - Pack T\n1. You may use these files"))
        self.assertEqual(len(re.findall(r"^\d\. ", lic, flags=re.M)), 7)

    def test_texts_have_no_banned_words(self):
        info = {"zip": "x.zip", "zip_size": 1000, "n_png_1k": 136}
        for key in "ABCDE":
            t = docs.store_description(key, info).lower()
            for w in docs.BANNED_WORDS:
                if w[0].isalnum():
                    self.assertIsNone(re.search(r"\b" + re.escape(w.lower()) + r"\b", t), (key, w))
                else:
                    self.assertNotIn(w.lower(), t)

    def test_out_path_guard(self):
        with self.assertRaises(SystemExit):
            build.check_out_path(os.path.join(build.repo_root(), "products"))
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(build.check_out_path(d), os.path.realpath(d))


if __name__ == "__main__":
    unittest.main()
