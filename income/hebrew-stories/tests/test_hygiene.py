"""Repo hygiene: no story text, email, or scratch path in this folder, and the commands
refuse source/output/data folders inside the repository."""
import io
import os
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stderr

from helpers import CODE

from ehs import PathError, outside_repo, xhtml

sys.path.insert(0, CODE)
import build  # noqa: E402
import verify  # noqa: E402


class FilesTest(unittest.TestCase):
    def test_no_long_hebrew_run(self):
        for path in verify.repo_files():
            with open(path, encoding="utf-8", errors="replace") as handle:
                for run in xhtml.HEBREW_RUN.findall(handle.read()):
                    self.assertLessEqual(len(run.split()), 12, path)

    def test_no_email_url_token_or_scratch_path(self):
        token = re.compile(r"https?://\S*[?&](token|key|access_token|sig)=", re.I)
        for path in verify.repo_files():
            with open(path, encoding="utf-8", errors="replace") as handle:
                data = handle.read()
            self.assertIsNone(verify.EMAIL.search(data), path)
            self.assertIsNone(token.search(data), path)
            for s in verify.SCRATCH:
                self.assertNotIn(s, data, path)

    def test_no_product_files(self):
        for path in verify.repo_files():
            self.assertIsNone(verify.PRODUCT.search(os.path.basename(path)), path)


class RefusalTest(unittest.TestCase):
    def test_outside_repo(self):
        with self.assertRaises(PathError):
            outside_repo(os.path.join(CODE, "out"), "output")
        with self.assertRaises(PathError):
            outside_repo(CODE, "output")
        with self.assertRaises(PathError):
            outside_repo("", "source")
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(outside_repo(folder, "output"), os.path.abspath(folder))

    def test_build_refuses_in_repo_output(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(SystemExit) as caught, redirect_stderr(io.StringIO()):
                build.main(["--source", folder, "--out", os.path.join(CODE, "out"),
                            "--data-dir", folder, "--author", "X"])
        self.assertIn("refused", str(caught.exception.code))

    def test_verify_refuses_in_repo_source(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(SystemExit) as caught, redirect_stderr(io.StringIO()):
                verify.main([folder, "--source", os.path.join(CODE, "data"), "--data-dir",
                             folder, "--epubcheck", "x.jar"])
        self.assertIn("refused", str(caught.exception.code))


if __name__ == "__main__":
    unittest.main()
