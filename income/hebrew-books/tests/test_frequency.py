"""Frequency count: data.count (ElementTree parser) against verify.recount (a regex over
the raw XML), on a tiny fixture with every lemma shape morphhb uses."""
import collections
import os
import shutil
import tempfile
import unittest

import support
from hebbooks import data, hebrew

import verify

HEAD = ('<?xml version="1.0" encoding="UTF-8"?>\n<osis xmlns="http://www.bibletechnologies.net/'
        '2003/OSIS/namespace"><osisText><div type="book" osisID="%s"><chapter osisID="%s.1">')
TAIL = '</chapter></div></osisText></osis>\n'
GEN = ('<verse osisID="Gen.1.1"><w lemma="b/7225" morph="HR/Ncfsa">בְּ/רֵאשִׁית</w>'
       '<w lemma="1254 a" morph="HVqp3ms">בָּרָא</w><w lemma="430" morph="HNcmpa">אֱלֹהִים</w>'
       '<w lemma="d/8064" morph="HTd/Ncmpa">הַ/שָּׁמַיִם</w><seg type="x-sof-pasuq">׃</seg></verse>'
       '<verse osisID="Gen.1.2"><w lemma="c/d/776" morph="HC/Td/Ncbsa">וְ/הָ/אָרֶץ</w>'
       '<w lemma="1961" morph="HVqp3fs">הָיְתָה</w><w lemma="c/1008+" morph="HC/Np">וּ/בֵית־אֵל</w>'
       '<w lemma="c" morph="HC">וְ</w></verse>')
DAN = ('<verse osisID="Dan.2.4"><w lemma="4430" morph="ANcmsd">מַלְכָּא</w>'
       '<w lemma="776" morph="HNcbsa">אֶרֶץ</w><w lemma="1961" morph="HVqi3ms">יִהְיֶה</w></verse>')
EXPECTED = collections.Counter({7225: 1, 1254: 1, 430: 1, 8064: 1, 776: 2, 1961: 2, 1008: 1})


class FixtureCountTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp(prefix="hebbooks-test-")
        cls.paths = {}
        for book in data.BOOKS:
            body = {"Gen": GEN, "Dan": DAN}.get(book, '<verse osisID="%s.1.1"></verse>' % book)
            path = os.path.join(cls.dir, "%s.xml" % book)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(HEAD % (book, book) + body + TAIL)
            cls.paths["wlc/%s.xml" % book] = path

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def test_parser_count(self):
        self.assertEqual(data.count(data.all_tokens(self.paths)), EXPECTED)

    def test_regex_recount_agrees(self):
        self.assertEqual(verify.recount(self.paths), EXPECTED)

    def test_aramaic_and_bare_prefixes_are_not_counted(self):
        counts = data.count(data.all_tokens(self.paths))
        self.assertNotIn(4430, counts)
        self.assertEqual(sum(counts.values()), 9)

    def test_lemma_shapes(self):
        self.assertEqual(data.strong_of("b/7225"), 7225)
        self.assertEqual(data.strong_of("1254 a"), 1254)
        self.assertEqual(data.strong_of("c/1008+"), 1008)
        self.assertIsNone(data.strong_of("c"))
        self.assertIsNone(data.strong_of(""))

    def test_consonant_frequencies_keep_finals_apart(self):
        freq = data.consonant_frequencies(data.all_tokens(self.paths))
        self.assertEqual(freq["ץ"], 2)          # הארץ, ארץ
        self.assertEqual(freq["ם"], 2)          # אלהים, השמים
        self.assertNotIn("/", freq)
        self.assertLessEqual(set(freq), hebrew.ALL_CONSONANTS)


class PinnedDataCountTests(unittest.TestCase):
    """The same agreement on the real pinned files (skipped without HEBBOOKS_DATA)."""

    def test_real_counts_agree(self):
        paths = support.data_paths()
        counts = data.count(data.all_tokens(paths))
        self.assertEqual(counts, verify.recount(paths))
        self.assertGreater(sum(counts.values()), 290000)


if __name__ == "__main__":
    unittest.main()
