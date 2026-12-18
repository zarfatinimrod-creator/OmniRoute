import copy
import json
import tempfile
import unittest
from pathlib import Path

from helpers import all_scripts, script

from puzzle_shorts.schema import ScriptError, load_script, validate


class Schema(unittest.TestCase):
    def test_batch_scripts_are_valid(self):
        for s in all_scripts():
            with self.subTest(s["id"]):
                self.assertEqual(validate(s), [])

    def test_missing_field(self):
        s = script("001")
        del s["countdown_s"]
        self.assertTrue(any("countdown_s" in e for e in validate(s)))

    def test_countdown_range(self):
        for bad in (4, 11, 6.5, "6"):
            s = script("001")
            s["countdown_s"] = bad
            self.assertTrue(validate(s), bad)

    def test_unknown_format(self):
        s = script("001")
        s["format"] = "crossword"
        self.assertTrue(any("format" in e for e in validate(s)))

    def test_line_too_long_for_one_caption(self):
        s = script("001")
        s["question_lines"].append("Here is a much longer spoken line than a caption holds")
        self.assertTrue(any("question_lines[2]" in e for e in validate(s)))

    def test_invented_statistics_are_refused(self):
        for hook in ("Only 1% can solve this.", "Only a genius gets this.",
                     "Most people get this wrong."):
            s = script("001")
            s["hook"] = hook
            self.assertTrue(validate(s), hook)

    def test_urls_are_refused(self):
        s = script("001")
        s["teaser"] = "More puzzles at https://example.com today"
        self.assertTrue(any("URL" in e for e in validate(s)))

    def test_reveal_must_teach_in_steps(self):
        s = script("001")
        s["explanation_lines"] = ["It is 65.", "That is all."]
        self.assertTrue(any("steps" in e for e in validate(s)))
        s = script("001")
        s["explanation_lines"][0]["step"] = 5
        self.assertTrue(any("numbered" in e for e in validate(s)))

    def test_load_script_reports_the_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = copy.deepcopy(script("001"))
            bad["difficulty"] = "impossible"
            path = Path(tmp) / "bad.json"
            path.write_text(json.dumps(bad))
            with self.assertRaisesRegex(ScriptError, "bad.json.*difficulty"):
                load_script(path)
            path.write_text("{not json")
            with self.assertRaisesRegex(ScriptError, "not valid JSON"):
                load_script(path)


if __name__ == "__main__":
    unittest.main()
