"""Nonograms: clues, two line rules, a solver that works one line at a time, a
grader, an independent solution counter and a fingerprint for the duplicate check.

A picture is a list of strings, '#' for a shaded square and '.' for an empty one.
A grid being solved holds UNKNOWN, EMPTY or FILLED in every square. A line is one
row or one column; its clue is the list of the lengths of its runs of shaded
squares ("blocks"), in order.

Three line rules, from the easiest, as the book teaches them:

- Rule B (basic, "counting from the ends"): place the blocks as far left and as
  far right as they go, respecting the line ends and the squares already crossed
  off, but not the shaded squares. Overlaps are shaded and squares no block can
  reach are empty, exactly as in rule S below. And a line whose shaded squares
  already add up to its clue is finished: the rest is empty.
- Rule S (simple): take the leftmost and the rightmost placement of the blocks
  that agree with every square already known. A square covered by block i in
  both is shaded. A square after the end of block i in the rightmost placement
  and before the start of block i+1 in the leftmost placement (or before block 1,
  or after the last block) is empty.
- Rule F (full): over all placements of the blocks that agree with the known
  squares, a square shaded in every one is shaded and a square empty in every one
  is empty. Dynamic programming, no enumeration.

Rule B can only decide less than rule S, and rule S less than rule F. All three
only mark squares that are the same in every solution of the line, so a grid the
solver finishes has exactly one solution.

Why three rules: rule S already uses every shaded square it knows, and on the
pictures drawn for the book it nearly always finishes the grid on its own, so
"S stalls, F finishes" picks out almost nothing. The book's levels therefore ask
whether rule B alone finishes a grid (levels 1, 2 and 4) or rules S and F are
needed as well (levels 3 and 5). count_solutions() proves it
a second way: it shares no code with the rules (its own line test, its own
propagation by trying both values of a square, and backtracking).
"""
import hashlib
from functools import lru_cache

UNKNOWN, EMPTY, FILLED = -1, 0, 1


class Contradiction(Exception):
    pass


# ------------------------------------------------------------------ pictures and clues


def parse(rows):
    """'#'/'.' strings -> list of lists of 0/1. Raises on any other character or a
    ragged picture."""
    grid = []
    for row in rows:
        if set(row) - set("#."):
            raise ValueError("a picture row may hold only '#' and '.': %r" % row)
        grid.append([1 if ch == "#" else 0 for ch in row])
    if not grid or len({len(r) for r in grid}) != 1:
        raise ValueError("a picture must be a non-empty rectangle")
    return grid


def to_rows(grid):
    return ["".join("#" if v == FILLED else "." for v in row) for row in grid]


def line_clue(cells):
    """Block lengths of one line of 0/1 (or FILLED/EMPTY) values."""
    out, run = [], 0
    for v in cells:
        if v == FILLED:
            run += 1
        elif run:
            out.append(run)
            run = 0
    if run:
        out.append(run)
    return out


def clues(grid):
    """(row clues, column clues) of a 0/1 grid."""
    rows = [line_clue(row) for row in grid]
    cols = [line_clue([row[c] for row in grid]) for c in range(len(grid[0]))]
    return rows, cols


# ------------------------------------------------------------------ the line rules


def _tables(clue, line):
    """Feasibility tables over the line with one empty square added at the end, so
    that every block is followed by a gap. bwd[i][j]: blocks i.. fit in squares j..
    agreeing with the known squares."""
    cells = list(line) + [EMPTY]
    n, k = len(cells), len(clue)
    bwd = [[False] * (n + 2) for _ in range(k + 1)]
    bwd[k][n] = True
    for j in range(n - 1, -1, -1):
        bwd[k][j] = cells[j] != FILLED and bwd[k][j + 1]
    for i in range(k - 1, -1, -1):
        length = clue[i]
        for j in range(n - 1, -1, -1):
            ok = cells[j] != FILLED and bwd[i][j + 1]
            end = j + length
            if not ok and end < n and EMPTY not in cells[j:end] and cells[end] != FILLED:
                ok = bwd[i + 1][end + 1]
            bwd[i][j] = ok
    return cells, bwd


