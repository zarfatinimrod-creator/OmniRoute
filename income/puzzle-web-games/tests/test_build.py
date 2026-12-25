"""The builds: tools/build.py makes the three zips, they pass the zip rules, they are byte for byte
the same on a second run, the GameDistribution zip waits for a Game ID, the publisher name comes from
--brand, each build's About screen tells the truth about saving and tracking, and the real builds pass
the headless browser checks in tools/verify.js (offline, no console errors, solved by mouse, touch and
keyboard, ads only between levels, playable without any SDK, no circled clue cut off)."""
import hashlib
import json
import os
import shutil
import tempfile
import unittest
import zipfile

from helpers import run  # first: it puts tools/ on sys.path

import build  # noqa: E402
import checks  # noqa: E402

TEST_GD_ID = "test-game-id-0000"  # a made-up id in the accepted shape, never a real one
# A fixed first day keeps the daily table (js/dailies.js) the same in every run; 40 days keeps it quick.
DAILY = ["--daily-start", "2026-12-06", "--daily-days", "40"]
# A made-up publisher name; the '&' checks that the build escapes it for HTML.
TEST_BRAND = "Test Desk & Sons"
BRAND = ["--brand", TEST_BRAND]


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


class BuildTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qpp-test-build-")
        cls.out_a = os.path.join(cls.tmp, "a")
        cls.stage = os.path.join(cls.tmp, "stage")
        run(["python3", "tools/build.py", "--out", cls.out_a, "--gd-game-id", TEST_GD_ID,
             "--skip-media", "--skip-verify", "--stage-dir", cls.stage] + DAILY + BRAND)
        cls.ver = os.path.join(cls.out_a, "margin-line", "1.0.0")
        with open(os.path.join(cls.ver, "build-report.json"), encoding="utf-8") as f:
            cls.report = json.load(f)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def zip_path(self, target):
        return os.path.join(self.ver, target, build.ZIP_NAMES[target])

    def test_report_is_clean(self):
        self.assertTrue(self.report["ok"], json.dumps(self.report, indent=1)[:3000])
        self.assertEqual(sorted(self.report["targets"]), ["crazygames", "gamedistribution", "itch"])

    def test_zips_follow_the_rules(self):
        for t in ("itch", "crazygames", "gamedistribution"):
            zp = self.zip_path(t)
            self.assertEqual(checks.check_zip(zp, t, build.SDK_URLS), [], t)
            names = zipfile.ZipFile(zp).namelist()
            self.assertIn("index.html", names, t)
            self.assertLess(os.path.getsize(zp), 2 * 1024 * 1024, t)
            unpacked = sum(i.file_size for i in zipfile.ZipFile(zp).infolist())
            self.assertLess(unpacked, 2 * 1024 * 1024, t)

    def test_each_zip_carries_only_its_own_adapter(self):
        want = {"itch": "none.js", "crazygames": "crazygames.js", "gamedistribution": "gamedistribution.js"}
        for t, adapter in want.items():
            z = zipfile.ZipFile(self.zip_path(t))
            adapters = [n for n in z.namelist() if n.startswith("js/adapters/")]
            self.assertEqual(adapters, ["js/adapters/" + adapter], t)
            html = z.read("index.html").decode("utf-8")
            self.assertIn('src="js/adapters/%s"' % adapter, html, t)
            config = z.read("js/config.js").decode("utf-8")
            self.assertIn(t, config)
            if t == "gamedistribution":
                self.assertIn(TEST_GD_ID, config)
            else:
                self.assertNotIn(TEST_GD_ID, config)

    def test_each_zip_carries_the_daily_table(self):
        self.assertEqual(self.report["daily_table"]["start"], "2026-12-06")
        self.assertEqual(self.report["daily_table"]["days"], 40)
        for t in ("itch", "crazygames", "gamedistribution"):
            z = zipfile.ZipFile(self.zip_path(t))
            self.assertIn('src="js/dailies.js"', z.read("index.html").decode("utf-8"), t)
            table = z.read("js/dailies.js").decode("utf-8")
            self.assertIn('var QPP_DAILIES = {"start":"2026-12-06","days":[', table, t)
            self.assertEqual(table.count("\n["), 40, t)

    def test_bad_daily_options_are_refused(self):
        for bad in (["--daily-start", "06/12/2026"], ["--daily-days", "0"]):
            with self.assertRaises(AssertionError):
                run(["python3", "tools/build.py", "--out", os.path.join(self.tmp, "e"),
                     "--skip-media", "--skip-verify"] + bad)

    def test_second_build_is_identical(self):
        out_b = os.path.join(self.tmp, "b")
        run(["python3", "tools/build.py", "--out", out_b, "--gd-game-id", TEST_GD_ID,
             "--skip-media", "--skip-verify"] + DAILY + BRAND)
        ver_b = os.path.join(out_b, "margin-line", "1.0.0")
        for t in ("itch", "crazygames", "gamedistribution"):
            self.assertEqual(sha(self.zip_path(t)), sha(os.path.join(ver_b, t, build.ZIP_NAMES[t])), t)
        for name in sorted(os.listdir(os.path.join(self.ver, "store"))):
            self.assertEqual(sha(os.path.join(self.ver, "store", name)),
                             sha(os.path.join(ver_b, "store", name)), name)

    def test_gamedistribution_waits_for_a_game_id(self):
        out_c = os.path.join(self.tmp, "c")
        run(["python3", "tools/build.py", "--out", out_c, "--skip-media", "--skip-verify"] + DAILY)
        ver_c = os.path.join(out_c, "margin-line", "1.0.0")
        with open(os.path.join(ver_c, "build-report.json"), encoding="utf-8") as f:
            rep = json.load(f)
        self.assertIn("gamedistribution", rep["skipped"])
        # The report's rebuild hint repeats this build's brand and first daily day.
        self.assertIn('--brand "Margin Line" --daily-start 2026-12-06', rep["skipped"]["gamedistribution"])
        self.assertFalse(os.path.exists(os.path.join(ver_c, "gamedistribution")))
        self.assertTrue(os.path.exists(os.path.join(ver_c, "itch", build.ZIP_NAMES["itch"])))
        # Without --brand the build names the neutral default, never a publisher written in the folder.
        html = zipfile.ZipFile(os.path.join(ver_c, "itch", build.ZIP_NAMES["itch"])).read("index.html").decode("utf-8")
        self.assertEqual(html.count('<span class="brand">Margin Line</span>'), 3)
        with open(os.path.join(ver_c, "store", "itch-game-page.md"), encoding="utf-8") as f:
            self.assertIn("Also from Margin Line: ", f.read())

    def test_about_screen_privacy_line_is_true_per_build(self):
        for t in ("itch", "crazygames", "gamedistribution"):
            z = zipfile.ZipFile(self.zip_path(t))
            html = z.read("index.html").decode("utf-8")
            self.assertIn('<p id="a-privacy">%s</p>' % build.PRIVACY[t], html, t)
            text = "\n".join(z.read(n).decode("utf-8").lower() for n in z.namelist() if n.endswith(checks.TEXT_EXT))
            for claim in ("no tracking", "this device only"):
                if t == "itch":
                    self.assertIn(claim, text, t)
                else:
                    self.assertNotIn(claim, text, "%s zip claims %r" % (t, claim))

    def test_brand_comes_from_the_command_line(self):
        self.assertEqual(self.report["brand"], TEST_BRAND)
        for t in ("itch", "crazygames", "gamedistribution"):
            z = zipfile.ZipFile(self.zip_path(t))
            html = z.read("index.html").decode("utf-8")
            self.assertEqual(html.count('<span class="brand">Test Desk &amp; Sons</span>'), 3, t)
            self.assertNotIn('<span class="brand">Margin Line</span>', html, t)
            self.assertEqual(json.loads(z.read("build.json").decode("utf-8"))["brand"], TEST_BRAND, t)
        for name in ("itch-game-page.md", "itch-pdf-page.md"):
            with open(os.path.join(self.ver, "store", name), encoding="utf-8") as f:
                self.assertIn("Also from %s: " % TEST_BRAND, f.read(), name)
        # The GD text's rebuild line carries this build's brand and first daily day, so a GD zip built
        # from it later matches the itch and CrazyGames zips.
        with open(os.path.join(self.ver, "store", "gamedistribution.md"), encoding="utf-8") as f:
            self.assertIn('--brand "%s" --daily-start 2026-12-06 --gd-game-id ' % TEST_BRAND, f.read())

    def test_bad_brand_is_refused(self):
        for bad in ("", "<b>Name</b>", "x" * 61, "{{BRAND}}"):
            with self.assertRaises(AssertionError):
                run(["python3", "tools/build.py", "--out", os.path.join(self.tmp, "f"), "--brand", bad,
                     "--skip-media", "--skip-verify"] + DAILY)

    def test_bad_game_id_is_refused(self):
        with self.assertRaises(AssertionError):
            run(["python3", "tools/build.py", "--out", os.path.join(self.tmp, "d"),
                 "--gd-game-id", "bad id; rm", "--skip-media", "--skip-verify"] + DAILY)

    def test_store_text(self):
        store = os.path.join(self.ver, "store")
        self.assertEqual(checks.check_store_dir(store), [])
        for name in os.listdir(store):
            with open(os.path.join(store, name), encoding="utf-8") as f:
                self.assertNotIn("{{", f.read(), name)

    def test_builds_play_in_a_headless_browser(self):
        checks_dir = os.path.join(self.tmp, "verify")
        args = ["node", "tools/verify.js", "--out", checks_dir]
        for t in ("itch", "crazygames", "gamedistribution"):
            args += ["--build", "%s=%s" % (t, os.path.join(self.stage, t))]
        out = run(args, timeout=1800)
        rep = json.loads(out.stdout.strip().splitlines()[-1])
        self.assertTrue(rep["ok"], "\n".join(rep["failures"]))


if __name__ == "__main__":
    unittest.main()
