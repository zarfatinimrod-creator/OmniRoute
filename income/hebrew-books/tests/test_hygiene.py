"""The code folder is public: no scratch paths, email addresses or pen name in it, and no
test opens a network connection."""
import os
import re
import unittest

import support

TEXT_EXT = (".py", ".cjs", ".js", ".json", ".tsv", ".md", ".txt", ".cfg", ".toml")
SCRATCH = ["/t" + "mp/", "scratch" + "pad", "claude" + "-0", "income" + "2/", "/ro" + "ot/",
           "/home/" + "user"]
PEN_NAME = "quiet" + " pencil"
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}")
NETWORK = re.compile(r"^\s*(import|from)\s+(urllib|requests|socket|http\.client|httpx|aiohttp)"
                     r"|urlopen\(", re.M)


def files():
    for root, dirs, names in os.walk(support.CODE):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git")]
        for name in names:
            if name.endswith(TEXT_EXT):
                yield os.path.join(root, name)


class HygieneTests(unittest.TestCase):
    def test_no_private_text(self):
        faults = []
        for path in files():
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
            rel = os.path.relpath(path, support.CODE)
            for s in SCRATCH:
                if s in text:
                    faults.append("%s holds %r" % (rel, s))
            if PEN_NAME in text.lower():
                faults.append("%s holds the pen name" % rel)
            for m in EMAIL.findall(text):
                faults.append("%s holds an email-like string %s" % (rel, m))
        self.assertEqual(faults, [])

    def test_tests_stay_offline(self):
        here = os.path.dirname(os.path.abspath(__file__))
        for name in sorted(os.listdir(here)):
            if name.endswith(".py"):
                with open(os.path.join(here, name), encoding="utf-8") as handle:
                    self.assertIsNone(NETWORK.search(handle.read()), name)

    def test_no_product_files_in_the_code_folder(self):
        bad = []
        for root, dirs, names in os.walk(support.CODE):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            bad += [n for n in names if n.endswith((".pdf", ".png", ".ttf", ".xml"))]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
