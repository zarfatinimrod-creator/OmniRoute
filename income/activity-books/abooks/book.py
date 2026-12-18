"""Book definitions: the JSON in books/ plus the shared Hebrew word list."""
import json
import os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOKS_DIR = os.path.join(HERE, "books")
SLUGS = ("passover", "purim")


def load(slug):
    if slug not in SLUGS:
        raise ValueError("unknown book %r" % slug)
    with open(os.path.join(BOOKS_DIR, slug + ".json"), encoding="utf-8") as handle:
        book = json.load(handle)
    with open(os.path.join(BOOKS_DIR, "hebrew-words.json"), encoding="utf-8") as handle:
        book["hebrew"] = json.load(handle)
    return book


def glossary(book):
    """The holiday's Hebrew glossary: a list of {english, hebrew, translit}."""
    return book["hebrew"]["%s_glossary" % book["slug"]]


def hebrew_entry(book, english):
    for entry in glossary(book):
        if entry["english"] == english:
            return entry
    raise KeyError("%s: no Hebrew word for %r" % (book["slug"], english))


def theme_words(book):
    return [w for t in book.get("wordsearch_themes", []) for w in t["words"]]


def all_words(book):
    return sorted(set(book["words"]) | set(theme_words(book)))


def every_hebrew_string(book):
    """Every Hebrew string the book prints, with its English and transliteration."""
    h = book["hebrew"]
    out = [dict(e) for e in glossary(book)]
    if book["slug"] == "passover":
        meanings = book["seder_meanings"]
        out += [{"english": meanings[s["translit"]], "hebrew": s["hebrew"],
                 "translit": s["translit"]} for s in h["seder_steps_in_order"]]
        out += [{"english": p["english"], "hebrew": p["hebrew"], "translit": p["translit"]}
                for p in h["ten_plagues_in_order"]]
    seen, unique = set(), []
    for e in out:
        if e["hebrew"] not in seen:
            seen.add(e["hebrew"])
            unique.append(e)
    return unique
