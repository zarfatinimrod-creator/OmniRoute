"""Listing text for each design (title, tags, description) and the validators that hold it to
Spoonflower's limits (support article "Titles, descriptions and tags", read 2026-12-06) and to
the honesty rules of this project."""

import csv
import io
import os
import re

from . import colourways

HONEST = "Drawn by original code written with an AI coding assistant; no image-generation model."
TITLE_MAX = 75
DESC_MAX = 150
LEAD_MAX = 63
TAGS_MAX = 13
COLOUR_TAGS_MAX = 3
MIN_COVER = 0.05  # a colour word needs its colour on at least 5 % of the print
TITLE_RE = re.compile(r"^[A-Za-z0-9 '\"-]+$")
TAG_RE = re.compile(r"^[a-z0-9 -]{1,20}$")
PRODUCT_WORDS = ("fabric", "wallpaper", "gift wrap", "pillow", "curtain", "tablecloth")
BANNED = (
    "hand drawn",
    "hand-drawn",
    "handmade",
    "hand painted",
    "painted",
    "watercolor",
    "watercolour",
    "exclusive",
    "limited",
    "best seller",
    "bestseller",
    "trending",
    "organic",
    "unique",
    "vintage",
    "in the style of",
    "inspired by",
    "truchet",
)
SMALL_WORDS = ("and",)
CSV_COLUMNS = [
    "file",
    "cid",
    "collection",
    "family",
    "application",
    "generator",
    "width_px",
    "height_px",
    "repeat_in",
    "repeat_type",
    "scale",
    "title",
    "tags",
    "description",
    "week",
    "batch",
]
JSON_EXTRA = ["sha256", "mask_hash", "nearest_adobe", "nearest_other", "attempt", "invert"]
GENERIC_COLOUR_WORDS = sorted({w for fam in colourways.FAMILIES.values() for _, w, _ in fam})


def private_words():
    """Words that must never appear (env SPOONFLOWER_PRIVATE_WORDS, comma separated)."""
    raw = os.environ.get("SPOONFLOWER_PRIVATE_WORDS", "")
    return [w.strip().lower() for w in raw.split(",") if w.strip()]


def has_term(text, term):
    """Whole-word (or whole-phrase) match, case-insensitive."""
    return re.search(r"(?<![a-z0-9])" + re.escape(term.lower()) + r"(?![a-z0-9])", text.lower()) is not None


def title_case(text):
    return " ".join(w if w in SMALL_WORDS else w[:1].upper() + w[1:] for w in text.split())


def ranked(cover):
    """(hex, fraction) pairs, most common first (ties by hex)."""
    return sorted(cover.items(), key=lambda kv: (-kv[1], kv[0]))


def ground_and_ink(cover):
    """The ground is the most common colour of the render; the main ink the next."""
    r = ranked(cover)
    if len(r) < 2:
        raise ValueError("a design needs a ground and an ink")
    return r[0][0], r[1][0]


def make_title(motif, style, family, cover):
    """{Motif} - {Ground} and {Main ink} {Style}. When even the main ink covers under 5 % of
    the print (a speckle of many small inks), the title says Multicolor on {Ground} instead of
    naming an ink that hardly shows. Buyer-facing text uses US spelling: Spoonflower is a US
    marketplace and its buyers search 'multicolor' and 'color'."""
    ground, ink = ground_and_ink(cover)
    ground_name = title_case(colourways.name_of(family, ground))
    if cover[ink] >= MIN_COVER:
        names = "%s and %s %s" % (ground_name, title_case(colourways.name_of(family, ink)), style)
        short = "%s and %s" % (ground_name, title_case(colourways.name_of(family, ink)))
    else:
        names = "Multicolor on %s %s" % (ground_name, style)
        short = "Multicolor on %s" % ground_name
    title = "%s - %s" % (motif, names)
    if len(title) > TITLE_MAX:
        title = "%s - %s" % (motif, short)
    return title


def make_description(motif, repeat_in):
    """{Motif} in flat color. {12 x 12} inch repeat. + the honest line ('inch', not 'in',
    which reads as a preposition)."""
    lead = "%s in flat color. %s inch repeat." % (motif, repeat_in)
    if len(lead) > LEAD_MAX:
        raise ValueError("description lead too long: " + lead)
    return lead + " " + HONEST


