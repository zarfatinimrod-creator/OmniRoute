"""Design checks on in-memory parts (spec C4-C10) and the divider plans."""
import math
import unittest

from _paths import ROOT  # noqa: F401
from print3d import checks, solid
from print3d.designs import cutter, dividers, dreidel, gragger, mezuzah, organizers, tiles


def arrays(part):
    return solid.to_arrays(part.man)


class Cutters(unittest.TestCase):
    def test_alef_and_samekh(self):
        for ch, size in (("א", "L"), ("ס", "M")):
            v, f = arrays(cutter.make(ch, size))
            ok, d = checks.check_cutter(v, f, ch, size)
            self.assertTrue(ok, (ch, size, d))
            self.assertTrue(checks.topology(v, f)["edges_ok"])

    def test_mem_scrap_piece_is_reported_not_counted(self):
        v, f = arrays(cutter.make("מ", "M"))
        ok, d = checks.check_cutter(v, f, "מ", "M")
        self.assertTrue(ok, d)
        self.assertGreater(d["scrap_pieces_mm2"], 100)

    def test_mirror_is_caught(self):
        v, f = arrays(cutter.make("ג", "L"))
        v = v.copy()
        v[:, 0] *= -1
        f = f[:, [0, 2, 1]]  # keep the winding outward after the mirror
        ok, d = checks.check_cutter(v, f, "ג", "L")
        self.assertFalse(ok, d)


class Gragger(unittest.TestCase):
    def test_mechanics(self):
        part, rotor, frame = gragger.make()
        v, f = arrays(part)
        ok, d = checks.check_gragger(v, f)
        self.assertTrue(ok, d)
        self.assertGreaterEqual(d["min_gap"], 0.35)
        self.assertGreaterEqual(d["engaged_angles"], 1)
        self.assertEqual(len(checks.bodies(solid.from_arrays(v, f))), 2)


class Dreidel(unittest.TestCase):
    def test_letters_and_balance(self):
        for ver in ("israel", "abroad"):
            v, f = arrays(dreidel.make(ver))
            ok, d = checks.check_dreidel(v, f, ver)
            self.assertTrue(ok, (ver, d))
            man = solid.from_arrays(v, f)
            self.assertTrue(checks.check_walls(man)[0])
            self.assertTrue(checks.check_overhang(v, f)[0])
            # printed handle-down: half way up the handle the section is the d 7 handle itself
            # (a hull that swallowed the handle into a cone failed this)
            area = solid.slice_geom(man, dreidel.HANDLE_L / 2).area
            self.assertAlmostEqual(area, math.pi * (dreidel.HANDLE_D / 2) ** 2, delta=1.0)


class Printability(unittest.TestCase):
    def test_parts_single_body_on_bed(self):
        parts = [tiles.tile("א", magnet=True), mezuzah.body(12), mezuzah.cover(12),
                 organizers.hook_screw(), organizers.cable_dock()]
        for p in parts:
            v, f = arrays(p)
            man = solid.from_arrays(v, f)
            self.assertEqual(len(checks.bodies(man)), p.bodies, p.stem)
            self.assertTrue(checks.check_bed(v, man)[0], p.stem)
            self.assertTrue(checks.check_walls(man)[0], p.stem)
            self.assertTrue(checks.check_overhang(v, f, p.bridges)[0], p.stem)


class Dividers(unittest.TestCase):
    def test_plans(self):
        for pr in dividers.PRESETS:
            pieces, sleeves = dividers.plan(pr)
            for kind, total in (("long", pr.length - dividers.END_CLEAR),
                                ("cross", pr.width - dividers.END_CLEAR)):
                ps = [p for p in pieces if p["kind"] == kind]
                self.assertAlmostEqual(sum(p["length"] for p in ps), total, places=6)
                for p in ps:
                    self.assertLessEqual(p["length"], dividers.MAX_LEN)
                    for s in p["slots"]:  # no cut through a slot
                        self.assertGreater(s, dividers.SLEEVE_LEN / 2)
                        self.assertLess(s, p["length"] - dividers.SLEEVE_LEN / 2)
            self.assertEqual(sleeves, sum(p["joints"] * p["qty"] for p in pieces
                                          if p["index"] == 0))
            self.assertLessEqual(pr.height, pr.depth - 5)


if __name__ == "__main__":
    unittest.main()
