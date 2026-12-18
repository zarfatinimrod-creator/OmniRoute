import math
import unittest

from helpers import ROOT  # noqa: F401
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from abooks import book as bookmod
from abooks import dots, library, plan
from abooks.shapes import Drawing, circle, line, poly, rect

FRAME = (60, 120, 550, 640)


def square(size=400, x=100, y=160):
    return Polygon([(x, y), (x + size, y), (x + size, y + size), (x, y + size)])


def star_outline(cx=305, cy=380, ro=230, ri=110, n=5):
    pts = []
    for i in range(2 * n):
        r = ro if i % 2 == 0 else ri
        a = math.radians(90 + 180.0 * i / n)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return Polygon(pts)


class DotsTest(unittest.TestCase):
    def test_numbers_are_one_to_n_and_rules_hold(self):
        for outline, n, level in ((square(), 12, 1), (square(), 20, 1), (star_outline(), 30, 2),
                                  (star_outline(ri=130), 44, 3)):
            puzzle = dots.make(outline, None, n, FRAME)
            self.assertEqual(puzzle["n"], n)
            self.assertEqual(len(puzzle["dots"]), n)
            self.assertEqual(len(puzzle["labels"]), n)
            self.assertEqual(dots.problems(puzzle, None, FRAME, level), [])

    def test_corners_become_dots(self):
        puzzle = dots.make(square(), None, 12, FRAME)
        pts = {(round(x), round(y)) for x, y in puzzle["dots"]}
        for corner in ((100, 160), (500, 160), (500, 560), (100, 560)):
            self.assertIn(corner, pts)

    def test_dot_one_is_at_the_top_and_order_is_clockwise(self):
        puzzle = dots.make(star_outline(), None, 20, FRAME)
        pts = puzzle["dots"]
        self.assertEqual(max(p[1] for p in pts), pts[0][1])
        area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                   for i in range(len(pts))) / 2
        self.assertLess(area, 0)       # negative signed area: clockwise

    def test_spacing(self):
        puzzle = dots.make(star_outline(ri=130), None, 40, FRAME)
        pts = puzzle["dots"]
        n = len(pts)
        for i in range(n):
            self.assertGreaterEqual(math.dist(pts[i], pts[(i + 1) % n]), dots.MIN_GAP - 0.01)
            for j in range(i + 2, n):          # dots 12 and 14 never crowd each other
                if (i, j) != (0, n - 1):
                    self.assertGreaterEqual(math.dist(pts[i], pts[j]), dots.MIN_ANY - 0.01)

    def test_sharp_tips_cannot_take_many_dots(self):
        # at a 36 degree star tip the dots either side of the tip would sit closer than
        # two dots and a number, so a 44-dot puzzle on that star is refused
        with self.assertRaises(ValueError):
            dots.make(star_outline(), None, 44, FRAME)

    def test_too_many_dots_refused(self):
        with self.assertRaises(ValueError):
            dots.make(square(60), None, 30, FRAME)

    def test_numbers_avoid_details(self):
        detail = LineString([(150, 360), (450, 360)]).buffer(1)
        puzzle = dots.make(square(), detail, 16, FRAME)
        self.assertEqual(dots.problems(puzzle, detail, FRAME, 1), [])

    def test_problems_catch_overlap_and_crowding(self):
        puzzle = dots.make(square(), None, 12, FRAME)
        bad = dict(puzzle, labels=[puzzle["labels"][0]] * 12)
        self.assertTrue(any("overlap" in p for p in dots.problems(bad)))
        crowded = dict(puzzle, dots=[[100 + i * 5, 160] for i in range(12)])
        self.assertTrue(any("apart" in p for p in dots.problems(crowded)))
        on_dot = dict(puzzle, labels=[list(box(p[0] - 3, p[1] - 3, p[0] + 3, p[1] + 3).bounds)
                                      for p in puzzle["dots"]])
        self.assertTrue(any("touches dot" in p for p in dots.problems(on_dot)))


