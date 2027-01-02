import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sfpatterns import colourways, recolour, use_design_catalog  # noqa: E402

SVG = (
    '<svg>\n<g id="background">\n<path d="M0 0Z" fill="#aaaaaa" fill-rule="evenodd"/>\n</g>\n'
    '<path d="M1 1Z" fill="#bbbbbb"/><path stroke="#AAAAAA" fill="none"/>\n</svg>\n'
)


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

    def test_despike_closes_a_wedge_and_keeps_the_rest(self):
        wedge = '<path d="M0 0L100 0L101 50L100 0.5L99 50L99 100Z" fill="#aaaaaa"/>'
        self.assertIn('d="M0 0L100 0L100 0.5L99 50L99 100Z"', recolour.despike(wedge))
        notch = '<path d="M0 0L101 50L150 0L110 52L100 50L0 100Z" fill="#aaaaaa"/>'
        self.assertEqual(recolour.despike(notch), notch)  # wider than the gap: a real notch
        self.assertEqual(recolour.despike(SVG), SVG)
        with self.assertRaises(ValueError):
            recolour.despike('<path d="M0 0l5 5z"/>')

    def test_seal_strokes_filled_paths_in_their_own_colour(self):
        out = recolour.seal(SVG, 2.0)
        self.assertIn('fill="#bbbbbb" stroke="#bbbbbb" stroke-width="2" stroke-linejoin="round"/>', out)
        self.assertIn('fill-rule="evenodd" stroke="#aaaaaa" stroke-width="2"', out)
        self.assertIn('<path stroke="#AAAAAA" fill="none"/>', out)  # a line stays a line
        self.assertEqual(recolour.seal(SVG, 0), SVG)
        self.assertEqual(recolour.seal(out, 2.0), out)  # never twice

    def test_despike_removes_every_qg03_wedge(self):
        use_design_catalog()
        from designcat import registry

        registry.load_all()
        src = registry.REGISTRY["QG03"].fn(random.Random("unit-test")).doc.to_string()
        out = recolour.despike(src)
        self.assertLess(len(out), len(src))
        self.assertEqual(recolour.despike(out), out)
        self.assertEqual(recolour.colours_in(out), recolour.colours_in(src))
        both = recolour.close_joins(src)
        self.assertEqual(both, recolour.seal(out, 2.0))
        self.assertEqual(both.count('stroke-width="2"'), both.count("<path"))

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