def _fits(cells, start, length):
    end = start + length
    return end < len(cells) and EMPTY not in cells[start:end] and cells[end] != FILLED


def leftmost(clue, line):
    """Start of every block in the leftmost placement that agrees with the known
    squares, or None if there is no such placement."""
    cells, bwd = _tables(clue, line)
    if not bwd[0][0]:
        return None
    starts, pos = [], 0
    for i, length in enumerate(clue):
        s = pos
        while True:
            if _fits(cells, s, length) and bwd[i + 1][s + length + 1]:
                break
            if cells[s] == FILLED:  # a shaded square may not be left behind
                return None
            s += 1
        starts.append(s)
        pos = s + length + 1
    return starts


def rightmost(clue, line):
    flipped = leftmost(list(reversed(clue)), list(reversed(line)))
    if flipped is None:
        return None
    n = len(line)
    return [n - s - length for s, length in zip(reversed(flipped), clue)]


def rule_b(clue, line):
    """The basic rule. Returns the line with the squares it decides, or raises
    Contradiction."""
    shaded = sum(1 for v in line if v == FILLED)
    if shaded > sum(clue):
        raise Contradiction("more shaded squares than the clue allows")
    if shaded == sum(clue):
        out = [FILLED if v == FILLED else EMPTY for v in line]
        if line_clue(out) != list(clue):
            raise Contradiction("the shaded squares do not match the clue")
        return out
    blind = rule_s(clue, [EMPTY if v == EMPTY else UNKNOWN for v in line])
    out = [b if v == UNKNOWN else v for b, v in zip(blind, line)]
    for old, new in zip(line, blind):
        if old != UNKNOWN and new != UNKNOWN and old != new:
            raise Contradiction("the basic rule disagrees with a known square")
    return out


def rule_s(clue, line):
    """The simple rule. Returns the line with the squares it decides, or raises
    Contradiction if no placement agrees with the known squares."""
    out = list(line)
    n = len(line)
    if not clue:
        if FILLED in line:
            raise Contradiction("a shaded square in a line with no blocks")
        return [EMPTY] * n
    left, right = leftmost(clue, line), rightmost(clue, line)
    if left is None or right is None:
        raise Contradiction("no placement agrees with the line")
    for i, length in enumerate(clue):
        for c in range(right[i], left[i] + length):
            out[c] = FILLED
    gaps = [(0, left[0])]
    for i in range(len(clue) - 1):
        gaps.append((right[i] + clue[i], left[i + 1]))
    gaps.append((right[-1] + clue[-1], n))
    for a, b in gaps:
        for c in range(a, b):
            out[c] = EMPTY
    for old, new in zip(line, out):
        if old != UNKNOWN and old != new:
            raise Contradiction("the simple rule disagrees with a known square")
    return out


def rule_f(clue, line):
    """The full rule: squares that are the same in every placement agreeing with
    the known squares. Raises Contradiction if there is no such placement."""
    cells, bwd = _tables(clue, line)
    n, k = len(cells), len(clue)
    if not bwd[0][0]:
        raise Contradiction("no placement agrees with the line")
    fwd = [[False] * (n + 2) for _ in range(k + 1)]
    fwd[0][0] = True
    can_fill = [False] * n
    can_empty = [False] * n
    for j in range(n):
        for i in range(k + 1):
            if not fwd[i][j]:
                continue
            if cells[j] != FILLED:
                fwd[i][j + 1] = True
                if bwd[i][j + 1]:
                    can_empty[j] = True
            if i < k and _fits(cells, j, clue[i]):
                end = j + clue[i]
                fwd[i + 1][end + 1] = True
                if bwd[i + 1][end + 1]:
                    for c in range(j, end):
                        can_fill[c] = True
                    can_empty[end] = True
    out = []
    for j in range(len(line)):
        if can_fill[j] and can_empty[j]:
            out.append(line[j])
        elif can_fill[j]:
            out.append(FILLED)
        elif can_empty[j]:
            out.append(EMPTY)
        else:
            raise Contradiction("a square can be neither shaded nor empty")
    return out


# ------------------------------------------------------------------ the solver


def _line(grid, kind, n):
    return list(grid[n]) if kind == "row" else [row[n] for row in grid]


