"""Append-only journals: rows survive a round trip, a torn line is skipped and flagged."""
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from shopbot.journal import AlreadyWritten, append, read, read_torn, write_once


class JournalTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def test_append_then_read_round_trip(self):
        path = self.dir / "pool" / "2026-11-29.jsonl"  # the folder does not exist yet
        first = {"product_id": "1005001", "title": "מעמד לטלפון", "sold_floor": 1000}
        append(path, first)
        append(path, {"product_id": "1005002", "t": "2026-11-29T06:00:00+00:00"})
        rows = read(path)
        self.assertEqual([r["product_id"] for r in rows], ["1005001", "1005002"])
        self.assertEqual(rows[0]["title"], "מעמד לטלפון")
        self.assertEqual(rows[0]["sold_floor"], 1000)
        # a missing "t" is filled with the UTC time of the write; a given one is kept
        self.assertEqual(datetime.fromisoformat(rows[0]["t"]).utcoffset(), timedelta(0))
        self.assertEqual(rows[1]["t"], "2026-11-29T06:00:00+00:00")
        self.assertNotIn("t", first)  # the caller's dict is left alone
        self.assertTrue(path.read_bytes().endswith(b"\n"))
        self.assertFalse(read_torn(path))

    def test_unicode_line_separators_inside_a_row_do_not_split_it(self):
        # scraped titles carry these; only "\n" ends a journal line
        titles = ["Phone\u2028stand", "Phone\u2029stand", "Phone\x85stand"]
        path = self.dir / "picks.jsonl"
        for i, title in enumerate(titles):
            append(path, {"product_id": str(i), "title": title})
        self.assertEqual([r["title"] for r in read(path)], titles)
        self.assertFalse(read_torn(path))
        pool = self.dir / "pool" / "2026-11-29.jsonl"
        write_once(pool, [{"title": title} for title in titles])
        self.assertEqual([r["title"] for r in read(pool)], titles)
        self.assertFalse(read_torn(pool))

    def test_missing_journal_reads_as_empty(self):
        path = self.dir / "picks.jsonl"
        self.assertEqual(read(path), [])
        self.assertFalse(read_torn(path))

    def test_torn_last_line_is_skipped_and_flagged(self):
        path = self.dir / "readings.jsonl"
        append(path, {"product_id": "1005001"})
        with open(path, "a", encoding="utf-8") as f:
            f.write('{"product_id": "10050')  # the write died mid-row: no newline
        rows = read(path)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["product_id"], "1005001")
        self.assertTrue(read_torn(path))

    def test_append_after_a_torn_line_keeps_the_new_row_whole(self):
        path = self.dir / "readings.jsonl"
        append(path, {"product_id": "1005001"})
        with open(path, "a", encoding="utf-8") as f:
            f.write('{"product_id": "10050')
        append(path, {"product_id": "1005003"})
        self.assertEqual([r["product_id"] for r in read(path)], ["1005001", "1005003"])
        self.assertTrue(read_torn(path))

    def test_write_once_refuses_second_write(self):
        path = self.dir / "state" / "registration.json"
        write_once(path, [{"zap_reading": "same_item", "n_per_group": 60}])
        before = path.read_bytes()
        self.assertEqual(read(path), [{"zap_reading": "same_item", "n_per_group": 60}])
        with self.assertRaises(AlreadyWritten):
            write_once(path, [{"zap_reading": "same_type", "n_per_group": 10}])
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual([p.name for p in path.parent.iterdir()], ["registration.json"])


if __name__ == "__main__":
    unittest.main()
