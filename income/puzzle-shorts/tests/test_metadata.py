import re
import unittest

from helpers import all_scripts, script

from puzzle_shorts import metadata as M


class Metadata(unittest.TestCase):
    def test_every_script_gives_valid_upload_text(self):
        for s in all_scripts():
            for end_card in ("books", "no-books"):
                with self.subTest(s["id"], end_card=end_card):
                    text = M.build(s, end_card)
                    self.assertEqual(M.check(text), [])
                    title = text.splitlines()[0][len("TITLE: "):]
                    self.assertEqual(title, s["title"])
                    self.assertLessEqual(len(title), 100)
                    self.assertIn(M.VOICE_LINE, text)
                    self.assertIn("PINNED COMMENT:", text)
                    self.assertIn("TIKTOK/REELS CAPTION:", text)
                    tags = re.findall(r"#\w+", text.split("HASHTAGS: ")[1].splitlines()[0])
                    self.assertTrue(3 <= len(tags) <= 5)
                    self.assertIn("#shorts", tags)

    def test_books_line_only_with_the_books_end_card(self):
        self.assertIn("Puzzle books: link on our channel page.", M.build(script("001"), "books"))
        self.assertNotIn("book", M.build(script("001"), "no-books").lower())

    def test_no_upload_schedule_is_promised(self):
        for s in all_scripts():
            for end_card in ("books", "no-books"):
                text = M.build(s, end_card)
                self.assertIn("More puzzles on the channel.", text)
                self.assertNotRegex(text.lower(), r"every day|daily|tomorrow")
        good = M.build(script("001"))
        for promise in ("New puzzle every day.", "New puzzle tomorrow", "A riddle each day",
                        "Daily puzzles", "new videos every week"):
            self.assertTrue(M.check(good + promise), promise)
        # a puzzle may still talk about days
        self.assertEqual(M.check(good.replace("What comes next?", "What day is tomorrow?")), [])

    def test_the_answer_is_not_given_away(self):
        for s in all_scripts():
            text = M.build(s)
            self.assertNotIn(s["answer_display"].lower() + ".", text.lower().split("hashtags")[0]
                             .replace(s["teaser"].lower(), ""))

    def test_check_catches_rule_breaks(self):
        good = M.build(script("001"))
        self.assertTrue(M.check(good.replace(M.VOICE_LINE, "")))
        self.assertTrue(M.check(good + "Only 2% of people solve this"))
        self.assertTrue(M.check(good + "books: link in the description"))
        self.assertTrue(M.check(good + "see https://example.com"))
        self.assertTrue(M.check(good.replace("#puzzle #brainteaser", "")))
        self.assertTrue(M.check(good.replace(script("001")["title"], "x" * 101)))


if __name__ == "__main__":
    unittest.main()
