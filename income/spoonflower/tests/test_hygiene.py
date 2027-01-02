import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sfpatterns  # noqa: E402
from sfpatterns import listings  # noqa: E402


class Hygiene(unittest.TestCase):
    def test_code_folder_is_clean(self):
        self.assertEqual(sfpatterns.scan_code_folder(sfpatterns.HERE, listings.private_words()), [])

    def test_scan_finds_problems(self):
        tmp = tempfile.mkdtemp()
        try:
            with open(os.path.join(tmp, "a.py"), "w") as fh:
                fh.write("x = 'someone" + "@" + "example.org'\n")
            with open(os.path.join(tmp, "b.py"), "w") as fh:
                fh.write("p = '/" + "home/x'\n")
            with open(os.path.join(tmp, "c.md"), "w") as fh:
                fh.write("the seed is zz-" + "qq\n")
            open(os.path.join(tmp, "d.png"), "wb").close()
            bad = sfpatterns.scan_code_folder(tmp, ["zz-qq"])
            self.assertEqual(len(bad), 4, bad)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_repo_root_and_inside(self):
        self.assertTrue(sfpatterns.inside(sfpatterns.HERE, sfpatterns.REPO_ROOT))
        self.assertFalse(sfpatterns.inside(tempfile.gettempdir(), sfpatterns.REPO_ROOT))


if __name__ == "__main__":
    unittest.main()
