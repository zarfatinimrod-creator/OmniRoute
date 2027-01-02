import itertools
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sfpatterns import colourways as C  # noqa: E402
from sfpatterns import use_design_catalog  # noqa: E402

use_design_catalog()
from designcat import palettes  # noqa: E402

SET_PALETTES = {"QG": palettes.QG, "PG": palettes.PG, "CF": palettes.CF, "SS": palettes.SS}


class Maths(unittest.TestCase):
    def test_luminance_and_contrast_ends(self):
        self.assertAlmostEqual(C.luminance("#ffffff"), 1.0, places=6)
        self.assertAlmostEqual(C.luminance("#000000"), 0.0, places=6)
        self.assertAlmostEqual(C.contrast("#ffffff", "#000000"), 21.0, places=4)
        self.assertAlmostEqual(C.contrast("#000000", "#ffffff"), 21.0, places=4)

    def test_lab_known_values(self):
        self.assertAlmostEqual(C.delta_e("#ffffff", "#000000"), 100.0, places=2)
        L, a, b = C.lab("#ff0000")
        self.assertAlmostEqual(L, 53.24, delta=0.05)
        self.assertAlmostEqual(a, 80.09, delta=0.1)
        self.assertAlmostEqual(b, 67.20, delta=0.1)


class Families(unittest.TestCase):
    def test_eight_distinct_colours_each(self):
        self.assertEqual(len(C.FAMILIES), 5)
        for fam, cols in C.FAMILIES.items():
            self.assertEqual(len(cols), 8, fam)
            self.assertEqual(len({h for _, _, h in cols}), 8, fam)
            self.assertEqual(len({n for n, _, _ in cols}), 8, fam)
            for name, word, h in cols:
                self.assertRegex(h, r"^#[0-9a-f]{6}$")
                self.assertRegex(word, r"^[a-z]+$")
                self.assertRegex(name, r"^[a-z ]+$")

    def test_family_colours_far_apart_and_printable(self):
        for fam, cols in C.FAMILIES.items():
            hs = [h for _, _, h in cols]
            for a, b in itertools.combinations(hs, 2):
                self.assertGreaterEqual(C.delta_e(a, b), C.MIN_PAIR_DELTA_E, (fam, a, b))
            for h in hs:
                # a rough print-gamut proxy: no screen-saturated colour
                self.assertLess(C.chroma(h), 60, (fam, h))

    def test_no_family_colour_is_a_design_catalog_colour(self):
        used = C.catalog_colours(palettes)
        for fam in C.FAMILIES:
            self.assertFalse(set(C.hexes(fam)) & used, fam)


class Mapping(unittest.TestCase):
    def test_rank_rule_for_seven_colours(self):
        pal = palettes.QG  # 7 colours
        src = C.by_luminance(set(pal.values()))
        for fam in C.FAMILIES:
            m = C.colour_map(pal, fam)
            dst = C.by_luminance(C.hexes(fam))
            self.assertEqual(len(set(m.values())), 7)
            expected = [0, 1, 2, 4, 5, 6, 7]  # round(i * 7 / 6)
            self.assertEqual([dst.index(m[h]) for h in src], expected)

    def test_rank_rule_for_eight_colours_is_identity_by_rank(self):
        pal = palettes.CF
        src = C.by_luminance(set(pal.values()))
        m = C.colour_map(pal, "harbour")
        dst = C.by_luminance(C.hexes("harbour"))
        self.assertEqual([dst.index(m[h]) for h in src], list(range(8)))

    def test_invert_reverses(self):
        pal = palettes.PG
        a = C.colour_map(pal, "berry ink")
        b = C.colour_map(pal, "berry ink", invert=True)
        dark = C.by_luminance(set(pal.values()))[0]
        self.assertEqual(a[dark], C.by_luminance(C.hexes("berry ink"))[0])
        self.assertEqual(b[dark], C.by_luminance(C.hexes("berry ink"))[-1])

    def test_every_set_palette_maps_into_every_family(self):
        for name, pal in SET_PALETTES.items():
            for fam in C.FAMILIES:
                for inv in (False, True):
                    m = C.colour_map(pal, fam, inv)
                    self.assertEqual(set(m), set(pal.values()), (name, fam))
                    self.assertTrue(set(m.values()) <= set(C.hexes(fam)))


