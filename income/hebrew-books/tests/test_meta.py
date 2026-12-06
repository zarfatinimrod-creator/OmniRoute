"""Metadata rules (acceptance check 6) and the description texts both books ship with."""
import unittest

import support  # noqa: F401
from hebbooks import book1, book2, meta


class MetadataRuleTests(unittest.TestCase):
    def test_shipped_values_pass(self):
        d1 = meta.description1(44, 300, 20, 2)
        self.assertEqual(meta.problems(book1.TITLE, book1.SUBTITLE, d1,
                                       meta.BOOK1["keywords"]), [])
        d2 = meta.description2(120)
        self.assertEqual(meta.problems(book2.TITLE, book2.SUBTITLE, d2,
                                       meta.BOOK2["keywords"]), [])

    def test_description_numbers_follow_the_book(self):
        d1 = meta.description1(44, 300, 20, 2)
        self.assertIn("24 puzzles of the 300 most frequent", d1)
        self.assertIn("20 themed puzzles", d1)
        self.assertIn("two pages of the most frequent short words", d1)
        self.assertIn("120 black-and-white pages", meta.description2(120))

    def test_banned_words_quotes_and_urls(self):
        kw = meta.BOOK2["keywords"]
        cases = {
            "The best workbook.": "uses best",
            "Children master the letters.": "uses master",
            "Loved by reviewers.": "review or a quote",
            "“A delight”, says a parent.": "review or a quote",
            "See www.example.org for more.": "URL or email",
        }
        for text, expect in cases.items():
            faults = meta.problems(book2.TITLE, book2.SUBTITLE, text, kw)
            self.assertTrue(any(expect in f for f in faults), (text, faults))

    def test_keyword_limits(self):
        title, sub = book2.TITLE, book2.SUBTITLE
        self.assertIn("6 keywords", meta.problems(title, sub, "x", meta.BOOK2["keywords"][:6]))
        long_kw = meta.BOOK2["keywords"][:6] + ["x" * 51]
        self.assertTrue(any("over 50" in f for f in meta.problems(title, sub, "x", long_kw)))
        repeat = meta.BOOK2["keywords"][:6] + [title.lower()]
        self.assertTrue(any("repeats a title phrase" in f
                            for f in meta.problems(title, sub, "x", repeat)))

    def test_us_spelling_and_ai_answer(self):
        texts = [meta.description1(44, 300, 20, 2), meta.description2(120)]
        for text in texts:
            for word in ("Colour", "colour", "Practise", "practise"):
                self.assertNotIn(word, text)
        self.assertIn("rows of outlined letters", meta.description2(120))
        answer = [a for a in meta.BOOK1["ai"] if a.startswith("Translations:")]
        self.assertEqual(len(answer), 1)
        self.assertTrue(answer[0].startswith('Translations: Yes, "Some sections"'), answer)

    def test_money_lines(self):
        m = meta.money(book2.PRICE_USD, 120, book2.TRIM)
        self.assertAlmostEqual(m["cost"], 3.04, places=2)
        self.assertGreater(m["royalty"], 0)
        self.assertAlmostEqual(m["after"], round(m["royalty"] * 0.9, 2))
        text = meta.render(book2, meta.BOOK2, meta.description2(120), 120, "AUTHOR")
        self.assertIn("- Author: AUTHOR", text)
        self.assertIn("- Reading age: 4-7", text)
        self.assertNotIn("%", text)


if __name__ == "__main__":
    unittest.main()
