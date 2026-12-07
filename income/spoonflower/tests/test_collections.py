import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sfpatterns import collections as K  # noqa: E402
from sfpatterns import colourways, use_design_catalog  # noqa: E402


class Collections(unittest.TestCase):
    def test_shape(self):
        self.assertEqual(len(K.COLLECTIONS), 8)
        self.assertEqual(len(K.designs()), 24)
        self.assertEqual([c.cid for c in K.COLLECTIONS], ["c%d" % i for i in range(1, 9)])
        for c in K.COLLECTIONS:
            self.assertEqual(len(c.families), 3)
            self.assertEqual(len(set(c.families)), 3)
            for f in c.families:
                self.assertIn(f, colourways.FAMILIES)
            self.assertEqual(len(c.moods), 3)
            self.assertTrue(set(c.moods) <= set(colourways.MOODS))
            self.assertGreaterEqual(len(set(c.moods)), 2, c.cid)  # a collection offers different looks

    def test_application_set(self):
        app = K.application_designs()
        self.assertEqual(sorted(c.fid for c, _ in app), sorted(K.APPLICATION_FIDS))
        self.assertEqual(len({c.cid for c, _ in app}), 5)
        self.assertEqual(len({c.set for c, _ in app}), 4)
        self.assertEqual(len({c.fid for c, _ in app if c.set == "PG"}), 2)
        # c1 (QG08) is the Adobe file's grid recoloured, so the geometric design is c6 (QG03)
        self.assertEqual(app[0][0].cid, "c6")
        self.assertFalse(K.by_cid("c1").application)

    def test_variants_exist(self):
        from sfpatterns import generators

        for c in K.COLLECTIONS:
            if c.variant:
                self.assertIn(c.variant, generators.VARIANTS)
        self.assertEqual(K.by_cid("c2").variant, "fern_fronds_apart")
        self.assertEqual(K.by_cid("c7").variant, "dandelion_clocks_backed")

    def test_file_names_and_sizes(self):
        names = [c.filename(f) for c, f in K.designs()]
        self.assertEqual(len(set(names)), 24)
        for n in names:
            self.assertRegex(n, K.FILE_RE)
        self.assertEqual(K.by_cid("c1").filename("harbour"), "sf-c1-nested-arches-harbour.png")
        for c in K.COLLECTIONS:
            w, h = c.size
            self.assertEqual(K.ROLL_PX % w, 0)
            self.assertEqual((w, h), (1800, 1200) if c.set == "CF" else (1800, 1800))
            self.assertEqual(c.repeat_in, "12 x 8" if c.set == "CF" else "12 x 12")

    def test_generators_exist_as_seamless_patterns(self):
        use_design_catalog()
        from designcat import registry

        registry.load_all()
        for c in K.COLLECTIONS:
            spec = registry.REGISTRY[c.fid]
            self.assertTrue(spec.tiled, c.fid)
            # the tile keeps the generator's aspect
            self.assertEqual(spec.width * c.size[1], spec.height * c.size[0])


if __name__ == "__main__":
    unittest.main()
