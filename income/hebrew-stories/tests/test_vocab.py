"""Tokenizer, niqqud hygiene and the vocabulary checker on the synthetic fixture."""
import copy
import unittest

import json
import os
import tempfile

from helpers import FORMS, STORY, fixture_book, write_source

from ehs import source

from ehs import vocab
from ehs.text import consonants, is_pointed, niqqud_problems, nfc, tokens


def errors_like(report, prefix):
    return [e for e in report["errors"] if e.startswith(prefix)]


class TokenizerTest(unittest.TestCase):
    def test_punctuation_and_quotes_are_stripped(self):
        self.assertEqual(tokens('"שָׁלוֹם, דָּנִי!"'), ["שָׁלוֹם", "דָּנִי"])

    def test_maqaf_splits(self):
        self.assertEqual(tokens("בֵּית־סֵפֶר"), ["בֵּית", "סֵפֶר"])

    def test_geresh_inside_a_word_stays(self):
        self.assertEqual(tokens("צ׳יפְּס."), ["צ׳יפְּס"])

    def test_tokens_are_nfc(self):
        import unicodedata
        decomposed = unicodedata.normalize("NFD", "שָׁלוֹם")
        self.assertEqual(tokens(decomposed), [nfc("שָׁלוֹם")])

    def test_english_has_no_tokens(self):
        self.assertEqual(tokens("I see a horse."), [])

    def test_consonants_and_pointed(self):
        self.assertEqual(consonants("שָׁלוֹם"), "שלום")
        self.assertTrue(is_pointed("סוּס"))
        self.assertFalse(is_pointed("סוס"))


class NiqqudTest(unittest.TestCase):
    def test_clean_text(self):
        self.assertEqual(niqqud_problems(nfc("אֲנִי רוֹאֶה סוּס.")), [])

    def test_shin_without_dot(self):
        self.assertTrue(any("shin without dot" in p for p in niqqud_problems(nfc("שָלוֹם"))))

    def test_cantillation(self):
        self.assertTrue(any("cantillation" in p for p in niqqud_problems("ס֑וּס")))

    def test_mark_without_letter(self):
        self.assertTrue(any("without a letter" in p for p in niqqud_problems("ָסוּס")))

    def test_not_nfc(self):
        # shin dot before qamats: canonical order puts the qamats (class 18) first
        self.assertIn("not NFC", niqqud_problems("ש\u05C1\u05B8לוֹם"))


