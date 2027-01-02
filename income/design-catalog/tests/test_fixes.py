"""Regression tests for the review findings: rose petals, wrapped brush strokes, curve
fitting, keywords, products, the circular maze, the mountain, the dissolving grid, the
drawn-number and maze-image checks, the puzzle-scene margin, and the CF and GR05 seamless
tiles."""
import math
import os
import random
import re
import sys
import unittest

import numpy as np
import shapely
from PIL import Image, ImageDraw
from shapely.geometry import LineString, Point, Polygon

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from designcat import curves, drawncheck, listings, metadata, puzzles as Z, registry  # noqa: E402
from designcat import geom as G  # noqa: E402
from designcat.glyphs import digit_lines  # noqa: E402
from designcat import svg  # noqa: E402
from designcat.sets import cf, pp, ss, tp  # noqa: E402
from designcat.svg import Doc  # noqa: E402

registry.load_all()


def _d(fitted):
    start, segs = fitted
    out = "M%f %f" % start
    for s in segs:
        out += ("L%f %f" % s[1]) if s[0] == "L" else ("C%f %f %f %f %f %f" % (s[1] + s[2] + s[3]))
    return out


def build(fid, seed="t0"):
    return registry.REGISTRY[fid].fn(random.Random("%s:%s" % (seed, fid)))


class RoseTest(unittest.TestCase):
    def test_five_petals_spread_over_the_full_turn(self):
        petals = tp.rose_petals(0, 0, 1000, 5)
        self.assertEqual(len(petals), 5)
        angles = sorted(math.degrees(math.atan2(p.centroid.y, p.centroid.x)) % 360 for p in petals)
        for a, b in zip(angles, angles[1:] + [angles[0] + 360]):
            self.assertAlmostEqual(b - a, 72, delta=1)

    def test_even_k_gives_2k_petals(self):
        petals = tp.rose_petals(0, 0, 1000, 4)
        self.assertEqual(len(petals), 8)
        angles = sorted(math.degrees(math.atan2(p.centroid.y, p.centroid.x)) % 360 for p in petals)
        for a, b in zip(angles, angles[1:] + [angles[0] + 360]):
            self.assertAlmostEqual(b - a, 45, delta=1)


class CurveTest(unittest.TestCase):
    def test_circle_fits_closely_with_few_anchors(self):
        pts = [(1000 * math.cos(t), 1000 * math.sin(t)) for t in np.linspace(0, math.tau, 720, endpoint=False)]
        start, segs = curves.fit(pts, closed=True)
        self.assertLess(len(segs), 20)
        d = "M%f %f" % start + "".join("C%f %f %f %f %f %f" % (s[1] + s[2] + s[3]) for s in segs) + "Z"
        sampled = [p for sub in curves.parse_d(d) for p in sub]
        err = max(abs(math.hypot(x, y) - 1000) for x, y in sampled)
        self.assertLess(err, 1.0)

    def test_corners_and_long_segments_stay_exact(self):
        square = [(0, 0), (500, 0), (500, 500), (0, 500)]
        start, segs = curves.fit(square, closed=True)
        self.assertEqual([s[0] for s in segs], ["L"] * 4)
        self.assertEqual(start, (0.0, 0.0))

    def test_cut_edges_never_bulge_past_the_artboard(self):
        # a wave flattened at the top edge (as a clip leaves it): fitted freely the curves
        # dip below y = 0; with the artboard as bounds no control point leaves it
        pts = [(x, max(0.0, 12 * math.cos(x / 25.0))) for x in range(0, 1000, 5)]
        free = curves.fit(pts)
        self.assertLess(min(p[1] for s in curves.parse_d(_d(free)) for p in s), 0)
        start, segs = curves.fit(pts, bounds=(0, 0, 1000, 1000))
        coords = [start] + [q for s in segs for q in s[1:]]
        self.assertTrue(all(0 <= x <= 1000 and 0 <= y <= 1000 for x, y in coords))
        # and Doc passes its size down
        doc = Doc(1000, 1000)
        doc.group("w").stroke(pts, "#222222", 20)
        d = doc.groups[0].items[0].split(' d="')[1].split('"')[0]
        self.assertTrue(all(0 <= float(v) <= 1000 for v in re.findall(r"-?\d+\.?\d*", d)))

    def test_anchor_count(self):
        self.assertEqual(curves.anchors("M0 0L1 1L2 2Z"), 3)
        self.assertEqual(curves.anchors("M0 0C1 1 2 2 3 3 4 4 5 5 6 6Z"), 3)


