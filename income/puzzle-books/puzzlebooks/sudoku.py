"""Sudoku grids: a backtracking solution counter, a random full grid, a canonical
form for the duplicate check, and a generator that digs clues out of a full grid
while a technique-limited solver (grader.py) can still finish the puzzle.

A grid is a list of 81 ints, row by row, 0 = empty.
"""
import hashlib
import random

from . import grader

ROWS = [[r * 9 + c for c in range(9)] for r in range(9)]
COLS = [[r * 9 + c for r in range(9)] for c in range(9)]
BOXES = [
    [(br * 3 + r) * 9 + bc * 3 + c for r in range(3) for c in range(3)]
    for br in range(3)
    for bc in range(3)
]
UNITS = ROWS + COLS + BOXES
PEERS = [
    sorted({j for u in UNITS if i in u for j in u} - {i}) for i in range(81)
]
ALL = 0x1FF


def to_string(grid):
    return "".join(str(d) for d in grid)


def from_string(text):
    cells = [int(ch) if ch.isdigit() else 0 for ch in text if ch.isdigit() or ch in ".-_"]
    if len(cells) != 81:
        raise ValueError("a sudoku needs 81 cells, got %d" % len(cells))
    return cells


def is_valid_solution(grid):
    return len(grid) == 81 and all(
        sorted(grid[i] for i in unit) == list(range(1, 10)) for unit in UNITS
    )


def _masks(grid):
    """Candidate bitmask per cell, or None if the givens already clash."""
    cand = [ALL] * 81
    for i, d in enumerate(grid):
        if d:
            bit = 1 << (d - 1)
            if not cand[i] & bit:
                return None
            cand[i] = bit
            for p in PEERS[i]:
                if grid[p] == d:
                    return None
                cand[p] &= ~bit
    return cand


def count_solutions(grid, limit=2):
    """Number of solutions, counting no further than `limit`.

    Plain depth-first search on the cell with the fewest candidates. It shares no
    code with the grader, so it is an independent proof of uniqueness.
    """
    cand = _masks(grid)
    if cand is None:
        return 0
    vals = list(grid)
    found = 0

    def search():
        nonlocal found
        best, best_n = -1, 10
        for i in range(81):
            if vals[i] == 0:
                n = cand[i].bit_count()
                if n == 0:
                    return
                if n < best_n:
                    best, best_n = i, n
                    if n == 1:
                        break
        if best < 0:
            found += 1
            return
        mask = cand[best]
        while mask and found < limit:
            bit = mask & -mask
            mask ^= bit
            changed = [p for p in PEERS[best] if vals[p] == 0 and cand[p] & bit]
            saved = cand[best]
            vals[best] = bit.bit_length()
            cand[best] = bit
            for p in changed:
                cand[p] ^= bit
            search()
            for p in changed:
                cand[p] |= bit
            vals[best] = 0
            cand[best] = saved

    search()
    return found


def solve(grid):
    """The solution if there is exactly one, else None."""
    if count_solutions(grid, 2) != 1:
        return None
    cand = _masks(grid)
    vals = list(grid)

    def search():
        best, best_n = -1, 10
        for i in range(81):
            if vals[i] == 0:
                n = cand[i].bit_count()
                if n == 0:
                    return False
                if n < best_n:
                    best, best_n = i, n
        if best < 0:
            return True
        mask = cand[best]
        while mask:
            bit = mask & -mask
            mask ^= bit
            changed = [p for p in PEERS[best] if vals[p] == 0 and cand[p] & bit]
            saved = cand[best]
            vals[best] = bit.bit_length()
            cand[best] = bit
            for p in changed:
                cand[p] ^= bit
            if search():
                return True
            for p in changed:
                cand[p] |= bit
            vals[best] = 0
            cand[best] = saved
        return False

    return vals if search() else None