def _put(grid, kind, n, values):
    if kind == "row":
        grid[n] = list(values)
    else:
        for r, v in enumerate(values):
            grid[r][n] = v


RULES = {"B": None, "S": None, "F": None}  # filled in below, easiest first
ORDER = ("B", "S", "F")


def first_sweep(row_clues, col_clues):
    """Rule B applied to every line of the empty grid on its own. Returns
    (kind, number from 1, squares shaded, squares decided) for each line, in
    reading order."""
    out = []
    width, height = len(col_clues), len(row_clues)
    for kind, lines, size in (("row", row_clues, width), ("column", col_clues, height)):
        for n, clue in enumerate(lines):
            line = rule_b(clue, [UNKNOWN] * size)
            out.append((kind, n + 1, line.count(FILLED), sum(1 for v in line if v != UNKNOWN)))
    return out


def solve(row_clues, col_clues, rules=ORDER, record=False):
    """Solve one line at a time. Rule B runs on every line whose squares changed,
    until nothing changes. Only then does the next rule run (S, then F), on the
    first line (rows first) where it decides something, and rule B takes over
    again.

    Returns (grid, steps, counts). The puzzle is finished when no square is UNKNOWN.
    With record=True every step keeps the line before and after."""
    height, width = len(row_clues), len(col_clues)
    grid = [[UNKNOWN] * width for _ in range(height)]
    clue_of = {("row", n): c for n, c in enumerate(row_clues)}
    clue_of.update({("column", n): c for n, c in enumerate(col_clues)})
    order = [("row", n) for n in range(height)] + [("column", n) for n in range(width)]
    steps = []
    counts = {"B": 0, "S": 0, "F": 0, "visits": 0}

    def apply(key, rule):
        kind, n = key
        before = _line(grid, kind, n)
        after = RULES[rule](clue_of[key], before)
        new = [i for i, (a, b) in enumerate(zip(before, after)) if a != b]
        counts["visits"] += 1
        if not new:
            return []
        _put(grid, kind, n, after)
        counts[rule] += 1
        step = {"line": (kind, n + 1), "rule": rule, "new": new}
        if record:
            step["before"], step["after"] = before, after
            step["clue"] = list(clue_of[key])
        steps.append(step)
        return new

    def crossing(key, cells):
        return [("column", i) if key[0] == "row" else ("row", i) for i in cells]

    dirty = list(order)
    while True:
        while dirty:
            key = dirty.pop(0)
            new = apply(key, rules[0])
            # a changed line goes back in the queue too: once rule B has shaded squares,
            # the line's shaded squares may add up to its clue and finish it
            for other in crossing(key, new) + ([key] if new else []):
                if other not in dirty:
                    dirty.append(other)
        if finished(grid):
            break
        for rule in rules[1:]:
            for key in order:
                if UNKNOWN in _line(grid, *key):
                    new = apply(key, rule)
                    if new:
                        dirty = crossing(key, new) + [key]
                        break
            if dirty:
                break
        if not dirty:
            break
    return grid, steps, counts


def finished(grid):
    return not any(UNKNOWN in row for row in grid)


RULES.update({"B": rule_b, "S": rule_s, "F": rule_f})
LEVELS = {(10, True): 1, (15, True): 2, (15, False): 3, (20, True): 4, (20, False): 5}
SCORE = {"B": 1, "S": 2, "F": 4}


def grade(rows):
    """Grade a picture. Returns None when the line rules cannot finish it (two lines
    at once or a guess would be needed); else its size, whether rule B alone
    finishes it, the hardest rule it needs, the level (None for a size and rule
    pair the book does not use), a score (line steps weighted by rule) and the
    line to start from."""
    picture = parse(rows)
    row_clues, col_clues = clues(picture)
    try:
        grid, steps, counts = solve(row_clues, col_clues)
    except Contradiction:
        return None
    if not finished(grid) or grid != picture:
        return None
    basic_only = counts["S"] == 0 and counts["F"] == 0
    size = len(picture) if len(picture) == len(picture[0]) else None
    sweep = first_sweep(row_clues, col_clues)
    start = max(sweep, key=lambda t: (t[2], t[3]))  # max keeps the first of equal lines
    return {
        "size": size,
        "basic_only": basic_only,
        "hardest": "F" if counts["F"] else "S" if counts["S"] else "B",
        "level": LEVELS.get((size, basic_only)),
        "score": sum(SCORE[r] * counts[r] for r in ORDER),
        "rule_steps": {r: counts[r] for r in ORDER},
        "start": {"line": start[0], "number": start[1], "shaded": start[2], "decided": start[3]},
        "row_clues": row_clues,
        "col_clues": col_clues,
    }


