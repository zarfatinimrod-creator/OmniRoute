"""Hebrew text basics: which code points count as Hebrew, tokenising, niqqud hygiene.

Tokens are NFC Hebrew words: the text is split on spaces and on maqaf, and punctuation
is stripped; geresh and gershayim stay inside a token.
"""
import re
import unicodedata

MAQAF = "־"
GERESH, GERSHAYIM = "׳", "״"
SHIN = "ש"
SHIN_DOT, SIN_DOT = "ׁ", "ׂ"
DAGESH = "ּ"
# vowel points, dagesh, meteg, rafe, shin/sin dots, qamats qatan
POINTS = set(chr(c) for c in range(0x05B0, 0x05BE)) | {"ֿ", SHIN_DOT, SIN_DOT, "ׇ"}
LETTERS = set(chr(c) for c in range(0x05D0, 0x05EB))
CANTILLATION = set(chr(c) for c in range(0x0591, 0x05B0))
_WORD = re.compile("[ְ-ׇֽֿׁׂא-ת%s%s]+"
                   % (GERESH, GERSHAYIM))


def nfc(text):
    return unicodedata.normalize("NFC", text or "")


def is_hebrew_char(ch):
    """Any code point of the Hebrew block or the Hebrew presentation forms."""
    o = ord(ch)
    return 0x0590 <= o <= 0x05FF or 0xFB1D <= o <= 0xFB4F


def has_hebrew(text):
    return any(is_hebrew_char(ch) for ch in text or "")


def tokens(text):
    """Hebrew word tokens of a text, NFC, in reading order."""
    out = []
    for match in _WORD.finditer(nfc(text).replace(MAQAF, " ")):
        word = match.group(0).strip(GERESH + GERSHAYIM)
        if any(ch in LETTERS for ch in word):
            out.append(word)
    return out


def consonants(word):
    """The letters of a word without marks."""
    return "".join(ch for ch in unicodedata.normalize("NFD", word) if ch in LETTERS)


def niqqud_problems(text):
    """Problems in a pointed text: not NFC, cantillation marks, a shin without its dot,
    a mark with no letter before it. Returns a list of short messages."""
    problems = []
    if unicodedata.normalize("NFC", text) != text:
        problems.append("not NFC")
    decomposed = unicodedata.normalize("NFD", text)
    for i, ch in enumerate(decomposed):
        if ch in CANTILLATION:
            problems.append("cantillation mark U+%04X" % ord(ch))
        if ch in POINTS and (i == 0 or not (decomposed[i - 1] in LETTERS or
                                            decomposed[i - 1] in POINTS)):
            problems.append("mark U+%04X without a letter" % ord(ch))
    for word in tokens(text):
        d = unicodedata.normalize("NFD", word)
        for i, ch in enumerate(d):
            if ch == SHIN:
                j, marks = i + 1, ""
                while j < len(d) and d[j] in POINTS:
                    marks += d[j]
                    j += 1
                if SHIN_DOT not in marks and SIN_DOT not in marks:
                    problems.append("shin without dot in %s" % word)
    return problems


def is_pointed(word):
    """True when the word carries at least one point (vowel, dagesh or shin/sin dot)."""
    return any(ch in POINTS for ch in unicodedata.normalize("NFD", word))
