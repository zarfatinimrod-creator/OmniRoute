"""A sudoku solver that works the way a person does, used to grade puzzles.

It keeps pencil marks (candidates) for every empty cell and applies the easiest
technique that makes progress, over and over. It never guesses. The grade of a
puzzle is the hardest technique this solver had to use:

  level 1  naked single   (a cell with one candidate left)
  level 2  hidden single  (a digit with one place left in a row, column or box)
  level 3  pointing, claiming, naked pair, hidden pair
  level 4  naked triple, hidden triple
  level 5  X-wing, Y-wing

Because every rule only removes candidates that cannot be right, the set of rules
up to a level always reaches the same end state whatever the order. So "needs
level N" means exactly: the rules below N get stuck, the rules up to N finish.
A puzzle that the full rule set cannot finish is rejected (grade() returns None).

The score is the sum of the weights of the steps taken, a plain measure of work.
"""
from itertools import combinations

ROWS = [[r * 9 + c for c in range(9)] for r in range(9)]
COLS = [[r * 9 + c for r in range(9)] for c in range(9)]
BOXES = [
    [(br * 3 + r) * 9 + bc * 3 + c for r in range(3) for c in range(3)]
    for br in range(3)
    for bc in range(3)
]
# (kind, number 1-9, cells); boxes first, because people look there first
UNITS = (
    [("box", n + 1, cells) for n, cells in enumerate(BOXES)]
    + [("row", n + 1, cells) for n, cells in enumerate(ROWS)]
    + [("column", n + 1, cells) for n, cells in enumerate(COLS)]
)
LINES = [u for u in UNITS if u[0] != "box"]
PEERS = [
    sorted({j for _, _, u in UNITS if i in u for j in u} - {i}) for i in range(81)
]
PEER_SETS = [frozenset(p) for p in PEERS]
BOX_OF = [(i // 27) * 3 + (i % 9) // 3 for i in range(81)]
ALL = 0x1FF

LEVEL = {
    "naked_single": 1,
    "hidden_single": 2,
    "pointing": 3,
    "claiming": 3,
    "naked_pair": 3,
    "hidden_pair": 3,
    "naked_triple": 4,
    "hidden_triple": 4,
    "x_wing": 5,
    "y_wing": 5,
}
WEIGHT = {
    "naked_single": 1,
    "hidden_single": 2,
    "pointing": 4,
    "claiming": 5,
    "naked_pair": 5,
    "hidden_pair": 7,
    "naked_triple": 9,
    "hidden_triple": 11,
    "x_wing": 14,
    "y_wing": 14,
}
ORDER = list(LEVEL)
NAMES = {
    "naked_single": "single candidate",
    "hidden_single": "hidden single",
    "pointing": "pointing",
    "claiming": "claiming",
    "naked_pair": "naked pair",
    "hidden_pair": "hidden pair",
    "naked_triple": "naked triple",
    "hidden_triple": "hidden triple",
    "x_wing": "X-wing",
    "y_wing": "Y-wing",
}


def digits_of(mask):
    return [d for d in range(1, 10) if mask & (1 << (d - 1))]


class State:
    def __init__(self, grid):
        self.vals = list(grid)
        self.cand = [0] * 81
        self.left = 0
        self.broken = False
        for i in range(81):
            if self.vals[i] == 0:
                mask = ALL
                for p in PEERS[i]:
                    if self.vals[p]:
                        mask &= ~(1 << (self.vals[p] - 1))
                self.cand[i] = mask
                self.left += 1
                if mask == 0:
                    self.broken = True
            else:
                for p in PEERS[i]:
                    if self.vals[p] == self.vals[i]:
                        self.broken = True

    def place(self, cell, digit):
        bit = 1 << (digit - 1)
        self.vals[cell] = digit
        self.cand[cell] = 0
        self.left -= 1
        for p in PEERS[cell]:
            if self.cand[p] & bit:
                self.cand[p] &= ~bit
                if self.cand[p] == 0:
                    self.broken = True

    def apply(self, step):
        if step.get("place"):
            self.place(*step["place"])
        for cell, digit in step.get("elim", ()):
            self.cand[cell] &= ~(1 << (digit - 1))


def _naked_single(s):
    cand = s.cand
    for i in range(81):
        mask = cand[i]
        if mask and mask & (mask - 1) == 0:
            return {"t": "naked_single", "place": (i, mask.bit_length()), "cells": [i]}
    return None


def _hidden_single(s):
    cand = s.cand
    for kind, number, unit in UNITS:
        once = twice = 0
        for i in unit:
            mask = cand[i]
            twice |= once & mask
            once |= mask
        single = once & ~twice
        if single:
            bit = single & -single
            for i in unit:
                if cand[i] & bit:
                    return {
                        "t": "hidden_single",
                        "place": (i, bit.bit_length()),
                        "cells": [i],
                        "unit": (kind, number),
                    }
    return None


def _pointing(s):
    cand = s.cand
    for _, number, box in UNITS[:9]:
        union = 0
        for i in box:
            union |= cand[i]
        for digit in digits_of(union):
            bit = 1 << (digit - 1)
            cells = [i for i in box if cand[i] & bit]
            if len(cells) < 2 or len(cells) > 3:
                continue
            rows = {i // 9 for i in cells}
            cols = {i % 9 for i in cells}
            if len(rows) == 1:
                line = ("row", cells[0] // 9 + 1, ROWS[cells[0] // 9])
            elif len(cols) == 1:
                line = ("column", cells[0] % 9 + 1, COLS[cells[0] % 9])
            else:
                continue
            elim = [(j, digit) for j in line[2] if j not in box and cand[j] & bit]
            if elim:
                return {
                    "t": "pointing",
                    "cells": cells,
                    "digits": [digit],
                    "unit": ("box", number),
                    "line": (line[0], line[1]),
                    "elim": elim,
                }
    return None


def _claiming(s):
    cand = s.cand
    for kind, number, line in LINES:
        union = 0
        for i in line:
            union |= cand[i]
        for digit in digits_of(union):
            bit = 1 << (digit - 1)
            cells = [i for i in line if cand[i] & bit]
            if len(cells) < 2 or len(cells) > 3:
                continue
            boxes = {BOX_OF[i] for i in cells}
            if len(boxes) != 1:
                continue
            box = boxes.pop()
            elim = [(j, digit) for j in BOXES[box] if j not in line and cand[j] & bit]
            if elim:
                return {
                    "t": "claiming",
                    "cells": cells,
                    "digits": [digit],
                    "unit": (kind, number),
                    "box": box + 1,
                    "elim": elim,
                }
    return None


def _naked_subset(s, size, name):
    cand = s.cand
    for kind, number, unit in UNITS:
        open_cells = [i for i in unit if cand[i]]
        if len(open_cells) <= size:
            continue
        small = [i for i in open_cells if cand[i].bit_count() <= size]
        for group in combinations(small, size):
            union = 0
            for i in group:
                union |= cand[i]
            if union.bit_count() != size:
                continue
            elim = [
                (j, d)
                for j in open_cells
                if j not in group
                for d in digits_of(cand[j] & union)
            ]
            if elim:
                return {
                    "t": name,
                    "cells": list(group),
                    "digits": digits_of(union),
                    "unit": (kind, number),
                    "elim": elim,
                }
    return None


def _hidden_subset(s, size, name):
    cand = s.cand
    for kind, number, unit in UNITS:
        open_cells = [i for i in unit if cand[i]]
        if len(open_cells) <= size:
            continue
        places = {}
        for i in open_cells:
            for d in digits_of(cand[i]):
                places.setdefault(d, set()).add(i)
        few = sorted(d for d, where in places.items() if len(where) <= size)
        for group in combinations(few, size):
            where = set()
            for d in group:
                where |= places[d]
            if len(where) != size:
                continue
            keep = 0
            for d in group:
                keep |= 1 << (d - 1)
            cells = sorted(where)
            elim = [(i, d) for i in cells for d in digits_of(cand[i] & ~keep)]
            if elim:
                return {
                    "t": name,
                    "cells": cells,
                    "digits": list(group),
                    "unit": (kind, number),
                    "elim": elim,
                }
    return None


def _x_wing(s):
    cand = s.cand
    for digit in range(1, 10):
        bit = 1 << (digit - 1)
        for base, cover, base_name, cover_name in (
            (ROWS, COLS, "row", "column"),
            (COLS, ROWS, "column", "row"),
        ):
            spots = []
            for n, line in enumerate(base):
                where = [k for k, i in enumerate(line) if cand[i] & bit]
                if len(where) == 2:
                    spots.append((n, where))
            for (n1, w1), (n2, w2) in combinations(spots, 2):
                if w1 != w2:
                    continue
                corners = [base[n1][w1[0]], base[n1][w1[1]], base[n2][w1[0]], base[n2][w1[1]]]
                elim = [
                    (j, digit)
                    for k in w1
                    for j in cover[k]
                    if j not in corners and cand[j] & bit
                ]
                if elim:
                    return {
                        "t": "x_wing",
                        "cells": corners,
                        "digits": [digit],
                        "base": (base_name, n1 + 1, n2 + 1),
                        "cover": (cover_name, w1[0] + 1, w1[1] + 1),
                        "elim": elim,
                    }
    return None


def _y_wing(s):
    cand = s.cand
    twos = [i for i in range(81) if cand[i].bit_count() == 2]
    for pivot in twos:
        pm = cand[pivot]
        wings = [w for w in twos if w in PEER_SETS[pivot] and (cand[w] & pm).bit_count() == 1]
        for w1, w2 in combinations(wings, 2):
            m1, m2 = cand[w1], cand[w2]
            if m1 & pm == m2 & pm:
                continue
            shared = m1 & m2 & ~pm
            if shared == 0 or shared & (shared - 1):
                continue
            digit = shared.bit_length()
            both = PEER_SETS[w1] & PEER_SETS[w2]
            elim = [(j, digit) for j in sorted(both) if j != pivot and cand[j] & shared]
            if elim:
                return {
                    "t": "y_wing",
                    "cells": [pivot, w1, w2],
                    "digits": [digit],
                    "pivot_digits": digits_of(pm),
                    "elim": elim,
                }
    return None


TECHNIQUES = [
    ("naked_single", _naked_single),
    ("hidden_single", _hidden_single),
    ("pointing", _pointing),
    ("claiming", _claiming),
    ("naked_pair", lambda s: _naked_subset(s, 2, "naked_pair")),
    ("hidden_pair", lambda s: _hidden_subset(s, 2, "hidden_pair")),
    ("naked_triple", lambda s: _naked_subset(s, 3, "naked_triple")),
    ("hidden_triple", lambda s: _hidden_subset(s, 3, "hidden_triple")),
    ("x_wing", _x_wing),
    ("y_wing", _y_wing),
]


def run(grid, max_level=5, record=True):
    """Solve as far as the techniques up to `max_level` go.

    Returns (state, steps). The puzzle is solved when state.left == 0.
    """
    state = State(grid)
    steps = []
    rules = [(name, fn) for name, fn in TECHNIQUES if LEVEL[name] <= max_level]
    while state.left and not state.broken:
        for name, fn in rules:
            step = fn(state)
            if step:
                state.apply(step)
                if record:
                    steps.append(step)
                break
        else:
            break
    return state, steps


def solvable(grid, max_level=5):
    state, _ = run(grid, max_level, record=False)
    return state.left == 0 and not state.broken


def grade(grid, max_level=5):
    """Grade a puzzle, or return None if it cannot be finished without guessing."""
    state, steps = run(grid, max_level)
    if state.left or state.broken:
        return None
    used = {step["t"] for step in steps}
    return {
        "level": max(LEVEL[t] for t in used) if used else 0,
        "score": sum(WEIGHT[step["t"]] for step in steps),
        "techniques": [t for t in ORDER if t in used],
        "steps": steps,
        "solution": state.vals,
    }


def state_before(grid, steps, index):
    """The grid and pencil marks just before steps[index] is applied."""
    state = State(grid)
    for step in steps[:index]:
        state.apply(step)
    return state


def first_step(steps, techniques):
    """Index of the first step that uses one of `techniques`, or None."""
    for index, step in enumerate(steps):
        if step["t"] in techniques:
            return index
    return None
