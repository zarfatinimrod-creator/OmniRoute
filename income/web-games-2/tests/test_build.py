"""Builds, zips, texts and the headless browser run (acceptance checks 4-12).

Builds each game twice into temporary folders (14-day daily table, no media): the first build also
runs tools/verify.js (headless Chromium from the system install, every request other than file://
and 127.0.0.1 aborted), the second must give byte-identical zips. Takes a few minutes.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

import w2util

GAMES = ("rootlace", "bargeway")
TEST_GD_ID = "0123456789abcdef0123456789abcdef"  # format-valid placeholder, not a real game id
COMMON = ["--brand", "Test Brand", "--daily-start", "2026-12-07", "--daily-days", "14", "--skip-media"]
RULES = {
    "rootlace": [
        "Tap a square to turn its root a quarter turn.",
        "Join every bud to the seed. When a bud is joined, it blooms.",
        "No root may end in open soil or at the edge of the garden, and the roots may not form a loop.",
        "In gardens with two seeds, each bud must join the seed of its colour, and the two root systems may never "
        "meet.",
        "Stone bridges let one root pass over another. Pebbles hold no root.",
    ],
    "bargeway": [
        "Slide a barge along its length. It stops at the first thing in its way.",
        "Ferries are small and slide up, down, left or right.",
        "Clear a path and sail the gold barge out through the lock gate.",
        "A barred gate opens only while a boat stands on the winch square.",
        "One move = one piece slid any distance in one direction.",
    ],
}
MEDIA_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".mp3", ".ogg", ".wav", ".m4a", ".mp4", ".webm")


def build(game, out, *extra):
    r = subprocess.run([sys.executable, os.path.join(w2util.TOOLS, "build.py"), "--game", game, "--out", out]
                       + COMMON + list(extra), capture_output=True, text=True, timeout=3600, check=False)
    path = os.path.join(out, game, "1.0.0", "build-report.json")
    report = json.loads(w2util.read(path)) if os.path.exists(path) else None
    return r, report


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


class Builds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="w2-test-")
        cls.runs = {}
        for g in GAMES:
            a = os.path.join(cls.tmp, "a")
            b = os.path.join(cls.tmp, "b")
            cls.runs[g] = (build(g, a, "--gd-game-id", TEST_GD_ID),
                           build(g, b, "--gd-game-id", TEST_GD_ID, "--skip-verify"))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def report(self, g, i=0):
        r, rep = self.runs[g][i]
        self.assertIsNotNone(rep, r.stderr[-3000:])
        return rep

    def test_builds_pass_every_check(self):
        for g in GAMES:
            with self.subTest(game=g):
                rep = self.report(g)
                browser = rep["checks"].get("browser") or {}
                self.assertTrue(browser.get("ok"), json.dumps(browser.get("failures"), indent=1)[:4000])
                self.assertTrue(rep["ok"], json.dumps({k: v["problems"] for k, v in rep["targets"].items()}))
                self.assertEqual(sorted(rep["targets"]), ["crazygames", "gamedistribution", "gamepix", "itch"])

    def test_zips_are_deterministic(self):
        for g in GAMES:
            a, b = self.report(g, 0), self.report(g, 1)
            for t in a["targets"]:
                with self.subTest(game=g, target=t):
                    self.assertEqual(a["targets"][t]["sha256"], b["targets"][t]["sha256"])
                    za = os.path.join(self.tmp, "a", g, "1.0.0", a["targets"][t]["zip"])
                    self.assertEqual(sha(za), a["targets"][t]["sha256"])

    def test_zip_rules(self):
        for g in GAMES:
            rep = self.report(g)
            for t, info in rep["targets"].items():
                with self.subTest(game=g, target=t):
                    zp = os.path.join(self.tmp, "a", g, "1.0.0", info["zip"])
                    self.assertEqual(w2util.checks.check_zip(zp, t), [])
                    zf = zipfile.ZipFile(zp)
                    names = zf.namelist()
                    self.assertIn("index.html", names)
                    self.assertIn("fonts/OFL.txt", names)
                    self.assertLessEqual(len(names), 60)
                    self.assertTrue(all(i.file_size <= 400 * 1024 for i in zf.infolist()))
                    self.assertFalse([n for n in names if n.startswith("/") or ".." in n])
                    self.assertFalse([n for n in names if n.lower().endswith(MEDIA_EXT)])
                    html = zf.read("index.html").decode("utf-8")
                    self.assertIn("Test Brand", html)
                    self.assertNotIn('type="module"', html)

    def test_texts(self):
        for g in GAMES:
            with self.subTest(game=g):
                rep = self.report(g)
                self.assertEqual(rep["checks"]["game_text"], [])
                self.assertEqual(rep["checks"]["store_text"], [])
                store = os.path.join(self.tmp, "a", g, "1.0.0", "store")
                for name in os.listdir(store):
                    self.assertNotIn("{{", w2util.read(os.path.join(store, name)), name)


class Sources(unittest.TestCase):
    def test_how_to_text_is_the_rules(self):
        for g in GAMES:
            ui = w2util.read(os.path.join(w2util.ROOT, g, "game", "js", "ui.js"))
            m = re.search(r"var HOW_TEXT = \[(.*?)\];", ui, re.S)
            self.assertIsNotNone(m)
            text = " ".join(re.findall(r"'((?:[^'\\]|\\.)*)'", m.group(1)))
            for rule in RULES[g]:
                with self.subTest(game=g, rule=rule[:30]):
                    self.assertIn(rule, text)

    def test_levels_regenerate_byte_for_byte(self):
        with tempfile.TemporaryDirectory() as tmp:
            for g in GAMES:
                with self.subTest(game=g):
                    out = os.path.join(tmp, g + ".js")
                    w2util.node(os.path.join(g, "tools", "gen_levels.js"), ["--out", out])
                    self.assertEqual(sha(out), sha(os.path.join(w2util.ROOT, g, "game", "js", "levels.js")))

    def test_gd_zip_skipped_without_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, rep = build("rootlace", tmp, "--targets", "itch,gamedistribution", "--skip-verify")
            self.assertIsNotNone(rep, r.stderr[-2000:])
            self.assertEqual(sorted(rep["targets"]), ["itch"])
            self.assertIn("--gd-game-id", rep["skipped"]["gamedistribution"])
            self.assertIn("--daily-start 2026-12-07", rep["skipped"]["gamedistribution"])


if __name__ == "__main__":
    unittest.main()
