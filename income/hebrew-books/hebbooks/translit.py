"""Rule-based transliteration of a pointed headword, and the cross-checks against the
`xlit` field of Strong's dictionary.

The rules are the ones printed on the book's transliteration key: simple Israeli-style
letters, no stress marks, dagesh forte not doubled, silent letters left out.
"""
import re
import unicodedata

from . import hebrew

SHVA, HATAF_SEGOL, HATAF_PATACH, HATAF_QAMATS = "ְ", "ֱ", "ֲ", "ֳ"
HIRIQ, TSERE, SEGOL, PATACH, QAMATS, HOLAM = "ִ", "ֵ", "ֶ", "ַ", "ָ", "ֹ"
HOLAM_VAV, QUBUTS, DAGESH, METEG, RAFE = "ֺ", "ֻ", "ּ", "ֽ", "ֿ"
SHIN_DOT, SIN_DOT, QAMATS_QATAN = "ׁ", "ׂ", "ׇ"

VOWEL = {PATACH: "a", QAMATS: "a", HATAF_PATACH: "a", QAMATS_QATAN: "o", HOLAM: "o",
         HOLAM_VAV: "o", HATAF_QAMATS: "o", SEGOL: "e", TSERE: "e", HATAF_SEGOL: "e",
         HIRIQ: "i", QUBUTS: "u"}
LONG = {QAMATS, TSERE, HOLAM, HOLAM_VAV}
PLAIN = {"ג": "g", "ד": "d", "ז": "z", "ח": "ch", "ט": "t", "י": "y", "ל": "l", "מ": "m",
         "ם": "m", "נ": "n", "ן": "n", "ס": "s", "צ": "ts", "ץ": "ts", "ק": "k", "ר": "r",
         "ת": "t", "ו": "v", "ה": "h"}
SOFT = {"ב": "v", "כ": "kh", "ך": "kh", "פ": "f", "ף": "f"}
HARD = {"ב": "b", "כ": "k", "ך": "k", "פ": "p", "ף": "p"}


def _vowel(marks):
    for ch in marks:
        if ch in VOWEL:
            return ch
    return None


def syllables(word):
    """[(consonant, marks, role)] where role says how the letter is read: 'cons' (sounded),
    'mater' (a silent vowel letter), 'holam' (vav as o), 'shuruk' (vav as u)."""
    items = hebrew.letters_with_marks(hebrew.strip_cantillation(word))
    out = []
    for i, (ch, marks) in enumerate(items):
        prev = out[-1] if out else None
        prev_vowel = _vowel(prev[1]) if prev else None
        has_vowel = _vowel(marks) is not None and not (ch == "ו" and marks == HOLAM)
        role = "cons"
        if ch == "ו":
            if HOLAM in marks and not prev_vowel and prev is not None and \
                    not any(m in marks for m in (QAMATS, PATACH, SEGOL, TSERE, HIRIQ, SHVA)):
                role = "holam"
            elif DAGESH in marks and _vowel(marks.replace(DAGESH, "")) is None and \
                    SHVA not in marks and (prev is None or not prev_vowel):
                role = "shuruk"
        elif ch == "י" and not has_vowel and SHVA not in marks and DAGESH not in marks \
                and prev_vowel in (HIRIQ, TSERE, SEGOL):
            role = "mater"
        elif ch in "אע" and not has_vowel:
            role = "mater"  # quiescent: no sound of its own
        elif ch == "ה" and i == len(items) - 1 and DAGESH not in marks:
            role = "mater"
        out.append((ch, marks, role))
    return out


def _shva_vocal(units, i):
    """Vocal shva: on the first letter, on a doubled letter (dagesh forte), after another
    shva, or after a long vowel (qamats, tsere, holam, shuruk, hiriq with yod); silent
    after a short vowel and at the end of the word."""
    ch, marks, role = units[i]
    if i == len(units) - 1:
        return False
    if i == 0:
        return True
    prev_ch, prev_marks, prev_role = units[i - 1]
    if DAGESH in marks and _vowel(prev_marks) is not None:
        return True
    if prev_role == "cons" and SHVA in prev_marks:
        return True
    if prev_role in ("holam", "shuruk") or (prev_role == "mater" and prev_ch == "י"):
        return True
    if prev_role == "mater" and i >= 2:
        prev_marks = units[i - 2][1]
    return _vowel(prev_marks) in (QAMATS, TSERE, HOLAM, HOLAM_VAV)


