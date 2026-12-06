import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sfpatterns import colourways, recolour, use_design_catalog  # noqa: E402

SVG = '<svg>\n<g id="background">\n<path d="M0 0Z" fill="#aaaaaa" fill-rule="evenodd"/>\n</g>\n' \
      '<path d="M1 1Z" fill="#bbbbbb"/><path stroke="#AAAAAA" fill="none"/>\n</svg>\n'


class Recolour(unittest.TestCase):
    def test_single_pass_swap(self):
        out = recolour.recolour(SVG, {"#aaaaaa": "#bbbbbb", "#bbbbbb": "#aaaaaa"})
        self.assertIn('fill="#bbbbbb" fill-rule', out)
        self.assertIn('d="M1 1Z" fill="#aaaaaa"', out)
        self.assertIn('stroke="#bbbbbb"', out)

    def test_unknown_colour_is_an_error(self):
        with self.assertRaises(ValueError):
            recolour.recolour(SVG, {"#aaaaaa": "#111111"})

    def test_merging_map_is_an_error(self):
        with self.assertRaises(ValueError):
            recolour.recolour(SVG, {"#aaaaaa": "#111111", "#bbbbbb": "#111111"})

    def test_background_colour(self):
        self.assertEqual(recolour.background_colour(SVG), "#aaaaaa")

    def test_real_generator_recolours_completely(self):
        use_design_catalog()
        from designcat import palettes, registry

        registry.load_all()
        spec = registry.REGISTRY["QG08"]
        src = spec.fn(random.Random("unit-test")).doc.to_string()
        m = colourways.colour_map(palettes.QG, "harbour")
        out = recolour.recolour(src, m)
        self.assertTrue(recolour.colours_in(out) <= set(colourways.hexes("harbour")))
        self.assertEqual(len(recolour.colours_in(out)), len(recolour.colours_in(src)))
        self.assertEqual(recolour.background_colour(out), m[recolour.background_colour(src)])


if __name__ == "__main__":
    unittest.main()