def allowed_colour_terms(family, cover):
    """Names and search words of the colours that cover at least MIN_COVER of the print."""
    out = set()
    for name, word, h in colourways.FAMILIES[family]:
        if cover.get(h, 0.0) >= MIN_COVER:
            out.add(name)
            out.add(word)
    return out


def colour_vocabulary(family):
    """Every colour term a check looks for: this family's names and search words, and the
    search words of every family (a stray 'green' on a print with no green is still wrong)."""
    out = set(GENERIC_COLOUR_WORDS)
    for name, word, _ in colourways.FAMILIES[family]:
        out.add(name)
        out.add(word)
    return out


def colour_terms_in(text, family):
    """Colour terms in text; a word inside a longer term found there (the 'blue' of
    'Ink Blue') counts as part of that term, not on its own."""
    found = {t for t in colour_vocabulary(family) if has_term(text, t)}
    return {t for t in found if not any(u != t and has_term(u, t) for u in found)}


def colour_tags(family, cover, title):
    """Search words of colours on at least 5 % of the print, not already in the title, at
    most 3, most common colour first."""
    out = []
    for h, frac in ranked(cover):
        if frac < MIN_COVER:
            continue
        word = colourways.word_of(family, h)
        if has_term(title, word) or word in out:
            continue
        out.append(word)
        if len(out) == COLOUR_TAGS_MAX:
            break
    return out


def make_tags(base_tags, family, cover, title):
    """Base tags (minus any that would name a colour this print does not show on 5 % of it,
    such as 'forest' on a fern print where the forest-green ink is sparse) plus colour tags."""
    allowed = allowed_colour_terms(family, cover)
    keep = [t for t in base_tags if colour_terms_in(t, family) <= allowed]
    tags = keep + [t for t in colour_tags(family, cover, title) if t not in keep]
    return tags[:TAGS_MAX]


# ------------------------------------------------------------------ validators


def title_problems(title):
    out = []
    if len(title) > TITLE_MAX:
        out.append("title over %d characters (%d)" % (TITLE_MAX, len(title)))
    if not TITLE_RE.match(title):
        out.append("title has a character Spoonflower does not allow")
    return out


def tag_problems(tags):
    out = []
    if not 1 <= len(tags) <= TAGS_MAX:
        out.append("%d tags (1-%d allowed)" % (len(tags), TAGS_MAX))
    if len(set(tags)) != len(tags):
        out.append("repeated tag")
    for t in tags:
        if not TAG_RE.match(t):
            out.append("bad tag %r" % t)
        for p in PRODUCT_WORDS:
            if has_term(t, p):
                out.append("product name as tag %r" % t)
    return out


def description_problems(desc):
    out = []
    if len(desc) > DESC_MAX:
        out.append("description over %d characters (%d)" % (DESC_MAX, len(desc)))
    if not desc.endswith(HONEST):
        out.append("description does not end with the honest line")
    return out


def banned_problems(texts, extra=()):
    out = []
    joined = " | ".join(texts).lower()
    for w in list(BANNED) + list(extra):
        if w and w.lower() in joined:
            out.append("banned word %r" % w if w in BANNED else "private word present")
    return out


def colour_word_problems(family, cover, title, tags):
    allowed = allowed_colour_terms(family, cover)
    out = []
    for text in [title] + list(tags):
        for term in sorted(colour_terms_in(text, family) - allowed):
            out.append("colour word %r in %r but that colour covers under 5 %%" % (term, text))
    return out


def row_problems(row, family, cover, extra_banned=()):
    tags = row["tags"] if isinstance(row["tags"], list) else split_tags(row["tags"])
    return (
        title_problems(row["title"])
        + tag_problems(tags)
        + description_problems(row["description"])
        + banned_problems([row["title"], row["description"]] + tags, extra_banned)
        + colour_word_problems(family, cover, row["title"], tags)
    )


# ------------------------------------------------------------------ files


def join_tags(tags):
    return ", ".join(tags)


def split_tags(text):
    return [t.strip() for t in text.split(",") if t.strip()]


def to_csv(rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(CSV_COLUMNS)
    for r in rows:
        w.writerow([join_tags(r[c]) if c == "tags" else r[c] for c in CSV_COLUMNS])
    return buf.getvalue()


def read_csv(text):
    rows = list(csv.DictReader(io.StringIO(text)))
    for r in rows:
        r["tags"] = split_tags(r["tags"])
    return rows
