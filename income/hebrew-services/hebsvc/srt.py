"""SRT subtitles: parse, write, validate, renumber, shift, cut, regroup, merge translations.

Times are integers in milliseconds. Every function returns new Cue objects and leaves
its input untouched. Standard library only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

from . import bidi

TIME_RE = re.compile(r"^\s*(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})")

# Defaults. They are common working figures, not a law: a client's style guide wins.
MAX_CHARS = 42
MAX_LINES = 2
MAX_CPS = 17.0
MIN_DURATION_MS = 833
MAX_DURATION_MS = 7000


class SrtError(ValueError):
    pass


class MergeError(ValueError):
    pass


@dataclass(frozen=True)
class Cue:
    index: int
    start: int
    end: int
    text: str

    @property
    def duration(self) -> int:
        return self.end - self.start

    @property
    def lines(self) -> list[str]:
        return self.text.split("\n")


@dataclass(frozen=True)
class Issue:
    code: str
    index: int
    message: str
    level: str = "warning"  # "error" breaks the file; "warning" needs a human look

    def __str__(self) -> str:
        return f"[{self.level}] cue {self.index}: {self.code}: {self.message}"


# ---------------------------------------------------------------- time helpers

def tc_to_ms(h: str, m: str, s: str, frac: str) -> int:
    frac = (frac + "00")[:3]
    return ((int(h) * 60 + int(m)) * 60 + int(s)) * 1000 + int(frac)


def ms_to_tc(ms: int) -> str:
    if ms < 0:
        raise SrtError(f"negative time {ms} ms")
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, frac = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{frac:03d}"


# ---------------------------------------------------------------- parse / write

def parse(text: str) -> list[Cue]:
    """Parse SRT text. Accepts a BOM, CRLF, '.' or ',' before milliseconds, and missing
    or wrong index numbers (they are kept as read; call renumber() to fix them)."""
    text = text.lstrip("\U0000feff").replace("\r\n", "\n").replace("\r", "\n")
    cues: list[Cue] = []
    lines = text.split("\n")
    i, n = 0, len(lines)
    while i < n:
        while i < n and not lines[i].strip():
            i += 1
        if i >= n:
            break
        block_start = i + 1
        index = None
        if lines[i].strip().isdigit() and i + 1 < n and TIME_RE.match(lines[i + 1]):
            index = int(lines[i].strip())
            i += 1
        m = TIME_RE.match(lines[i])
        if not m:
            raise SrtError(f"line {block_start}: expected a timecode line, got {lines[i]!r}")
        g = m.groups()
        start, end = tc_to_ms(*g[:4]), tc_to_ms(*g[4:])
        i += 1
        body: list[str] = []
        while i < n and lines[i].strip():
            body.append(lines[i].rstrip())
            i += 1
        cues.append(Cue(index if index is not None else len(cues) + 1, start, end, "\n".join(body)))
    return cues


def format_srt(cues: list[Cue], crlf: bool = False) -> str:
    nl = "\r\n" if crlf else "\n"
    blocks = [f"{c.index}{nl}{ms_to_tc(c.start)} --> {ms_to_tc(c.end)}{nl}{c.text.replace(chr(10), nl)}" for c in cues]
    return (nl + nl).join(blocks) + nl


def read_srt(path: str) -> list[Cue]:
    with open(path, encoding="utf-8-sig") as f:
        return parse(f.read())


def write_srt(path: str, cues: list[Cue], crlf: bool = False) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(format_srt(cues, crlf=crlf))


# ---------------------------------------------------------------- edits

def renumber(cues: list[Cue], start: int = 1) -> list[Cue]:
    return [replace(c, index=start + k) for k, c in enumerate(cues)]


def shift(cues: list[Cue], delta_ms: int) -> list[Cue]:
    out = [replace(c, start=c.start + delta_ms, end=c.end + delta_ms) for c in cues]
    if out and min(c.start for c in out) < 0:
        raise SrtError("shift would move a cue before 00:00:00,000")
    return out


def cut(cues: list[Cue], start_ms: int, end_ms: int) -> list[Cue]:
    """Keep the cues that overlap [start_ms, end_ms), clip them, move them to start at 0,
    and renumber. Used to subtitle an excerpt of a longer video."""
    kept = []
    for c in cues:
        if c.end <= start_ms or c.start >= end_ms:
            continue
        kept.append(replace(c, start=max(c.start, start_ms) - start_ms, end=min(c.end, end_ms) - start_ms))
    return renumber(kept)


_SENT_END = re.compile(r"[.!?\U00002026][\"')\]]*$")
_SPEAKER = re.compile(r"^\s*>>\s*")


def clean_markers(text: str) -> str:
    """Drop '>>' speaker markers that some caption files put at the start of a line."""
    return "\n".join(_SPEAKER.sub("", ln) for ln in text.split("\n")).strip()


def _frag_text(c: Cue) -> str:
    return clean_markers(c.text).replace("\n", " ").strip()


def _join(frags: list[Cue]) -> str:
    return re.sub(r"\s+", " ", " ".join(_frag_text(c) for c in frags)).strip()


def _split_group(frags: list[Cue], max_chars: int, max_duration: int) -> list[list[Cue]]:
    """Split one sentence's fragments into cues that fit, cutting at the fragment
    boundary that keeps the halves most even and prefers a boundary after a comma."""
    text = _join(frags)
    if len(frags) == 1 or (len(text) <= max_chars and frags[-1].end - frags[0].start <= max_duration):
        return [frags]
    def pieces(part: list[Cue]) -> int:
        need = max(len(_join(part)) / max_chars, (part[-1].end - part[0].start) / max_duration)
        return max(1, -(-int(need * 1000) // 1000))  # ceiling without floats drifting

    best = None
    for k in range(1, len(frags)):
        left, right = _join(frags[:k]), _join(frags[k:])
        comma = left.endswith((",", ";", ":", "\U00002014", "-"))
        score = (pieces(frags[:k]) + pieces(frags[k:]), abs(len(left) - len(right)) - (25 if comma else 0))
        if best is None or score < best[0]:
            best = (score, k)
    k = best[1]
    return _split_group(frags[:k], max_chars, max_duration) + _split_group(frags[k:], max_chars, max_duration)


def regroup(cues: list[Cue], max_chars: int = MAX_CHARS * MAX_LINES, max_duration: int = MAX_DURATION_MS,
            max_gap: int = 300) -> list[Cue]:
    """Join caption fragments (two or three words each, as many broadcast caption files
    have) into readable subtitle cues. Fragments are first collected into sentences (a
    sentence ends at . ! ? or an ellipsis, at a '>>' speaker change, or at a pause longer
    than max_gap); a sentence too long for one cue is split at the most even fragment
    boundary, preferring one after a comma. Each new cue runs from its first fragment's
    start to its last fragment's end, so no timing is invented."""
    sentences: list[list[Cue]] = []
    cur: list[Cue] = []
    for c in cues:
        if cur and (_SPEAKER.match(c.text) or c.start - cur[-1].end > max_gap):
            sentences.append(cur)
            cur = []
        cur.append(c)
        if _SENT_END.search(_frag_text(c)):
            sentences.append(cur)
            cur = []
    if cur:
        sentences.append(cur)
    out: list[Cue] = []
    for sent in sentences:
        for grp in _split_group(sent, max_chars, max_duration):
            out.append(Cue(len(out) + 1, grp[0].start, grp[-1].end, _join(grp)))
    return out


