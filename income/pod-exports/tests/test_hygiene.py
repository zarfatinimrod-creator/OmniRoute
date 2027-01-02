"""The kit folder is public: no scratch paths, e-mail addresses, links to personal pages, or
words from the owner's private list."""
import os
import re
import unittest

from _kit import KIT
from podexports import owner

TEXT_EXT = (".py", ".md", ".json", ".txt", ".cjs", ".js", ".csv")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def kit_files():
    for root, dirs, files in os.walk(KIT):
        dirs[:] = [d for d in dirs if d != "__pycache__" and not d.startswith(".")]
        for f in files:
            if f.endswith(TEXT_EXT):
                yield os.path.join(root, f)


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


class Hygiene(unittest.TestCase):
    def test_no_scratch_paths_or_emails(self):
        scratch = re.compile("/" + "tmp/|/" + "root/|" + "scratch" + "pad", re.I)
        for p in kit_files():
            text = read(p)
            self.assertIsNone(scratch.search(text), p)
            self.assertIsNone(EMAIL.search(text), p)

    def test_only_output_files_are_images_none_in_the_kit(self):
        for root, dirs, files in os.walk(KIT):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for f in files:
                self.assertFalse(f.lower().endswith((".png", ".jpg", ".svg", ".zip")), os.path.join(root, f))

    def test_public_code_holds_no_private_words(self):
        words = owner.private_words()
        if not words:
            self.skipTest("no private-word list: set POD_EXPORTS_PRIVATE_WORDS or POD_EXPORTS_OWNER_NOTES")
        for p in kit_files():
            low = read(p).lower()
            for w in words:
                self.assertNotIn(w, low, "%s holds a private word" % os.path.relpath(p, KIT))


if __name__ == "__main__":
    unittest.main()