def random_solution(rng):
    """A full valid grid, filled cell by cell with shuffled digits."""
    vals = [0] * 81
    cand = [ALL] * 81

    def search():
        best, best_n = -1, 10
        for i in range(81):
            if vals[i] == 0:
                n = cand[i].bit_count()
                if n == 0:
                    return False
                if n < best_n:
                    best, best_n = i, n
        if best < 0:
            return True
        digits = [d for d in range(1, 10) if cand[best] & (1 << (d - 1))]
        rng.shuffle(digits)
        for d in digits:
            bit = 1 << (d - 1)
            changed = [p for p in PEERS[best] if vals[p] == 0 and cand[p] & bit]
            saved = cand[best]
            vals[best] = d
            cand[best] = bit
            for p in changed:
                cand[p] ^= bit
            if search():
                return True
            for p in changed:
                cand[p] |= bit
            vals[best] = 0
            cand[best] = saved
        return False

    search()
    return vals


def _symmetries():
    maps = []
    for flip in (False, True):
        for turns in range(4):
            order = []
            for r in range(9):
                for c in range(9):
                    rr, cc = r, c
                    if flip:
                        rr, cc = cc, rr
                    for _ in range(turns):
                        rr, cc = cc, 8 - rr
                    order.append(rr * 9 + cc)
            maps.append(order)
    return maps


SYMMETRIES = _symmetries()


def canonical(solution):
    """Smallest string over the 8 rotations/reflections, digits renamed in the
    order they first appear. Two grids that differ only by turning the page or
    renaming digits get the same canonical string."""
    best = None
    for order in SYMMETRIES:
        rename = {}
        out = []
        for i in order:
            d = solution[i]
            if d not in rename:
                rename[d] = len(rename) + 1
            out.append(str(rename[d]))
        text = "".join(out)
        if best is None or text < best:
            best = text
    return best


def fingerprint(solution):
    return hashlib.sha256(canonical(solution).encode("ascii")).hexdigest()


def puzzle_fingerprint(givens):
    return hashlib.sha256(("puzzle:" + to_string(givens)).encode("ascii")).hexdigest()


# Removal units with 180-degree rotational symmetry: a cell and its mirror image
# leave together, so the printed pattern of givens looks balanced.
PAIRS = [(i, 80 - i) for i in range(40)] + [(40, 40)]


def dig(solution, rng, max_level, min_givens):
    """Remove mirrored pairs of clues in random order, keeping each removal only if
    a solver limited to `max_level` techniques still finishes the puzzle. Stops at
    `min_givens`. Because that solver only makes forced deductions, a puzzle it
    finishes has exactly one solution."""
    grid = list(solution)
    givens = 81
    order = list(PAIRS)
    rng.shuffle(order)
    for a, b in order:
        removed = 1 if a == b else 2
        if givens - removed < min_givens:
            continue
        grid[a] = grid[b] = 0
        if grader.solvable(grid, max_level):
            givens -= removed
        else:
            grid[a], grid[b] = solution[a], solution[b]
    return grid


def make_puzzle(seed_text, max_level, min_givens, max_givens=81):
    """One generation attempt, fully decided by `seed_text`.

    Returns a dict (givens, solution, grade data) or None when the attempt does not
    land on a puzzle that needs exactly `max_level` and fits the clue range.
    """
    rng = random.Random(seed_text)
    solution = random_solution(rng)
    target = rng.randint(min_givens, max_givens) if max_givens < 81 else min_givens
    givens = dig(solution, rng, max_level, target)
    count = sum(1 for d in givens if d)
    if count > max_givens:
        return None
    result = grader.grade(givens, max(5, max_level))
    if result is None or result["level"] != max_level:
        return None
    if result["solution"] != solution or count_solutions(givens, 2) != 1:
        raise AssertionError("grader and counter disagree on " + to_string(givens))
    return {
        "givens": to_string(givens),
        "solution": to_string(solution),
        "clues": count,
        "level": result["level"],
        "score": result["score"],
        "techniques": result["techniques"],
        "steps": result["steps"],
    }
