"""The vendored transliteration, pinned on 30 words: rule output and source overrides."""
import unittest

from helpers import fixture_book

from ehs import source, translit
from ehs.text import nfc

RULES = [
    ("שָׁלוֹם", "shalom"), ("יֶלֶד", "yeled"), ("יַלְדָּה", "yalda"), ("בַּיִת", "bayit"),
    ("סֵפֶר", "sefer"), ("מַיִם", "mayim"), ("לֶחֶם", "lechem"), ("חָלָב", "chalav"),
    ("קָפֶה", "kafe"), ("תּוֹדָה", "toda"), ("בֹּקֶר", "boker"), ("עֶרֶב", "erev"),
    ("לַיְלָה", "layla"), ("כֶּלֶב", "kelev"), ("אוֹכֵל", "okhel"), ("שׁוֹתָה", "shota"),
    ("הוֹלֶכֶת", "holekhet"), ("גָּדוֹל", "gadol"), ("רְחוֹב", "rechov"),
    ("אֲנַחְנוּ", "anachnu"), ("עַכְשָׁו", "akhshav"), ("בְּבַקָּשָׁה", "bevakasha"),
    ("חֻלְצָה", "chultsa"), ("שְׂמֵחָה", "semecha"),
]
# The rules say a vocal shva or a qamats where everyday speech differs: the source then
# carries an override with a reason, and the override is what the book prints.
OVERRIDES = {"זְמַן": "zman", "גְּבִינָה": "gvina", "כָּל": "kol", "שְׂמֵחָה": "smecha",
             "פְּרִי": "pri"}
RULES_FOR_OVERRIDDEN = [("זְמַן", "zeman"), ("גְּבִינָה", "gevina"), ("כָּל", "kal"),
                        ("פְּרִי", "peri")]


class RulesTest(unittest.TestCase):
    def test_pinned_rule_output(self):
        for word, expected in RULES + RULES_FOR_OVERRIDDEN:
            with self.subTest(word=word):
                self.assertEqual(translit.transliterate(nfc(word)), expected)

    def test_count(self):
        self.assertEqual(len(RULES) + len(RULES_FOR_OVERRIDDEN) + 2, 30)

    def test_phrase_keeps_spaces_and_maqaf(self):
        self.assertEqual(translit.phrase(nfc("בֹּקֶר טוֹב")), "boker tov")
        self.assertEqual(translit.phrase(nfc("בֵּית־סֵפֶר")), "bet-sefer")  # tsere + yod: e


class OverrideTest(unittest.TestCase):
    def test_override_wins(self):
        table = {nfc(k): v for k, v in OVERRIDES.items()}
        for word, expected in OVERRIDES.items():
            with self.subTest(word=word):
                self.assertEqual(translit.with_override(word, table), (expected, True))

    def test_no_override_gives_the_rule(self):
        self.assertEqual(translit.with_override(nfc("סֵפֶר"), {}), ("sefer", False))

    def test_book_reads_form_overrides_from_notes(self):
        book = fixture_book()
        self.assertEqual(book.forms[nfc("תַּפּוּחַ")].reason, "test override")
        self.assertEqual(book.translit(nfc("תַּפּוּחַ")), ("tapuach", True))
        self.assertEqual(book.translit(nfc("סוּס")), ("sus", False))

    def test_names_follow_the_english_spelling(self):
        book = fixture_book()
        self.assertEqual(book.translit(nfc("נוֹעָה")), ("Noa", True))
        self.assertEqual(book.translit(nfc("וְנוֹעָה")), ("ve-Noa", True))

    def test_parse_note(self):
        self.assertEqual(source.parse_note("translit=kol; qamats said o"), ("kol", "qamats said o"))
        self.assertEqual(source.parse_note("just a note"), ("", ""))


if __name__ == "__main__":
    unittest.main()
