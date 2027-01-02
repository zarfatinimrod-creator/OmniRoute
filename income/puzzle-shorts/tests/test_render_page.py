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

    def probe(self, script_path, times):
        p = R.plan(script_path, self.cfg, FakeTTS())
        tl = p["timeline"]
        numbers = [min(tl["frames"] - 1, round(t * tl["fps"])) for t in times(tl)]
        return p, list(R.probe(p["payload"], self.work / "probe", numbers).values())

    def test_frame_zero_shows_the_whole_question(self):
        """The feed and the thumbnail show frame 0: headline and hook caption are complete."""
        for path in sorted(SCRIPTS.glob("*.json")):
            with self.subTest(path.name):
                p, (first,) = self.probe(path, lambda tl: [0.0])
                script = p["script"]
                headline = script["headline"].replace("*", "").replace("|", " ").split()
                hook = script["hook"] if isinstance(script["hook"], str) else script["hook"]["text"]
                for word in headline + hook.split():
                    self.assertIn(word, first["text"])   # drawn at full opacity, not dimmed

    def test_end_card_names_only_the_format(self):
        """The end card carries the format name alone, with no "TODAY" in front of it."""
        for end_card in ("books", "no-books"):
            self.cfg["end_card"] = end_card
            for path in sorted(SCRIPTS.glob("*.json")):
                with self.subTest(path.name, end_card=end_card):
                    p, (last,) = self.probe(path, lambda tl: [tl["duration"]])
                    name = p["payload"]["config"]["format_name"].upper()
                    self.assertIn(name, last["text"])
                    self.assertFalse([s for s in last["text"] if "TODAY" in s.upper()])

    def test_every_scale_stays_level_until_its_weights_change(self):
        """The voice says "all three scales are balanced": no beam may lean, not even the
        one with the unknown weight (0.01 rad is 4 px at the end of a beam)."""
        def times(tl):
            reveal = tl["phases"]["reveal"]
            return [n / 6 for n in range(int(reveal["t0"] * 6) + 1)] + [reveal["t1"] - 0.05]
        p, frames = self.probe(SCRIPTS / "006-balance.json", times)
        self.assertGreater(len(frames), 40)
        for frame in frames:
            self.assertEqual(len(frame["scene"]["tilts"]), len(p["script"]["puzzle"]["scales"]))
            for tilt in frame["scene"]["tilts"]:
                self.assertLess(abs(tilt), 0.01)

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
        self.cfg["end_card"] = "books"
        books = self.frames(path, self.key_times, "a")
        self.cfg["end_card"] = "no-books"
        plain = self.frames(path, self.key_times, "b")
        b, p = list(books.values()), list(plain.values())
        self.assertEqual(b[:3], p[:3])
        self.assertNotEqual(b[3], p[3])


if __name__ == "__main__":
    unittest.main()
