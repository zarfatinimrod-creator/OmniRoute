"""Nothing in this folder talks to the network: no network module is imported."""
import os
import re
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# joined at run time (not folded into the compiled file) so a grep of the tests finds nothing
WORDS = ["".join(pair) for pair in (("url", "open"), ("requ", "ests"), ("soc", "ket"),
                                    ("http", ".client"), ("url", "lib.request"), ("ftp", "lib"),
                                    ("smtp", "lib"))]


class NoNetworkTest(unittest.TestCase):
    def test_no_network_modules(self):
        found = []
        for root, dirs, files in os.walk(HERE):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for name in files:
                if name.endswith(".py"):
                    path = os.path.join(root, name)
                    with open(path, encoding="utf-8") as handle:
                        text = handle.read()
                    for word in WORDS:
                        if re.search(r"\b%s\b" % re.escape(word), text):
                            found.append("%s: %s" % (os.path.relpath(path, HERE), word))
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