class BrushStrokeTest(unittest.TestCase):
    def test_no_two_strokes_overlap_once_wrapped(self):
        for seed in ("t0", "a", "b"):
            art = build("SS05", seed)
            layers = []
            for g in art.doc.groups:
                if not g.id.startswith("strokes-"):
                    continue
                layer = Polygon()
                for item in g.items:
                    d = item.split(' d="')[1].split('"')[0]
                    for sub in curves.parse_d(d):
                        if len(sub) >= 4:
                            layer = layer.symmetric_difference(Polygon(sub).buffer(0))
                layers.append(layer)
            total = sum(x.area for x in layers)
            union = layers[0]
            for x in layers[1:]:
                union = union.union(x)
            # different colours never cover each other (a little slack for the sampling)
            self.assertLess(total - union.area, 0.002 * total, seed)


class MountainTest(unittest.TestCase):
    def test_snow_and_sun_end_on_the_mountain(self):
        ridge, snow, sun = tp.tp19_lines()
        r = LineString(ridge)
        for line in snow:
            self.assertLess(r.distance(Point(line[0])), 0.5)
            self.assertLess(r.distance(Point(line[-1])), 0.5)
        # every sun arc ends on the ridge line, where the ridge stroke covers its end
        self.assertEqual(len(sun), 5)
        for arc in sun:
            self.assertLess(r.distance(Point(arc[0])), 0.5)
            self.assertLess(r.distance(Point(arc[-1])), 0.5)


class DissolveTest(unittest.TestCase):
    def test_grid_dissolves_over_at_most_40_percent(self):
        for seed in ("t0", "x", "y", "z"):
            self.assertLessEqual(build("CF07", seed).notes["dissolve_share"], cf.MAX_DISSOLVE)

    def test_layout_redraws_instead_of_failing(self):
        # "s66" dissolved over 42 % on the first draw and used to stop the build
        shares = [cf.iso_grid_layout(random.Random("s%d:CF07" % k))[-1] for k in range(48)]
        self.assertLessEqual(max(shares), cf.MAX_DISSOLVE)
        again = cf.iso_grid_layout(random.Random("s66:CF07"))
        self.assertEqual(again, cf.iso_grid_layout(random.Random("s66:CF07")))


def _seam_run(g, axis, size, span, eps=0.01, step=0.25, slack=0.2, frame=None):
    """The longest stretch (px) along a tile edge where the shape just inside one edge and
    the shape just inside the opposite edge disagree, leaving out samples within `slack` of
    an outline of the drawing (an outline that grazes the cut, moved a hair by the 0.05 px
    simplification, is no break). A broken repeat leaves a stretch far from any outline."""
    t = np.arange(step / 2, span, step)
    near, far = np.full_like(t, eps), np.full_like(t, size - eps)
    xy = ((near, t), (far, t)) if axis == 0 else ((t, near), (t, far))
    shapely.prepare(g)
    diff = shapely.contains_xy(g, *xy[0]) != shapely.contains_xy(g, *xy[1])
    if diff.any():
        # the outlines inside the tile, without the cut along the artboard edge
        inner = g.boundary.difference((frame if frame is not None else cf.FRAME).exterior.buffer(1e-3))
        idx = np.nonzero(diff)[0]
        for side in xy:
            pts = shapely.points(side[0][idx], side[1][idx])
            diff[idx[shapely.distance(inner, pts) < slack]] = False
    run = best = 0
    for d in diff:
        run = run + 1 if d else 0
        best = max(best, run)
    return best * step


