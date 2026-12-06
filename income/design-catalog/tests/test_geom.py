import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shapely import affinity  # noqa: E402
from shapely.geometry import LineString, box  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

from designcat import geom as G  # noqa: E402
from designcat.layers import Layers  # noqa: E402

W = H = 1000


def edge_profile(g, x):
    """Where geometry g meets the vertical line at x: a set of rounded y intervals."""
    cut = g.intersection(LineString([(x, -1), (x, H + 1)]))
    parts = getattr(cut, "geoms", [cut])
    return sorted((round(p.bounds[1], 3), round(p.bounds[3], 3)) for p in parts if not p.is_empty)


class WrapTest(unittest.TestCase):
    def test_motif_leaving_one_edge_returns_on_the_other(self):
        g = G.wrap(G.circle(980, 30, 60, 64), W, H)
        self.assertTrue(box(0, 0, W, H).buffer(1e-6).contains(g))
        self.assertAlmostEqual(g.area, G.circle(0, 0, 60, 64).area, delta=1.0)
        self.assertEqual(edge_profile(g, 0), edge_profile(g, W))
        top = g.intersection(LineString([(-1, 0), (W + 1, 0)])).length
        bottom = g.intersection(LineString([(-1, H), (W + 1, H)])).length
        self.assertAlmostEqual(top, bottom, places=3)

    def test_quiet_shift_moves_the_seam_off_an_edge(self):
        # stripes whose edges fall exactly on the tile edges x = 0 and x = W
        stripes = unary_union([box(k * 250 - 60, -50, k * 250 + 60, H + 50) for k in range(5)])
        stripes = stripes.union(box(-60, -50, 0, H + 50))
        seg = G.outline_segments([stripes])
        self.assertGreater(G.band_length(seg, 60, 0), 900)
        dx, dy = G.quiet_shift_torus([stripes], W, H)
        moved = affinity.translate(stripes, dx, dy)
        seg = G.outline_segments([moved])
        for k in (-1, 0, 1, 2):
            self.assertLess(G.band_length(seg, k * W, 0), 1.0)
        self.assertTrue(-W / 2 < dx <= W / 2)

    def test_layers_keep_the_tile_seamless_after_the_shift(self):
        L = Layers({"ink": "#000000"}, W, H, tiled=True)
        for x, y in ((20, 500), (500, 990), (990, 10), (400, 400)):
            L.add("dots", "ink", G.circle(x, y, 70, 48))

        class Sink:
            def __init__(self):
                self.geoms = []

            def group(self, gid):
                return self

            def fill(self, g, colour):
                self.geoms.append(g)

        sink = Sink()
        L.write(sink)
        g = sink.geoms[0]
        self.assertEqual(edge_profile(g, 0), edge_profile(g, W))
        self.assertAlmostEqual(g.area, 4 * G.circle(0, 0, 70, 48).area, delta=4.0)

    def test_band_length(self):
        seg = G.outline_segments([box(0, 0, 100, 100)])
        self.assertAlmostEqual(G.band_length(seg, 100, 0, band=2), 100 + 2 * 2, places=6)
        self.assertAlmostEqual(G.band_length(seg, 50, 0, band=2), 2 * 4, places=6)


class PencilBoundsTest(unittest.TestCase):
    def test_pencil_must_stay_on_the_artboard(self):
        from designcat.sets import pp
        from designcat.svg import Doc

        self.assertTrue(pp.pencil_fits(2000, 2000, 0, 1000, 100))
        self.assertFalse(pp.pencil_fits(3900, 2000, 0, 1000, 100))
        with self.assertRaises(ValueError):
            pp.add_pencil(Doc(pp.W, pp.H), 3900, 2000, 0, 1000, 100)


if __name__ == "__main__":
    unittest.main()
