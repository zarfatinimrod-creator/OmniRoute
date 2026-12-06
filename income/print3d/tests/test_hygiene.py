"""C15: no local path, e-mail, token or build output in the code folder; --out in the repo is
refused. This file holds the only literal copies of the forbidden strings."""
import os
import re
import tempfile
import unittest

from _paths import ROOT
import build
import verify

SELF = "tests/test_hygiene.py"
LOCAL_PATTERN = r"/home/|/root/|/tmp/|scratchpad|claude-0"
EMAIL_PATTERN = r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,}"


def _files():
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = sorted(x for x in dirs if x not in ("__pycache__", ".git"))
        for n in sorted(files):
            yield os.path.relpath(os.path.join(d, n), ROOT).replace(os.sep, "/")


def matching(pattern):
    rx = re.compile(pattern, re.I)
    out = []
    for rel in _files():
        with open(os.path.join(ROOT, rel), "rb") as fh:
            data = fh.read()
        if b"\0" not in data and rx.search(data.decode("utf-8", errors="replace")):
            out.append(rel)
    return out


class Hygiene(unittest.TestCase):
    def test_only_this_file_holds_local_paths(self):
        self.assertEqual(matching(LOCAL_PATTERN), [SELF])

    def test_no_email_addresses(self):
        self.assertEqual(matching(EMAIL_PATTERN), [])  # the pattern does not match itself

    def test_verify_scan_agrees(self):
        self.assertEqual(verify.hygiene_hits(ROOT), [])

    def test_no_build_output_or_fonts_in_the_code_folder(self):
        bad = [r for r in _files() if os.path.splitext(r)[1].lower() in
               (".stl", ".3mf", ".png", ".zip", ".ttf", ".otf", ".woff", ".woff2")]
        self.assertEqual(bad, [])

    def test_out_inside_repo_refused(self):
        for inside in (ROOT, os.path.join(ROOT, "out"), os.path.join(build.repo_root(), "x")):
            with self.assertRaises(SystemExit):
                build.check_out_dir(inside)
        with self.assertRaises(SystemExit):
            build.check_out_dir("")
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(build.check_out_dir(d), os.path.realpath(d))


if __name__ == "__main__":
    unittest.main()
