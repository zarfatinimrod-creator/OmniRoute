"""Listing metadata: limits, banned words, the series line, price, and the puzzle-books pin."""
import copy
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr

from helpers import CODE

from ehs import PLACEHOLDER_AUTHOR, SERIES, SUBTITLE, TITLE, is_placeholder_author, meta
from ehs.meta import pbmeta

sys.path.insert(0, CODE)
import build  # noqa: E402
import verify  # noqa: E402


class PuzzleBooksPinTest(unittest.TestCase):
    """The shared values imported read-only from income/puzzle-books."""

    def test_constants(self):
        self.assertEqual(pbmeta.MAX_TITLE_AND_SUBTITLE, 199)
        self.assertEqual(pbmeta.MAX_DESCRIPTION, 4000)
        self.assertEqual(pbmeta.KEYWORDS, 7)
        self.assertEqual(pbmeta.MAX_KEYWORD, 50)
        self.assertEqual(pbmeta.BANNED_IN_DESCRIPTION,
                         ("http", "www.", "@", "bestsell", "best-sell", "free", "review"))
        self.assertEqual(pbmeta.BANNED_IN_KEYWORDS,
                         ("bestsell", "best sell", "free", "kindle", "amazon", "new", "sale"))

    def test_helpers(self):
        self.assertEqual(pbmeta.series_line_text({"name": SERIES, "number": 1}),
                         "Easy Hebrew Stories, Book 1.")
        with self.assertRaises(ValueError):
            pbmeta.fill("{missing}", {})


class ListingTest(unittest.TestCase):
    def setUp(self):
        self.m = meta.build(269, 85_000, "Pen Name")

    def test_clean_listing(self):
        self.assertEqual(meta.problems(self.m), [])
        self.assertLessEqual(len(TITLE) + len(SUBTITLE), 199)
        self.assertTrue(self.m["description"].endswith("Easy Hebrew Stories, Book 1."))
        self.assertIn("269 everyday words", self.m["description"])
        self.assertEqual(len(self.m["keywords"]), 7)

    def test_description_follows_the_book_order(self):
        """The front/back sentence names the reference pages where the spine puts them."""
        from ehs.xhtml import BACK, FRONT
        d = self.m["description"]
        front = d[d.index("The front of the book"):d.index("The back has")]
        back = d[d.index("The back has"):]
        place = {"primer": "letters", "key": "transliteration key", "answers": "answer key",
                 "words": "word list"}
        for _, key, _ in FRONT:
            if key in place:
                self.assertIn(place[key], front)
        for _, key, _ in BACK:
            if key in place:
                self.assertIn(place[key], back, key)
                self.assertNotIn(place[key], front, key)
        order = [back.index(place[k]) for _, k, _ in BACK if k in place]
        self.assertEqual(order, sorted(order))

    def test_checked_sentence_only_when_checked(self):
        self.assertNotIn("native Hebrew speaker", self.m["description"])
        checked = meta.build(269, 85_000, "Pen Name", checked=True)
        self.assertIn("checked by a native Hebrew speaker", checked["description"])

    def test_problems_are_found(self):
        m = copy.deepcopy(self.m)
        m["description"] = "A free book. " + m["description"]
        m["keywords"] = m["keywords"][:6] + ["x" * 51]
        m["price"]["list_price_usd"] = 1.99
        found = " | ".join(meta.problems(m))
        for part in ("'free'", "keyword over 50", "price outside"):
            self.assertIn(part, found)
        m = copy.deepcopy(self.m)
        m["description"] += " More."
        m["keywords"] = m["keywords"][:6]
        found = " | ".join(meta.problems(m))
        self.assertIn("series line", found)
        self.assertIn("6 keywords", found)

    def test_price_and_delivery(self):
        p = self.m["price"]
        self.assertEqual(p["list_price_usd"], 2.99)
        self.assertEqual(p["band_70"], [2.99, 12.99])
        self.assertEqual(meta.delivery_cost(85_000), 0.01)
        self.assertEqual(meta.delivery_cost(1024 * 1024), 0.15)
        self.assertEqual(p["royalty_per_us_sale_usd"], round(0.7 * (2.99 - 0.01), 2))

    def test_markdown_holds_the_values(self):
        md = meta.to_markdown(self.m)
        for value in (TITLE, SUBTITLE, self.m["description"], "2.99 USD", "Pen Name",
                      "review-sentences.pdf", "0.01-0.05 USD", "do not publish",
                      "do not sell this eBook or its text in any other store"):
            self.assertIn(value, md)
        self.assertLess(md.index("review-sentences.pdf"), md.index("- Title:"))
        self.assertNotIn("DRAFT", md)
        self.assertIn("DRAFT", meta.to_markdown(self.m, draft=True))

    def test_markdown_lists_open_questions(self):
        q = [{"story": "s02", "sentence": 9, "now": "x", "question": "Is x natural?"}]
        self.assertIn("Story 2, sentence 9 (x): Is x natural?", meta.to_markdown(self.m, q))

    def test_keywords_pin(self):
        self.assertEqual(meta.KEYWORDS, [
            "learn ivrit for adults", "nikud reading practice",
            "graded reader with english translation", "vocabulary with transliteration",
            "ulpan self study", "modern israeli language", "read with vowel points"])
        for kw in meta.KEYWORDS:
            self.assertNotIn("hebrew", kw)          # already in the title
            self.assertNotIn("short reads", kw)     # an Amazon store section

    def test_ai_answers_do_not_overstate_editing(self):
        for value in meta.AI_ANSWERS.values():
            self.assertTrue(value.startswith("Yes."))
            self.assertNotIn("owner edits", value)
            self.assertNotIn("some edits", value)
        self.assertIn("minimal or no editing", meta.AI_ANSWERS["Text"])