class CheckerTest(unittest.TestCase):
    def test_fixture_has_no_list_errors(self):
        report = vocab.check(fixture_book())
        for prefix in ("out of list", "niqqud", "not pointed", "two spellings", "form ",
                       "lemma never used", "forms.tsv row"):
            self.assertEqual(errors_like(report, prefix), [], prefix)
        story = report["stories"][0]
        self.assertEqual((story["tokens"], story["sentences"], story["max_sentence"]), (8, 3, 3))
        self.assertEqual(story["new_lemmas"], 8)      # the article counts as a lemma

    def test_limits_are_reported(self):
        report = vocab.check(fixture_book())
        self.assertTrue(errors_like(report, "t01: 8 tokens, limit 100-150"))
        self.assertTrue(errors_like(report, "t01: 2 glossary entries"))
        self.assertTrue(errors_like(report, "8 lemmas, limit 250-320"))
        self.assertFalse(report["ok"])

    def test_unknown_token_is_out_of_list(self):
        story = copy.deepcopy(STORY)
        story["sentences"][1]["he"] = "הַסּוּס גָּבוֹהַּ."
        report = vocab.check(fixture_book(stories=[story]))
        self.assertEqual(errors_like(report, "out of list"),
                         ["out of list: %s (t01 sentence 2)" % nfc("גָּבוֹהַּ")])
        self.assertEqual(report["totals"]["out_of_list"], 1)

    def test_prefixed_form_is_not_guessed(self):
        story = copy.deepcopy(STORY)
        story["sentences"][0]["he"] = "אֲנִי רוֹאֶה וְסוּס."
        report = vocab.check(fixture_book(stories=[story]))
        self.assertTrue(errors_like(report, "out of list: " + nfc("וְסוּס")))

    def test_glossary_word_must_occur(self):
        story = copy.deepcopy(STORY)
        story["glossary"].append({"form": "אֲנַחְנוּ", "en": "we"})
        report = vocab.check(fixture_book(stories=[story]))
        self.assertTrue(errors_like(report, "t01 glossary: %s does not occur" % nfc("אֲנַחְנוּ")))

    def test_two_spellings_of_one_word(self):
        forms = FORMS + [("גָּדֹל", "גָּדוֹל", "adj", "big (m.)", "")]
        story = copy.deepcopy(STORY)
        story["sentences"].append({"he": "הוּא גָּדֹל.", "en": "He is big."})
        report = vocab.check(fixture_book(stories=[story], forms=forms))
        self.assertTrue(errors_like(report, "two spellings of one word"))

    def test_unused_lemma_and_override_without_reason(self):
        lemmas = [("לִרְאוֹת", "to see", "", ""), ("אֲנִי", "I", "", ""),
                  ("סוּס", "horse", "", ""), ("הַ", "the", "", ""), ("גָּדוֹל", "big", "", ""),
                  ("הוּא", "he", "", ""), ("לֶאֱכֹל", "to eat", "", ""),
                  ("תַּפּוּחַ", "apple", "", ""), ("כֶּלֶב", "dog", "kelev", "")]
        report = vocab.check(fixture_book(lemmas=lemmas))
        self.assertTrue(errors_like(report, "lemma never used: " + nfc("כֶּלֶב")))
        self.assertTrue(errors_like(report, "lemma %s: override without a reason" % nfc("כֶּלֶב")))

    def test_shared_runs(self):
        a = {"id": "a", "sentences": [{"he": "אֲנִי רוֹאֶה סוּס גָּדוֹל."}]}
        b = {"id": "b", "sentences": [{"he": "הוּא רוֹאֶה סוּס גָּדוֹל."}]}
        self.assertEqual(vocab.shared_runs([a, b], 3),
                         [("a", "b", nfc("רוֹאֶה סוּס גָּדוֹל"))])
        self.assertEqual(vocab.shared_runs([a, b], 4), [])

    def test_contains(self):
        self.assertTrue(vocab.contains(["a", "b", "c"], ["b", "c"]))
        self.assertFalse(vocab.contains(["a", "b", "c"], ["a", "c"]))

    def test_word_list_in_alefbet_order(self):
        words = vocab.word_list(fixture_book())
        self.assertEqual(words, sorted(words, key=vocab.alefbet_key))
        self.assertEqual(words[0], nfc("אֲנִי"))
        self.assertEqual(words[-1], nfc("תַּפּוּחַ"))


class ReviewQuestionsTest(unittest.TestCase):
    def load(self, questions):
        with tempfile.TemporaryDirectory() as folder:
            write_source(folder)
            with open(os.path.join(folder, "review-questions.json"), "w",
                      encoding="utf-8") as handle:
                json.dump(questions, handle, ensure_ascii=False)
            return source.load(folder)

    def test_questions_load(self):
        book = self.load([{"story": "t01", "sentence": 2, "now": "גָּדוֹל", "question": "ok?"}])
        self.assertEqual(book.questions[0]["sentence"], 2)
        self.assertEqual(fixture_book().questions, [])

    def test_stale_or_misplaced_question_stops_the_load(self):
        for q in ({"story": "t01", "sentence": 2, "now": "קָטָן", "question": "?"},
                  {"story": "t09", "sentence": 1, "now": "סוּס", "question": "?"},
                  {"story": "t01", "sentence": 4, "now": "סוּס", "question": "?"}):
            with self.assertRaises(source.SourceError):
                self.load([q])


if __name__ == "__main__":
    unittest.main()
