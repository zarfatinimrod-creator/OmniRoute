"""Pinned source data: download, check, parse and count.

Every file comes from one commit of its repository and is checked against the SHA-256 in
data/pins.tsv; a mismatch stops the build. Files are cached in the data folder given on the
command line (or HEBBOOKS_DATA), never inside this repository.

- morphhb (Open Scriptures Hebrew Bible): the Westminster Leningrad Codex text (public
  domain) with lemma and morphology data (CC BY 4.0).
- HebrewLexicon: Strong's Hebrew dictionary as XML (data CC BY 4.0; Strong's text public
  domain).
- Noto Sans Hebrew and Noto Serif Hebrew (SIL OFL 1.1), variable fonts from google/fonts.
"""
import collections
import hashlib
import os
import re
import urllib.request
import xml.etree.ElementTree as ET  # inputs are hash-pinned files, see ensure()

from . import hebrew

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.dirname(HERE)
PINS = os.path.join(CODE, "data", "pins.tsv")

MORPHHB_COMMIT = "".join("db6c5c9b 46b8f393 46f10915 ddb1a70d cd429901".split())
LEXICON_COMMIT = "".join("21c9add1 3bc727d3 a9513617 78e97e3f f7afd1ce".split())
FONTS_COMMIT = "".join("4662aa00 aa3cbe69 de11428b 65ead922 c2ab9683".split())
SOURCES = {
    "M": "https://raw.githubusercontent.com/openscriptures/morphhb/%s/" % MORPHHB_COMMIT,
    "L": "https://raw.githubusercontent.com/openscriptures/HebrewLexicon/%s/" % LEXICON_COMMIT,
    "F": "https://raw.githubusercontent.com/google/fonts/%s/ofl/" % FONTS_COMMIT,
}
BOOKS = ("Gen Exod Lev Num Deut Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Neh Esth Job "
         "Ps Prov Eccl Song Isa Jer Lam Ezek Dan Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag "
         "Zech Mal").split()
OSIS = "{http://www.bibletechnologies.net/2003/OSIS/namespace}"
LEX = "{http://openscriptures.github.com/morphhb/namespace}"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"


class DataError(Exception):
    pass


def pins():
    """[(local name, source url, sha256)] from data/pins.tsv."""
    rows = []
    with open(PINS, encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("#") or not line.strip():
                continue
            name, source, digest = line.rstrip("\n").split("\t")
            base, rel = source.split(":", 1)
            rows.append((name, SOURCES[base] + rel, "".join(digest.split())))
    return rows


def sha256(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def ensure(data_dir, fetch=True):
    """Download what is missing, check every pinned file, return {name: path}."""
    if not data_dir:
        raise DataError("no data folder: pass --data-dir or set HEBBOOKS_DATA")
    if os.path.abspath(data_dir).startswith(CODE + os.sep):
        raise DataError("the data folder must be outside the code folder")
    paths = {}
    for name, url, digest in pins():
        path = os.path.join(data_dir, name)
        if not os.path.exists(path):
            if not fetch:
                raise DataError("missing %s in %s" % (name, data_dir))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with urllib.request.urlopen(url, timeout=120) as response:
                body = response.read()
            with open(path + ".part", "wb") as out:
                out.write(body)
            os.replace(path + ".part", path)
        if sha256(path) != digest:
            raise DataError("%s: SHA-256 differs from data/pins.tsv; delete it to download "
                            "again, or pin the new file on purpose" % path)
        paths[name] = path
    return paths


# ------------------------------------------------------------------ morphhb


Token = collections.namedtuple("Token", "book chapter verse strong morph text")


def strong_of(lemma):
    """Strong's number of a morphhb lemma: the numeric part of its last segment
    ("b/7225" -> 7225, "1254 a" -> 1254, "1008+" -> 1008); None for a bare prefix."""
    last = (lemma or "").split("/")[-1].strip()
    match = re.match(r"(\d+)", last)
    return int(match.group(1)) if match else None


def tokens(path):
    """Every word of one OSIS book file."""
    book = os.path.basename(path)[:-4]
    root = ET.parse(path).getroot()
    for verse in root.iter(OSIS + "verse"):
        ref = verse.get("osisID")  # Gen.1.1
        _, chapter, number = ref.split(".")
        for word in verse.iter(OSIS + "w"):
            yield Token(book, int(chapter), int(number), strong_of(word.get("lemma")),
                        word.get("morph") or "", "".join(word.itertext()))


def is_hebrew(token):
    """morphhb marks Hebrew words with a morph code starting H (Aramaic with A)."""
    return token.morph.startswith("H")


def count(token_iter):
    """Counter of Strong's numbers over the Hebrew tokens given."""
    counts = collections.Counter()
    for token in token_iter:
        if token.strong is not None and is_hebrew(token):
            counts[token.strong] += 1
    return counts


def book_files(paths, books=BOOKS):
    return [paths["wlc/%s.xml" % book] for book in books]


def all_tokens(paths, books=BOOKS):
    for path in book_files(paths, books):
        yield from tokens(path)


def in_range(token, start, end):
    """True when the token's (chapter, verse) lies within start..end inclusive."""
    return start <= (token.chapter, token.verse) <= end


def consonant_frequencies(token_iter):
    """Counter of the 27 consonant forms (finals separate) over the Hebrew tokens."""
    counts = collections.Counter()
    for token in token_iter:
        if is_hebrew(token):
            for ch in hebrew.consonants(token.text.replace("/", "")):
                counts[ch] += 1
    return counts


def written_forms(token_iter, classify):
    """{Strong's number: {class: Counter of written stems}} over the Hebrew tokens;
    classify(morph, text) gives (class or None, stem), see vocab.written_class."""
    out = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    for token in token_iter:
        if token.strong is None or not is_hebrew(token):
            continue
        key, stem = classify(token.morph, token.text)
        out[token.strong]["any"][stem] += 1
        if key:
            out[token.strong][key][stem] += 1
    return out


# ------------------------------------------------------------------ Strong's dictionary


# alts: the other spellings Strong's lists in <source> ("or <w xlit=...>form</w>"), as
# (pointed form, xlit) pairs; a <w src=...> there is a cross-reference, not a spelling
Entry = collections.namedtuple("Entry", "id word pos xlit lang source meaning usage defs alts",
                               defaults=((),))


def _text(node):
    return "" if node is None else " ".join("".join(node.itertext()).split())


def strongs(path):
    """{int id: Entry} of HebrewStrong.xml."""
    out = {}
    root = ET.parse(path).getroot()
    for entry in root.iter(LEX + "entry"):
        ident = entry.get("id") or ""
        word = entry.find(LEX + "w")
        if not ident.startswith("H") or word is None:
            continue
        number = int(re.match(r"H(\d+)", ident).group(1))
        meaning = entry.find(LEX + "meaning")
        defs = [_text(d) for d in meaning.iter(LEX + "def")] if meaning is not None else []
        source = entry.find(LEX + "source")
        alts = tuple((w.text or "", w.get("xlit") or "") for w in source.iter(LEX + "w")
                     if w.get("src") is None and w.text) if source is not None else ()
        out[number] = Entry(number, word.text or "", word.get("pos") or "", word.get("xlit") or "",
                            word.get(XML_LANG) or "", _text(source),
                            _text(meaning), _text(entry.find(LEX + "usage")), defs, alts)
    return out
