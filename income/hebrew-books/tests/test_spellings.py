"""Printed spellings: the text's own written form (vocab.written_*), the headwords.tsv rule
(headword, a spelling the entry lists, or the text's majority form) and the Strong's
notation a printed form is checked against."""
import collections
import os
import shutil
import tempfile
import unittest

import support
from hebbooks import data, hebrew, translit, vocab

import verify

C = collections.Counter
AHARON = data.Entry(175, "אַהֲרוֹן", "n-pr-m", "ʼAhărôwn", "x-pn", "of uncertain derivation;",
                    "Aharon", "Aaron.", ["Aharon"])
CHATAT = data.Entry(2403, "חַטָּאָה", "n-f", "chaṭṭâʼâh", "heb", "or חַטָּאת; from 2398;",
                    "an offence", "sin(-ner, offering).", ["offence"],
                    (("חַטָּאת", "chaṭṭâʼth"),))
NIGHT = data.Entry(3915, "לַיִל", "n-m", "layil", "heb", "or לֵיל; also לַיְלָה;", "night",
                   "night.", ["night"], (("לֵיל", "lêyl"), ("לַיְלָה", "laylâh")))
ELIJAH = data.Entry(452, "אֵלִיָּה", "n-pr-m", "ʼÊlîyâh", "x-pn", "or prolonged אֵלִיָּהוּ;",
                    "Elijah", "Elijah.", ["Elijah"], (("אֵלִיָּהוּ", "ʼÊlîyâhûw"),))
HALAKH = data.Entry(1980, "הָלַךְ", "v", "hâlak", "heb", "akin to 3212;", "to walk", "go.",
                    ["walk"])

STRONG = ('<?xml version="1.0" encoding="UTF-8"?>\n<lexicon xmlns="http://openscriptures.github.'
          'com/morphhb/namespace"><entry id="H2403"><w pos="n-f" xlit="chaṭṭâʼâh" xml:lang="heb">'
          'חַטָּאָה</w><source>or <w xlit="chaṭṭâʼth">חַטָּאת</w>; from <w src="H2398">2398</w>;'
          '</source><meaning>an <def>offence</def></meaning><usage>sin.</usage></entry>'
          '<entry id="H175"><w pos="n-pr-m" xlit="ʼAhărôwn" xml:lang="x-pn">אַהֲרוֹן</w>'
          '<source>of uncertain derivation;</source><meaning><def>Aharon</def></meaning>'
          '<usage>Aaron.</usage></entry></lexicon>\n')


class FakeLexicon:
    def __init__(self, entries, overrides):
        self.entries, self.overrides = entries, overrides

    def pointed(self, sid):
        return hebrew.nfd(self.overrides.get(sid) or self.entries[sid].word)


class WrittenClassTests(unittest.TestCase):
    def test_prefixes_and_suffixes_are_separate_morphemes(self):
        self.assertEqual(vocab.written_class("HC/Np", "וְ/אַהֲרֹ֑ן"), ("name", "אהרן"))
        self.assertEqual(vocab.written_class("HR/Ncfsa", "בְּ/רֵאשִׁ֖ית"), ("s", "ראשית"))
        self.assertEqual(vocab.written_class("HTd/Ncmpa", "הַ/שָּׁמַ֖יִם"), ("p", "שמים"))
        self.assertEqual(vocab.written_class("HTo", "אֵ֥ת"), ("other", "את"))

    def test_inflected_forms_are_not_dictionary_forms(self):
        self.assertEqual(vocab.written_class("HNcmsc/Sp3ms", "זַרְע/וֹ"), (None, "זרע"))
        self.assertEqual(vocab.written_class("HR/Sp3ms", "ב֖/וֹ"), (None, "ב"))
        # without a suffix they are 'bare', the fallback for a lemma with no dictionary form
        self.assertEqual(vocab.written_class("HNcfsc", "שְׁנַת"), ("bare", "שנת"))
        self.assertEqual(vocab.written_class("HC/Vqw3ms", "וַ/יֹּ֥אמֶר"), ("bare", "יאמר"))
        self.assertEqual(vocab.written_class("HVqa", "הָלֹ֥וךְ"), ("bare", "הלוך"))

    def test_a_participle_in_the_absolute_state_reads_as_a_noun(self):
        self.assertEqual(vocab.written_class("HTd/Vqrmsa", "הָ/אוֹיֵ֖ב"), ("s", "אויב"))
        self.assertEqual(vocab.written_class("HVqrmpc", "אֹיְבֵי"), ("bare", "איבי"))
        self.assertEqual(vocab.written_class("HVqrmpc/Sp1cs", "אֹיְבַ֣/י"), (None, "איב"))


