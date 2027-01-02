import unittest

from _kit import podexports  # noqa: F401
from podexports import compose as C

SVG = ('<?xml version="1.0"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50" viewBox="0 0 100 50">'
       '<g id="far"><path d="M0 0L10 10" fill="#AABBCC" stroke="#112233" stroke-width="4"/></g>'
       '<g id="near"><path d="M0 0" fill="#aabbcc"/></g></svg>')


class Compose(unittest.TestCase):
    def test_recolour_maps_every_colour_and_refuses_unknown(self):
        out = C.recolour(SVG, {"#aabbcc": "#000001", "#112233": "#000002"})
        self.assertEqual(C.colours_in(out), ["#000001", "#000002"])
        with self.assertRaises(KeyError):
            C.recolour(SVG, {"#aabbcc": "#000001"})

    def test_group_fill_changes_only_that_group(self):
        out = C.group_fill(SVG, "far", "#ffffff")
        self.assertIn('<g id="far"><path d="M0 0L10 10" fill="#ffffff"', out)
        self.assertIn('<g id="near"><path d="M0 0" fill="#aabbcc"', out)

    def test_nested_sets_box_view_and_strokes(self):
        out = C.nested(SVG, (10, 20, 300, 150), view=(0, 0, 50, 25), stroke=2)
        self.assertTrue(out.startswith('<svg x="10" y="20" width="300" height="150" viewBox="0 0 50 25"'))
        self.assertIn('stroke-width="8"', out)
        self.assertNotIn("<?xml", out)

    def test_shape_bounds(self):
        self.assertEqual(C.shape_bounds("circle", 100, 100, 50), (50, 50, 150, 150))
        self.assertEqual(C.shape_bounds("arch", 10, 20, 30, 40), (10, 20, 40, 60))
        x0, y0, x1, y1 = C.shape_bounds("hexagon", 0, 0, 10)
        self.assertAlmostEqual(y0, -10)
        self.assertAlmostEqual(x1, 10 * 3 ** 0.5 / 2)
        x0, y0, x1, y1 = C.shape_bounds("hexagon-flat", 0, 0, 10)
        self.assertAlmostEqual(x0, -10)

    def test_canvas_margin_and_background(self):
        cv = C.Canvas(1000, 800, "#ABCDEF")
        cv.clipped("circle", (500, 400, 300), "<g/>", fill="#000000")
        self.assertEqual(cv.margin(), 100)
        text = cv.to_string()
        self.assertIn('<rect x="0" y="0" width="1000" height="800" fill="#abcdef"/>', text)
        self.assertIn('clip-path="url(#clip1)"', text)


if __name__ == "__main__":
    unittest.main()
