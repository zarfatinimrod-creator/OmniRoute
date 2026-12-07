"""STL / 3MF writers and readers, canonical meshes (spec C2, C3, determinism)."""
import os
import tempfile
import unittest
import zipfile

import numpy as np

from _paths import ROOT  # noqa: F401  (puts the package on sys.path)
from print3d import checks, solid, stl, threemf


def cube(s=10.0):
    import manifold3d as m3
    return m3.Manifold.cube([s, s, s])


class StlTest(unittest.TestCase):
    def test_round_trip_and_bytes(self):
        v, f = solid.to_arrays(cube())
        data = stl.encode(v, f)
        self.assertEqual(len(data), 84 + 50 * len(f))
        self.assertEqual(data, stl.encode(v, f))
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "c.stl")
            stl.write(p, v, f)
            ok, info, _ = checks.check_stl(p)
            self.assertTrue(ok, info)
            self.assertAlmostEqual(info["volume"], 1000.0, places=3)


class ThreeMfTest(unittest.TestCase):
    def test_twin_matches_and_fixed_times(self):
        v, f = solid.to_arrays(cube().translate([0.123456789, 1.5, 0]))
        with tempfile.TemporaryDirectory() as d:
            s, m = os.path.join(d, "c.stl"), os.path.join(d, "c.3mf")
            stl.write(s, v, f)
            threemf.write(m, [("c", v, f)], "cube")
            sv, sf = stl.read(s)
            ok, info = checks.check_3mf(m, (sv, sf), "single")
            self.assertTrue(ok, info)
            with zipfile.ZipFile(m) as z:
                self.assertEqual(sorted(z.namelist()),
                                 ["3D/3dmodel.model", "[Content_Types].xml", "_rels/.rels"])
                self.assertTrue(all(i.date_time == (1980, 1, 1, 0, 0, 0) for i in z.infolist()))
            self.assertEqual(threemf.encode([("c", v, f)], "cube"),
                             threemf.encode([("c", v, f)], "cube"))

    def test_reader_refuses_dtd(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.3mf")
            with zipfile.ZipFile(p, "w") as z:
                z.writestr("[Content_Types].xml", threemf.CONTENT_TYPES)
                z.writestr("_rels/.rels", threemf.RELS)
                z.writestr("3D/3dmodel.model", '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]>'
                           '<model unit="millimeter"/>')
            with self.assertRaises(ValueError):
                threemf.read(p)


class CanonicalTest(unittest.TestCase):
    def test_order_independent(self):
        v, f = solid.to_arrays(cube())
        rng = np.random.default_rng(1)
        perm = rng.permutation(len(v))
        inv = np.argsort(perm)
        v2, f2 = v[perm], inv[f][rng.permutation(len(f))]
        a, b = solid.canonical(v2, f2)
        self.assertTrue(np.array_equal(a, v) and np.array_equal(b, f))

    def test_pinched_mesh_refused(self):
        a = cube()
        b = cube().translate([10.0, 10.0, 0.0])  # touches the first along one edge
        with self.assertRaises(solid.MeshError):
            solid.to_arrays(a + b)

    def test_components_split(self):
        from print3d import pipeline
        v, f = solid.to_arrays(cube() + cube().translate([20, 0, 0]))
        parts = pipeline.components(v, f)
        self.assertEqual(len(parts), 2)
        self.assertAlmostEqual(sum(solid.mesh_volume(*p) for p in parts), 2000.0, places=3)


if __name__ == "__main__":
    unittest.main()
