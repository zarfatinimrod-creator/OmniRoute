"""The folder is published in a public repository: no personal data, keys, scratch
paths or large files in it. The patterns are built from pieces so this file does not
match itself."""
import os
import re
import unittest

import helpers

SKIP_DIRS = {"__pycache__", "puzzlebooks", "common_vendored", "fonts", "storage"}
PATTERNS = [re.compile(r"@[a-z0-9-]+\.[a-z]"), re.compile("apify" + "_api_"),
            re.compile("/" + "tmp/"), re.compile("scratch" + "pad"), re.compile("/" + "home/"),
            re.compile("/" + "root/"), re.compile("C:" + r"\\" + "Users")]


def files():
    for root, dirs, names in os.walk(helpers.ACTORS_DIR):
        rel = os.path.relpath(root, helpers.ACTORS_DIR)
        vendored = os.path.join("src", "common")
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS
                   and not os.path.join(rel, d).endswith(vendored)]
        for name in names:
            if name != "VENDORED.json" and not name.endswith(".pyc"):
                yield os.path.join(root, name)


class Hygiene(unittest.TestCase):
    def test_no_personal_data_keys_or_scratch_paths(self):
        for path in files():
            with open(path, encoding="utf-8", errors="replace") as handle:
                text = handle.read()
            for pattern in PATTERNS:
                match = pattern.search(text)
                self.assertIsNone(match, "%s: %s" % (os.path.relpath(path, helpers.ACTORS_DIR),
                                                      match and match.group(0)))

    def test_no_large_files(self):
        for path in files():
            self.assertLess(os.path.getsize(path), 2 * 1024 * 1024, path)

    def test_no_test_output_inside_the_repository(self):
        for actor in ("kdp-cover-template", "puzzle-book-interior"):
            folder = os.path.join(helpers.ACTORS_DIR, actor)
            for name in os.listdir(folder):
                self.assertNotRegex(name, r"\.(pdf|png)$|^storage$|^out", name)


if __name__ == "__main__":
    unittest.main()
