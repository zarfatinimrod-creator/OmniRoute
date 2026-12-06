import os
import re
import sys
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shapely.geometry import Polygon, box  # noqa: E402

from designcat import geom as G  # noqa: E402
from designcat.svg import Doc, poly_d  # noqa: E402

NS = "{http://www.w3.org/2000/svg}"


class SvgWriterTest(unittest.TestCase):
    def make(self):
        doc = Doc(400, 300).background("#F5ECD9")
        ring = box(50, 50, 250, 250).difference(box(100, 100, 200, 200))
        doc.group("ring").fill(ring, "#2f2f2f")
        doc.group("lines").stroke([(10, 10), (390, 290)], "#aa3300", 6)
        return doc

    def test_root_and_groups(self):
        root = ET.fromstring(self.make().to_string().split("?>", 1)[1])
        self.assertEqual(root.tag, NS + "svg")
        self.assertEqual(root.get("viewBox"), "0 0 400 300")
        self.assertEqual((root.get("width"), root.get("height")), ("400", "300"))
        ids = [g.get("id") for g in root if g.tag == NS + "g"]
        self.assertEqual(ids, ["background", "ring", "lines"])

    def test_colours_are_lowercase_hex(self):
        doc = self.make()
        self.assertEqual(doc.colours, {"#f5ecd9", "#2f2f2f", "#aa3300"})
        for c in re.findall(r'(?:fill|stroke)="([^"]+)"', doc.to_string()):
            self.assertTrue(c == "none" or re.fullmatch(r"#[0-9a-f]{6}", c), c)

    def test_filled_subpaths_close(self):
        d = poly_d(box(0, 0, 10, 10).difference(box(3, 3, 6, 6)))
        subs = [s for s in re.split(r"(?=M)", d) if s.strip()]
        self.assertEqual(len(subs), 2)
        self.assertTrue(all(s.strip().endswith("Z") for s in subs))

    def test_min_stroke_is_tracked(self):
        doc = self.make()
        doc.group("fine").strokes([[(0, 0), (5, 5)]], "#000000", 3)
        self.assertEqual(doc.min_stroke, 3)

    def test_bad_group_id_refused(self):
        with self.assertRaises(ValueError):
            Doc(10, 10).group("Bad Id")

    def test_empty_group_not_written(self):
        doc = Doc(10, 10).background("#ffffff")
        doc.group("nothing").fill(Polygon(), "#000000")
        self.assertNotIn('id="nothing"', doc.to_string())

    def test_smooth_closed_stroke_ends_with_z(self):
        doc = Doc(100, 100)
        doc.group("c").stroke(G.circle(50, 50, 20, 12).exterior.coords[:-1], "#000000", 4, closed=True, smooth=True)
        d = re.search(r'\sd="([^"]+)"', doc.to_string()).group(1)
        self.assertTrue(d.endswith("Z"))


if __name__ == "__main__":
    unittest.main()