def picture():
    """A square to trace (scale 4, so the inset is 2.6 units) with the things a dot page must
    not pre-draw and the things it must: the answer picture's lines inside the inset."""
    d = Drawing()
    d.o(rect(0, 0, 100, 100))                                       # 0 the outline
    d.l(rect(8, 8, 92, 92).exterior)                                 # 1 seam: copies the outline
    d.p(circle(30, 70, 1.5), "k")                                    # 2 chip: 12 pt at scale 4
    d.p(circle(93, 50, 5))                                           # 3 jewel the inset cuts
    d.l(line([(70, 75), (70, 100)]))                                 # 4 stem: the inset cuts one end
    d.p(poly([(50, 64), (64, 50), (50, 36), (36, 50)]))              # 5 diamond: kept
    d.l(line([(0, 20), (100, 20)]))                                  # 6 stripe: cut at both ends
    d.p(rect(-4, 26, 104, 32))                                       # 7 rim across the outline
    d.l(line([(30, 71.5), (30, 85)]))                                # 8 ends at the chip (left out)
    d.l(line([(50, 64), (50, 75)]))                                  # 9 ends at the diamond (kept)
    d.l(line([(45, 84), (45, 96)]))                                  # 10 runs under the tab
    d.o(rect(40, 90, 60, 110))                                       # 11 tab: an outline part
    return d


TRANSFORM = (4.0, 100.0, 120.0)


def page_of(d):
    outline = plan.page_outline(d, TRANSFORM)
    kept = plan.dot_detail_parts(d, TRANSFORM, outline)
    return outline, kept


def faults_of(d, outline, kept):
    return dots.detail_problems(plan.drawn_details(kept), outline,
                                plan.outline_edges(d, TRANSFORM, outline))