class PlaceholderAuthorTest(unittest.TestCase):
    """A build with the placeholder pen name must never pass as ready to upload."""

    def test_detection(self):
        for name in ("", "  ", PLACEHOLDER_AUTHOR, "pen name", " PEN NAME "):
            self.assertTrue(is_placeholder_author(name), repr(name))
        self.assertFalse(is_placeholder_author("Dana Levi"))

    def test_build_refuses_without_draft(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("Pen Name", "pen name", ""):
                with self.assertRaises(SystemExit) as caught, redirect_stderr(io.StringIO()):
                    build.main(["--source", folder, "--out", os.path.join(folder, "o"),
                                "--data-dir", folder, "--author", name])
                self.assertIn("refused: placeholder author", str(caught.exception.code))

    def test_draft_passes_the_author_check(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(SystemExit) as caught, redirect_stderr(io.StringIO()):
                build.main(["--source", folder, "--out", os.path.join(CODE, "out"),
                            "--data-dir", folder, "--author", "Pen Name", "--draft"])
        self.assertNotIn("placeholder", str(caught.exception.code))     # stops later

    def _a16(self, author, draft=False):
        import zipfile
        from helpers import fixture_book
        from ehs import pipeline
        m = meta.build(269, 85_000, author)
        data = pipeline.make_epubs(fixture_book(), author, {400: b"r", 700: b"b"}, "OFL")
        with tempfile.TemporaryDirectory() as out:
            with open(os.path.join(out, "metadata.json"), "w", encoding="utf-8") as handle:
                import json
                json.dump(m, handle)
            with open(os.path.join(out, "metadata.md"), "w", encoding="utf-8") as handle:
                handle.write(meta.to_markdown(m))
            r = verify.Report()
            with redirect_stderr(io.StringIO()), open(os.devnull, "w") as null:
                stdout, sys.stdout = sys.stdout, null
                try:
                    verify.a16_metadata(r, out, {"draft": draft}, zipfile.ZipFile(
                        io.BytesIO(data[pipeline.EPUB_FONT])))
                finally:
                    sys.stdout = stdout
        return r

    def test_verify_fails_placeholder_and_draft(self):
        self.assertEqual(self._a16("Pen Name").failed, 1)
        self.assertEqual(self._a16("Dana Levi", draft=True).failed, 1)
        self.assertEqual(self._a16("Dana Levi").failed, 0)


if __name__ == "__main__":
    unittest.main()
