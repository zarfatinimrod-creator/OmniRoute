"""Repository hygiene (acceptance check 14): this folder is in a public repository."""

import os
import re
import shutil
import subprocess
import unittest

import w2util

SKIP_DIRS = {"__pycache__", "node_modules"}
SKIP_EXT = (".woff", ".woff2", ".pyc")
# Built from pieces so this file does not match itself.
PATH_WORDS = ["/" + "tmp/", "scratch" + "pad", "/" + "home/", "/" + "root/", "C:" + "\\Users"]
PATTERNS = [
    ("email address", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")),
    ("GitHub token", re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})")),
    ("API key", re.compile(r"\b(sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}|xox[abpr]-[A-Za-z0-9-]{10,})")),
    ("private key", re.compile("-----BEGIN [A-Z ]*PRIVATE " + "KEY-----")),
    ("long hex secret", re.compile(r"\b[0-9a-f]{40,}\b")),
]


def files():
    for dirpath, dirnames, filenames in os.walk(w2util.ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            if not name.endswith(SKIP_EXT):
                yield os.path.join(dirpath, name)


class Hygiene(unittest.TestCase):
    def test_no_secrets_or_local_paths(self):
        problems = []
        for path in files():
            text = w2util.read(path)
            rel = os.path.relpath(path, w2util.ROOT)
            for word in PATH_WORDS:
                if word in text:
                    problems.append("%s: local path %r" % (rel, word))
            for label, rx in PATTERNS:
                m = rx.search(text)
                if m:
                    problems.append("%s: %s %r" % (rel, label, m.group(0)[:12]))
        self.assertEqual(problems, [])

    def test_copied_files_name_their_source(self):
        """Files adapted from income/puzzle-web-games say so on their first lines."""
        for rel in ("tools/build.py", "tools/checks.py", "tools/verify.js", "tools/capture.js", "tools/gen_dailies.js",
                    "shared/js/shell.js", "shared/js/storage.js"):
            head = w2util.read(os.path.join(w2util.ROOT, rel), 400)
            self.assertIn("Adapted from income/puzzle-web-games/", head, rel)

    @unittest.skipUnless(shutil.which("git"), "git not installed")
    def test_margin_line_folder_unchanged(self):
        """income/puzzle-web-games has no change against the last commit (read-only git status)."""
        other = os.path.join(os.path.dirname(w2util.ROOT), "puzzle-web-games")
        if not os.path.isdir(other):
            self.skipTest("income/puzzle-web-games not present")
        r = subprocess.run(["git", "-C", other, "status", "--porcelain", "--", "."], capture_output=True, text=True,
                           check=False)
        if r.returncode != 0:
            self.skipTest("not a git checkout")
        self.assertEqual(r.stdout, "")


if __name__ == "__main__":
    unittest.main()
