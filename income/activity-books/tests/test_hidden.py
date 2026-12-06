import random
import unittest

from helpers import ROOT  # noqa: F401

from abooks import hidden
from abooks.shapes import Drawing, circle, line, rect

FRAME = (60, 120, 560, 600)


def lookup(name):
    d = Drawing()
    if name == "ball":
        d.p(circle(50, 50, 40))
    elif name == "box":
        d.p(rect(10, 10, 90, 90))
    elif name == "wall":
        d.p(rect(0, 0, 400, 300))
    elif name == "shelf":
        d.p(rect(0, 0, 60, 100))
    elif name == "pillow":
        d.p(rect(0, 0, 100, 60))
    elif name == "rack_with_ball":              # decor that shows a ball
        d.p(rect(0, 0, 100, 20))
        d.p(circle(50, 60, 30))
    elif name == "noisy":                       # a grogger: its sound lines stick out
        d.p(circle(40, 50, 30))
        d.l(line([(74, 50), (100, 50)]))
        d.l(line([(74, 60), (96, 72)]))
    return d


def kinds(name):
    return {"rack_with_ball": {"rack_with_ball", "ball"}}.get(name, {name})


class HiddenTest(unittest.TestCase):
    def test_layout_meets_rules(self):
        for seed in range(6):
            page = hidden.layout(lookup, [{"name": "shelf", "x": 310, "y": 360, "size": 200}],
                                 [("ball", 3), ("box", 2)], [], FRAME, random.Random(seed))
            self.assertEqual(hidden.problems(lookup, page, FRAME), [])
            self.assertEqual(page["counts"], {"ball": 3, "box": 2})

    def test_targets_and_decoys_keep_off_the_furniture(self):
        shelf = {"name": "shelf", "x": 310, "y": 360, "size": 200}
        for seed in range(6):
            page = hidden.layout(lookup, [shelf], [("ball", 4)], ["box"], FRAME,
                                 random.Random(seed))
            furniture = hidden.solid_shape(lookup, shelf)
            for it in page["items"]:
                if it["role"] != "background":
                    self.assertGreaterEqual(hidden.item_shape(lookup, it).distance(furniture),
                                            hidden.FURNITURE_GAP - 0.01)
        page = hidden.layout(lookup, [], [("ball", 1)], [], FRAME, random.Random(3))
        ball = page["items"][0]
        on_shelf = dict(page, items=[dict(shelf, x=ball["x"], y=ball["y"], role="background"),
                                     ball])
        self.assertTrue(any("crosses the shelf" in p
                            for p in hidden.problems(lookup, on_shelf, FRAME)))

    def test_decor_showing_a_target_is_counted(self):
        # the crown on a costume rack was one more crown than the page asked for
        page = hidden.layout(lookup, [], [("ball", 2)], [], FRAME, random.Random(4))
        rack = {"name": "rack_with_ball", "x": 120, "y": 160, "size": 60, "role": "background"}
        with_rack = dict(page, items=[rack] + page["items"])
        self.assertEqual(hidden.problems(lookup, page, FRAME, kinds), [])
        faults = hidden.problems(lookup, with_rack, FRAME, kinds)
        self.assertTrue(any("3 ball drawn on the page, 2 stated" in p for p in faults))

    def test_foreground_never_hides_more_than_allowed(self):
        fg = [{"name": "pillow", "x": 200 + 90 * k, "y": 300, "size": 110} for k in range(4)]
        for seed in range(6):
            page = hidden.layout(lookup, [], [("ball", 4)], [], FRAME, random.Random(seed),
                                 foreground=fg)
            self.assertEqual(hidden.problems(lookup, page, FRAME), [])
            for i, it in enumerate(page["items"]):
                if it["role"] == "target":
                    self.assertGreaterEqual(hidden.visibility(lookup, page, i), 0.6)

    def test_problems_catch_wrong_count_small_and_hidden(self):
        page = hidden.layout(lookup, [], [("ball", 2)], [], FRAME, random.Random(1))
        wrong = dict(page, counts={"ball": 3})
        self.assertTrue(any("counts" in p for p in hidden.problems(lookup, wrong, FRAME)))
        tiny = dict(page, items=[dict(it, size=20) for it in page["items"]])
        self.assertTrue(any("tall" in p for p in hidden.problems(lookup, tiny, FRAME)))
        first = page["items"][0]
        covered = dict(page, items=page["items"] + [{"name": "box", "x": first["x"],
                                                     "y": first["y"], "size": 90,
                                                     "role": "foreground"}])
        self.assertTrue(any("visible" in p for p in hidden.problems(lookup, covered, FRAME)))

    def test_lines_and_frame_keep_their_distance(self):
        # a grogger's sound lines ran into the next grogger; an egg touched the frame
        for seed in range(4):
            page = hidden.layout(lookup, [], [("noisy", 6)], [], FRAME, random.Random(seed),
                                 max_angle=10)
            self.assertEqual(hidden.spacing_problems(lookup, page["items"], FRAME), [])
            self.assertEqual(hidden.problems(lookup, page, FRAME), [])
        a = {"name": "noisy", "x": 200, "y": 300, "size": 100, "role": "target"}
        b = dict(a, x=a["x"] + 104)        # footprints 34 pt apart, a's lines reach b
        self.assertGreater(hidden.item_shape(lookup, a).distance(hidden.item_shape(lookup, b)),
                           hidden.GAP)
        faults = hidden.spacing_problems(lookup, [a, b], FRAME)
        self.assertTrue(any("closer than" in f and "frame" not in f for f in faults), faults)
        edge = dict(a, x=FRAME[0] + 50)
        self.assertTrue(any("frame" in f for f in hidden.spacing_problems(lookup, [edge],
                                                                          FRAME)))

    def test_gaps_are_paper_between_the_strokes(self):
        # two outlines painted 3 pt wide whose centre lines were 2.2 to 2.6 pt apart
        # overlapped on paper (an egg against a plant pot, a spoon against a bookshelf)
        shelf = {"name": "shelf", "x": 300, "y": 360, "size": 100, "role": "background"}
        box = {"name": "box", "x": 0, "y": 360, "size": 100, "role": "target"}
        shelf_right = hidden.item_shape(lookup, shelf).bounds[2]
        for gap in (2.2, 2.6, 4.5):                 # centre line to centre line, pt
            item = dict(box, x=shelf_right + gap + 50)
            centre = hidden.item_shape(lookup, item).distance(hidden.item_shape(lookup, shelf))
            self.assertAlmostEqual(centre, gap, places=3)
            page = {"items": [shelf, item], "counts": {"box": 1}}
            crosses = any("crosses the shelf" in f for f in hidden.problems(lookup, page, FRAME))
            self.assertEqual(crosses, gap < 2 * (hidden.LW / 2 + 0.5) + hidden.FURNITURE_GAP)
        from abooks import interior
        self.assertEqual(hidden.LW, interior.LW)     # strokes measured as they are printed

    def test_key_circle_per_target(self):
        page = hidden.layout(lookup, [], [("ball", 3)], ["box"], FRAME, random.Random(2))
        self.assertEqual(len(hidden.key_circles(lookup, page)), 3)


if __name__ == "__main__":
    unittest.main()
