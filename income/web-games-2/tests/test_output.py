"""Checks on a finished output folder (acceptance checks 3, 5 and 13 on the real products).

Skipped unless W2_OUT names the folder given to tools/build.py --out. Then for every
W2_OUT/<game>/<version>/: build-report.json says ok, every zip still matches its sha256 and the zip
rules, the daily table inside each zip passes the daily checks for every day, and the media pass
the media checks. The folder must stay under 150 MB.
"""

import hashlib
import json
import os
import unittest
import zipfile

import test_dailies
import w2util

OUT = os.environ.get("W2_OUT", "")


def game_dirs():
    for game in ("rootlace", "bargeway"):
        base = os.path.join(OUT, game)
        if os.path.isdir(base):
            for version in sorted(os.listdir(base)):
                d = os.path.join(base, version)
                if os.path.isfile(os.path.join(d, "build-report.json")):
                    yield game, d


@unittest.skipUnless(OUT, "set W2_OUT to the build output folder")
class Output(unittest.TestCase):
    def test_reports_zips_dailies_media(self):
        found = list(game_dirs())
        self.assertTrue(found, "no build-report.json under W2_OUT")
        for game, d in found:
            rep = json.loads(w2util.read(os.path.join(d, "build-report.json")))
            with self.subTest(game=game):
                self.assertTrue(rep["ok"])
                tables = set()
                for t, info in rep["targets"].items():
                    zp = os.path.join(d, info["zip"])
                    with open(zp, "rb") as f:
                        self.assertEqual(hashlib.sha256(f.read()).hexdigest(), info["sha256"])
                    self.assertEqual(w2util.checks.check_zip(zp, t), [])
                    with zipfile.ZipFile(zp) as zf:
                        tables.add(zf.read("js/dailies.js"))
                self.assertEqual(len(tables), 1, "zips carry different daily tables")
                text = tables.pop().decode("utf-8")
                table = json.loads(text[text.index("{"):text.rindex("}") + 1])
                test_dailies.check_table(self, game, table, rep["daily_start"], len(table["days"]))
                if os.path.isdir(os.path.join(d, "media")):
                    self.assertEqual(w2util.checks.check_media(os.path.join(d, "media")), [])

    def test_size(self):
        total = 0
        for dirpath, _dirs, files in os.walk(OUT):
            total += sum(os.path.getsize(os.path.join(dirpath, f)) for f in files)
        self.assertLess(total, 150 * 1024 * 1024)


if __name__ == "__main__":
    unittest.main()