class WrittenShareTests(unittest.TestCase):
    def test_share_of_the_printed_spelling(self):
        names = {"name": C({"אהרן": 9, "אהרון": 1}), "any": C({"אהרן": 9, "אהרון": 1})}
        self.assertEqual(vocab.written_share("אהרון", names), (0.1, "name", 10))
        self.assertEqual(vocab.written_share("אהרן", names), (0.9, "name", 10))

    def test_final_letters_read_as_base_letters_and_only_letters_in_front_count(self):
        three = {"s": C({"שלש": 3, "שלשה": 3, "שלוש": 2})}
        self.assertEqual(vocab.written_share("שלש", three)[0], 0.375)
        self.assertEqual(vocab.written_share("חזקיהו", {"name": C({"חזקיהו": 74,
                                                                   "יחזקיהו": 40,
                                                                   "חזקיה": 16})})[0],
                         114 / 130)

    def test_a_stem_with_letters_after_the_form_is_another_spelling(self):
        night = {"s": C({"לילה": 217, "ליל": 3}), "p": C({"לילות": 9})}
        self.assertEqual(vocab.written_share("ליל", night), (3 / 220, "s", 220))
        self.assertTrue(vocab.written_problems(3915, "ליל", NIGHT, night))
        self.assertEqual(vocab.written_problems(3915, "לילה", NIGHT, night), [])
        elijah = {"name": C({"אליהו": 63, "אליה": 8})}
        self.assertTrue(vocab.written_problems(452, "אליה", ELIJAH, elijah))
        self.assertEqual(vocab.written_problems(452, "אליהו", ELIJAH, elijah), [])

    def test_best_number_class_wins(self):
        family = {"s": C({"משפחה": 3}), "p": C({"משפחות": 9})}
        self.assertEqual(vocab.written_share("משפחה", family), (1.0, "s", 3))

    def test_fallbacks_only_without_a_dictionary_form(self):
        kind = {"any": C({"מינ": 30})}
        self.assertEqual(vocab.written_share("מין", kind), (1.0, "any", 30))
        self.assertEqual(vocab.written_share("מין", {}), (0.0, None, 0))
        # unsuffixed tokens come before every token
        bare = {"bare": C({"אויב": 52, "איב": 3}), "any": C({"איבי": 130, "איב": 53})}
        self.assertEqual(vocab.written_share("אויב", bare), (52 / 55, "bare", 55))
        self.assertEqual(vocab.majority_written(bare), "אויב")
        with_noun = dict(bare, s=C({"איב": 2}))
        self.assertEqual(vocab.written_share("איב", with_noun), (1.0, "s", 2))
        self.assertEqual(vocab.majority_written(with_noun), "איב")

    def test_problems(self):
        names = {"name": C({"אהרן": 347})}
        faults = vocab.written_problems(175, "אהרון", AHARON, names)
        self.assertEqual(faults, ["H175: אהרון is written so in 0% of 347 name tokens "
                                  "(most often אהרן)"])
        self.assertEqual(vocab.written_problems(175, "אהרן", AHARON, names), [])
        self.assertTrue(vocab.written_problems(175, "אהרן", AHARON, None))
        # verbs keep the dictionary's citation form, which most tokens never show
        self.assertEqual(vocab.written_problems(1980, "הלך", HALAKH, {"any": C({"וילך": 9})}),
                         [])

    def test_threshold(self):
        at = {"name": C({"אהרון": 1, "אהרן": 4})}
        below = {"name": C({"אהרון": 1, "אהרן": 5})}
        self.assertEqual(vocab.written_problems(175, "אהרון", AHARON, at), [])
        self.assertTrue(vocab.written_problems(175, "אהרון", AHARON, below))


