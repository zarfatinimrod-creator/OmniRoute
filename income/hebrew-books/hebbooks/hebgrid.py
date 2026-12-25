"""Hebrew word-search grids.

Words are stored first letter first, final forms kept (ך ם ן ף ץ), and "forward" means
right to left. A grid is a list of rows; row 0 is the top row and column 0 the LEFT column,
so a word read right to left has its first letter in the highest column.

Bands of allowed directions:
  A  right to left, top to bottom                         (core puzzles 1-12)
  B  A + down-left and up-left diagonals (still leftward)  (core puzzles 13-24)
  C  all eight directions                                  (themed puzzles)

Fairness, checked on every grid: each listed word is found exactly once (as one set of
cells) in any of the eight directions, and only in a direction of its band; no other word
of the book and no divine form appears anywhere in any direction, except inside the cells
of one placed word (a short book word can be part of a longer listed word, as בן in בנים;
that cannot be avoided and the solver is not looking for it); at least 35% of the cells are
filler.
"""
import random

from . import hebrew

DIRS = {
    "L": (0, -1),   # right to left: the reading direction
    "D": (1, 0),    # top to bottom
    "DL": (1, -1),
    "UL": (-1, -1),
    "R": (0, 1),    # left to right: backwards
    "U": (-1, 0),
    "DR": (1, 1),
    "UR": (-1, 1),
}
BANDS = {"A": ("L", "D"), "B": ("L", "D", "DL", "UL"), "C": tuple(DIRS)}
MIN_FILLER = 0.35
NAMES = {"L": "right to left", "D": "down", "DL": "down-left", "UL": "up-left",
         "R": "left to right", "U": "up", "DR": "down-right", "UR": "up-right"}


class GridError(RuntimeError):
    pass


def cells_of(row, col, direction, length):
    dr, dc = DIRS[direction]
    return [(row + dr * i, col + dc * i) for i in range(length)]


def occurrences(grid, word):
    """[(row, col, direction)] for every place `word` reads in the grid, any direction."""
    size_r, size_c = len(grid), len(grid[0])
    n = len(word)
    out = []
    for r in range(size_r):
        for c in range(size_c):
            if grid[r][c] != word[0]:
                continue
            for d, (dr, dc) in DIRS.items():
                er, ec = r + dr * (n - 1), c + dc * (n - 1)
                if not (0 <= er < size_r and 0 <= ec < size_c):
                    continue
                if all(grid[r + dr * i][c + dc * i] == word[i] for i in range(n)):
                    out.append((r, c, d))
    return out


def distinct_hits(grid, word):
    """Occurrences of `word` grouped by their set of cells (a palindrome read both ways is
    one hit). Returns [(frozenset cells, [(r, c, d), ...])]."""
    groups = {}
    for r, c, d in occurrences(grid, word):
        key = frozenset(cells_of(r, c, d, len(word)))
        groups.setdefault(key, []).append((r, c, d))
    return list(groups.items())


def all_sequences(grid, lengths):
    """Yield (string, cells) for every straight run of the given lengths, all directions."""
    size_r, size_c = len(grid), len(grid[0])
    for r in range(size_r):
        for c in range(size_c):
            for d, (dr, dc) in DIRS.items():
                for n in lengths:
                    er, ec = r + dr * (n - 1), c + dc * (n - 1)
                    if 0 <= er < size_r and 0 <= ec < size_c:
                        cells = [(r + dr * i, c + dc * i) for i in range(n)]
                        yield "".join(grid[x][y] for x, y in cells), cells


def problems(grid, placements, band, forbidden):
    """Fairness faults of a finished grid. placements: [{"word", "row", "col", "dir"}];
    forbidden: other book words and divine forms (never found except inside one placed
    word)."""
    faults = []
    allowed = set(BANDS[band])
    owners = [set(cells_of(p["row"], p["col"], p["dir"], len(p["word"]))) for p in placements]
    words = [p["word"] for p in placements]
    for p in placements:
        hits = distinct_hits(grid, p["word"])
        if len(hits) != 1:
            faults.append("%s found %d times" % (p["word"], len(hits)))
            continue
        dirs = {d for _, d_list in hits for _, _, d in d_list}
        if not dirs & allowed:
            faults.append("%s only in %s, not allowed in band %s" % (p["word"], dirs, band))
        expected = frozenset(cells_of(p["row"], p["col"], p["dir"], len(p["word"])))
        if hits[0][0] != expected:
            faults.append("%s is not where it was placed" % p["word"])
    for word in forbidden:
        if word in words:
            continue
        for cells, _ in distinct_hits(grid, word):
            if not any(cells <= own for own in owners):
                faults.append("%s appears by accident" % word)
                break
    used = set().union(*owners) if owners else set()
    total = len(grid) * len(grid[0])
    if (total - len(used)) / float(total) < MIN_FILLER:
        faults.append("filler below %d%%" % int(MIN_FILLER * 100))
    return faults