class SeamlessTileTest(unittest.TestCase):
    """The eight CF patterns are tiles: every layer meets the left edge where it meets the
    right edge, and the top edge where it meets the bottom (Adobe takes generative-AI vectors
    only as seamless patterns, scenes or icons, spec section 2.1)."""

    def test_field_helpers_repeat_every_tile(self):
        rng = random.Random(5)
        W, H = cf.W, cf.H
        X = np.array([0.0, 123.4, 2400.0, 4799.0])
        Y = np.array([0.0, 77.7, 1600.0, 3199.0])
        bs = cf.torus_bumps(rng, 6, 300, 1200)
        tf = G.TrigField(rng, W, H, terms=5, fmin=1, fmax=3, periodic=True)
        dist = cf.chord_distance((1000.0, 900.0))
        for f in (lambda a, b: cf.bump_value(bs, a, b), tf.at, dist):
            v = f(X, Y)
            # one tile away (the bump sum keeps three repeats each side: exact to ~1e-6 there,
            # and the tiles themselves are sampled on [0, W) x [0, H) only)
            for kx, ky in ((1, 0), (0, 1), (-1, -1)):
                np.testing.assert_allclose(f(X + kx * W, Y + ky * H), v, atol=1e-5)
        xs, ys, v = cf.periodic_grid(lambda a, b: cf.bump_value(bs, a[None, :], b[:, None]), 32, 4)
        n = W // 32
        np.testing.assert_array_equal(v[:, :4], v[:, n:n + 4])
        self.assertEqual(xs[4], 0.0)
        with self.assertRaises(ValueError):
            cf.periodic_grid(lambda a, b: np.zeros((len(b), len(a))), 7, 2)

    def test_previews_render_at_the_exact_aspect(self):
        # a 666.67 px high preview leaves half-covered edge pixels, a light line in a 2x2 sheet
        from designcat.render import exact_size
        self.assertEqual(exact_size(4800, 3200, 1000), (999, 666))
        self.assertEqual(exact_size(4000, 4000, 1000), (1000, 1000))

    def test_every_pattern_meets_itself_across_the_edges(self):
        # the measure catches a shape cut by one edge that does not come back on the other
        broken = G.circle(0, 1600, 300, 64).intersection(cf.FRAME)
        self.assertGreater(_seam_run(broken, 0, cf.W, cf.H), 400)
        self.assertEqual(_seam_run(G.wrap(G.circle(0, 1600, 300, 64), cf.W, cf.H), 0, cf.W, cf.H), 0)
        seen = []
        orig = svg.Group.fill

        def record(group, geom, fill, *a, **k):
            seen.append((group.id, geom))
            return orig(group, geom, fill, *a, **k)

        svg.Group.fill = record
        try:
            for fid in ("CF01", "CF02", "CF04", "CF05", "CF06", "CF07", "CF09", "CF10"):
                del seen[:]
                build(fid)
                layers = [(gid, g) for gid, g in seen if gid != "background"]
                self.assertGreaterEqual(len(layers), 2, fid)
                for gid, g in layers:
                    for axis, size, span in ((0, cf.W, cf.H), (1, cf.H, cf.W)):
                        self.assertLess(_seam_run(g, axis, size, span), 3.0, (fid, gid, axis))
            # GR05, the guilloche mesh tile among the GR subjects
            from shapely.geometry import box
            del seen[:]
            build("GR05")
            layers = [(gid, g) for gid, g in seen]
            self.assertEqual([gid for gid, _ in layers], ["mesh-a", "mesh-b", "rosettes"])
            for gid, g in layers:
                for axis in (0, 1):
                    self.assertLess(_seam_run(g, axis, 4000, 4000, frame=box(0, 0, 4000, 4000)), 3.0, ("GR05", gid, axis))
        finally:
            svg.Group.fill = orig


