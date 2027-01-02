import struct
import tempfile
import unittest
from pathlib import Path

from helpers import all_scripts

from puzzle_shorts import mp4atoms
from puzzle_shorts import render as R
from puzzle_shorts.__main__ import check_batch


def box(kind: bytes, payload: bytes = b"") -> bytes:
    return struct.pack(">I4s", 8 + len(payload), kind) + payload


class BatchRules(unittest.TestCase):
    def test_first_batch_is_clean(self):
        scripts = all_scripts()
        self.assertEqual(check_batch(scripts), [])
        self.assertEqual(len({s["format"] for s in scripts}), 6)
        self.assertEqual(sorted(s["difficulty"] for s in scripts),
                         ["easy", "easy", "hard", "medium", "medium", "medium"])

    def test_same_format_twice_in_a_row(self):
        scripts = all_scripts()
        scripts[1] = dict(scripts[0], id="002-copy", number=2)
        problems = check_batch(scripts)
        self.assertTrue(any("in a row" in p for p in problems))
        self.assertTrue(any("repeats the puzzle" in p for p in problems))


class OutputFolder(unittest.TestCase):
    def test_config_default_is_the_end_card_that_may_be_published_today(self):
        self.assertEqual(R.load_config()["end_card"], "no-books")

    def test_folder_note_says_whether_to_upload(self):
        with tempfile.TemporaryDirectory() as tmp:
            note = R.write_folder_note(Path(tmp) / "out", "no-books")
            self.assertEqual(note.name, "README.txt")
            self.assertTrue(note.read_text().startswith("Upload these."))
            self.assertEqual(len(note.read_text().splitlines()), 1)
            held = R.write_folder_note(Path(tmp) / "out" / "books", "books").read_text()
            self.assertIn("Do NOT upload these yet", held)
            self.assertIn("book link", held)


class Mp4Atoms(unittest.TestCase):
    def write(self, data: bytes) -> Path:
        tmp = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
        tmp.write(data)
        tmp.close()
        self.addCleanup(Path(tmp.name).unlink)
        return Path(tmp.name)

    def test_fast_start_and_edit_lists(self):
        moov = box(b"moov", box(b"trak", box(b"edts", box(b"elst", b"\0" * 8))))
        fast = self.write(box(b"ftyp", b"isom") + moov + box(b"mdat", b"x" * 32))
        self.assertEqual(mp4atoms.summary(fast),
                         {"top_level": ["ftyp", "moov", "mdat"], "fast_start": True, "edit_lists": 1})
        slow = self.write(box(b"ftyp", b"isom") + box(b"mdat", b"x" * 32) + box(b"moov", box(b"trak")))
        s = mp4atoms.summary(slow)
        self.assertFalse(s["fast_start"])
        self.assertEqual(s["edit_lists"], 0)

    def test_truncated_file_does_not_crash(self):
        self.assertEqual(mp4atoms.summary(self.write(b"\0\0\0\x20moov"))["top_level"], [])


if __name__ == "__main__":
    unittest.main()
