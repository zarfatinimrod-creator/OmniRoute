"""Caption text: what the voice says, when each word lights up, how lines wrap."""

from __future__ import annotations

import re

_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
         "fifteen sixteen seventeen eighteen nineteen").split()
_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
_SYMBOLS = {"+": "plus", "-": "minus", "−": "minus", "=": "equals", "×": "times",
            "÷": "divided by", "&": "and"}
_TRAIL = ".,!?:;"

MAX_LINE_CHARS = 20   # at 72 px Inter ExtraBold this is the widest line that fits the plate
MIN_WORD_S = 0.12


def number_words(n: int) -> str:
    if n < 0:
        return "minus " + number_words(-n)
    if n < 20:
        return _ONES[n]
    if n < 100:
        tens, ones = divmod(n, 10)
        return _TENS[tens] + ("-" + _ONES[ones] if ones else "")
    if n < 1000:
        hundreds, rest = divmod(n, 100)
        return _ONES[hundreds] + " hundred" + (" " + number_words(rest) if rest else "")
    if n < 1_000_000:
        thousands, rest = divmod(n, 1000)
        return number_words(thousands) + " thousand" + (" " + number_words(rest) if rest else "")
    raise ValueError("number too large to read aloud")


def _split_trail(piece: str) -> tuple[str, str]:
    core = piece.rstrip(_TRAIL)
    return (core, piece[len(core):]) if core else (piece, "")


def spoken_form(piece: str) -> str:
    """One caption piece as the voice should say it: '17,' -> 'seventeen,', '=' -> 'equals'."""
    core, trail = _split_trail(piece)
    if re.fullmatch(r"\d+", core):
        return number_words(int(core)) + trail
    if core in _SYMBOLS:
        return _SYMBOLS[core] + trail
    return piece


def say_text(text: str) -> str:
    return " ".join(spoken_form(piece) for piece in text.split())


def word_weights(pieces: list[str]) -> list[float]:
    """Relative speaking time per piece: letters of the spoken form, plus a
    short pause after a comma, colon or semicolon inside the phrase."""
    weights = []
    for i, piece in enumerate(pieces):
        spoken = spoken_form(piece)
        letters = max(1, sum(ch.isalnum() for ch in spoken))
        pause = 3 if i < len(pieces) - 1 and spoken[-1:] in ",:;" else 0
        weights.append(float(letters + pause))
    return weights


def time_words(pieces: list[str], t0: float, t1: float,
               min_dur: float = MIN_WORD_S) -> list[tuple[float, float]]:
    """Share [t0, t1] between the pieces by weight, no word shorter than min_dur."""
    n = len(pieces)
    if n == 0:
        return []
    total = t1 - t0
    weights = word_weights(pieces)
    if n * min_dur >= total:
        durs = [total / n] * n
    else:
        durs = [0.0] * n
        free = set(range(n))
        left = total
        while True:  # pin the words that would fall under the floor, re-share the rest
            wsum = sum(weights[i] for i in free)
            short = [i for i in free if left * weights[i] / wsum < min_dur]
            if not short:
                for i in free:
                    durs[i] = left * weights[i] / wsum
                break
            for i in short:
                durs[i] = min_dur
                free.discard(i)
                left -= min_dur
    out, t = [], t0
    for d in durs:
        out.append((t, t + d))
        t += d
    out[-1] = (out[-1][0], t1)
    return out


def _line_len(words: list[str]) -> int:
    return sum(len(w) for w in words) + max(0, len(words) - 1)


def wrap(pieces: list[str], max_chars: int = MAX_LINE_CHARS) -> list[list[int]]:
    """Greedy wrap; returns lines of piece indices."""
    lines, cur = [], []
    for i, piece in enumerate(pieces):
        if cur and _line_len([pieces[j] for j in cur] + [piece]) > max_chars:
            lines.append(cur)
            cur = []
        cur.append(i)
    if cur:
        lines.append(cur)
    return lines


def chunk(pieces: list[str], max_chars: int = MAX_LINE_CHARS,
          max_lines: int = 2) -> list[list[list[int]]]:
    """Caption chunks: each chunk is at most ``max_lines`` lines of piece indices.
    A two-line chunk is balanced so the lines are close in length."""
    lines = wrap(pieces, max_chars)
    chunks = [lines[i:i + max_lines] for i in range(0, len(lines), max_lines)]
    for c in chunks:
        if len(c) == 2:
            idx = c[0] + c[1]
            best = None
            for cut in range(1, len(idx)):
                a = _line_len([pieces[j] for j in idx[:cut]])
                b = _line_len([pieces[j] for j in idx[cut:]])
                # a break after punctuation reads better than a perfectly even one
                end = pieces[idx[cut - 1]][-1:]
                score = abs(a - b) - (12 if end in ".!?" else 7 if end in ",:;" else 0)
                if a <= max_chars and b <= max_chars and (best is None or score < best[0]):
                    best = (score, cut)
            if best:
                c[0], c[1] = idx[:best[1]], idx[best[1]:]
    return chunks
