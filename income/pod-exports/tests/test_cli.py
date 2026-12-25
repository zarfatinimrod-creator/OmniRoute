import os
import tempfile
import unittest

from _kit import KIT

import make_kits


class Cli(unittest.TestCase):
    def test_refuses_output_inside_the_repository(self):
        if not make_kits.repo_root(KIT):
            self.skipTest("not inside a git checkout")
        with self.assertRaises(SystemExit):
            make_kits.parse(["--out", os.path.join(KIT, "out"), "--catalog", KIT, "--seed", "s"])

    def test_needs_a_seed_for_displate_and_a_catalogue_manifest(self):
        tmp = tempfile.mkdtemp()
        old = os.environ.pop("POD_EXPORTS_SEED", None)
        try:
            with self.assertRaises(SystemExit):
                make_kits.parse(["--out", tmp, "--catalog", tmp])
            with self.assertRaises(SystemExit):
                make_kits.parse(["--out", tmp, "--catalog", tmp, "--seed", "s"])
            open(os.path.join(tmp, "manifest.json"), "w").close()
            args = make_kits.parse(["--out", tmp, "--catalog", tmp, "--only", "spreadshirt"])
            self.assertEqual(args.only, "spreadshirt")
        finally:
            if old is not None:
                os.environ["POD_EXPORTS_SEED"] = old


if __name__ == "__main__":
    unittest.main()
