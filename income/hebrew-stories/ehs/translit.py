"""Rule-based transliteration of a pointed Hebrew word.

VENDORED, not imported: the functions down to `transliterate()` are copied unchanged from
the sibling project income/hebrew-books, so that this book keeps working while that project
changes. Sources and their git blob hashes at copy time (2026-12-06):

- income/hebrew-books/hebbooks/translit.py  blob d3b827b31008ac0afd409cc307f1755e866c2a00
  (constants, _vowel, syllables, _shva_vocal, transliterate, _prev_vowel_sound)
- income/hebrew-books/hebbooks/hebrew.py    blob 5a11fed9ed525c2ae6c499681e7fc406849cb962
  (LETTERS, FINALS, ALL_CONSONANTS, CANTILLATION, HebrewError, nfd, strip_cantillation,
  letters_with_marks)

The rules are the ones printed on the book's transliteration key: simple Israeli-style
letters, no stress marks, dagesh forte not doubled, silent letters left out, vocal shva
written as e. Words whose everyday pronunciation differs from the rules carry an override
in the story source (see `with_override`).
"""
import unicodedata

# ---------------------------------------------------------------- from hebbooks/hebrew.py
LETTERS = "אבגדהוזחטיכלמנסעפצקרשת"          # the 22, in Alef-Bet order
FINALS = "ךםןףץ"                              # final kaf, mem, nun, pe, tsadi
ALL_CONSONANTS = set(LETTERS + FINALS)
CANTILLATION = set(range(0x0591, 0x05B0))


class HebrewError(ValueError):
    pass


def nfd(text):
    return unicodedata.normalize("NFD", text or "")


def strip_cantillation(text):
    return "".join(ch for ch in nfd(text) if ord(ch) not in CANTILLATION)


def letters_with_marks(text):
    """[(consonant, marks string)] of a pointed word, marks in NFD order."""
    out = []
    for ch in nfd(text):
        if ch in ALL_CONSONANTS:
            out.append([ch, ""])
        elif out:
            out[-1][1] += ch
        else:
            raise HebrewError("mark before the first letter in %r" % text)
    return [tuple(x) for x in out]


# ------------------------------------------------------------- from hebbooks/translit.py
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
    items = letters_with_marks(strip_cantillation(word))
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


# ------------------------------------------------------------------ this project's own


def phrase(text, proper=False):
    """Transliteration of a run of words (spaces kept, maqaf as a hyphen)."""
    words = text.replace("־", " - ").split(" ")
    return " ".join(w if w == "-" or not w else transliterate(w, proper=proper)
                    for w in words).replace(" - ", "-")


def with_override(form, overrides, proper=False):
    """(transliteration, is_override): the override for this exact pointed form when the
    source gives one, else the rule output."""
    key = unicodedata.normalize("NFC", form)
    if key in overrides:
        return overrides[key], True
    return phrase(form, proper=proper), False
