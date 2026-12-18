"""Gloss rule, transliteration, the data tables and the Book 1 eligibility rule."""
import unittest

import support
from hebbooks import data, hebrew, translit, vocab

ENTRY = data.Entry(4428, "מֶלֶךְ", "n-m", "melek", "heb", "from H4427",
                   "a king", "king, royal.", ["king", "royal"])


class GlossRuleTests(unittest.TestCase):
    def test_words_from_the_entry_pass(self):
        self.assertEqual(vocab.gloss_problems(4428, "king", ENTRY), [])
        self.assertEqual(vocab.gloss_problems(4428, "a king (man)", ENTRY), [])

    def test_invented_words_fail(self):
        faults = vocab.gloss_problems(4428, "ruler", ENTRY)
        self.assertEqual(faults, ["'ruler' is not in Strong's entry H4428"])
        self.assertEqual(vocab.gloss_problems(4428, "", ENTRY), ["no gloss"])
        self.assertTrue(vocab.gloss_problems(4428, "king of all the royal lands", ENTRY))
        self.assertTrue(vocab.gloss_problems(4428, "king [title]", ENTRY))

    def test_kjv_notation_and_inflections(self):
        entry = ENTRY._replace(usage="even(-ing, tide), name(-d)")
        words = vocab.source_words(entry)
        self.assertIn("evening", words)
        self.assertIn("named", words)
        self.assertTrue(vocab.occurs("name", {"named"}))
        self.assertFalse(vocab.occurs("ruler", {"ruled", "rule"}))

    def test_glosses_table(self):
        glosses = vocab.load_glosses()
        self.assertGreater(len(glosses), 500)
        for sid, gloss in glosses.items():
            self.assertLessEqual(len(gloss), vocab.GLOSS_MAX, (sid, gloss))
            self.assertNotIn(sid, vocab.DIVINE_IDS)

    def test_every_gloss_against_strongs(self):
        paths = support.data_paths()
        entries = data.strongs(paths["HebrewStrong.xml"])
        faults = []
        for sid, gloss in vocab.load_glosses().items():
            faults += vocab.gloss_problems(sid, gloss, entries[sid])
        self.assertEqual(faults, [])


class TransliterationTests(unittest.TestCase):
    def test_simple_words(self):
        cases = {"שָׁלוֹם": "shalom", "בַּיִת": "bayit", "דָּג": "dag", "שֶׁמֶשׁ": "shemesh",
                 "מֶלֶךְ": "melekh"}
        for word, xlit in cases.items():
            self.assertEqual(translit.transliterate(hebrew.nfd(word)), xlit)

    def test_skeleton_matches_strongs_notation(self):
        self.assertEqual(translit.skeleton(hebrew.nfd("שָׁלוֹם")), translit.xlit_skeleton("shâlôwm"))
        self.assertEqual(translit.vowels_of(hebrew.nfd("שָׁלוֹם")), translit.xlit_vowels("shâlôwm"))

    def test_override_rows_are_well_formed(self):
        for sid, (xlit, why) in vocab.load_translit_overrides().items():
            self.assertTrue(xlit and xlit == xlit.strip(), sid)
            self.assertTrue(why.strip(), "override H%d needs a reason" % sid)


class EligibilityTests(unittest.TestCase):
    def lexicon(self):
        entries = {
            4428: ENTRY,
            3068: ENTRY._replace(id=3068, word="יְהֹוָה"),
            1004: ENTRY._replace(id=1004, word="בַּיִת"),
            1005: ENTRY._replace(id=1005, word="בַּיִת", lang="arc"),
            1008: ENTRY._replace(id=1008, word="בֵּית־אֵל"),
            9999: ENTRY._replace(id=9999, word="שָׁלֹומ"),
        }
        counts = {4428: 2500, 3068: 6000, 1004: 2000, 1005: 40, 1008: 70, 9999: 900, 1: 5}
        return vocab.Lexicon(entries, counts, overrides={}, exclusions={})

    def test_reasons(self):
        lex = self.lexicon()
        self.assertEqual(lex.why_not(3068), "name of God")
        self.assertEqual(lex.why_not(1005), "Aramaic")
        self.assertEqual(lex.why_not(1008), "more than one word")
        self.assertEqual(lex.why_not(9999), "final letter forms out of place")
        self.assertEqual(lex.why_not(1), "not in Strong's dictionary")
        self.assertEqual(lex.eligible_by_frequency(), [4428, 1004])
        self.assertEqual(lex.grid_form(4428), "מלך")


if __name__ == "__main__":
    unittest.main()
