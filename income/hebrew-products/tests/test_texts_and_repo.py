"""Listing and post texts say what the spec asks and nothing banned; the code folder is clean."""
import os
import unittest

from hebprod import checks, soldier, texts
from hebprod import config as c

CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SLUGS = ("budget", "wedding", "soldier")


class Texts(unittest.TestCase):
    def test_listing_has_every_part_and_no_banned_word(self):
        for slug in SLUGS:
            text = texts.listing(slug)
            self.assertEqual(checks.listing_problems(
                text, texts.PRODUCTS[slug]["title"], c.PRODUCTS[slug]["price"]), [], slug)
            for line in texts.PRODUCTS[slug]["inside"]:
                self.assertIn(line, text)
            self.assertIn(texts.PRODUCTS[slug]["not"], text)

    def test_prices_follow_the_spec(self):
        self.assertEqual([c.PRODUCTS[slug]["price"] for slug in SLUGS], [39, 49, 29])

    def test_lite_listing_is_free_and_names_what_the_full_version_adds(self):
        for slug in SLUGS:
            text = texts.listing_lite(slug)
            self.assertIn(texts.PRODUCTS[slug]["lite_title"], text)
            self.assertIn("0 ₪", text)
            self.assertIn(texts.PRODUCTS[slug]["lite_adds"], text)
            self.assertIn(texts.PRODUCTS[slug]["lite_not"], text)
            self.assertIn("cover-lite.png", text)
            self.assertFalse([word for word in texts.BANNED if word in text])

    def test_post_is_short_honest_and_says_who_made_it(self):
        for slug in SLUGS:
            text = texts.post_text(slug)
            self.assertLess(checks.word_count(text), 90, slug)
            self.assertTrue(text.startswith("בניתי"), slug)
            self.assertIn(texts.LITE_LINK, text)
            self.assertIn(f"{c.PRODUCTS[slug]['price']} ₪", text)
            self.assertIn("לא ייעוץ", text)
            self.assertFalse([word for word in texts.BANNED if word in text])
            self.assertNotIn("!", text)

    def test_banned_words_are_caught(self):
        problems = checks.listing_problems("רווח מובטח", "כותרת", 39)
        self.assertIn("banned: מובטח", problems)
        self.assertIn("missing title", problems)

    def test_soldier_texts_keep_to_the_two_official_pages(self):
        everything = texts.listing("soldier") + texts.listing_lite("soldier") + \
            texts.post_text("soldier") + str(texts.PRODUCTS["soldier"])
        for forbidden in ("נקודות זיכוי", "עבודה מועדפת", "עבודה נדרשת", "כדאי לכם", "מומלץ"):
            self.assertNotIn(forbidden, everything)
        self.assertEqual({url for _, url in texts.SOLDIER_SOURCES},
                         {soldier.GRANT_URL, soldier.DEPOSIT_URL})


class Repository(unittest.TestCase):
    def test_no_secret_scratch_path_or_built_file_in_the_code_folder(self):
        self.assertEqual(checks.repo_problems(CODE), [])

    def test_the_scan_catches_what_it_should(self):
        import tempfile
        folder = tempfile.mkdtemp()
        samples = {"a.py": "x = 'someone" + "@" + "example.org'\n",
                   "b.md": "see /" + "tmp" + "/out\n",
                   "c.py": "key = 'sk" + "-" + "a" * 24 + "'\n",
                   "e.py": "key = '" + "aB3" * 12 + "'\n",
                   "f.py": "def test_a_long_plain_name_is_not_a_token_at_all(): pass\n",
                   "d.xlsx": ""}
        for name, body in samples.items():
            with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
                handle.write(body)
        found = checks.repo_problems(folder)
        self.assertEqual({label for _, label in found},
                         {"email address", "scratch path", "token-like string",
                          "built file inside the code folder"})
        self.assertEqual(sorted(where.split(":")[0] for where, _ in found),
                         ["a.py", "b.md", "c.py", "d.xlsx", "e.py"])


if __name__ == "__main__":
    unittest.main()
