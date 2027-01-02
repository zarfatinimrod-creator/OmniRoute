import os
import tempfile
import unittest

import _path  # noqa: F401
from hebsvc import bidi, srt

SAMPLE = """1
00:00:01,000 --> 00:00:03,500
Hello there.

2
00:00:03,600 --> 00:00:06,000
How are you
today?

3
00:00:06,500 --> 00:00:07,000
Good.
"""


class ParseWrite(unittest.TestCase):
    def test_parse_basic(self):
        cues = srt.parse(SAMPLE)
        self.assertEqual(len(cues), 3)
        self.assertEqual((cues[0].start, cues[0].end), (1000, 3500))
        self.assertEqual(cues[1].text, "How are you\ntoday?")

    def test_bom_crlf_and_dot_millis(self):
        text = "\U0000feff1\r\n00:00:01.5 --> 00:00:02.25\r\nA\r\n\r\n2\r\n00:00:03,000 --> 00:00:04,000\r\nB\r\n"
        cues = srt.parse(text)
        self.assertEqual(cues[0].start, 1500)
        self.assertEqual(cues[0].end, 2250)
        self.assertEqual(cues[1].text, "B")

    def test_missing_index_and_bad_timecode(self):
        cues = srt.parse("00:00:01,000 --> 00:00:02,000\nNo index\n")
        self.assertEqual(cues[0].index, 1)
        with self.assertRaises(srt.SrtError):
            srt.parse("1\n00:00:01 --> 00:00:02\nbroken\n")

    def test_write_parse_round_trip(self):
        cues = srt.parse(SAMPLE)
        self.assertEqual(srt.parse(srt.format_srt(cues)), cues)
        self.assertEqual(srt.parse(srt.format_srt(cues, crlf=True)), cues)

    def test_ms_tc(self):
        self.assertEqual(srt.ms_to_tc(3_723_456), "01:02:03,456")


class Edits(unittest.TestCase):
    def test_renumber(self):
        cues = [srt.Cue(7, 0, 1000, "a"), srt.Cue(9, 1000, 2000, "b")]
        self.assertEqual([c.index for c in srt.renumber(cues)], [1, 2])

    def test_shift_and_negative(self):
        cues = srt.parse(SAMPLE)
        self.assertEqual(srt.shift(cues, 500)[0].start, 1500)
        with self.assertRaises(srt.SrtError):
            srt.shift(cues, -2000)

    def test_cut(self):
        out = srt.cut(srt.parse(SAMPLE), 3000, 6600)
        self.assertEqual([(c.index, c.start, c.end) for c in out], [(1, 0, 500), (2, 600, 3000), (3, 3500, 3600)])

    def test_regroup_joins_fragments_without_inventing_time(self):
        frags = srt.parse(
            "1\n00:00:00,000 --> 00:00:01,000\n>> The rocket\n\n"
            "2\n00:00:01,000 --> 00:00:02,000\nis very tall.\n\n"
            "3\n00:00:02,000 --> 00:00:03,000\n>> Go for launch.\n")
        out = srt.regroup(frags)
        self.assertEqual([(c.start, c.end, c.text) for c in out],
                         [(0, 2000, "The rocket is very tall."), (2000, 3000, "Go for launch.")])

    def test_wrap_text_balances_two_lines(self):
        t = srt.wrap_text("הרקטה הזאת גבוהה יותר מפסל החירות ושוקלת יותר ממה שחשבתם")
        lines = t.split("\n")
        self.assertEqual(len(lines), 2)
        self.assertTrue(all(len(x) <= 42 for x in lines))


class MergeTranslation(unittest.TestCase):
    def setUp(self):
        self.cues = srt.parse(SAMPLE)
        self.he = ["שלום לכם.", "מה שלומכם היום?", "טוב."]

    def test_round_trip_keeps_every_timecode(self):
        out = srt.merge_translation(self.cues, self.he)
        self.assertTrue(srt.same_timing(self.cues, out))
        back = srt.parse(srt.format_srt(out))
        self.assertTrue(srt.same_timing(self.cues, back))
        self.assertEqual(bidi.strip_controls(back[1].text), "מה שלומכם היום?")

    def test_rlm_marks_on_hebrew_lines(self):
        out = srt.merge_translation(self.cues, self.he)
        for c in out:
            for ln in c.lines:
                self.assertTrue(ln.startswith(bidi.RLM) and ln.endswith(bidi.RLM))
        self.assertEqual(srt.validate(out, max_cps=99, min_duration=0), [])

    def test_count_mismatch_and_empty_refused(self):
        with self.assertRaises(srt.MergeError):
            srt.merge_translation(self.cues, self.he[:2])
        with self.assertRaises(srt.MergeError):
            srt.merge_translation(self.cues, ["א", "", "ב"])

    def test_sheet_round_trip(self):
        rows = srt.to_rows(self.cues, self.he)
        self.assertEqual(srt.targets_from_rows(self.cues, rows), self.he)
        rows[1]["start"] = "00:00:09,000"
        with self.assertRaises(srt.MergeError):
            srt.targets_from_rows(self.cues, rows)

    def test_file_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.srt")
            srt.write_srt(p, srt.merge_translation(self.cues, self.he))
            self.assertTrue(srt.same_timing(self.cues, srt.read_srt(p)))


class Validate(unittest.TestCase):
    def codes(self, cues, **kw):
        return {i.code for i in srt.validate(cues, **kw)}

    def test_long_line_and_too_many_lines(self):
        long = "א" * 43
        self.assertIn("LINE_TOO_LONG", self.codes([srt.Cue(1, 0, 6000, long)]))
        self.assertIn("TOO_MANY_LINES", self.codes([srt.Cue(1, 0, 6000, "א\nב\nג")]))

    def test_reading_speed_flagged(self):
        fast = srt.Cue(1, 0, 1000, "זה משפט ארוך מדי לשנייה אחת")  # 27 chars in 1 s
        self.assertIn("READING_SPEED", self.codes([fast]))
        ok = srt.Cue(1, 0, 3000, "זה משפט קצר")
        self.assertNotIn("READING_SPEED", self.codes([ok]))

    def test_rlm_not_counted_in_length(self):
        line = bidi.RLM + "א" * 42 + bidi.RLM
        self.assertNotIn("LINE_TOO_LONG", self.codes([srt.Cue(1, 0, 7000, line)]))

    def test_overlap_order_duration_numbering(self):
        cues = [srt.Cue(1, 0, 2000, "a"), srt.Cue(3, 1500, 1400, "b")]
        codes = self.codes(cues)
        self.assertTrue({"OVERLAP", "BAD_DURATION", "NUMBERING"} <= codes)

    def test_rtl_punctuation_flag(self):
        self.assertIn("RTL_PUNCTUATION", self.codes([srt.Cue(1, 0, 3000, "שלום.")]))
        self.assertNotIn("RTL_PUNCTUATION", self.codes(srt.rtl_fix([srt.Cue(1, 0, 3000, "שלום.")])))


class Bidi(unittest.TestCase):
    def test_direction_rule(self):
        self.assertTrue(bidi.is_rtl_text("שלום world"))
        self.assertFalse(bidi.is_rtl_text("Hello עולם and more"))
        self.assertFalse(bidi.is_rtl_text("1234"))

    def test_rlm_idempotent(self):
        once = bidi.rlm_line("שלום?")
        self.assertEqual(bidi.rlm_line(once), once)
        self.assertEqual(bidi.rlm_line("Hello."), "Hello.")

    def test_niqqud_not_counted(self):
        self.assertEqual(bidi.visible_len("שָׁלוֹם"), 4)


if __name__ == "__main__":
    unittest.main()
