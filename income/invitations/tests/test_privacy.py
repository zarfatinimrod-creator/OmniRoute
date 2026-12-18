"""The code folder is public: no scratch paths, home paths, secrets or personal details in it."""

import os
import re
import unittest

from tests import _util

TEXT_EXT = {".py", ".js", ".cjs", ".css", ".json", ".md", ".txt", ".html", ".sh"}
# built from pieces so this file does not match itself
BANNED = [
    "/t" + "mp/",
    "scratch" + "pad",
    "claude" + "-0",
    "/ho" + "me/",
    "/ro" + "ot/",
    "Users" + "/",
    "api" + "_key",
    "sec" + "ret=",
    "pass" + "word=",
    "to" + "ken=",
]
BANNED_WORDS = ["ar" + "my", "milit" + "ary", "I" + "DF", "צב" + "א", "מילו" + "אים", "צה" + "״ל", 'צה"' + "ל"]
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE = re.compile(r"(?<!\d)0(5\d|[2-489])-?\d{7}(?!\d)")


def code_files():
    for root, dirs, files in os.walk(_util.CODE_DIR):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git")]
        for f in files:
            if os.path.splitext(f)[1] in TEXT_EXT:
                yield os.path.join(root, f)


class PrivacyTest(unittest.TestCase):
    def test_no_paths_secrets_or_banned_words(self):
        for path in code_files():
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            rel = os.path.relpath(path, _util.CODE_DIR)
            for b in BANNED:
                self.assertNotIn(b, text, f"{rel} contains {b!r}")
            for w in BANNED_WORDS:
                self.assertIsNone(re.search(rf"(?<![A-Za-z֐-׿]){re.escape(w)}(?![A-Za-z֐-׿])", text),
                                  f"{rel} contains {w!r}")

    def test_no_emails_or_phone_numbers_outside_licences(self):
        for path in code_files():
            rel = os.path.relpath(path, _util.CODE_DIR)
            if os.path.basename(path) in ("OFL.txt", "license.txt") or rel.startswith("vendor"):
                continue  # licence texts carry the font and library authors' public contact lines
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            self.assertIsNone(EMAIL.search(text), f"{rel} has an email address")
            self.assertIsNone(PHONE.search(text), f"{rel} has a phone number")

    def test_no_output_files_in_code_folder(self):
        for root, _dirs, files in os.walk(_util.CODE_DIR):
            for f in files:
                self.assertFalse(f.endswith((".mp4", ".pdf", ".png", ".jpg")), os.path.join(root, f))


if __name__ == "__main__":
    unittest.main()