def wrap_text(text: str, max_chars: int = MAX_CHARS, max_lines: int = MAX_LINES) -> str:
    """Break one cue's text into at most max_lines lines of at most max_chars, keeping the
    lines as even as possible (a bottom-heavy split wins a tie). Existing line breaks
    are respected when every line already fits. If the text cannot fit, the best split
    is returned and validate() reports it."""
    raw = bidi.strip_controls(text).strip()
    if all(len(ln) <= max_chars for ln in raw.split("\n")) and len(raw.split("\n")) <= max_lines:
        return raw
    words = raw.replace("\n", " ").split()
    flat = " ".join(words)
    if len(flat) <= max_chars or max_lines < 2:
        return flat
    best = None
    for k in range(1, len(words)):
        a, b = " ".join(words[:k]), " ".join(words[k:])
        score = (max(len(a), len(b)) > max_chars, abs(len(a) - len(b)) + (0 if len(b) >= len(a) else 1))
        if best is None or score < best[0]:
            best = (score, a + "\n" + b)
    return best[1]


def rtl_fix(cues: list[Cue]) -> list[Cue]:
    """Add RLM marks to every Hebrew line (see bidi.rlm_line)."""
    return [replace(c, text=bidi.rlm_text(c.text)) for c in cues]


def merge_translation(cues: list[Cue], translations: list[str], wrap: bool = True, rtl: bool = True,
                      max_chars: int = MAX_CHARS, max_lines: int = MAX_LINES) -> list[Cue]:
    """Put translated text into the cues one-for-one. Index, start and end of every cue
    are kept exactly; only the text changes. Raises MergeError if the counts differ or a
    translation is empty, so a shifted sheet can never be merged silently."""
    if len(translations) != len(cues):
        raise MergeError(f"{len(cues)} cues but {len(translations)} translations")
    empty = [c.index for c, t in zip(cues, translations) if not bidi.strip_controls(t or "").strip()]
    if empty:
        raise MergeError(f"empty translation for cue(s) {empty[:10]}")
    out = []
    for c, t in zip(cues, translations):
        t = t.replace("\\n", "\n").strip()
        if wrap:
            t = wrap_text(t, max_chars, max_lines)
        if rtl:
            t = bidi.rlm_text(t)
        out.append(replace(c, text=t))
    return out