class DetailsTest(unittest.TestCase):
    def test_the_page_draws_the_answer_pictures_lines_inside_the_inset(self):
        d = picture()
        outline, kept = page_of(d)
        drawn = [i for i, k in enumerate(kept) if not k["painted"].is_empty]
        self.assertEqual(drawn, [5, 6, 7, 9, 10, 11])
        self.assertEqual(faults_of(d, outline, kept), [])
        inside = outline.buffer(-dots.DETAIL_INSET)
        # the stripe and both edges of the rim are cut short by the inset, never whole
        self.assertLess(kept[6]["painted"].length, kept[6]["answer"].length)
        self.assertEqual(len(dots.line_pieces(kept[7]["painted"])), 2)
        for k in kept:
            self.assertLess(k["painted"].difference(inside.buffer(0.01)).length, 0.01)
        # the tab hides the line under it (an outline part hides again), and the line ends
        # on the tab's inner edge, which the page draws
        self.assertAlmostEqual(kept[10]["painted"].length, 6 * 4.0, places=3)
        self.assertGreater(kept[11]["painted"].length, 20 * 4.0)

    def test_problems_catch_what_breaks_the_answer_picture(self):
        d = picture()
        outline, kept = page_of(d)
        empty = [dict(k, painted=LineString()) for k in kept]
        self.assertTrue(any("draws only 0%" in f for f in faults_of(d, outline, empty)))

        def with_part(i, painted):
            return faults_of(d, outline, [dict(k, painted=painted) if j == i else k
                                          for j, k in enumerate(kept)])
        inside = outline.buffer(-dots.DETAIL_INSET)
        answer = [k["answer"] for k in kept]
        self.assertTrue(any("detail 2 copies" in f for f in with_part(1, answer[1])))
        self.assertTrue(any("detail 3 is only" in f for f in with_part(2, answer[2])))
        self.assertTrue(any("detail 4 is a piece of a line cut" in f
                            for f in with_part(3, answer[3].intersection(inside))))
        self.assertTrue(any("detail 5 is a loose piece" in f
                            for f in with_part(4, answer[4].intersection(inside))))
        self.assertTrue(any("detail 9 ends at a part the page does not draw" in f
                            for f in with_part(8, answer[8])))
        self.assertTrue(any("does not have" in f
                            for f in with_part(5, LineString([(250, 260), (300, 260)]))))
        # a fold line drawn while the rim it ends at is left out (the gift basket)
        no_tab = with_part(11, LineString())
        self.assertTrue(any("detail 11 ends at a part" in f for f in no_tab), no_tab)

    def test_lines_run_on_to_a_hole_of_the_outline(self):
        # a basket: the rim's top line runs under the handle's opening, a hole of the
        # outline with no dots and drawn as a line, so the inset is not applied round it
        d = Drawing()
        d.o(rect(0, 0, 100, 100).difference(rect(30, 60, 70, 90)))      # 0 outline, a hole
        d.l(line([(0, 60), (100, 60)]))                                  # 1 rim under the hole
        d.l(line([(50, 0), (50, 60)]))                                   # 2 a line up to the hole
        outline, kept = page_of(d)
        self.assertEqual(len(outline.interiors), 1)
        self.assertEqual(faults_of(d, outline, kept), [])
        hole = LineString(outline.interiors[0].coords)
        rim = dots.line_pieces(kept[1]["painted"])
        self.assertEqual(len(rim), 1)                    # one line, not two dashes
        self.assertGreater(rim[0].length, 90 * 4.0)
        ends = dots.line_ends(dots.line_pieces(kept[2]["painted"])[0])
        self.assertLessEqual(min(hole.distance(Point(e)) for e in ends), dots.TOUCH)
        # what the page drew while the inset was applied round the holes too
        old = outline.buffer(-dots.DETAIL_INSET)
        for i in (1, 2):
            faults = faults_of(d, outline, [dict(k, painted=k["answer"].intersection(old))
                                            if j == i else k for j, k in enumerate(kept)])
            self.assertTrue(any("detail %d stops 10.5 pt short of a hole" % (i + 1) in f
                                for f in faults), faults)

    def test_a_short_piece_the_inset_cuts_is_left_out(self):
        # the gift basket's V: a line from the rim up to a notch of the outline, which the
        # inset cuts to a stub shorter than DETAIL_MIN that no other line ends on
        d = Drawing()
        d.o(rect(0, 0, 100, 100).difference(rect(40, 38, 60, 101)))     # 0 outline, a slot
        d.p(rect(-4, 26, 104, 32))                                       # 1 rim across the outline
        d.l(line([(45, 32), (45, 38)]))                                  # 2 rim to slot: a stub
        outline, kept = page_of(d)
        self.assertTrue(kept[2]["painted"].is_empty)
        self.assertFalse(kept[1]["painted"].is_empty)
        self.assertEqual(faults_of(d, outline, kept), [])
        stub = kept[2]["answer"].intersection(dots.inset_area(outline))
        faults = faults_of(d, outline, [dict(k, painted=stub) if j == 2 else k
                                        for j, k in enumerate(kept)])
        self.assertTrue(any("detail 3 is a stub only 13.5 pt long" in f for f in faults), faults)

    def test_holes_the_closing_makes_are_filled(self):
        d = Drawing()
        d.o(rect(0, 0, 100, 20))
        d.o(rect(0, 0, 20, 100))
        d.o(rect(80, 0, 100, 100))
        d.o(rect(0, 90, 45, 100))
        d.o(rect(55, 90, 100, 100))                 # a 40 pt gap the closing bridges
        closed = plan.transform_geom(plan.outline_of(d), *TRANSFORM).buffer(24).buffer(-24)
        self.assertEqual(len(closed.interiors), 1)
        self.assertEqual(len(plan.page_outline(d, TRANSFORM, 24.0).interiors), 0)

    def test_small_holes_of_the_outline_are_filled(self):
        d = Drawing()
        d.o(rect(0, 0, 100, 100).difference(circle(30, 50, 2)).difference(circle(70, 50, 10)))
        outline = plan.page_outline(d, TRANSFORM)
        self.assertEqual(len(outline.interiors), 1)         # the 80 pt hole stays
        raw = plan.transform_geom(plan.outline_of(d), *TRANSFORM)
        self.assertTrue(any("hole" in f for f in dots.detail_problems([], raw)))
        self.assertEqual(dots.detail_problems([], outline), [])

    def test_copies_outline_measures_along_the_ring(self):
        # a rectangle with its corners on the outline and its long sides far inside
        outline = square()
        band = Polygon([(100, 300), (500, 300), (500, 360), (100, 360)]).exterior
        self.assertFalse(dots.copies_outline(band, outline))
        seam = Polygon([(105, 165), (495, 165), (495, 555), (105, 555)]).exterior
        self.assertTrue(dots.copies_outline(seam, outline))


LINEAL = ("LineString", "LinearRing", "MultiLineString")
KEY_NEAR = 0.5      # a line of the key this close to a line of the page is the same line, pt
KEY_TOL = 1.0       # line length allowed to differ, per picture, pt


def _outside(a, b):
    """Length of line `a` farther than KEY_NEAR from line `b`."""
    if a.is_empty:
        return 0.0
    return a.length if b.is_empty else a.difference(b.buffer(KEY_NEAR)).length


def _union(entries, weight=None):
    return unary_union([g for g, w in entries if g.geom_type in LINEAL and
                        (weight is None or w is not None and round(w, 3) == weight)])