def _weighted(rng, letters, weights):
    return rng.choices(letters, weights)[0]


def _place(rng, size, words, band, tries=400):
    grid = [[None] * size for _ in range(size)]
    placements = []
    dirs = list(BANDS[band])
    for word in sorted(words, key=lambda w: (-len(w), w)):
        n = len(word)
        options = []
        for d in dirs:
            dr, dc = DIRS[d]
            for r in range(size):
                for c in range(size):
                    er, ec = r + dr * (n - 1), c + dc * (n - 1)
                    if not (0 <= er < size and 0 <= ec < size):
                        continue
                    overlap, ok = 0, True
                    for i in range(n):
                        cur = grid[r + dr * i][c + dc * i]
                        if cur is None:
                            continue
                        if cur != word[i]:
                            ok = False
                            break
                        overlap += 1
                    if ok and overlap < n:
                        options.append((overlap, d, r, c))
        if not options:
            return None
        # spread directions evenly, prefer a crossing about a third of the time
        d_pick = rng.choice(dirs)
        pool = [o for o in options if o[1] == d_pick] or options
        crossing = [o for o in pool if o[0] > 0]
        if crossing and rng.random() < 0.35:
            pool = crossing
        else:
            pool = [o for o in pool if o[0] == 0] or pool
        _, d, r, c = rng.choice(pool)
        dr, dc = DIRS[d]
        for i in range(n):
            grid[r + dr * i][c + dc * i] = word[i]
        placements.append({"word": word, "row": r, "col": c, "dir": d})
    return grid, placements


def make(words, size, band, filler_weights, forbidden, seed, max_restarts=300,
         max_repairs=4000):
    """Build a fair grid. words: grid forms; filler_weights: {letter: weight} over the 27
    forms; forbidden: words that must not appear by accident. Returns (grid, placements,
    restarts used)."""
    for w in words:
        if not (3 <= len(w) <= size) or not hebrew.final_form_ok(w) or \
                set(w) - hebrew.ALL_CONSONANTS:
            raise GridError("bad grid word %r" % w)
    rng = random.Random(seed)
    letters = sorted(filler_weights)
    weights = [filler_weights[ch] for ch in letters]
    banned = set(forbidden) - set(words)
    lengths = sorted({len(w) for w in banned | set(words)})
    for restart in range(max_restarts):
        placed = _place(rng, size, words, band)
        if placed is None:
            continue
        grid, placements = placed
        fixed = {(r, c) for r in range(size) for c in range(size) if grid[r][c] is not None}
        owners = [set(cells_of(p["row"], p["col"], p["dir"], len(p["word"]))) for p in placements]
        for r in range(size):
            for c in range(size):
                if grid[r][c] is None:
                    grid[r][c] = _weighted(rng, letters, weights)
        hopeless = False
        for _ in range(max_repairs):
            bad = []
            counts = {}
            for s, cells in all_sequences(grid, lengths):
                if s in banned:
                    cs = frozenset(cells)
                    if any(cs <= own for own in owners):
                        continue
                    bad.append(cells)
                elif s in counts or s in words:
                    counts.setdefault(s, set()).add(frozenset(cells))
            for w in words:
                expected = frozenset(owners[[p["word"] for p in placements].index(w)])
                for cs in counts.get(w, ()):
                    if cs != expected:
                        bad.append(sorted(cs))
            if not bad:
                break
            touched = set()
            for cells in bad:
                free = [cell for cell in cells if cell not in fixed]
                if not free:
                    hopeless = True
                    break
                if touched & set(free):
                    continue
                r, c = rng.choice(free)
                grid[r][c] = _weighted(rng, letters, weights)
                touched.add((r, c))
            if hopeless:
                break
        else:
            hopeless = True
        if hopeless:
            continue
        faults = problems(grid, placements, band, banned)
        if not faults:
            return grid, placements, restart
    raise GridError("no fair grid for %s after %d restarts" % (" ".join(words), max_restarts))


def fingerprint(grid):
    return "".join("".join(row) for row in grid)