def transliterate(word, proper=False):
    """Latin transliteration of a pointed word, by the printed key."""
    units = syllables(word)
    out = []
    last = len(units) - 1
    for i, (ch, marks, role) in enumerate(units):
        vowel = _vowel(marks)
        if role == "holam":
            out.append("o")
            continue
        if role == "shuruk":
            out.append("u")
            continue
        if role == "mater":
            if ch in "אע" and vowel is None:
                continue
            if ch == "ה":
                continue
            continue
        # sounded consonant
        if ch in "אע":
            sound = "" if i == 0 or i == last else "'"
        elif ch in SOFT:
            sound = HARD[ch] if DAGESH in marks else SOFT[ch]
        elif ch == "ש":
            sound = "s" if SIN_DOT in marks else "sh"
        else:
            sound = PLAIN[ch]
        furtive = i == last and vowel == PATACH and ch in "חעה" and i > 0 and \
            _prev_vowel_sound(units, i) not in ("a",)
        if furtive:
            out.append("a" + ("" if ch == "ע" else sound))
            continue
        if ch == "ה" and i == last and DAGESH in marks:
            sound = "h"
        out.append(sound)
        if vowel:
            out.append(VOWEL[vowel])
        elif SHVA in marks and _shva_vocal(units, i):
            out.append("e")
    text = "".join(out)
    text = text.replace("''", "'")
    if text.startswith("'"):
        text = text[1:]
    if proper and text:
        text = text[0].upper() + text[1:]
    return text


def _prev_vowel_sound(units, i):
    for ch, marks, role in reversed(units[:i]):
        if role == "holam":
            return "o"
        if role == "shuruk":
            return "u"
        vowel = _vowel(marks)
        if vowel:
            return VOWEL[vowel]
        if role == "mater":
            continue
        return None
    return None


def vowels_of(word):
    """Sequence of vowel classes (a e i o u) we print, including vocal shva as e."""
    return re.sub(r"[^aeiou]", "", transliterate(word).lower())


# ------------------------------------------------------------------ Strong's xlit

CLASS = {"א": "A", "ב": "B", "ג": "G", "ד": "D", "ה": "H", "ו": "W", "ז": "Z", "ח": "X",
         "ט": "T", "י": "Y", "כ": "K", "ך": "K", "ל": "L", "מ": "M", "ם": "M", "נ": "N",
         "ן": "N", "ס": "S", "ע": "E", "פ": "P", "ף": "P", "צ": "C", "ץ": "C", "ק": "Q",
         "ר": "R", "ת": "V"}
XLIT_TOKENS = [("sh", "Š"), ("ts", "C"), ("ch", "X"), ("ph", "P"), ("th", "V"), ("kh", "K"),
               ("ʼ", "A"), ("ʻ", "E"), ("b", "B"), ("g", "G"), ("d", "D"), ("h", "H"),
               ("v", "W"), ("w", "W"), ("z", "Z"), ("ṭ", "T"), ("y", "Y"), ("k", "K"),
               ("l", "L"), ("m", "M"), ("n", "N"), ("ç", "S"), ("q", "Q"), ("r", "R"),
               ("s", "Ś"), ("t", "V"), ("p", "P"), ("f", "P")]
XLIT_VOWELS = {"â": "a", "a": "a", "ă": "a", "ê": "e", "e": "e", "ĕ": "e", "î": "i", "i": "i",
               "ô": "o", "o": "o", "ŏ": "o", "û": "u", "u": "u", "ᵉ": "e"}


def _collapse(seq):
    out = []
    for item in seq:
        if not out or out[-1] != item:
            out.append(item)
    return "".join(out)


def skeleton(word):
    """Consonant classes of a Hebrew word (every letter, shin and sin told apart),
    doubled neighbours collapsed."""
    seq = []
    for ch, marks in hebrew.letters_with_marks(hebrew.strip_cantillation(word)):
        if ch == "ש":
            seq.append("Ś" if SIN_DOT in marks else "Š")
        else:
            seq.append(CLASS[ch])
    return _collapse(seq)


def _xlit_scan(xlit):
    text = unicodedata.normalize("NFC", xlit).lower()
    text = text.replace("ș", "s")
    cons, vowels = [], []
    i = 0
    while i < len(text):
        for token, cls in XLIT_TOKENS:
            if text.startswith(token, i):
                cons.append(cls)
                i += len(token)
                break
        else:
            ch = text[i]
            if ch in XLIT_VOWELS:
                vowels.append(XLIT_VOWELS[ch])
            i += 1
    return cons, vowels


def xlit_defective(xlit):
    """Strong's xlit with the vowel letters dropped (ôw -> ô, ûw -> û, îy -> î, êy -> ê): the
    notation of the same word written without them, as the text often writes it."""
    text = unicodedata.normalize("NFC", xlit)
    for full, short in (("ôw", "ô"), ("ûw", "û"), ("îy", "î"), ("êy", "ê")):
        text = text.replace(full, short).replace(full.capitalize(), short.capitalize())
    return text


def xlit_skeleton(xlit):
    return _collapse(_xlit_scan(xlit)[0])


def xlit_vowels(xlit):
    return "".join(_xlit_scan(xlit)[1])