class Shift(unittest.TestCase):
    def test_light_ground_moves_darker_and_swaps(self):
        pal = palettes.SS  # 8 colours: rank map is the identity by rank
        m = C.colour_map(pal, "olive butter")
        ground = pal["cream"]
        fam = C.by_luminance(C.hexes("olive butter"))
        s1 = C.shift_ground(m, "olive butter", ground, 1)
        self.assertEqual(s1[ground], fam[6])
        self.assertEqual(s1[pal["sand"]], fam[7])  # sand held rank 6, takes the ground's place
        self.assertEqual(len(set(s1.values())), len(s1))
        self.assertEqual(
            {k: v for k, v in s1.items() if k not in (ground, pal["sand"])},
            {k: v for k, v in m.items() if k not in (ground, pal["sand"])},
        )

    def test_dark_ground_moves_lighter(self):
        pal = palettes.PG
        m = C.colour_map(pal, "harbour")
        ground = pal["dark green"]
        fam = C.by_luminance(C.hexes("harbour"))
        self.assertEqual(C.shift_ground(m, "harbour", ground, 2)[ground], fam[2])
        self.assertEqual(C.shift_ground(m, "harbour", ground, 0), m)

    def test_shift_into_an_unused_rank(self):
        pal = palettes.QG  # 7 colours: family rank 3 is unused
        m = C.colour_map(pal, "harbour")
        fam = C.by_luminance(C.hexes("harbour"))
        g = C.by_luminance(set(pal.values()))[2]  # source rank 2 maps to family rank 2
        s = C.shift_ground(m, "harbour", g, 1)
        self.assertEqual(s[g], fam[3])
        self.assertEqual(len(set(s.values())), 7)

    def test_candidates(self):
        self.assertEqual(C.candidates("light", True)[:3], [(False, 0), (False, 1), (False, 2)])
        self.assertEqual(C.candidates("light", False)[:3], [(True, 0), (True, 1), (True, 2)])
        self.assertEqual(C.candidates("dark", True)[:3], [(True, 0), (True, 1), (True, 2)])
        self.assertEqual(C.candidates("mid", True)[:3], [(False, 2), (False, 3), (False, 1)])
        for mood in C.MOODS:
            c = C.candidates(mood, True)
            self.assertEqual(len(c), 8)
            self.assertEqual(len(set(c)), 8)


class Problems(unittest.TestCase):
    def test_passing_colourway(self):
        used = ["#eef1f0", "#16212c", "#b9533a"]
        self.assertEqual(C.colour_problems("harbour", used, "#eef1f0", "#14213d", palettes.QG.values()), [])

    def test_each_failure_is_reported(self):
        p = C.colour_problems("harbour", ["#eef1f0", "#123456"], "#eef1f0", None)
        self.assertTrue(any("outside" in x for x in p))
        p = C.colour_problems("harbour", ["#eef1f0", "#16212c"], "#eef1f0", "#efeff0")
        self.assertTrue(any("twin" in x for x in p))
        p = C.colour_problems("harbour", ["#eef1f0", "#c8d9e0"], "#eef1f0", None)
        self.assertTrue(any("contrast" in x for x in p))
        p = C.colour_problems("harbour", ["#eef1f0"], "#eef1f0", None)
        self.assertTrue(any("no ink" in x for x in p))
        p = C.colour_problems("harbour", ["#eef1f0", "#16212c"], "#eef1f0", None, forbidden=["#16212c"])
        self.assertTrue(any("reused" in x for x in p))


if __name__ == "__main__":
    unittest.main()