class KeywordTest(unittest.TestCase):
    def test_misleading_words_are_gone(self):
        gone = {"PP10": ["puzzle", "brain teaser", "game", "logic"], "CF05": ["raster"], "PG08": ["lucky"],
                "SS09": ["christmas"], "CF06": ["rising sun"], "GR10": ["certificate", "diploma"]}
        for fid, words in gone.items():
            kws = metadata.keywords_for(registry.REGISTRY[fid], build(fid).doc.colours)
            for w in words:
                self.assertNotIn(w, kws, fid)
            self.assertGreaterEqual(len(kws), 25, fid)

    def test_scenes_and_gr05_are_not_offered_as_backgrounds(self):
        # the CF landscapes once carried "backdrop" and "poster background", GR05 "background panel"
        for fid in ("CF03", "CF08", "GR05"):
            spec = registry.REGISTRY[fid]
            kws = metadata.keywords_for(spec, set())
            self.assertEqual(metadata.background_words(kws), [], fid)
            for w in ("layout", "panel", "presentation background"):
                self.assertNotIn(w, kws, fid)
        self.assertIn("sun", metadata.keywords_for(registry.REGISTRY["CF03"], set()))


class ProductTest(unittest.TestCase):
    def test_stickers_only_for_thick_lines_and_never_pins(self):
        for fid in listings.LISTINGS:
            self.assertNotIn("pin", listings.products_for(fid, 80))
            self.assertNotIn("sticker", listings.products_for(fid, 49))
            self.assertIn("sticker", listings.products_for(fid, 50))
        self.assertEqual(listings.small_product_problems("t-shirt, sticker", 40), ["sticker"])
        self.assertEqual(listings.small_product_problems("t-shirt, pin", 90), ["pin"])
        self.assertEqual(listings.small_product_problems("t-shirt, sticker", 60), [])

    def test_filled_line_work_counts_as_the_thinnest_line(self):
        # TP05 draws its graph paper as 16 px filled bars inside a 60 px outline: no sticker
        art = build("TP05")
        self.assertEqual(art.doc.min_stroke, 16)
        self.assertNotIn("sticker", listings.products_for("TP05", art.doc.min_stroke))
        self.assertEqual(build("TP01").doc.min_stroke, 22)

    def test_dark_garments_turned_off_in_every_row(self):
        names = {sp.fid: sp.filename for sp in registry.pod_specs()}
        rows = listings.rows(names, {k: 40 for k in names})
        self.assertTrue(all(r[6] == listings.DARK_GARMENTS for r in rows))


class CircularMazeTest(unittest.TestCase):
    def test_runs_from_the_farthest_outer_cell_to_the_centre(self):
        for s in range(5):
            m = Z.circular_maze(random.Random(s), rings=10, base=6)
            self.assertEqual(m["exit"], (0, 0))
            dist = m["maze"].distances((0, 0))
            outer = [c for c in m["maze"].cells if c[0] == 9]
            self.assertEqual(dist[m["entrance"]], max(dist[c] for c in outer))
            self.assertEqual(Z.check_maze_record(Z.maze_record(m)), [])

    def test_checker_rejects_an_outer_exit(self):
        rec = Z.maze_record(Z.circular_maze(random.Random(3), rings=10, base=6))
        rec["exit"] = [9, 0]
        self.assertTrue(Z.check_maze_record(rec))


class DigitCheckTest(unittest.TestCase):
    def doc_with(self, text, pid):
        doc = Doc(1000, 1000)
        doc.group("numbers").strokes(digit_lines(text, 500, 500, 200), "#222222", 12, pid=pid)
        return doc.to_string()

    def test_right_digits_pass(self):
        for text, pid in (("7", "given-r1c1-7"), ("34", "n-r1c1-34"), ("12", "num-r1c2-12"), ("3", "clue-row-1-1-3")):
            n, bad = drawncheck.digit_problems(self.doc_with(text, pid))
            self.assertEqual((n, bad), (1, []), text)

    def test_wrong_ids_fail(self):
        for text, pid in (("7", "given-r1c1-1"), ("6", "entry-r2c2-9"), ("34", "n-r1c1-35")):
            n, bad = drawncheck.digit_problems(self.doc_with(text, pid))
            self.assertEqual(n, 1)
            self.assertTrue(bad, pid)


