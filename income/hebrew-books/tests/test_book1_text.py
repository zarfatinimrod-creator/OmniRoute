"""Book 1 printed claims: name capitals, themed notes, Part 1 headings, the reference list's
page column and the owner sheet's name labels."""
import unittest

import support
from hebbooks import book1, data, vocab

ENTRY = data.Entry(4428, "מֶלֶךְ", "n-m", "melek", "heb", "from H4427",
                   "a king", "king, royal.", ["king", "royal"])


class IsProperTests(unittest.TestCase):
    def test_alef_and_ayin_marks_are_skipped(self):
        self.assertTrue(vocab.is_proper(ENTRY._replace(xlit="ʼAbrâhâm")))
        self.assertTrue(vocab.is_proper(ENTRY._replace(xlit="ʻÊsâv")))
        self.assertTrue(vocab.is_proper(ENTRY._replace(xlit="Mosheh")))

    def test_common_words_stay_lower_case(self):
        self.assertFalse(vocab.is_proper(ENTRY))
        self.assertFalse(vocab.is_proper(ENTRY._replace(xlit="ʼâmar")))
        self.assertFalse(vocab.is_proper(ENTRY._replace(xlit="ʻam")))
        self.assertFalse(vocab.is_proper(ENTRY._replace(xlit="ʼʻ")))


class FakeLexicon:
    def __init__(self, entries, forms):
        self.entries, self.forms = entries, forms

    def grid_form(self, sid):
        return self.forms[sid]


def lexicon():
    entries = {1: ENTRY._replace(id=1, pos="n-pr-m"), 2: ENTRY._replace(id=2, pos="n-pr-f"),
               3: ENTRY._replace(id=3, pos="n-pr-loc"), 4: ENTRY._replace(id=4, pos="n-m")}
    forms = {1: "אברהם", 2: "שרה", 3: "כנען", 4: "ארץ"}
    return FakeLexicon(entries, forms)


COUNTS = {"genesis-1": {1: 0, 2: 0, 3: 0, 4: 21}, "genesis": {1: 134, 2: 38, 3: 41, 4: 300},
          "psalms": {1: 0, 2: 0, 3: 0, 4: 190}}
RANK = {1: 120, 2: 410, 3: 305, 4: 9}


class ThemeNoteTests(unittest.TestCase):
    def test_computed_notes_are_true(self):
        lex = lexicon()
        for key, sids in (("genesis-people", [1, 2]), ("genesis-1", [4]), ("psalms", [4]),
                          ("finals", [1, 3, 4])):
            note = vocab.theme_note(key, sids, COUNTS, RANK)
            self.assertTrue(note, key)
            self.assertEqual(vocab.note_problems(note, sids, lex, COUNTS, RANK), [], note)
        self.assertEqual(vocab.theme_note("genesis-people", [1, 2], COUNTS, RANK),
                         "Each is named 38 or more times in Genesis.")
        self.assertEqual(vocab.theme_note("next", [2, 3], COUNTS, RANK),
                         "Ranked 305-410 by frequency, after the core 300.")
        self.assertEqual(vocab.theme_note("animals", [4], COUNTS, RANK), "")

    def test_false_notes_are_caught(self):
        lex = lexicon()
        cases = [
            ("Each is named 38 or more times in Genesis.", [1, 3]),       # 3 is a place
            ("Each is named 100 or more times in Genesis.", [1, 2]),      # Sarah: 38
            ("Each word occurs 200 or more times in the Psalms.", [4]),   # 190
            ("Every word ends in one of the five final letters.", [2]),   # ends in hey
            ("Ranked 301-420 by frequency, after the core 300.", [1]),    # rank 120 is core
            ("Each word occurs 0 or more times in Genesis 1:1-2:3.", [1]),
        ]
        for note, sids in cases:
            self.assertTrue(vocab.note_problems(note, sids, lex, COUNTS, RANK), note)

    def test_unchecked_wording_is_refused(self):
        for note in ("The most frequent words of the Psalms.", "Words beyond the core list."):
            self.assertEqual(vocab.note_problems(note, [4], lexicon(), COUNTS, RANK),
                             ["note %r is not a claim the build can check" % note])