def same_timing(a: list[Cue], b: list[Cue]) -> bool:
    return [(c.index, c.start, c.end) for c in a] == [(c.index, c.start, c.end) for c in b]


# ---------------------------------------------------------------- checks

def cps(cue: Cue) -> float:
    chars = sum(bidi.visible_len(ln) for ln in cue.lines)
    return chars / max(cue.duration / 1000.0, 0.001)


def validate(cues: list[Cue], max_chars: int = MAX_CHARS, max_lines: int = MAX_LINES, max_cps: float = MAX_CPS,
             min_duration: int = MIN_DURATION_MS, max_duration: int = MAX_DURATION_MS) -> list[Issue]:
    issues: list[Issue] = []
    prev = None
    seen = set()
    for k, c in enumerate(cues, start=1):
        if c.index != k:
            issues.append(Issue("NUMBERING", c.index, f"index {c.index} at position {k}; run renumber", "warning"))
        if c.index in seen:
            issues.append(Issue("DUPLICATE_INDEX", c.index, "index used twice", "error"))
        seen.add(c.index)
        if c.end <= c.start:
            issues.append(Issue("BAD_DURATION", c.index, f"ends at or before it starts ({ms_to_tc(c.start)} -> {ms_to_tc(c.end)})", "error"))
        if prev is not None and c.start < prev.end:
            issues.append(Issue("OVERLAP", c.index, f"starts {prev.end - c.start} ms before cue {prev.index} ends", "error"))
        if prev is not None and c.start < prev.start:
            issues.append(Issue("ORDER", c.index, "starts before the previous cue", "error"))
        if not bidi.strip_controls(c.text).strip():
            issues.append(Issue("EMPTY", c.index, "no text", "error"))
        if len(c.lines) > max_lines:
            issues.append(Issue("TOO_MANY_LINES", c.index, f"{len(c.lines)} lines (max {max_lines})"))
        for ln in c.lines:
            if bidi.visible_len(ln) > max_chars:
                issues.append(Issue("LINE_TOO_LONG", c.index, f"{bidi.visible_len(ln)} chars (max {max_chars}): {bidi.strip_controls(ln)[:50]}"))
        if c.end > c.start:
            rate = cps(c)
            if rate > max_cps:
                issues.append(Issue("READING_SPEED", c.index, f"{rate:.1f} chars/sec (max {max_cps:g})"))
            if c.duration < min_duration:
                issues.append(Issue("TOO_SHORT", c.index, f"on screen {c.duration} ms (min {min_duration})"))
            if c.duration > max_duration:
                issues.append(Issue("TOO_LONG", c.index, f"on screen {c.duration} ms (max {max_duration})"))
        for ln in c.lines:
            if bidi.has_hebrew(ln) and not (ln.startswith(bidi.RLM) and ln.endswith(bidi.RLM)):
                core = bidi.strip_controls(ln).strip()
                if core and (not core[0].isalnum() or not core[-1].isalnum()):
                    issues.append(Issue("RTL_PUNCTUATION", c.index, "Hebrew line starts or ends with punctuation but has no RLM marks; run rtl-fix"))
                    break
        prev = c
    return issues


# ---------------------------------------------------------------- translation sheet

def to_rows(cues: list[Cue], targets: list[str] | None = None) -> list[dict]:
    rows = []
    for k, c in enumerate(cues):
        rows.append({
            "key": str(c.index),
            "start": ms_to_tc(c.start),
            "end": ms_to_tc(c.end),
            "source": c.text.replace("\n", " / "),
            "target": "" if targets is None else bidi.strip_controls(targets[k]).replace("\n", " / "),
        })
    return rows


def targets_from_rows(cues: list[Cue], rows: list[dict]) -> list[str]:
    """Read target texts back from a sheet, checking that every row still belongs to the
    same cue (same key and same start time). ' / ' in a cell becomes a line break."""
    if len(rows) != len(cues):
        raise MergeError(f"sheet has {len(rows)} rows, subtitle file has {len(cues)} cues")
    out = []
    for c, r in zip(cues, rows):
        if str(r.get("key", "")).strip() != str(c.index) or r.get("start", ms_to_tc(c.start)).strip() != ms_to_tc(c.start):
            raise MergeError(f"sheet row {r.get('key')!r} does not match cue {c.index} at {ms_to_tc(c.start)}")
        out.append((r.get("target") or "").replace(" / ", "\n"))
    return out
