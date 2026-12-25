"""Shared test fixtures. The fixture story is synthetic (three short sentences that are not
in the book): the real story text lives only in the source folder outside the repository."""
import json
import os
import sys
import tempfile

CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if CODE not in sys.path:
    sys.path.insert(0, CODE)

from ehs import source  # noqa: E402

STORY = {
    "id": "t01", "title_he": "סוּס", "title_en": "A Horse",
    "sentences": [
        {"he": "אֲנִי רוֹאֶה סוּס.", "en": "I see a horse."},
        {"he": "הַסּוּס גָּדוֹל.", "en": "The horse is big."},
        {"he": "הוּא אוֹכֵל תַּפּוּחַ.", "en": "He eats an apple."},
    ],
    "glossary": [{"form": "סוּס", "en": "a horse"}, {"form": "תַּפּוּחַ", "en": "an apple"}],
    "questions": [{"q": "What does the horse eat?", "a": "An apple.", "sentence_index": 2}],
}
FORMS = [
    ("אֲנִי", "אֲנִי", "pron", "I", ""),
    ("רוֹאֶה", "לִרְאוֹת", "verb", "sees (m.)", ""),
    ("סוּס", "סוּס", "noun", "horse", ""),
    ("הַסּוּס", "הַ + סוּס", "noun", "the horse", ""),
    ("גָּדוֹל", "גָּדוֹל", "adj", "big (m.)", ""),
    ("הוּא", "הוּא", "pron", "he", ""),
    ("אוֹכֵל", "לֶאֱכֹל", "verb", "eats (m.)", ""),
    ("תַּפּוּחַ", "תַּפּוּחַ", "noun", "apple", "translit=tapuach; test override"),
]
LEMMAS = [
    ("אֲנִי", "I", "", ""), ("לִרְאוֹת", "to see", "", ""), ("סוּס", "horse", "", ""),
    ("הַ", "the", "ha", "the prefix alone: its vowel is said"), ("גָּדוֹל", "big", "", ""),
    ("הוּא", "he", "", ""),
    ("לֶאֱכֹל", "to eat", "", ""), ("תַּפּוּחַ", "apple", "", ""),
]
NAMES = [("נוֹעָה", "נוֹעָה", "Noa"), ("וְנוֹעָה", "נוֹעָה", "and Noa")]


def write_source(folder, stories=None, forms=None, lemmas=None, names=None):
    """Write a source folder in the book's format; returns the folder."""
    with open(os.path.join(folder, "stories.json"), "w", encoding="utf-8") as handle:
        json.dump(stories if stories is not None else [STORY], handle, ensure_ascii=False)
    tables = {"forms.tsv": (("form", "lemma", "pos", "en", "note"), forms or FORMS),
              "lemmas.tsv": (("lemma", "en", "translit_override", "reason"), lemmas or LEMMAS),
              "names.tsv": (("form", "name", "en"), names or NAMES)}
    for name, (header, rows) in tables.items():
        with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
            handle.write("\t".join(header) + "\n")
            handle.writelines("\t".join(row) + "\n" for row in rows)
    return folder


def fixture_book(**kwargs):
    with tempfile.TemporaryDirectory() as folder:
        return source.load(write_source(folder, **kwargs))
