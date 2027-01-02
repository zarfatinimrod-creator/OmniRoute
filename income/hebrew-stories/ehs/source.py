"""Read the book source folder: stories.json, forms.tsv, lemmas.tsv, names.tsv.

forms.tsv   form | lemma | pos | en | note   (lemma parts joined by " + " for prefixes;
            a note "translit=XXX; reason" overrides the rule transliteration of that form)
lemmas.tsv  lemma | en | translit_override | reason
names.tsv   form | name | en                 (fictional first names, prefixed forms too)
review-questions.json (optional)  [{story, sentence, now, question}]: points a native
            speaker must decide; `now` is the words in question, which must still occur in
            that sentence (a question about text that has changed stops the load)
"""
import json
import os
from dataclasses import dataclass, field

from . import translit
from .text import consonants, nfc


class SourceError(ValueError):
    pass


@dataclass
class Form:
    form: str
    lemmas: tuple
    pos: str
    en: str
    translit: str = ""
    reason: str = ""


@dataclass
class Lemma:
    lemma: str
    en: str
    translit: str = ""
    reason: str = ""


@dataclass
class Name:
    form: str
    name: str
    en: str


@dataclass
class Book:
    stories: list
    forms: dict = field(default_factory=dict)
    lemmas: dict = field(default_factory=dict)
    names: dict = field(default_factory=dict)
    questions: list = field(default_factory=list)

    def overrides(self):
        """{pointed form: transliteration} from forms.tsv notes and lemmas.tsv."""
        out = {k: v.translit for k, v in self.lemmas.items() if v.translit}
        out.update({k: v.translit for k, v in self.forms.items() if v.translit})
        return out

    def translit(self, form):
        """(transliteration, is_override) of a pointed form, lemma or name."""
        key = nfc(form)
        if key in self.names:
            return name_translit(key, self.names[key].name, self.names[self.names[key].name].en)
        return translit.with_override(key, self.overrides())


PREFIX_SOUND = {"וְ": "ve-", "וּ": "u-", "לְ": "le-", "בְּ": "be-", "הַ": "ha-"}


def name_translit(form, name, english):
    """(transliteration, True) of a name, spelled as in the English text; a prefix before
    the name is written as in the transliteration key (ve-, u-, le-, be-)."""
    extra = len(consonants(form)) - len(consonants(name))
    if extra <= 0:
        return english, True
    letters = translit.letters_with_marks(form)[:extra]
    prefix = "".join(PREFIX_SOUND.get(nfc(ch + marks), translit.transliterate(ch + marks) + "-")
                     for ch, marks in letters)
    return prefix + english, True


def read_tsv(path, columns):
    """Rows of a tab-separated file with the given header, as dicts; NFC text."""
    with open(path, encoding="utf-8") as handle:
        lines = [line.rstrip("\n") for line in handle if line.strip()]
    header = lines[0].split("\t")
    if header != list(columns):
        raise SourceError("%s: header %r, expected %r" % (path, header, list(columns)))
    rows = []
    for n, line in enumerate(lines[1:], 2):
        cells = line.split("\t")
        cells += [""] * (len(columns) - len(cells))
        if len(cells) != len(columns):
            raise SourceError("%s line %d: %d cells" % (path, n, len(cells)))
        rows.append({c: nfc(v.strip()) for c, v in zip(columns, cells)})
    return rows


def _unique(rows, key, path):
    out = {}
    for row in rows:
        if row[key] in out:
            raise SourceError("%s: %s listed twice" % (path, row[key]))
        out[row[key]] = row
    return out


def parse_note(note):
    """(translit, reason) from a forms.tsv note like 'translit=kol; qamats qatan'."""
    if not note.startswith("translit="):
        return "", ""
    value, _, reason = note[len("translit="):].partition(";")
    return value.strip(), reason.strip()


def load(folder):
    """The whole source as a Book. Raises SourceError on a malformed file."""
    with open(os.path.join(folder, "stories.json"), encoding="utf-8") as handle:
        stories = json.load(handle)
    for story in stories:
        for key in ("title_he", "title_en"):
            story[key] = nfc(story[key])
        for s in story["sentences"]:
            s["he"], s["en"] = nfc(s["he"]), nfc(s["en"])
        for g in story["glossary"]:
            g["form"], g["en"] = nfc(g["form"]), nfc(g["en"])
    book = Book(stories)
    path = os.path.join(folder, "forms.tsv")
    for key, row in _unique(read_tsv(path, ("form", "lemma", "pos", "en", "note")),
                            "form", path).items():
        value, reason = parse_note(row["note"])
        book.forms[key] = Form(key, tuple(p.strip() for p in row["lemma"].split(" + ")),
                               row["pos"], row["en"], value, reason)
    path = os.path.join(folder, "lemmas.tsv")
    for key, row in _unique(read_tsv(path, ("lemma", "en", "translit_override", "reason")),
                            "lemma", path).items():
        book.lemmas[key] = Lemma(key, row["en"], row["translit_override"], row["reason"])
    path = os.path.join(folder, "names.tsv")
    for key, row in _unique(read_tsv(path, ("form", "name", "en")), "form", path).items():
        book.names[key] = Name(key, row["name"], row["en"])
    book.questions = load_questions(os.path.join(folder, "review-questions.json"), stories)
    return book


def load_questions(path, stories):
    """The owner's open questions, each tied to a sentence that still holds `now`."""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as handle:
        questions = json.load(handle)
    by_id = {s["id"]: s for s in stories}
    for q in questions:
        story = by_id.get(q.get("story"))
        n = q.get("sentence", 0)
        if story is None or not 1 <= n <= len(story["sentences"]):
            raise SourceError("review question points nowhere: %r" % q)
        q["now"], q["question"] = nfc(q["now"]), nfc(q["question"])
        if q["now"] not in story["sentences"][n - 1]["he"]:
            raise SourceError("review question about text no longer in %s sentence %d"
                              % (q["story"], n))
    return questions
