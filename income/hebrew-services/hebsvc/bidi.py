"""Hebrew detection and bidi control-mark helpers (standard library only).

Code points are written as \\U escapes on purpose: no invisible control character
appears literally in this source file.
"""

from __future__ import annotations

import re

RLM = "\U0000200f"  # RIGHT-TO-LEFT MARK
LRM = "\U0000200e"  # LEFT-TO-RIGHT MARK
# Marks and embeddings that some editors leave at line edges; stripped before re-marking.
BIDI_CONTROLS = (
    "\U0000200e\U0000200f\U0000202a\U0000202b\U0000202c\U0000202d\U0000202e"
    "\U00002066\U00002067\U00002068\U00002069\U0000061c"
)

_HEB = re.compile("[\U00000590-\U000005ff\U0000fb1d-\U0000fb4f]")
_HEB_LETTER = re.compile("[\U000005d0-\U000005ea\U0000fb1d-\U0000fb4f]")
_LATIN_LETTER = re.compile("[A-Za-z\U000000c0-\U0000024f]")
_STRONG = re.compile("[\U000005d0-\U000005ea\U0000fb1d-\U0000fb4fA-Za-z\U000000c0-\U0000024f]")
_CONTROLS_RE = re.compile("[" + BIDI_CONTROLS + "]")
# Hebrew points and cantillation marks. Maqaf (05BE), paseq (05C0), sof pasuq (05C3)
# and nun hafukha (05C6) are punctuation and are kept.
_POINTS_RE = re.compile(
    "[\U00000591-\U000005bd\U000005bf\U000005c1\U000005c2\U000005c4\U000005c5\U000005c7]"
)


def has_hebrew(text: str) -> bool:
    return bool(_HEB.search(text or ""))


def hebrew_count(text: str) -> int:
    return len(_HEB_LETTER.findall(text or ""))


def latin_count(text: str) -> int:
    return len(_LATIN_LETTER.findall(text or ""))


def first_strong_is_hebrew(text: str) -> bool:
    m = _STRONG.search(text or "")
    return bool(m and _HEB_LETTER.match(m.group(0)))


def is_rtl_text(text: str) -> bool:
    """True when a paragraph should be right-to-left.

    Rule: it has Hebrew letters, and either its first letter is Hebrew (a Hebrew sentence
    with English product names in it) or it has at least as many Hebrew letters as Latin
    letters (a Hebrew sentence that opens with an English word).
    """
    h = hebrew_count(text)
    if h == 0:
        return False
    return first_strong_is_hebrew(text) or h >= latin_count(text)


def is_neutral_text(text: str) -> bool:
    """True for text with no Hebrew or Latin letters (numbers, dates, prices, symbols)."""
    return bool((text or "").strip()) and not _STRONG.search(text)


def strip_controls(text: str) -> str:
    return _CONTROLS_RE.sub("", text or "")


def visible_len(text: str) -> int:
    """Length as a viewer counts it: no bidi marks, no Hebrew points (niqqud)."""
    return len(_POINTS_RE.sub("", strip_controls(text)))


def rlm_line(line: str) -> str:
    """Wrap one Hebrew line in RLM marks so punctuation stays at the correct end.

    Players that lay a subtitle line out left-to-right put a trailing '.' or '?' after
    Hebrew at the right-hand end (the start of the sentence for a Hebrew reader). With an
    RLM on both ends every edge punctuation mark sits between two right-to-left
    characters and is shown where a Hebrew reader expects it. Lines without Hebrew are
    returned unchanged (minus stray marks and spaces at the edges).
    """
    core = line.strip(BIDI_CONTROLS + " ")
    if not has_hebrew(core):
        return core
    return RLM + core + RLM


def rlm_text(text: str) -> str:
    return "\n".join(rlm_line(ln) for ln in (text or "").split("\n"))


def unmark_text(text: str) -> str:
    return "\n".join(ln.strip(BIDI_CONTROLS) for ln in (text or "").split("\n"))
