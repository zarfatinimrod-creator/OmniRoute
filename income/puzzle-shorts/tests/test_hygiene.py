"""The repository is public: no credential, address, temp path or media file may sit in it."""

import re
import unittest

from helpers import ROOT

# Fixtures: the words the reviewer's search looks for (spec, acceptance check 13).
FORBIDDEN = re.compile(r"(api[_-]?key|token|secret|@gmail|/tmp/claude|scratchpad)", re.I)
MEDIA = {".mp4", ".wav", ".m4a", ".onnx", ".bin", ".otf", ".ttf", ".npy", ".png", ".jpg"}


class Hygiene(unittest.TestCase):
    def files(self):
        return [p for p in ROOT.rglob("*") if p.is_file() and "__pycache__" not in p.parts]

    def test_no_forbidden_words(self):
        hits = []
        for path in self.files():
            if path.name == "test_hygiene.py" or path.suffix.lower() in MEDIA:
                continue
            for n, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                if FORBIDDEN.search(line):
                    hits.append(f"{path.relative_to(ROOT)}:{n}")
        self.assertEqual(hits, [])

    def test_no_media_model_or_font_files(self):
        self.assertEqual([p.name for p in self.files() if p.suffix.lower() in MEDIA], [])

    def test_page_draws_from_time_only(self):
        for name in ("engine.js", "scenes.js"):
            source = (ROOT / "puzzle_shorts" / "web" / name).read_text(encoding="utf-8")
            for banned in ("Date.now", "new Date", "performance.now", "requestAnimationFrame",
                           "Math.random", "setTimeout", "setInterval"):
                self.assertNotIn(banned, source, f"{name} must not use {banned}")


if __name__ == "__main__":
    unittest.main()
