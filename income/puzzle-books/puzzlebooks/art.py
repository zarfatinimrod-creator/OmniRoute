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


# Book 2: digits in the other cells of rungs 6 to 10 (rows 5 to 9), none repeated in a row
LADDER2_DIGITS = {
    (5, 0): 2, (5, 2): 8, (6, 0): 1, (6, 1): 5, (7, 1): 3, (7, 2): 4, (8, 0): 6, (9, 1): 7,
}


def ladder(c, x, y, cell, rows, line, fill, digit_on_fill, digit, font, tilt=0.0,
           rail=None, numbers=True, faint=0, faint_colour=None, digits=True):
    """A ladder three sudoku cells wide and `rows` cells high. (x, y) is the foot
    of the left rail; `tilt` leans it, in degrees, anticlockwise. With `faint`,
    the lowest `faint` rungs are drawn as outlines in `faint_colour` (the rungs
    climbed in an earlier book) and the others as usual. `numbers` draws the rung
    numbers on the filled cells, `digits` the other cells' digits."""
    if faint:
        return _ladder_upper(c, x, y, cell, rows, line, fill, digit_on_fill, digit, font, tilt,
                             rail or cell * 0.13, faint, faint_colour)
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
    for (row, col), value in LADDER_DIGITS.items() if digits else ():
        if row < rows and col != STEP_COLUMNS[row % len(STEP_COLUMNS)]:
            c.drawCentredString((col + 0.5) * cell, (row + 0.5) * cell - drop, str(value))
    c.restoreState()


def _ladder_upper(c, x, y, cell, rows, line, fill, digit_on_fill, digit, font, tilt, rail, faint,
                  faint_colour):
    thin = max(0.75, cell * 0.02)
    width, height, over = 3 * cell, rows * cell, cell * 0.55
    split = faint * cell
    c.saveState()
    c.translate(x, y)
    c.rotate(tilt)
    for row in range(faint, rows):
        col = STEP_COLUMNS[row % len(STEP_COLUMNS)]
        c.setFillColor(fill)
        c.rect(col * cell, row * cell, cell, cell, stroke=0, fill=1)
    c.setLineWidth(thin)
    for colour, y0, y1 in ((faint_colour, 0, split), (line, split, height)):
        c.setStrokeColor(colour)
        for col in (1, 2):
            c.line(col * cell, y0, col * cell, y1)
    c.setLineWidth(rail * 0.8)
    c.setLineCap(0)
    for row in range(rows + 1):
        c.setStrokeColor(faint_colour if row < faint else line)
        c.line(0, row * cell, width, row * cell)
    c.setLineWidth(rail)
    c.setLineCap(1)
    for colour, y0, y1 in ((faint_colour, -over, split), (line, split, height + over)):
        c.setStrokeColor(colour)
        c.line(0, y0, 0, y1)
        c.line(width, y0, width, y1)
    for row in range(rows):
        col = STEP_COLUMNS[row % len(STEP_COLUMNS)]
        label = str(row + 1)
        size = cell * (0.62 if len(label) == 1 else 0.50)
        c.setFillColor(faint_colour if row < faint else digit_on_fill)
        c.setFont(font, size)
        c.drawCentredString((col + 0.5) * cell, (row + 0.5) * cell - size * 0.35, label)
    size = cell * 0.62
    c.setFillColor(digit)
    c.setFont(font, size)
    for (row, col), value in LADDER2_DIGITS.items():
        if faint <= row < rows and col != STEP_COLUMNS[row % len(STEP_COLUMNS)]:
            c.drawCentredString((col + 0.5) * cell, (row + 0.5) * cell - size * 0.35, str(value))
    c.restoreState()


def ladder_box(x, y, cell, rows, tilt=0.0, rail=None):
    """The upright rectangle (x0, y0, x1, y1) round the ladder that ladder() draws
    with the same arguments, rails and their round ends included."""
    rail = rail or cell * 0.13
    over = cell * 0.55 + rail / 2.0
    corners = [(-rail / 2.0, -over), (3 * cell + rail / 2.0, -over),
               (-rail / 2.0, rows * cell + over), (3 * cell + rail / 2.0, rows * cell + over)]
    turn = math.radians(tilt)
    cos, sin = math.cos(turn), math.sin(turn)
    xs = [x + px * cos - py * sin for px, py in corners]
    ys = [y + px * sin + py * cos for px, py in corners]
    return (min(xs), min(ys), max(xs), max(ys))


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


def clue_text_width(clue, font, size):
    numbers = clue or [0]
    return (sum(pdfmetrics.stringWidth(str(n), font, size) for n in numbers)
            + 0.4 * size * (len(numbers) - 1))


def nonogram(c, x, top, cell, row_clues, col_clues, font, size, ink, shade=None, rows=None,
             solved_rows=(), dot=None, thin=0.75, thick=1.6):
    """A nonogram on a canvas: clues above and to the left of a grid whose top-left
    corner is (x, top), grid lines every square and heavier every fifth. With `rows`
    (the picture) the rows listed in `solved_rows` are filled in: shaded squares in
    `shade`, empty squares marked with a small dot in `dot`. Returns the bounding
    box (x0, y0, x1, y1) of everything drawn."""
    n_cols, n_rows = len(col_clues), len(row_clues)
    pitch = size * 1.12
    c.setFillColor(ink)
    c.setFont(font, size)
    for k, clue in enumerate(col_clues):
        for j, value in enumerate(reversed(clue or [0])):
            c.drawCentredString(x + (k + 0.5) * cell, top + size * 0.45 + j * pitch, str(value))
    widest = 0.0
    for r, clue in enumerate(row_clues):
        text = "  ".join(str(v) for v in (clue or [0]))
        w = clue_text_width(clue, font, size)
        widest = max(widest, w)
        cx = x - size * 0.45
        for value in reversed(clue or [0]):
            vw = pdfmetrics.stringWidth(str(value), font, size)
            c.drawString(cx - vw, top - (r + 0.5) * cell - size * 0.35, str(value))
            cx -= vw + 0.4 * size
    if rows is not None:
        for r in solved_rows:
            for k, ch in enumerate(rows[r]):
                if ch == "#":
                    c.setFillColor(shade)
                    c.rect(x + k * cell, top - (r + 1) * cell, cell, cell, stroke=0, fill=1)
                elif dot is not None:
                    c.setFillColor(dot)
                    c.circle(x + (k + 0.5) * cell, top - (r + 0.5) * cell, cell * 0.09, stroke=0, fill=1)
    c.setStrokeColor(ink)
    for k in range(n_cols + 1):
        c.setLineWidth(thick if k % 5 == 0 or k == n_cols else thin)
        c.line(x + k * cell, top, x + k * cell, top - n_rows * cell)
    for k in range(n_rows + 1):
        c.setLineWidth(thick if k % 5 == 0 or k == n_rows else thin)
        c.line(x, top - k * cell, x + n_cols * cell, top - k * cell)
    deepest = max(len(cl) or 1 for cl in col_clues)
    return (x - size * 0.45 - widest, top - n_rows * cell, x + n_cols * cell,
            top + size * 0.45 + (deepest - 1) * pitch + size * 0.75)
