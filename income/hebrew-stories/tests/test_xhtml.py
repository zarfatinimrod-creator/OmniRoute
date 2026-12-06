"""The lang/dir wrapper, the direction check and the Kindle CSS rules."""
import re
import unittest

from helpers import fixture_book

from ehs import xhtml
from ehs.text import is_hebrew_char


def ctx(font=False):
    return xhtml.Context(fixture_book(), "Test Author", font=font,
                         ofl="Copyright 2022 The Noto Project Authors\n\nOFL text" if font else "")


class WrapperTest(unittest.TestCase):
    def test_he_span_carries_all_three_attributes(self):
        html = xhtml.he("סוּס")
        self.assertIn('lang="he" xml:lang="he" dir="rtl"', html)

    def test_mixed_wraps_every_hebrew_run(self):
        html = xhtml.mixed("this (m.; f. זֹאת), not אֲנִי")
        self.assertEqual(html.count('dir="rtl"'), 2)
        page = xhtml.page("t", "<p>%s</p>" % html)
        self.assertEqual(xhtml.direction_problems(page), [])

    def test_mixed_escapes_english(self):
        self.assertEqual(xhtml.mixed("a < b & c"), "a &lt; b &amp; c")


class DirectionCheckTest(unittest.TestCase):
    def test_bare_hebrew_is_caught(self):
        page = xhtml.page("t", "<p>horse: סוּס</p>")
        self.assertTrue(any("outside" in p for p in xhtml.direction_problems(page)))

    def test_lang_without_dir_is_caught(self):
        page = xhtml.page("t", '<p lang="he" xml:lang="he">סוּס</p>')
        problems = xhtml.direction_problems(page)
        self.assertTrue(any("without dir" in p for p in problems))

    def test_root_must_be_english(self):
        page = xhtml.page("t", "<p>x</p>").replace('lang="en" xml:lang="en"',
                                                   'lang="he" xml:lang="he"')
        self.assertIn("root element is not lang=en", xhtml.direction_problems(page))

    def test_every_page_of_a_book_is_clean(self):
        for font in (True, False):
            for name, _, doc in xhtml.pages(ctx(font)):
                with self.subTest(page=name, font=font):
                    self.assertEqual(xhtml.direction_problems(doc), [])

    def test_every_hebrew_char_sits_in_a_he_element(self):
        import xml.etree.ElementTree as ET
        for name, _, doc in xhtml.pages(ctx()):
            root = ET.fromstring(doc.encode("utf-8"))
            inside = {id(t) for el in root.iter() if el.get("lang") == "he" for t in el.iter()}
            for el in root.iter():
                if id(el) not in inside:
                    own = (el.text or "") + "".join(c.tail or "" for c in el)
                    self.assertFalse(any(is_hebrew_char(ch) for ch in own), name)


class StylesheetTest(unittest.TestCase):
    def test_kindle_rules(self):
        for font in (True, False):
            css = xhtml.stylesheet(ctx(font))
            self.assertNotRegex(css, r"(^|\n)\s*body\b")
            self.assertNotRegex(css, r"font-size:\s*[\d.]+(px|pt)")
            self.assertNotRegex(css, r"(?<![\w-])-\d")
            self.assertNotIn("unicode-bidi", css)       # EPUB forbids it (CSS-001)
            for sel, body in re.findall(r"([^{}]+)\{([^}]*)\}", css):
                if re.match(r"\s*h[1-6]", sel):
                    self.assertIn("text-align", body, sel)

    def test_font_only_in_the_font_build(self):
        self.assertIn("@font-face", xhtml.stylesheet(ctx(True)))
        self.assertNotIn("@font-face", xhtml.stylesheet(ctx(False)))
        self.assertNotIn("font-family", xhtml.stylesheet(ctx(False)))

    def test_line_height_flag(self):
        c = ctx()
        c.he_line_height = "1.5"
        self.assertIn("p.he-story { line-height: 1.5; }", xhtml.stylesheet(c))


class PagesTest(unittest.TestCase):
    def test_spine_order_and_story_parts(self):
        names = [n for n, _, _ in xhtml.pages(ctx())]
        self.assertEqual(names[:2], ["title.xhtml", "toc.xhtml"])
        self.assertEqual(names[6], "s01.xhtml")
        self.assertEqual(names[-3:], ["answers.xhtml", "words.xhtml", "credits.xhtml"])
        story = dict((n, d) for n, _, d in xhtml.pages(ctx()))["s01.xhtml"]
        for anchor in ('id="glossary"', 'id="questions"', 'id="translation"',
                       'href="answers.xhtml#a-t01-1"'):
            self.assertIn(anchor, story)
        self.assertNotIn("<table", story)

    def test_checked_sentence_only_when_checked(self):
        c = ctx()
        self.assertNotIn("native Hebrew speaker", xhtml.copyright_page(c))
        c.checked = True
        self.assertIn("checked by a native Hebrew speaker", xhtml.copyright_page(c))

    def test_paragraphs_keep_quotes_alone(self):
        sentences = [{"he": "א"}, {"he": '"ב"'}, {"he": "ג"}, {"he": "ד"}, {"he": "ה"},
                     {"he": "ו"}]
        self.assertEqual(xhtml.paragraphs(sentences), [[0], [1], [2, 3, 4], [5]])


if __name__ == "__main__":
    unittest.main()