class AnswerKeyTest(unittest.TestCase):
    """The rule of both books: joining every dot of a dot-to-dot plus the lines the page
    pre-draws gives exactly the picture the answer key shows."""

    @classmethod
    def setUpClass(cls):
        def measure(text, size=plan.SMALL_SIZE):
            return plan.text_width(text, size)
        cls.puzzles = [(slug, dp) for slug in bookmod.SLUGS
                       for dp in plan.make_dots(bookmod.load(slug), measure)]

    def test_every_answer_key_is_its_page_with_the_dots_joined(self):
        # Every dot-to-dot of both books: the key's lines are the path the child draws
        # (straight from dot to dot, and from the last dot back to the star), the holes of
        # the outline (page_outline with the closing the puzzle used: a hole has no dots, so
        # the page draws it) and the lines the page paints (dot_detail_parts), nothing more
        # and nothing less, in the page's weights (the path in the weight the page draws its
        # holes), with no fill. The key built as the art less some details (before this rule)
        # failed on all 24: 22 drew lines the page does not give or lacked lines it gives
        # (Passover bowl 947 pt extra and 474 pt missing, Purim gift basket 484 and 315, the
        # mask 1943 pt extra with its jewels filled black, the crown 381 pt short of the
        # frame its 36 pt closing draws), and the other two drew the outline in another
        # weight. The key drawn with the smooth outline the dots sit on (page_outline's
        # exterior) instead of the path failed on 23 of 24: it showed the scroll's forked
        # ribbon tails (up to 42.5 pt off the path), the scepter's star, the grogger's square
        # teeth and a full corner of the Haggadah where the child draws a diagonal.
        self.assertEqual(len(self.puzzles), 24)
        faults = []
        for slug, dp in self.puzzles:
            drawing = library.get(dp["art"])
            outline = plan.page_outline(drawing, dp["transform"], dp["close"])
            kept = plan.dot_detail_parts(drawing, dp["transform"], outline)
            path = [tuple(p) for p in dp["dots"]]
            want = ([(LineString(path + path[:1]), 1.0)] +
                    [(LineString(r.coords), 1.0) for r in outline.interiors] +
                    [(d["painted"], d["part"].lw) for d in kept if not d["painted"].is_empty])
            key = plan.answer_key(dp)
            got_all, want_all = _union(key), _union(want)
            extra, missing = _outside(got_all, want_all), _outside(want_all, got_all)
            weights = {round(w, 3) for _, w in want} | {round(w, 3) for _, w in key
                                                         if w is not None}
            weighed = sum(_outside(_union(key, w), _union(want, w)) +
                          _outside(_union(want, w), _union(key, w)) for w in weights)
            fills = sum(1 for g, _ in key if g.geom_type not in LINEAL)
            if extra + missing > KEY_TOL or weighed > 2 * KEY_TOL or fills:
                faults.append("%s %d %s: key draws %.0f pt the page does not give, lacks %.0f "
                              "pt it gives, %.0f pt in another weight, %d fills" % (
                                  slug, dp["number"], dp["art"], extra, missing,
                                  max(0.0, weighed - extra - missing), fills))
        self.assertEqual(faults, [], "\n" + "\n".join(faults))


class NumbersTest(unittest.TestCase):
    def test_each_number_is_clearly_nearer_its_own_dot(self):
        for outline, n in ((square(), 16), (star_outline(), 30), (star_outline(ri=130), 44)):
            puzzle = dots.make(outline, None, n, FRAME)
            self.assertFalse([f for f in dots.problems(puzzle) if "nearly" in f])
            pts = puzzle["dots"]
            for i, b in enumerate(puzzle["labels"]):
                own = box(*b).distance(Point(pts[i]))
                for j, p in enumerate(pts):
                    if j != i:
                        self.assertGreaterEqual(box(*b).distance(Point(p)),
                                                own + dots.OWN_MARGIN - 0.01)

    def test_problems_catch_a_number_between_two_dots(self):
        puzzle = dots.make(square(), None, 12, FRAME)
        (ax, ay), (bx, by) = puzzle["dots"][1], puzzle["dots"][2]
        mx, my = (ax + bx) / 2, (ay + by) / 2 + 12
        labels = [list(b) for b in puzzle["labels"]]
        labels[1] = [mx - 6, my - 5, mx + 6, my + 5]
        faults = dots.problems(dict(puzzle, labels=labels))
        self.assertTrue(any("number 2 is nearly as close to dot 3" in f for f in faults), faults)


if __name__ == "__main__":
    unittest.main()