# ------------------------------------------------------------------ independent counter


def _line_ok(values, clue):
    """True if the blocks of `clue` can be placed in `values` (UNKNOWN, EMPTY,
    FILLED) so that every FILLED square is covered and no EMPTY square is.
    Written separately from the rules above on purpose."""
    values = tuple(values)
    clue = tuple(clue)
    n = len(values)

    @lru_cache(maxsize=None)
    def place(pos, block):
        if block == len(clue):
            return all(v != FILLED for v in values[pos:])
        need = sum(clue[block:]) + len(clue) - block - 1
        for start in range(pos, n - need + 1):
            if any(v == FILLED for v in values[pos:start]):
                break
            stop = start + clue[block]
            if any(v == EMPTY for v in values[start:stop]):
                continue
            if stop < n and values[stop] == FILLED:
                continue
            if place(min(stop + 1, n), block + 1):
                return True
        return False

    return place(0, 0)


def _settle(grid, row_clues, col_clues):
    """Try both values of every unknown square of every line; a value that leaves no
    placement for the line is impossible. Repeat until nothing changes. Returns
    False on a contradiction."""
    height, width = len(grid), len(grid[0])
    changed = True
    while changed:
        changed = False
        for kind, count, size in (("row", height, width), ("column", width, height)):
            for n in range(count):
                values = [grid[n][k] for k in range(size)] if kind == "row" else [
                    grid[k][n] for k in range(size)]
                clue = row_clues[n] if kind == "row" else col_clues[n]
                if not _line_ok(values, clue):
                    return False
                for k in range(size):
                    if values[k] != UNKNOWN:
                        continue
                    options = []
                    for v in (FILLED, EMPTY):
                        values[k] = v
                        if _line_ok(values, clue):
                            options.append(v)
                    values[k] = UNKNOWN
                    if not options:
                        return False
                    if len(options) == 1:
                        values[k] = options[0]
                        if kind == "row":
                            grid[n][k] = options[0]
                        else:
                            grid[k][n] = options[0]
                        changed = True
    return True


def count_solutions(row_clues, col_clues, limit=2):
    """(number of solutions, counting no further than `limit`; the first solution
    found or None). Backtracking with its own propagation."""
    found = []

    def search(grid):
        if len(found) >= limit:
            return
        if not _settle(grid, row_clues, col_clues):
            return
        for r, row in enumerate(grid):
            for c, v in enumerate(row):
                if v == UNKNOWN:
                    for value in (FILLED, EMPTY):
                        copy = [list(x) for x in grid]
                        copy[r][c] = value
                        search(copy)
                        if len(found) >= limit:
                            return
                    return
        found.append([[1 if v == FILLED else 0 for v in row] for row in grid])

    search([[UNKNOWN] * len(col_clues) for _ in row_clues])
    return len(found), (found[0] if found else None)


# ------------------------------------------------------------------ fingerprints


def _turns(grid):
    """The 8 rotations and reflections of a square grid."""
    out = []
    g = [list(r) for r in grid]
    for _ in range(4):
        g = [list(r) for r in zip(*g[::-1])]
        out.append(g)
        out.append([list(reversed(r)) for r in g])
    return out


def canonical(rows):
    grid = parse(rows)
    if len(grid) != len(grid[0]):
        return "/".join(rows)
    return min("/".join(to_rows(g)) for g in _turns(grid))


def fingerprint(rows):
    """SHA-256 of the smallest form of the picture over the 8 turns and mirrors."""
    return hashlib.sha256(("nonogram:" + canonical(rows)).encode("ascii")).hexdigest()
