"""Every name used from the sibling puzzle-books package exists with the expected
parameters, so a change there fails here, in one place."""
import inspect
import unittest

from helpers import ROOT  # noqa: F401

from abooks import reuse


class ReuseTest(unittest.TestCase):
    def test_expected_signatures(self):
        for name, functions in reuse.EXPECTED.items():
            module = reuse.module(name)
            for fn, params in functions.items():
                self.assertTrue(hasattr(module, fn), "%s.%s missing" % (name, fn))
                got = list(inspect.signature(getattr(module, fn)).parameters)
                self.assertEqual(got[:len(params)], params, "%s.%s" % (name, fn))

    def test_constants_used(self):
        self.assertGreater(reuse.kdp().BLEED_IN, 0)
        self.assertTrue(hasattr(reuse.registry(), "DuplicateError"))

    def test_only_reuse_imports_the_sibling(self):
        import os
        root = os.path.join(ROOT, "abooks")
        for f in os.listdir(root):
            if f.endswith(".py") and f != "reuse.py":
                with open(os.path.join(root, f), encoding="utf-8") as h:
                    text = h.read()
                self.assertNotIn("import puzzlebooks", text, f)
                self.assertNotIn("from puzzlebooks", text, f)


if __name__ == "__main__":
    unittest.main()