class HeadingAndPageTests(unittest.TestCase):
    def test_core_title_is_the_rank_range(self):
        rank = {10: 13, 11: 25, 12: 18, 13: 36}
        self.assertEqual(book1.core_title([10, 11], rank), "Core words 13-25")
        self.assertEqual(book1.core_title([13, 12], rank), "Core words 18-36")

    def test_reference_column_is_the_list_page_not_the_puzzle_number(self):
        puzzles = [{"part": 1, "number": 1, "list_page": 10, "words": [{"id": 7}, {"id": 8}]},
                   {"part": 1, "number": 3, "list_page": 14, "words": [{"id": 9}]},
                   {"part": 2, "number": 25, "list_page": 58, "words": [{"id": 7}]}]
        self.assertEqual(book1.list_pages(puzzles), {7: 10, 8: 10, 9: 14})

    def test_owner_sheet_name_labels_follow_strongs_tag(self):
        self.assertEqual(book1.name_kind(ENTRY._replace(pos="n-pr-loc")), "place name")
        self.assertEqual(book1.name_kind(ENTRY._replace(pos="n-pr-m n-pr-loc")), "place name")
        self.assertEqual(book1.name_kind(ENTRY._replace(pos="n-pr-m")), "name of a person")
        self.assertEqual(book1.name_kind(ENTRY._replace(pos="n-pr")), "proper name")


class RealDataTests(unittest.TestCase):
    """Run with HEBBOOKS_DATA: the notes and labels recomputed from the real counts."""

    @classmethod
    def setUpClass(cls):
        support.data_paths()
        cls.ctx = book1.Context(support.DATA_DIR, fetch=False)

    def test_every_counted_theme_note_holds(self):
        ctx, notes = self.ctx, 0
        for key, sids in ctx.themes.items():
            note = vocab.theme_note(key, sids, ctx.counts_by, ctx.rank)
            self.assertEqual(vocab.note_problems(note, sids, ctx.lex, ctx.counts_by, ctx.rank),
                             [], key)
            notes += bool(note)
        self.assertEqual(notes, 5)

    def test_names_from_alef_and_ayin_are_capitalised(self):
        for sid in (85, 6215):                # Avraham, Esav
            self.assertTrue(vocab.is_proper(self.ctx.entries[sid]), sid)

    def test_printed_spellings_are_the_texts(self):
        ctx = self.ctx
        want = {175: "אהרן", 2403: "חטאת", 3091: "יהושע", 7887: "שלה", 53: "אבשלום",
                7970: "שלשים", 1144: "בנימן", 7969: "שלש", 3915: "לילה", 452: "אליהו",
                3470: "ישעיהו", 2977: "יאשיהו", 3414: "ירמיהו", 2396: "חזקיהו", 341: "אויב",
                3881: "לוי"}
        for sid, form in want.items():
            self.assertEqual(ctx.lex.grid_form(sid), form, sid)
        self.assertEqual(ctx.word(53)["translit"], "Avshalom")
        self.assertEqual(ctx.word(2403)["translit"], "chatat")
        faults = []
        for sid in ctx.all_ids:
            faults += vocab.written_problems(sid, ctx.lex.grid_form(sid), ctx.entries[sid],
                                             ctx.written.get(sid))
        for sid, printed in ctx.lex.overrides.items():
            faults += vocab.headword_problems(sid, printed, ctx.entries[sid],
                                              ctx.written.get(sid))
        self.assertEqual(faults, [])

    def test_written_tally_agrees_with_the_regex_tally(self):
        import verify
        plain = lambda d: {k: {c: dict(v) for c, v in cls.items()} for k, cls in d.items()}
        self.assertEqual(plain(self.ctx.written),
                         plain(verify.recount_written(support.data_paths())))

    def test_owner_sheet_rows(self):
        rows = book1.owner_sheet_words(self.ctx, 5)      # a test seed, not a product's
        self.assertNotEqual(rows, book1.owner_sheet_words(self.ctx, 6))
        self.assertEqual(len(rows), 40)
        self.assertEqual(len({sid for _, sid in rows}), 40)
        names = rows[:12]
        for label, sid in names:
            self.assertEqual(label, book1.name_kind(self.ctx.entries[sid]), sid)
        for label, sid in rows[12:]:
            self.assertFalse(label.endswith("name") or label == "name of a person", sid)


if __name__ == "__main__":
    unittest.main()