class MazeImageTest(unittest.TestCase):
    def maze_image(self, extra_wall=None):
        # a 2 x 2 perfect maze (cells TL, TR, BL, BR): one inner wall between BL and BR, so
        # the passages TL-TR, TL-BL and TR-BR join the four cells without a loop; one
        # opening in the top side over TL, one in the bottom side under BR
        im = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        ink = (0, 0, 0, 255)
        for seg in ([(50, 50), (75, 50)], [(125, 50), (250, 50)],      # top, gap over TL
                    [(250, 50), (250, 250)],                           # right
                    [(250, 250), (225, 250)], [(175, 250), (50, 250)],  # bottom, gap under BR
                    [(50, 250), (50, 50)],                             # left
                    [(150, 150), (150, 250)]):                         # inner wall
            d.line(seg, fill=ink, width=8)
        if extra_wall:
            d.line(extra_wall, fill=ink, width=8)
        return np.array(im)

    def test_perfect_maze_passes(self):
        self.assertEqual(drawncheck.maze_image_problems(self.maze_image(), None, 2), [])

    def test_closed_cell_and_loose_wall_fail(self):
        # a wall between TL and BL seals off the lower-left cell
        sealed = self.maze_image(extra_wall=[(50, 150), (150, 150)])
        self.assertTrue(any("regions" in x for x in drawncheck.maze_image_problems(sealed, None, 2)))
        # a loose wall piece floating in a corridor
        loose = self.maze_image(extra_wall=[(190, 100), (210, 100)])
        self.assertTrue(any("pieces" in x for x in drawncheck.maze_image_problems(loose, None, 2)))

    def test_line_through_a_wall_fails(self):
        walls = self.maze_image()
        line = np.zeros_like(walls)
        line[240:260, 145:155, 3] = 255  # crosses the inner wall
        self.assertTrue(drawncheck.maze_image_problems(walls, line, 2))

    def test_components(self):
        m = np.zeros((10, 10), dtype=bool)
        m[1:3, 1:3] = True
        m[5:9, 5:9] = True
        m[0, 9] = True
        self.assertEqual(drawncheck.components(m), 3)
        self.assertEqual(drawncheck.components(m, min_px=4), 2)


class SceneMarginTest(unittest.TestCase):
    def test_pencils_keep_three_percent_clear(self):
        self.assertEqual(pp.MARGIN, 120)
        self.assertFalse(pp.pencil_fits(2900, 3700, -8, length=1100, width=110))
        with self.assertRaises(ValueError):
            pp.add_pencil(Doc(4000, 4000), 2900, 3700, -8, length=1100, width=110)
        for fid in ("PP04", "PP07", "PP02", "PP09"):
            build(fid)


class BlobTest(unittest.TestCase):
    @staticmethod
    def ring(cx, cy, r):
        pts = [(cx + r * math.cos(t), cy + r * math.sin(t)) for t in np.linspace(0, math.tau, 120, endpoint=False)]
        return pts + [pts[0]]

    def test_clean_contours_pass(self):
        parts = ss.blob_parts([self.ring(0, 0, 300), self.ring(900, 0, 300)])
        self.assertEqual(len(parts), 2)

    def test_close_contours_and_necks_are_refused(self):
        # two blobs 30 px apart
        self.assertIsNone(ss.blob_parts([self.ring(0, 0, 300), self.ring(630, 0, 300)]))
        # a dumbbell joined by a 60 px neck
        a, b = Point(0, 0).buffer(300, 32), Point(900, 0).buffer(300, 32)
        neck = Polygon([(0, -30), (900, -30), (900, 30), (0, 30)])
        dumbbell = list(a.union(b).union(neck).exterior.coords)
        self.assertIsNone(ss.blob_parts([dumbbell]))

    def test_small_holes_are_filled(self):
        parts = ss.blob_parts([self.ring(0, 0, 600), self.ring(0, 0, 80)])
        self.assertEqual(len(parts), 1)
        self.assertEqual(len(parts[0].interiors), 0)


if __name__ == "__main__":
    unittest.main()
