"""Hebrew letters and marks: what a run may contain, consonant skeletons, final forms."""
import unicodedata

LETTERS = "אבגדהוזחטיכלמנסעפצקרשת"          # the 22, in Alef-Bet order
FINALS = "ךםןףץ"                              # final kaf, mem, nun, pe, tsadi
BASE_OF_FINAL = dict(zip(FINALS, "כמנפצ"))
FINAL_OF_BASE = {v: k for k, v in BASE_OF_FINAL.items()}
ALL_CONSONANTS = set(LETTERS + FINALS)

CANTILLATION = set(range(0x0591, 0x05B0))     # stripped from every headword
# niqqud kept: points and meteg U+05B0-U+05BD, rafe U+05BF, shin/sin dots, qamats qatan
NIQQUD = set(range(0x05B0, 0x05BE)) | {0x05BF, 0x05C1, 0x05C2, 0x05C7}
DAGESH = "ּ"
SHIN_DOT, SIN_DOT = "ׁ", "ׂ"
DIVINE_FORMS = ("יהוה", "אלהים", "אלוה", "אדני", "שדי")


class HebrewError(ValueError):
    pass


def nfd(text):
    return unicodedata.normalize("NFD", text or "")


def strip_cantillation(text):
    return "".join(ch for ch in nfd(text) if ord(ch) not in CANTILLATION)


def check_run(text):
    """A Hebrew run holds only letters and kept niqqud; anything else is an error."""
    for ch in nfd(text):
        if ch not in ALL_CONSONANTS and ord(ch) not in NIQQUD:
            raise HebrewError("U+%04X is not allowed in a Hebrew run %r" % (ord(ch), text))
    if not consonants(text):
        raise HebrewError("empty Hebrew run")
    return text


def consonants(text):
    """The letters of a word without any marks, final forms kept."""
    return "".join(ch for ch in nfd(text) if ch in ALL_CONSONANTS)


def is_hebrew_letter(ch):
    return ch in ALL_CONSONANTS


def final_form_ok(word):
    """Final forms only at the end, base forms of ך ם ן ף ץ never at the end."""
    if not word:
        return False
    if any(ch in FINALS for ch in word[:-1]):
        return False
    return word[-1] not in FINAL_OF_BASE


def unify(word):
    """Base forms for every letter (for comparing skeletons with a transliteration)."""
    return "".join(BASE_OF_FINAL.get(ch, ch) for ch in word)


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
