"""The KDP print rules the Actors need on top of puzzlebooks.kdp: every paperback
trim with its page limits per paper, the spine per page for each paper, the
hardcover papers offered here, and the interior margins.

Read from kdp.amazon.com on 2026-12-06 and re-read before this code was written:
- trims, page limits, margins, bleed: kdp.amazon.com/en_US/help/topic/GVBQ3CMEQW3W2VL6
- spine per page, cover formula:      kdp.amazon.com/en_US/help/topic/G201953020
The arithmetic that already exists (cover size, gutter, hardcover geometry, printing
cost, royalty, lowest list price) is imported from puzzlebooks.kdp, not repeated.
"""
import re

from puzzlebooks import kdp

RULES_READ_ON = "2026-12-06"

PAPERBACK, HARDCOVER = kdp.PAPERBACK, kdp.HARDCOVER
BINDINGS = (PAPERBACK, HARDCOVER)
PAPERS = ("white", "cream", "standard-color", "premium-color")
BLACK_INK_PAPERS = ("white", "cream")
HARDCOVER_PAPERS = ("white", "cream")  # KDP also prints premium colour hardcovers; not in v1

# inches of spine per page (G201953020); white is the number puzzlebooks.kdp uses
SPINE_PER_PAGE = {
    "white": kdp.SPINE_IN_PER_PAGE,
    "cream": 0.0025,
    "standard-color": 0.002252,
    "premium-color": 0.002347,
}

# paperback trim (width, height) in inches: maximum page count on white, cream,
# standard colour and premium colour paper; None = KDP does not offer that paper
PAPERBACK_TRIMS = {
    (5.0, 8.0): (828, 776, 600, 828),
    (5.06, 7.81): (828, 776, 600, 828),
    (5.25, 8.0): (828, 776, 600, 828),
    (5.5, 8.5): (828, 776, 600, 828),
    (6.0, 9.0): (828, 776, 600, 828),
    (6.14, 9.21): (828, 776, 600, 828),
    (6.69, 9.61): (828, 776, 600, 828),
    (7.0, 10.0): (828, 776, 600, 828),
    (7.44, 9.69): (828, 776, 600, 828),
    (7.5, 9.25): (828, 776, 600, 828),
    (8.0, 10.0): (828, 776, 600, 828),
    (8.25, 6.0): (800, 750, 600, 800),
    (8.25, 8.25): (800, 750, 600, 800),
    (8.5, 8.5): (590, 550, 600, 590),
    (8.5, 11.0): (590, 550, 600, 590),
    (8.27, 11.69): (780, 730, None, 590),
}
PAPERBACK_MIN_PAGES = {"white": 24, "cream": 24, "standard-color": 72, "premium-color": 24}
HARDCOVER_TRIMS = tuple(kdp.HC_TRIMS)

OUTSIDE_MARGIN_IN = 0.25        # no bleed
OUTSIDE_MARGIN_BLEED_IN = 0.375  # with bleed
INTERIOR_BLEED_IN = (0.125, 0.25)  # added to the trim width and height of a bleed page

_TRIM_RE = re.compile(r'^\s*(\d+(?:\.\d+)?)\s*(?:in|")?\s*[xX×]\s*(\d+(?:\.\d+)?)\s*(?:in|")?\s*$')


def trim_name(width_in, height_in):
    """6.0, 9.0 -> "6x9"; 8.5, 11.0 -> "8.5x11"."""
    return "%gx%g" % (width_in, height_in)


def trim_names(binding):
    trims = PAPERBACK_TRIMS if binding == PAPERBACK else HARDCOVER_TRIMS
    return [trim_name(w, h) for w, h in trims]


def parse_trim(text, binding=PAPERBACK):
    """"6x9", "6 x 9 in", "8.5x11" -> (6.0, 9.0) ... Raises ValueError for a trim KDP
    does not print in that binding."""
    match = _TRIM_RE.match(str(text))
    if not match:
        raise ValueError("trim %r is not written like 6x9" % (text,))
    size = (float(match.group(1)), float(match.group(2)))
    allowed = PAPERBACK_TRIMS if binding == PAPERBACK else HARDCOVER_TRIMS
    if size not in allowed:
        raise ValueError("%s is not a KDP %s trim; allowed: %s" % (
            trim_name(*size), binding, ", ".join(trim_names(binding))))
    return size


def page_range(binding, width_in, height_in, paper):
    """(minimum, maximum) page count KDP accepts; raises ValueError when the paper is
    not offered for this binding and trim."""
    if binding == HARDCOVER:
        if paper not in HARDCOVER_PAPERS:
            raise ValueError("hardcover paper must be white or cream here, got %r" % (paper,))
        return kdp.HC_MIN_PAGES, kdp.HC_MAX_PAGES
    if paper not in PAPERS:
        raise ValueError("unknown paper %r; use one of %s" % (paper, ", ".join(PAPERS)))
    maximum = PAPERBACK_TRIMS[(width_in, height_in)][PAPERS.index(paper)]
    if maximum is None:
        raise ValueError("KDP offers no %s paper for %s paperbacks" % (
            paper, trim_name(width_in, height_in)))
    return PAPERBACK_MIN_PAGES[paper], maximum


def pages_used(binding, width_in, height_in, paper, pages):
    """The page count KDP will print: odd counts go up to the next even number.
    Returns (pages used, notes). Raises ValueError outside KDP's range."""
    if isinstance(pages, bool) or not isinstance(pages, int):
        raise ValueError("pages must be a whole number, got %r" % (pages,))
    notes = []
    used = pages + (pages % 2)
    if used != pages:
        notes.append("%d pages rounded up to %d: KDP prints an even page count" % (pages, used))
    low, high = page_range(binding, width_in, height_in, paper)
    if not low <= used <= high:
        raise ValueError("%d pages is outside KDP's %d-%d for a %s %s on %s paper" % (
            used, low, high, trim_name(width_in, height_in), binding, paper))
    return used, notes


def spine_width(binding, pages, paper):
    """Spine in inches: paper only for a paperback, paper plus board for a hardcover."""
    if binding == HARDCOVER:
        return kdp.hc_spine_width(pages, paper)
    return pages * SPINE_PER_PAGE[paper]


def paperback_cover_size(width_in, height_in, pages, paper):
    """Bleed + back + spine + front + bleed wide, bleed + trim + bleed tall (G201953020).
    White paper is exactly puzzlebooks.kdp.cover_size."""
    if paper == "white":
        return kdp.cover_size(width_in, height_in, pages)
    no_spine_w, height = kdp.cover_size(width_in, height_in, 0)
    return no_spine_w + spine_width(PAPERBACK, pages, paper), height


def inside_margin(pages):
    """KDP's minimum inside (gutter) margin for the page count."""
    return kdp.min_gutter(pages)
