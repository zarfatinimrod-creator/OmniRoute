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

    def test_the_seed_has_no_default(self):
        import contextlib
        import importlib.util
        import inspect
        import io
        import tempfile
        from hebbooks import book1, book2
        # by path: a sibling folder on sys.path has its own build.py
        spec = importlib.util.spec_from_file_location("hebbooks_build",
                                                      os.path.join(support.CODE, "build.py"))
        build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build)
        for fn in (book1.make_puzzles, book1.build, book1.owner_sheet_words, book2.render):
            self.assertIs(inspect.signature(fn).parameters["seed"].default,
                          inspect.Parameter.empty, fn.__name__)
        saved = os.environ.pop("HEBBOOKS_SEED", None)
        try:
            with tempfile.TemporaryDirectory() as tmp, self.assertRaises(SystemExit), \
                    contextlib.redirect_stderr(io.StringIO()) as err:
                build.main(["--out", tmp, "--author", "A", "--data-dir", tmp])
            self.assertIn("HEBBOOKS_SEED", err.getvalue())
        finally:
            if saved is not None:
                os.environ["HEBBOOKS_SEED"] = saved

    def test_a_short_seed_is_refused(self):
        # The generator and a printed grid are public, so a seed below 2**64 could be found by
        # trying every value; build.py stops before it reads any data.
        import contextlib
        import importlib.util
        import io
        import tempfile
        spec = importlib.util.spec_from_file_location("hebbooks_build",
                                                      os.path.join(support.CODE, "build.py"))
        build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build)
        self.assertEqual(build.MIN_SEED, 2 ** 64)
        for short in ("1", "999999", str(2 ** 64 - 1)):
            with tempfile.TemporaryDirectory() as tmp, self.assertRaises(SystemExit), \
                    contextlib.redirect_stderr(io.StringIO()) as err:
                build.main(["--out", tmp, "--author", "A", "--data-dir", tmp, "--seed", short])
            self.assertIn("2**64", err.getvalue(), short)

    def test_no_product_files_in_the_code_folder(self):
        bad = []
        for root, dirs, names in os.walk(support.CODE):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            bad += [n for n in names if n.endswith((".pdf", ".png", ".ttf", ".xml"))]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
