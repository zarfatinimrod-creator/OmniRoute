"""Drawings made in code and used on covers and title pages: a ladder built from
sudoku cells, a bird silhouette built from Bezier curves, and a letter grid.
Nothing here is traced or taken from any picture.

All functions draw on a reportlab canvas in points. Colours are passed in, so the
same drawing works in CMYK on a cover and in grey inside a book.
"""
from reportlab.pdfbase import pdfmetrics

# which column carries the numbered step on each rung, bottom to top
STEP_COLUMNS = [0, 1, 2, 1, 0, 1, 2]
# digits shown in the other cells of the ladder: (row, column) -> digit
LADDER_DIGITS = {
    (0, 1): 6, (0, 2): 7, (1, 0): 9, (2, 0): 4, (2, 1): 8, (3, 2): 1, (4, 1): 7, (4, 2): 2,
}
# With the step digits 1-5 no digit repeats in a row, a column or a 3 x 3 box.


def ladder(c, x, y, cell, rows, line, fill, digit_on_fill, digit, font, tilt=0.0,
           rail=None, numbers=True):
    """A ladder three sudoku cells wide and `rows` cells high. (x, y) is the foot
    of the left rail; `tilt` leans it, in degrees, anticlockwise."""
    rail = rail or cell * 0.13
    thin = max(0.75, cell * 0.02)
    width = 3 * cell
    height = rows * cell
    over = cell * 0.55
    c.saveState()
    c.translate(x, y)
    c.rotate(tilt)
    # step cells
    for row in range(rows):
        col = STEP_COLUMNS[row % len(STEP_COLUMNS)]
        c.setFillColor(fill)
        c.rect(col * cell, row * cell, cell, cell, stroke=0, fill=1)
    # thin cell borders
    c.setStrokeColor(line)
    c.setLineWidth(thin)
    for col in (1, 2):
        c.line(col * cell, 0, col * cell, height)
    # rungs
    c.setLineWidth(rail * 0.8)
    c.setLineCap(0)
    for row in range(rows + 1):
        c.line(0, row * cell, width, row * cell)
    # rails
    c.setLineWidth(rail)
    c.setLineCap(1)
    c.line(0, -over, 0, height + over)
    c.line(width, -over, width, height + over)
    # digits
    size = cell * 0.62
    drop = size * 0.35
    for row in range(rows):
        col = STEP_COLUMNS[row % len(STEP_COLUMNS)]
        if numbers:
            c.setFillColor(digit_on_fill)
            c.setFont(font, size)
            c.drawCentredString((col + 0.5) * cell, (row + 0.5) * cell - drop, str(row + 1))
    c.setFillColor(digit)
    c.setFont(font, size)
    for (row, col), value in LADDER_DIGITS.items():
        if row < rows and col != STEP_COLUMNS[row % len(STEP_COLUMNS)]:
            c.drawCentredString((col + 0.5) * cell, (row + 0.5) * cell - drop, str(value))
    c.restoreState()


def bird(c, x, y, size, angle, colour, halo=None, halo_width=0.0):
    """A swallow seen from above, flying towards `angle` (degrees). `size` is half
    the body length. Eleven Bezier curves, mirror-symmetric. `halo` draws a rim in
    the background colour so the bird stands clear of what lies under it."""
    c.saveState()
    c.translate(x, y)
    c.rotate(angle)
    c.scale(size, size)
    upper = [
        ((0.86, 0.17), (0.60, 0.20), (0.38, 0.21)),     # crown and back, to the wing root
        ((0.30, 0.62), (0.02, 1.02), (-0.62, 1.30)),    # leading edge out to the wing tip
        ((-0.36, 0.86), (-0.24, 0.50), (-0.22, 0.19)),  # trailing edge back to the body
        ((-0.52, 0.15), (-0.82, 0.20), (-1.20, 0.40)),  # flank out to the tail tip
        ((-0.98, 0.17), (-0.92, 0.06), (-0.86, 0.0)),   # into the fork of the tail
    ]
    path = c.beginPath()
    path.moveTo(1.0, 0.0)
    for a, b, d in upper:
        path.curveTo(a[0], a[1], b[0], b[1], d[0], d[1])
    # the lower half is the mirror image, walked backwards
    points = [(1.0, 0.0)] + [p for curve in upper for p in curve]
    mirrored = [(px, -py) for px, py in reversed(points)]
    for k in range(1, len(mirrored), 3):
        a, b, d = mirrored[k], mirrored[k + 1], mirrored[k + 2]
        path.curveTo(a[0], a[1], b[0], b[1], d[0], d[1])
    path.close()
    if halo is not None and halo_width:
        c.setStrokeColor(halo)
        c.setLineWidth(2.0 * halo_width / size)
        c.setLineJoin(1)
        c.drawPath(path, stroke=1, fill=0)
    c.setFillColor(colour)
    c.drawPath(path, stroke=0, fill=1)
    c.restoreState()


def flock(c, birds, colour):
    """birds: list of (x, y, size, angle)."""
    for x, y, size, angle in birds:
        bird(c, x, y, size, angle, colour)


def capsule(c, x0, y0, x1, y1, radius, colour, width=1.0, fill=None):
    """A rounded outline round the straight run of cells from (x0, y0) to (x1, y1)
    (cell centres)."""
    import math

    length = math.hypot(x1 - x0, y1 - y0)
    angle = math.degrees(math.atan2(y1 - y0, x1 - x0))
    c.saveState()
    c.translate(x0, y0)
    c.rotate(angle)
    c.setLineWidth(width)
    c.setStrokeColor(colour)
    if fill is not None:
        c.setFillColor(fill)
    c.roundRect(-radius, -radius, length + 2 * radius, 2 * radius, radius,
                stroke=1 if width else 0, fill=1 if fill is not None else 0)
    c.restoreState()


def letter_grid(c, x, top, cell, rows, font, size, colour, only=None):
    """Letters of `rows` (strings) in a square lattice whose top-left corner is
    (x, top). `only(row, column)` picks which letters to draw."""
    c.setFillColor(colour)
    c.setFont(font, size)
    drop = size * 0.345
    for r, row in enumerate(rows):
        for k, ch in enumerate(row):
            if only is None or only(r, k):
                c.drawCentredString(x + (k + 0.5) * cell, top - (r + 0.5) * cell - drop, ch)


def fit_size(text, font, width, start, floor=6.0):
    """Largest font size not above `start` at which `text` fits in `width`."""
    size = start
    while size > floor and pdfmetrics.stringWidth(text, font, size) > width:
        size -= 0.25
    return size
