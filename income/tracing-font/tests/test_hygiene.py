"""Repo hygiene (spec 4.1 and check 3o). This file holds the only copy of the forbidden
strings, so it is the only file the search may match."""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SELF = os.path.join("tests", "test_hygiene.py")
# scratch paths, e-mail addresses, and the name of the font family the old skeleton was fitted to
PATTERN = r"/tmp/|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,}|noto"
# what no name record of the fonts may hold (spec 3g)
NAME_PATTERN = r"@|http|noto"
# paths of this machine that must never be written into the repo
LOCAL_PATTERN = r"/home/|/root/|scratchpad|claude-0"


def _files(root):
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x != "__pycache__")
        for name in sorted(files):
            yield os.path.join(d, name)


def matches(root=ROOT, pattern=PATTERN):
    """Files (relative to root) whose text matches pattern, ignoring case; binary files skipped."""
    rx = re.compile(pattern, re.I)
    found = []
    for path in _files(root):
        with open(path, "rb") as f:
            data = f.read()
        if b"\0" in data:
            continue
        if rx.search(data.decode("utf-8", errors="replace")):
            found.append(os.path.relpath(path, root))
    return found


class Hygiene(unittest.TestCase):
    def test_only_this_file_holds_the_forbidden_strings(self):
        self.assertEqual(matches(), [SELF])

    def test_no_local_paths(self):
        self.assertEqual(matches(pattern=LOCAL_PATTERN), [SELF])

    def test_no_font_files_or_build_output_in_the_repo(self):
        bad = [p for p in _files(ROOT)
               if os.path.splitext(p)[1].lower() in (".ttf", ".otf", ".woff", ".woff2", ".pdf", ".png", ".zip")]
        self.assertEqual(bad, [])

    def test_strokes_json_has_no_font_key(self):
        import json
        with open(os.path.join(ROOT, "data", "strokes.json"), encoding="utf-8") as f:
            data = json.load(f)
        self.assertNotIn("font", data)
        self.assertEqual(data["source"], "clean-room construction rules, see PROVENANCE.md")


if __name__ == "__main__":
    unittest.main()
