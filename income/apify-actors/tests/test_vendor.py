"""tools/vendor.py: the copies match their sources, the copied Actor runs on its own
copies only, and the Docker files are the ones the spec names."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import helpers
from tools import ACTORS, vendor


def sha256(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def source_of(entry):
    label = entry["source"]
    if label.startswith("puzzle-books/") or label.startswith("apify-actors/"):
        return os.path.join(helpers.INCOME, label)
    return None  # a system font or the generated licence text


class Vendor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tempfile.mkdtemp()
        with open(os.devnull, "w") as quiet:
            stdout, sys.stdout = sys.stdout, quiet
            try:
                vendor.main(["--dest-root", cls.root])
            finally:
                sys.stdout = stdout

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def record(self, actor):
        with open(os.path.join(self.root, actor, "src", "VENDORED.json"), encoding="utf-8") as h:
            return json.load(h)

    def test_copies_match_their_sources(self):
        for actor in ACTORS:
            for entry in self.record(actor)["files"]:
                path = os.path.join(self.root, actor, "src", entry["path"])
                self.assertEqual(sha256(path), entry["sha256"], entry["path"])
                source = source_of(entry)
                if source:
                    self.assertEqual(sha256(source), entry["sha256"], entry["path"])

    def test_uncommitted_sources_are_recorded(self):
        for actor in ACTORS:
            record = self.record(actor)
            labels = {e["source"] for e in record["files"]}
            self.assertIsInstance(record["uncommittedSources"], list)
            self.assertLessEqual(set(record["uncommittedSources"]), labels)
            self.assertFalse(any(x.startswith("system font") for x in record["uncommittedSources"]))

    def test_fonts_and_licence_are_included(self):
        for actor in ACTORS:
            paths = {e["path"] for e in self.record(actor)["files"]}
            for name in vendor.FONT_FILES:
                self.assertIn("fonts/" + name, paths)
            with open(os.path.join(self.root, actor, "src", "fonts", "OFL.txt"),
                      encoding="utf-8") as handle:
                text = handle.read()
            self.assertIn("SIL OPEN FONT LICENSE Version 1.1", text)
            self.assertIn("Reserved Font Name Liberation", text)

    def test_the_interior_gets_the_modules_it_imports(self):
        paths = {e["path"] for e in self.record("puzzle-book-interior")["files"]}
        for name in ("sudoku", "grader", "books", "nonogram", "pdf_interior", "pdfcheck",
                     "wordsearch", "kdp", "layout"):
            self.assertIn("puzzlebooks/%s.py" % name, paths)
        self.assertIn("puzzlebooks/blocklist.rot13.txt", paths)
        self.assertNotIn("puzzlebooks/aplus.py", paths)  # not imported, not shipped

    def test_the_copy_runs_on_its_own_modules(self):
        for actor in ACTORS:
            folder = os.path.join(self.root, actor)
            code = ("import src.core, puzzlebooks, common; from common import cover; "
                    "print(puzzlebooks.__file__); print(common.__file__); print(cover.fonts_dir())")
            out = subprocess.run([sys.executable, "-c", code], cwd=folder, capture_output=True,
                                 text=True, timeout=120, env=dict(os.environ, PYTHONPATH=""))
            self.assertEqual(out.returncode, 0, out.stderr)
            for line in out.stdout.split():
                self.assertTrue(os.path.realpath(line).startswith(os.path.realpath(folder)), line)

    def test_vendored_copies_in_the_repository_are_current(self):
        for actor in ACTORS:
            path = os.path.join(helpers.ACTORS_DIR, actor, "src", "VENDORED.json")
            if not os.path.isfile(path):
                continue  # not vendored here: nothing to compare
            with open(path, encoding="utf-8") as handle:
                record = json.load(handle)
            for entry in record["files"]:
                source = source_of(entry)
                if source:
                    self.assertEqual(sha256(source), entry["sha256"],
                                     "%s is stale: run tools/vendor.py" % entry["path"])


class DockerFiles(unittest.TestCase):
    def test_dockerfile_and_requirements(self):
        import PIL
        import reportlab
        for actor in ACTORS:
            folder = os.path.join(helpers.ACTORS_DIR, actor)
            with open(os.path.join(folder, "Dockerfile"), encoding="utf-8") as handle:
                docker = handle.read()
            self.assertIn("FROM apify/actor-python:3.13", docker)
            self.assertIn("COPY --chown=myuser:myuser requirements.txt ./", docker)
            self.assertIn('CMD ["python3", "-m", "src"]', docker)
            with open(os.path.join(folder, "requirements.txt"), encoding="utf-8") as handle:
                pins = dict(line.strip().split("==") for line in handle if line.strip())
            self.assertEqual(pins, {"apify": "4.3.0", "reportlab": reportlab.Version,
                                    "pillow": PIL.__version__})


if __name__ == "__main__":
    unittest.main()