class HeadwordRuleTests(unittest.TestCase):
    def test_three_routes(self):
        text = {"s": C({"חטאת": 126, "חטאה": 2})}
        self.assertEqual(vocab.headword_problems(2403, "חַטָּאָה", CHATAT, text), [])
        self.assertEqual(vocab.headword_problems(2403, "חַטָּאת", CHATAT, text), [])
        self.assertEqual(vocab.headword_problems(175, "אַהֲרֹן", AHARON,
                                                 {"name": C({"אהרן": 347})}), [])

    def test_other_forms_are_refused(self):
        faults = vocab.headword_problems(175, "אַהֲרֹן", AHARON, {"name": C({"אהרון": 5})})
        self.assertEqual(len(faults), 1)
        self.assertIn("majority form אהרון", faults[0])
        self.assertTrue(vocab.headword_problems(2403, "חֵטְא", CHATAT, {}))

    def test_majority_ignores_inflected_tokens(self):
        self.assertEqual(vocab.majority_written({"any": C({"שנת": 9, "שנה": 2}),
                                                 "s": C({"שנה": 2})}), "שנה")
        self.assertEqual(vocab.majority_written({"any": C({"מינ": 3})}), "מינ")
        self.assertIsNone(vocab.majority_written({}))


class NotationTests(unittest.TestCase):
    def test_defective_xlit(self):
        self.assertEqual(translit.xlit_defective("ʼAhărôwn"), "ʼAhărôn")
        self.assertEqual(translit.xlit_defective("Binyâmîyn"), "Binyâmîn")
        self.assertEqual(translit.xlit_defective("Yᵉrûwshâlaim"), "Yᵉrûshâlaim")

    def test_printed_form_is_checked_against_its_own_notation(self):
        lex = FakeLexicon({175: AHARON, 2403: CHATAT}, {175: "אַהֲרֹן", 2403: "חַטָּאת"})
        self.assertEqual(vocab.reference_xlits(175, lex), ["ʼAhărôn"])
        self.assertEqual(vocab.reference_xlits(2403, lex), ["chaṭṭâʼth"])
        self.assertEqual(vocab.translit_problems(175, lex, {}), [])
        self.assertEqual(vocab.translit_problems(2403, lex, {}), [])
        self.assertEqual(vocab.transliteration(175, lex, {}), "Aharon")
        headword = FakeLexicon({2403: CHATAT}, {})
        self.assertEqual(vocab.reference_xlits(2403, headword), ["chaṭṭâʼâh"])
        self.assertEqual(vocab.translit_problems(2403, headword, {}), [])


class ParsingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp(prefix="hebbooks-test-")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def test_listed_spellings_are_read_cross_references_are_not(self):
        path = os.path.join(self.dir, "HebrewStrong.xml")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(STRONG)
        entries = data.strongs(path)
        self.assertEqual(entries[2403].alts, (("חַטָּאת", "chaṭṭâʼth"),))
        self.assertEqual(entries[175].alts, ())

    def test_parser_and_regex_tally_agree(self):
        from test_frequency import DAN, GEN, HEAD, TAIL
        paths = {}
        for book in data.BOOKS:
            body = {"Gen": GEN, "Dan": DAN}.get(book, '<verse osisID="%s.1.1"></verse>' % book)
            path = os.path.join(self.dir, "%s.xml" % book)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(HEAD % (book, book) + body + TAIL)
            paths["wlc/%s.xml" % book] = path
        mine = data.written_forms(data.all_tokens(paths), vocab.written_class)
        theirs = verify.recount_written(paths)
        plain = lambda d: {k: {c: dict(v) for c, v in cls.items()} for k, cls in d.items()}
        self.assertEqual(plain(mine), plain(theirs))
        self.assertEqual(dict(mine[776]["s"]), {"ארץ": 2})
        self.assertEqual(dict(mine[1008]["name"]), {"ביתאל": 1})
        self.assertNotIn(4430, mine)          # Aramaic


if __name__ == "__main__":
    unittest.main()
