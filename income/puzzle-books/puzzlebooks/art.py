"""Drawings made in code and used on covers and title pages: a ladder built from
sudoku cells, a bird silhouette built from Bezier curves (and the rule that keeps
a flock of them off the words of a cover), and a letter grid.
Nothing here is traced or taken from any picture.

All functions draw on a reportlab canvas in points. Colours are passed in, so the
same drawing works in CMYK on a cover and in grey inside a book.
"""
import math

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


# The upper half of the swallow, beak at (1, 0), seen from above and flying to the
# right, in units of half the body length: five Bezier curves as (control,
# control, end). The lower half is the mirror image.
SWALLOW = [
    ((0.86, 0.17), (0.60, 0.20), (0.38, 0.21)),     # crown and back, to the wing root
    ((0.30, 0.62), (0.02, 1.02), (-0.62, 1.30)),    # leading edge out to the wing tip
    ((-0.36, 0.86), (-0.24, 0.50), (-0.22, 0.19)),  # trailing edge back to the body
    ((-0.52, 0.15), (-0.82, 0.20), (-1.20, 0.40)),  # flank out to the tail tip
    ((-0.98, 0.17), (-0.92, 0.06), (-0.86, 0.0)),   # into the fork of the tail
]
BEAK = (1.0, 0.0)
# how much of its wished size a bird keeps when there is no room for more
FLOCK_SCALES = (1.0, 0.85, 0.7, 0.55)


def swallow_curves():
    """The whole outline, starting and ending at the beak: ten Bezier curves."""
    points = [BEAK] + [p for curve in SWALLOW for p in curve]
    # the lower half is the mirror image, walked backwards
    mirrored = [(px, -py) for px, py in reversed(points)]
    return SWALLOW + [tuple(mirrored[k:k + 3]) for k in range(1, len(mirrored), 3)]


def bird(c, x, y, size, angle, colour, halo=None, halo_width=0.0):
    """A swallow seen from above, flying towards `angle` (degrees). `size` is half
    the body length. Ten Bezier curves, mirror-symmetric. `halo` draws a rim in
    the background colour so the bird stands clear of what lies under it."""
    c.saveState()
    c.translate(x, y)
    c.rotate(angle)
    c.scale(size, size)
    path = c.beginPath()
    path.moveTo(*BEAK)
    for a, b, d in swallow_curves():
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


def bird_box(x, y, size, angle, margin=0.0):
    """The upright rectangle (x0, y0, x1, y1) round the swallow that bird() draws
    with the same arguments, `margin` wider on every side."""
    turn = math.radians(angle)
    cos, sin = math.cos(turn), math.sin(turn)
    xs, ys = [], []
    start = BEAK
    for a, b, d in swallow_curves():
        for k in range(1, 13):  # twelve points along each curve
            t = k / 12.0
            u = 1.0 - t
            w = (u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t)
            px = w[0] * start[0] + w[1] * a[0] + w[2] * b[0] + w[3] * d[0]
            py = w[0] * start[1] + w[1] * a[1] + w[2] * b[1] + w[3] * d[1]
            xs.append(px * cos - py * sin)
            ys.append(px * sin + py * cos)
        start = d
    return (x + size * min(xs) - margin, y + size * min(ys) - margin,
            x + size * max(xs) + margin, y + size * max(ys) + margin)


def boxes_touch(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def place_flock(flock, limits, blocked, margin=0.0, reach=None, step=3.0):
    """Where the swallows of `flock` can be drawn without covering anything that
    must stay readable. Each entry of `flock` is a wish: (x, y, size, angle).

    A bird's box (bird_box, `margin` wider all round) must lie inside the rectangle
    `limits` and may touch neither a rectangle in `blocked` nor another bird. A
    bird goes to the free spot nearest to its wish, at most `reach` away. If there
    is none, it is drawn smaller; if even the smallest size finds no spot anywhere,
    it is left out. The biggest birds choose first. Returns the birds that found a
    place, as (x, y, size, angle), in the order of the wishes."""
    far = math.hypot(limits[2] - limits[0], limits[3] - limits[1])

    def offsets(radius):
        n = int(radius // step)
        spots = [(i * step, j * step) for i in range(-n, n + 1) for j in range(-n, n + 1)
                 if (i * i + j * j) * step * step <= radius * radius]
        # nearest first; ties in a fixed order, so the same wishes give the same flock
        spots.sort(key=lambda s: (s[0] * s[0] + s[1] * s[1], abs(s[1]), s[1], s[0]))
        return spots

    near = offsets(min(reach, far) if reach else far)
    taken = list(blocked)
    found = {}

    def settle(index, scale, spots):
        x, y, size, angle = flock[index]
        size *= scale
        unit = bird_box(0.0, 0.0, size, angle, margin)
        for dx, dy in spots:
            box = (x + dx + unit[0], y + dy + unit[1], x + dx + unit[2], y + dy + unit[3])
            if (box[0] >= limits[0] and box[1] >= limits[1] and box[2] <= limits[2]
                    and box[3] <= limits[3] and not any(boxes_touch(box, b) for b in taken)):
                found[index] = (x + dx, y + dy, size, angle)
                taken.append(box)
                return True
        return False

    for index in sorted(range(len(flock)), key=lambda k: -flock[k][2]):
        if any(settle(index, scale, near) for scale in FLOCK_SCALES):
            continue
        if reach and reach < far:
            settle(index, FLOCK_SCALES[-1], offsets(far))
    return [found[k] for k in range(len(flock)) if k in found]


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
