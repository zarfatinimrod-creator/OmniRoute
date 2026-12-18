"""Plates, determinism and an end-to-end build + verify of one small product (P10)."""
import filecmp
import os
import tempfile
import unittest

from _paths import ROOT  # noqa: F401
import verify
from print3d import pipeline, products


class Plates(unittest.TestCase):
    def test_pack_fits_and_keeps_gaps(self):
        parts = products.group_parts("clips") + products.group_parts("alef")
        plates = pipeline.pack_plates(parts)
        for objs in plates:
            boxes = []
            for _, v, _f in objs:
                lo, hi = v.min(axis=0), v.max(axis=0)
                self.assertGreaterEqual(lo.min(), -1e-4)
                self.assertLessEqual(hi[0], 180 + 1e-4)
                self.assertLessEqual(hi[1], 180 + 1e-4)
                self.assertAlmostEqual(float(lo[2]), 0.0, places=4)
                boxes.append((lo, hi))
            for i, (a0, a1) in enumerate(boxes):
                for b0, b1 in boxes[i + 1:]:
                    apart_x = b0[0] >= a1[0] + 5 - 1e-3 or a0[0] >= b1[0] + 5 - 1e-3
                    apart_y = b0[1] >= a1[1] + 5 - 1e-3 or a0[1] >= b1[1] + 5 - 1e-3
                    self.assertTrue(apart_x or apart_y)


class EndToEnd(unittest.TestCase):
    def test_build_twice_same_bytes_and_verify(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            pipeline.build(a, only=["P10"], log=lambda *_: None)
            pipeline.build(b, only=["P10"], log=lambda *_: None)
            names = sorted(os.path.relpath(os.path.join(dp, n), a)
                           for dp, _, fn in os.walk(a) for n in fn)
            self.assertGreater(len(names), 15)
            for n in names:
                self.assertTrue(filecmp.cmp(os.path.join(a, n), os.path.join(b, n),
                                            shallow=False), n)
            code = verify.main(["--out", a])
            with open(os.path.join(a, "verify-report.txt"), encoding="utf-8") as fh:
                report = fh.read()
            self.assertEqual(code, 0, report[:3000])


if __name__ == "__main__":
    unittest.main()
