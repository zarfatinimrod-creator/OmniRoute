"""Page geometry and text helpers for the 8.5 x 11 in interior (no bleed).

Everything inside a page is drawn in local coordinates: (0, 0) is the bottom-left
corner of the safe area, which is mirrored on odd (right-hand) and even pages.
"""
from reportlab.pdfbase.pdfmetrics import stringWidth

INCH = 72.0
PAGE_W, PAGE_H = 8.5 * INCH, 11 * INCH
INSIDE, OUTSIDE, TOP, BOTTOM = 0.625 * INCH, 0.5 * INCH, 0.5 * INCH, 0.55 * INCH
SAFE_W = PAGE_W - INSIDE - OUTSIDE        # 531
SAFE_H = PAGE_H - TOP - BOTTOM            # 716.4

TITLE_SIZE, TEXT_SIZE, SMALL_SIZE = 28.0, 18.0, 14.0
STRIP_H = 56.0
STRIP_GAP = 8.0
PIC = 54.0       # start and finish pictures of a maze
PIC_GAP = 6.0

REGULAR, BOLD = "Andika", "Andika-Bold"


def safe_x0(number):
    """Left edge of the safe area on page `number` (1 = first right-hand page)."""
    return INSIDE if number % 2 == 1 else OUTSIDE


def safe_rect(number):
    x0 = safe_x0(number)
    return x0, BOTTOM, x0 + SAFE_W, BOTTOM + SAFE_H


def width(text, size, font=REGULAR):
    try:
        return stringWidth(text, font, size)
    except KeyError:                 # fonts not registered (some tests): close enough
        return stringWidth(text, "Helvetica-Bold" if font == BOLD else "Helvetica", size)


def wrap(text, size, max_width, font=REGULAR):
    """Greedy word wrap; returns the lines."""
    lines, current = [], ""
    for word in text.split():
        trial = word if not current else current + " " + word
        if width(trial, size, font) <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def header_bottom(instruction, max_width=SAFE_W):
    """Local y where the header (title + instruction lines) ends."""
    lines = wrap(instruction, TEXT_SIZE, max_width) if instruction else []
    return SAFE_H - 36 - 23 * len(lines) - 10


def content_box(instruction, strip=True):
    """(x0, y0, x1, y1) free for the activity, between header and strip."""
    y0 = (STRIP_H + STRIP_GAP + 4) if strip else 4
    return (0.0, y0, SAFE_W, header_bottom(instruction))
