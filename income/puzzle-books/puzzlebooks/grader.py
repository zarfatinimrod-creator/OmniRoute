"""A sudoku solver that works the way a person does, used to grade puzzles.

It keeps pencil marks (candidates) for every empty cell and applies the easiest
technique that makes progress, over and over. It never guesses. The grade of a
puzzle is the hardest technique this solver had to use:

  level 1  naked single   (a cell with one candidate left)
  level 2  hidden single  (a digit with one place left in a row, column or box)
  level 3  pointing, claiming, naked pair, hidden pair
  level 4  naked triple, hidden triple
  level 5  X-wing, Y-wing
  level 6  skyscraper, two-string kite        (Book 2 of the ladder from here on)
  level 7  swordfish
  level 8  XYZ-wing, W-wing
  level 9  simple coloring: wrap and trap
  level 10 XY-chain of four or more cells

run(), solvable() and grade() stop at level 5 unless asked for more, so the
first book is graded exactly as before.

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
    "skyscraper": 6,
    "two_string_kite": 6,
    "swordfish": 7,
    "xyz_wing": 8,
    "w_wing": 8,
    "color_wrap": 9,
    "color_trap": 9,
    "xy_chain": 10,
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
    "skyscraper": 18,
    "two_string_kite": 18,
    "swordfish": 22,
    "xyz_wing": 24,
    "w_wing": 24,
    "color_wrap": 28,
    "color_trap": 28,
    "xy_chain": 34,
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
    "skyscraper": "skyscraper",
    "two_string_kite": "two-string kite",
    "swordfish": "swordfish",
    "xyz_wing": "XYZ-wing",
    "w_wing": "W-wing",
    "color_wrap": "simple coloring (wrap)",
    "color_trap": "simple coloring (trap)",
    "xy_chain": "XY-chain",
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


# ---------------------------------------------------------------- levels 6-10
# The techniques of The Sudoku Ladder, Book 2. Each one only removes candidates
# that cannot be right, so the grading rule above holds unchanged.


def _cells_with(cand, bit, cells):
    return [i for i in cells if cand[i] & bit]


def _pairs_on(cand, bit, lines):
    """(line number, [two cells]) for every line where the digit has exactly two places."""
    out = []
    for n, line in enumerate(lines):
        where = _cells_with(cand, bit, line)
        if len(where) == 2:
            out.append((n, where))
    return out


def _seeing_both(cand, bit, a, b, skip):
    both = PEER_SETS[a] & PEER_SETS[b]
    return [j for j in sorted(both) if j not in skip and cand[j] & bit]


def _skyscraper(s):
    """Two rows (or columns) where a digit has exactly two places. One end of each
    pair stands in the same column (row); the other two ends do not. One of the two
    other ends holds the digit, so a cell that sees both loses it."""
    cand = s.cand
    for digit in range(1, 10):
        bit = 1 << (digit - 1)
        for lines, name, pos in ((ROWS, "row", lambda i: i % 9), (COLS, "column", lambda i: i // 9)):
            for (n1, p1), (n2, p2) in combinations(_pairs_on(cand, bit, lines), 2):
                for k1 in (0, 1):
                    for k2 in (0, 1):
                        base1, base2 = p1[k1], p2[k2]
                        top1, top2 = p1[1 - k1], p2[1 - k2]
                        if pos(base1) != pos(base2) or pos(top1) == pos(top2):
                            continue
                        four = (base1, top1, base2, top2)
                        elim = [(j, digit) for j in _seeing_both(cand, bit, top1, top2, four)]
                        if elim:
                            return {
                                "t": "skyscraper",
                                "cells": list(four),
                                "digits": [digit],
                                "base": (name, n1 + 1, n2 + 1),
                                "strong": [(base1, top1), (base2, top2)],
                                "weak": [(base1, base2)],
                                "ends": [top1, top2],
                                "elim": elim,
                            }
    return None


def _two_string_kite(s):
    """A row and a column where a digit has exactly two places each, with one cell
    of the row pair and one of the column pair in the same box. One of the two far
    ends holds the digit, so a cell that sees both far ends loses it."""
    cand = s.cand
    for digit in range(1, 10):
        bit = 1 << (digit - 1)
        rows = _pairs_on(cand, bit, ROWS)
        cols = _pairs_on(cand, bit, COLS)
        for r, rp in rows:
            for c, cp in cols:
                for k1 in (0, 1):
                    for k2 in (0, 1):
                        near_r, far_r = rp[k1], rp[1 - k1]
                        near_c, far_c = cp[k2], cp[1 - k2]
                        cells = {near_r, far_r, near_c, far_c}
                        if len(cells) != 4 or BOX_OF[near_r] != BOX_OF[near_c]:
                            continue
                        if BOX_OF[far_r] == BOX_OF[near_r] or BOX_OF[far_c] == BOX_OF[near_c]:
                            continue
                        elim = [(j, digit) for j in _seeing_both(cand, bit, far_r, far_c, cells)]
                        if elim:
                            return {
                                "t": "two_string_kite",
                                "cells": [near_r, far_r, near_c, far_c],
                                "digits": [digit],
                                "row": r + 1,
                                "column": c + 1,
                                "box": BOX_OF[near_r] + 1,
                                "strong": [(near_r, far_r), (near_c, far_c)],
                                "weak": [(near_r, near_c)],
                                "ends": [far_r, far_c],
                                "elim": elim,
                            }
    return None


def _swordfish(s):
    """Three rows in which a digit has two or three places, all inside the same
    three columns: the digit takes one cell in each of those columns from these
    rows, so remove it from the rest of the three columns. Also columns and rows
    swapped."""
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
                if 2 <= len(where) <= 3:
                    spots.append((n, where))
            for trio in combinations(spots, 3):
                union = sorted({k for _, where in trio for k in where})
                if len(union) != 3:
                    continue
                fish = [base[n][k] for n, where in trio for k in where]
                elim = [
                    (j, digit)
                    for k in union
                    for j in cover[k]
                    if j not in fish and cand[j] & bit
                ]
                if elim:
                    return {
                        "t": "swordfish",
                        "cells": fish,
                        "digits": [digit],
                        "base": tuple([base_name] + [n + 1 for n, _ in trio]),
                        "cover": tuple([cover_name] + [k + 1 for k in union]),
                        "elim": elim,
                    }
    return None


def _xyz_wing(s):
    """A pivot with three marks x, y, z sees two pincers, one with x and z, the other
    with y and z. One of the three cells is z, so a cell that sees all three loses z."""
    cand = s.cand
    twos = [i for i in range(81) if cand[i].bit_count() == 2]
    for pivot in range(81):
        pm = cand[pivot]
        if pm.bit_count() != 3:
            continue
        pincers = [w for w in twos if w in PEER_SETS[pivot] and cand[w] & ~pm == 0]
        for w1, w2 in combinations(pincers, 2):
            if cand[w1] == cand[w2]:
                continue
            shared = cand[w1] & cand[w2]
            digit = shared.bit_length()
            both = PEER_SETS[pivot] & PEER_SETS[w1] & PEER_SETS[w2]
            elim = [(j, digit) for j in sorted(both) if cand[j] & shared]
            if elim:
                return {
                    "t": "xyz_wing",
                    "cells": [pivot, w1, w2],
                    "digits": [digit],
                    "pivot_digits": digits_of(pm),
                    "elim": elim,
                }
    return None


def _strong_links(cand, bit):
    """Every pair of cells that are the only two places of a digit in some unit:
    (unit kind, unit number, a, b), each pair once."""
    seen = set()
    out = []
    for kind, number, unit in UNITS:
        where = _cells_with(cand, bit, unit)
        if len(where) == 2 and tuple(where) not in seen:
            seen.add(tuple(where))
            out.append((kind, number, where[0], where[1]))
    return out


def _w_wing(s):
    """Two cells that do not see each other both hold exactly x and y. A strong link
    on x has one end seeing the first cell and the other end seeing the second.
    If the first cell is not y it is x, so the strong link puts x next to the
    second cell, which is then y: one of the two is y. A cell that sees both loses y."""
    cand = s.cand
    twos = [i for i in range(81) if cand[i].bit_count() == 2]
    links = {}
    for p, q in combinations(twos, 2):
        if cand[p] != cand[q] or q in PEER_SETS[p]:
            continue
        for x in digits_of(cand[p]):
            bit = 1 << (x - 1)
            y = (cand[p] & ~bit).bit_length()
            if x not in links:
                links[x] = _strong_links(cand, bit)
            for kind, number, a, b in links[x]:
                if a in (p, q) or b in (p, q):
                    continue
                for e1, e2 in ((a, b), (b, a)):
                    if e1 in PEER_SETS[p] and e2 in PEER_SETS[q]:
                        elim = [(j, y) for j in _seeing_both(cand, 1 << (y - 1), p, q, (p, q))]
                        if elim:
                            return {
                                "t": "w_wing",
                                "cells": [p, q, e1, e2],
                                "digits": [y],
                                "link_digit": x,
                                "unit": (kind, number),
                                "strong": [(e1, e2)],
                                "weak": [(p, e1), (e2, q)],
                                "elim": elim,
                            }
    return None


def _color_chains(cand, bit):
    """The chains of one digit: groups of cells joined by strong links, each cell
    given one of two colours so that every link joins two colours. A chain that
    cannot be coloured that way is skipped (it cannot happen with true marks)."""
    links = _strong_links(cand, bit)
    graph = {}
    for _, _, a, b in links:
        graph.setdefault(a, []).append(b)
        graph.setdefault(b, []).append(a)
    colour = {}
    chains = []
    for start in sorted(graph):
        if start in colour:
            continue
        colour[start] = 0
        order, queue, edges, good = [start], [start], [], True
        while queue:
            cell = queue.pop(0)
            for other in sorted(graph[cell]):
                if (min(cell, other), max(cell, other)) not in edges:
                    edges.append((min(cell, other), max(cell, other)))
                if other not in colour:
                    colour[other] = 1 - colour[cell]
                    order.append(other)
                    queue.append(other)
                elif colour[other] == colour[cell]:
                    good = False
        if good and len(order) >= 3:
            chains.append(([(c, colour[c]) for c in order], edges))
    return chains


def _color_wrap(s):
    """Simple coloring, the wrap: two cells of the same colour in one row, column or
    box cannot both hold the digit, so every cell of that colour loses it."""
    cand = s.cand
    for digit in range(1, 10):
        bit = 1 << (digit - 1)
        for coloured, edges in _color_chains(cand, bit):
            for wrong in (0, 1):
                cells = [c for c, k in coloured if k == wrong]
                clash = next(((a, b) for a, b in combinations(cells, 2) if b in PEER_SETS[a]), None)
                if clash:
                    return {
                        "t": "color_wrap",
                        "cells": [c for c, _ in coloured],
                        "colors": coloured,
                        "digits": [digit],
                        "links": edges,
                        "clash": clash,
                        "false_color": wrong,
                        "elim": [(c, digit) for c in sorted(cells)],
                    }
    return None


def _color_trap(s):
    """Simple coloring, the trap: one colour of a chain holds the digit, the other
    does not. A cell outside the chain that sees a cell of each colour loses it."""
    cand = s.cand
    for digit in range(1, 10):
        bit = 1 << (digit - 1)
        for coloured, edges in _color_chains(cand, bit):
            members = {c for c, _ in coloured}
            first = [c for c, k in coloured if k == 0]
            second = [c for c, k in coloured if k == 1]
            elim = []
            for j in range(81):
                if j in members or not cand[j] & bit:
                    continue
                if any(c in PEER_SETS[j] for c in first) and any(c in PEER_SETS[j] for c in second):
                    elim.append((j, digit))
            if elim:
                return {
                    "t": "color_trap",
                    "cells": [c for c, _ in coloured],
                    "colors": coloured,
                    "digits": [digit],
                    "links": edges,
                    "elim": elim,
                }
    return None


XY_CHAIN_MAX = 12  # cells; longer chains are not searched


def _xy_chain(s):
    """A chain of at least four cells with exactly two marks each. Each cell sees the
    next and shares a digit with it; the first and the last cell both hold z, at the
    two open ends of the chain. If the first cell is not z, each link forces the next
    cell, and the last cell becomes z: one of the two ends is z, so a cell that sees
    both ends loses z. The shortest such chain is used; ties go to the first found."""
    cand = s.cand
    twos = [i for i in range(81) if cand[i].bit_count() == 2]
    near = {i: [j for j in twos if j in PEER_SETS[i]] for i in twos}
    best = None
    for start in twos:
        for z in digits_of(cand[start]):
            zbit = 1 << (z - 1)
            out = (cand[start] & ~zbit).bit_length()
            # breadth first over (cell, the digit the cell must then be)
            parent = {(start, out): None}
            frontier = [(start, out)]
            depth = 1
            found = None
            while frontier and found is None and depth < XY_CHAIN_MAX:
                depth += 1
                if best is not None and depth >= len(best["chain"]):
                    break
                nxt = []
                for cell, digit in frontier:
                    bit = 1 << (digit - 1)
                    for other in near[cell]:
                        if not cand[other] & bit:
                            continue
                        state = (other, (cand[other] & ~bit).bit_length())
                        if state in parent:
                            continue
                        parent[state] = (cell, digit)
                        nxt.append(state)
                        if state[1] == z and depth >= 4 and found is None:
                            path = [state]
                            while parent[path[-1]] is not None:
                                path.append(parent[path[-1]])
                            path.reverse()
                            cells = [c for c, _ in path]
                            if len(set(cells)) != len(cells):
                                continue
                            elim = [(j, z) for j in _seeing_both(cand, zbit, start, other, (start, other))]
                            if elim:
                                found = (path, elim)
                frontier = nxt
            if found and (best is None or len(found[0]) < len(best["chain"])):
                path, elim = found
                chain = []
                prev = z
                for cell, digit in path:
                    chain.append((cell, prev, digit))  # (cell, digit it is not, digit it is)
                    prev = digit
                best = {
                    "t": "xy_chain",
                    "cells": [c for c, _, _ in chain],
                    "digits": [z],
                    "chain": chain,
                    "elim": elim,
                }
    return best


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
    ("skyscraper", _skyscraper),
    ("two_string_kite", _two_string_kite),
    ("swordfish", _swordfish),
    ("xyz_wing", _xyz_wing),
    ("w_wing", _w_wing),
    ("color_wrap", _color_wrap),
    ("color_trap", _color_trap),
    ("xy_chain", _xy_chain),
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
