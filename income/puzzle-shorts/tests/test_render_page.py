"""Draws real frames in headless Chromium with a fake voice.  Local only: no
network, no voice model.  Skipped when Node, Playwright or the Inter font is missing."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from helpers import SCRIPTS

from puzzle_shorts import render as R
from puzzle_shorts.tts import FakeTTS


def _browser_ready() -> bool:
    if not shutil.which("node") or not (Path(R.DEFAULT_FONT_DIR) / "Inter-Black.otf").is_file():
        return False
    return subprocess.run(["node", "-e", "require('playwright')"],
                          capture_output=True).returncode == 0


@unittest.skipUnless(_browser_ready(), "needs Node with Playwright and the Inter font")
class Page(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.work = Path(self.tmp.name)
        self.cfg = R.load_config()

    def frames(self, script_path, times, sub="a"):
        p = R.plan(script_path, self.cfg, FakeTTS())
        tl = p["timeline"]
        numbers = [min(tl["frames"] - 1, round(t * tl["fps"])) for t in times(tl)]
        return R.frames_to_png(p["payload"], self.work / sub, numbers, self.work / sub / "png")

    @staticmethod
    def key_times(tl):
        ph = tl["phases"]
        return [0.0, ph["countdown"]["t0"] + 1.0, ph["reveal"]["t1"] - 0.2, ph["end"]["t1"] - 0.3]

    def test_every_format_draws_without_a_page_error(self):
        for path in sorted(SCRIPTS.glob("*.json")):
            with self.subTest(path.name):
                hashes = self.frames(path, self.key_times)
                self.assertEqual(len(set(hashes.values())), 4)   # four different pictures
                for png in (self.work / "a" / "png").glob(path.stem + "_f00000.png"):
                    self.assertGreater(png.stat().st_size, 60_000)   # frame 0 is not empty

    def test_all_text_stays_inside_the_safe_area(self):
        for name in ("Puzzle Ledger", "Chalkline Riddles", "Nine Second Mind"):
            for end_card in ("books", "no-books"):
                self.cfg.update(channel_name=name, end_card=end_card)
                for path in sorted(SCRIPTS.glob("*.json")):
                    with self.subTest(path.name, name=name, end_card=end_card):
                        p = R.plan(path, self.cfg, FakeTTS())
                        self.assertEqual(R.audit_text(p["payload"], self.work / "audit", every=10), {})

    def test_same_script_same_pixels(self):
        path = SCRIPTS / "002-matchstick.json"
        first = self.frames(path, self.key_times, "a")
        second = self.frames(path, self.key_times, "b")
        self.assertEqual(first, second)

    def test_end_card_variant_changes_only_the_end(self):
        path = SCRIPTS / "001-sequence.json"
        books = self.frames(path, self.key_times, "a")
        self.cfg["end_card"] = "no-books"
        plain = self.frames(path, self.key_times, "b")
        b, p = list(books.values()), list(plain.values())
        self.assertEqual(b[:2], p[:2])
        self.assertNotEqual(b[3], p[3])


if __name__ == "__main__":
    unittest.main()
