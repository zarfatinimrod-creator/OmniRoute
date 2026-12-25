"""Puzzle data for the Pencil and Paper set and the puzzle t-shirts.

Every puzzle drawn is made here first as plain data, checked here, and written to
puzzles.json so the verifier can check it again without trusting the drawing code.

Sudoku and nonogram logic is reused, read-only, from the sibling puzzle-books package
(income/puzzle-books) through a path shim; that package is not modified.
"""
import math
import os
import random
import sys
from collections import deque

_PB = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "puzzle-books")
if _PB not in sys.path:
    sys.path.insert(0, _PB)

from puzzlebooks import nonogram, sudoku  # noqa: E402

# ------------------------------------------------------------------ sudoku


def sudoku_puzzle(seed_text, level=2, min_givens=30, max_givens=34):
    """A sudoku with exactly one solution: (givens, solution) as 81-char strings."""
    for attempt in range(400):
        p = sudoku.make_puzzle("%s:%d" % (seed_text, attempt), level, min_givens, max_givens)
        if p:
            return p["givens"], p["solution"]
    raise RuntimeError("no sudoku found for " + seed_text)


def sudoku_candidates(grid):
    """Legal candidates of every empty cell of an 81-char grid ('0' = empty)."""
    vals = [int(c) for c in grid]
    out = {}
    for i, v in enumerate(vals):
        if v:
            continue
        r, c = divmod(i, 9)
        seen = set()
        for k in range(9):
            seen.add(vals[r * 9 + k])
            seen.add(vals[k * 9 + c])
        br, bc = 3 * (r // 3), 3 * (c // 3)
        for rr in range(br, br + 3):
            for cc in range(bc, bc + 3):
                seen.add(vals[rr * 9 + cc])
        out[i] = sorted(d for d in range(1, 10) if d not in seen)
    return out


def sudoku_in_progress(seed_text, rng, entered=14, marked=10):
    """A puzzle part way through: givens, some cells solved in pencil, and candidate
    marks (the legal candidates after the pencil entries) in some empty cells."""
    givens, solution = sudoku_puzzle(seed_text)
    empty = [i for i, ch in enumerate(givens) if ch == "0"]
    rng.shuffle(empty)
    entries = sorted(empty[:entered])
    state = list(givens)
    for i in entries:
        state[i] = solution[i]
    state = "".join(state)
    cands = sudoku_candidates(state)
    multi = sorted(i for i, v in cands.items() if len(v) >= 2)
    rng.shuffle(multi)
    marks = {i: cands[i] for i in sorted(multi[:marked])}
    return {
        "givens": givens,
        "solution": solution,
        "entries": {str(i): int(solution[i]) for i in entries},
        "marks": {str(i): v for i, v in marks.items()},
    }


# ------------------------------------------------------------------ mazes


class Maze:
    """A perfect maze on any graph of cells: a random spanning tree (depth-first),
    with the unique path between any two cells."""

    def __init__(self, cells, adj, rng, start=0):
        self.cells = list(cells)
        self.adj = adj
        seen = {start}
        stack = [start]
        self.passages = set()
        while stack:
            cur = stack[-1]
            nxt = [n for n in adj[cur] if n not in seen]
            if not nxt:
                stack.pop()
                continue
            n = nxt[rng.randrange(len(nxt))]
            seen.add(n)
            self.passages.add(frozenset((cur, n)))
            stack.append(n)
        if len(seen) != len(self.cells):
            raise ValueError("maze graph is not connected")

    def open(self, a, b):
        return frozenset((a, b)) in self.passages

    def distances(self, a):
        """Number of steps from cell a to every cell along the passages."""
        dist = {a: 0}
        q = deque([a])
        while q:
            cur = q.popleft()
            for n in self.adj[cur]:
                if n not in dist and self.open(cur, n):
                    dist[n] = dist[cur] + 1
                    q.append(n)
        return dist

    def path(self, a, b):
        prev = {a: None}
        q = deque([a])
        while q:
            cur = q.popleft()
            if cur == b:
                break
            for n in self.adj[cur]:
                if n not in prev and self.open(cur, n):
                    prev[n] = cur
                    q.append(n)
        out = [b]
        while out[-1] != a:
            out.append(prev[out[-1]])
        return out[::-1]


def circular_maze(rng, rings=9, base=6, core=1.0):
    """Cells (ring, index). Ring 0 is the centre disc; ring k has n_k cells, doubled
    when the cells grow wide. Radii: ring k spans core+k-1 .. core+k (ring 0: 0..core)."""
    counts = [1, base]
    for k in range(2, rings):
        n = counts[-1]
        width = TAU_ * (core + k - 0.5) / n
        counts.append(n * 2 if width > 2.0 else n)
    cells = [(k, j) for k in range(rings) for j in range(counts[k])]
    adj = {c: [] for c in cells}

    def link(a, b):
        adj[a].append(b)
        adj[b].append(a)

    for k in range(1, rings):
        n = counts[k]
        for j in range(n):
            if n > 1:
                link((k, j), (k, (j + 1) % n))
            if k == 1:
                link((0, 0), (1, j))
            else:
                ratio = n // counts[k - 1]
                link((k - 1, j // ratio), (k, j))
    for c in adj:
        adj[c] = sorted(set(adj[c]))
    maze = Maze(cells, adj, rng, start=(rings - 1, rng.randrange(counts[-1])))
    # the goal is the centre; the way in is the outer cell with the longest route to it
    dist = maze.distances((0, 0))
    outer = [(rings - 1, j) for j in range(counts[-1])]
    far = max(dist[c] for c in outer)
    ties = [c for c in outer if dist[c] == far]
    entrance, exit_ = ties[rng.randrange(len(ties))], (0, 0)
    return {
        "kind": "circular",
        "rings": rings,
        "counts": counts,
        "core": core,
        "maze": maze,
        "entrance": entrance,
        "exit": exit_,
        "path": maze.path(entrance, exit_),
    }


TAU_ = math.tau


def hex_maze(rng, cols=13, rows=11):
    """Pointy-top hexagons in offset rows (odd rows shifted right). Cell (r, c)."""
    cells = [(r, c) for r in range(rows) for c in range(cols)]
    adj = {cell: [] for cell in cells}
    for r, c in cells:
        for nr, nc in hex_neighbours(r, c):
            if 0 <= nr < rows and 0 <= nc < cols:
                adj[(r, c)].append((nr, nc))
    for k in adj:
        adj[k] = sorted(adj[k])
    maze = Maze(cells, adj, rng, start=(0, 0))
    entrance, exit_ = (0, rng.randrange(cols // 3)), (rows - 1, cols - 1 - rng.randrange(cols // 3))
    return {
        "kind": "hex",
        "rows": rows,
        "cols": cols,
        "maze": maze,
        "entrance": entrance,
        "exit": exit_,
        "path": maze.path(entrance, exit_),
    }


def hex_neighbours(r, c):
    """Neighbours in the order of the six sides of a pointy-top hexagon, starting with
    the right side and going clockwise on screen (y down)."""
    odd = r % 2
    return [
        (r, c + 1),
        (r + 1, c + odd),
        (r + 1, c - 1 + odd),
        (r, c - 1),
        (r - 1, c - 1 + odd),
        (r - 1, c + odd),
    ]


def heart_maze(rng, n=19):
    """A square-grid maze inside a heart curve. Cell (r, c) on an n x n grid."""
    inside = set()
    for r in range(n):
        for c in range(n):
            x = (c + 0.5) / n * 2.6 - 1.3
            y = 1.25 - (r + 0.5) / n * 2.5
            if (x * x + y * y - 1) ** 3 - x * x * y ** 3 <= 0:
                inside.add((r, c))
    # keep the largest 4-connected component
    best = set()
    left = set(inside)
    while left:
        seed = left.pop()
        comp = {seed}
        q = [seed]
        while q:
            r, c = q.pop()
            for nb in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
                if nb in left:
                    left.discard(nb)
                    comp.add(nb)
                    q.append(nb)
        if len(comp) > len(best):
            best = comp
    cells = sorted(best)
    adj = {cell: [] for cell in cells}
    for r, c in cells:
        for nb in ((r - 1, c), (r, c - 1), (r, c + 1), (r + 1, c)):
            if nb in best:
                adj[(r, c)].append(nb)
    maze = Maze(cells, adj, rng, start=cells[0])
    # entrance: the top cell of the left lobe; exit: the bottom tip
    left_lobe = [cell for cell in cells if cell[1] < n // 2]
    entrance = min(left_lobe, key=lambda rc: (rc[0], rc[1]))
    exit_ = max(cells, key=lambda rc: (rc[0], -abs(rc[1] - n // 2)))
    return {
        "kind": "heart",
        "n": n,
        "maze": maze,
        "entrance": entrance,
        "exit": exit_,
        "path": maze.path(entrance, exit_),
    }


def maze_record(m):
    """JSON-ready data of a maze."""
    maze = m["maze"]
    rec = {k: v for k, v in m.items() if k not in ("maze", "path", "entrance", "exit")}
    rec["cells"] = [list(c) if isinstance(c, tuple) else c for c in maze.cells]
    rec["passages"] = sorted(sorted(list(c) for c in p) for p in maze.passages)
    rec["entrance"] = list(m["entrance"])
    rec["exit"] = list(m["exit"])
    rec["path"] = [list(c) for c in m["path"]]
    return rec


def check_maze_record(rec):
    """Problems with a maze record (empty list = perfect maze, valid unique path)."""
    problems = []
    cells = [tuple(c) for c in rec["cells"]]
    cellset = set(cells)
    passages = [tuple(tuple(c) for c in p) for p in rec["passages"]]
    if len(passages) != len(cells) - 1:
        problems.append("passages %d != cells-1 %d" % (len(passages), len(cells) - 1))
    adj = {c: [] for c in cells}
    for a, b in passages:
        if a not in cellset or b not in cellset:
            problems.append("passage to unknown cell")
            continue
        adj[a].append(b)
        adj[b].append(a)
    seen = {cells[0]}
    q = [cells[0]]
    while q:
        cur = q.pop()
        for n in adj[cur]:
            if n not in seen:
                seen.add(n)
                q.append(n)
    if len(seen) != len(cells):
        problems.append("maze not connected")
    path = [tuple(c) for c in rec["path"]]
    if path[0] != tuple(rec["entrance"]) or path[-1] != tuple(rec["exit"]):
        problems.append("path does not join entrance and exit")
    for a, b in zip(path, path[1:]):
        if b not in adj.get(a, []):
            problems.append("path crosses a wall")
            break
    if len(set(path)) != len(path):
        problems.append("path repeats a cell")
    # in a tree a simple path between two cells is unique; with the checks above it is it
    if rec["kind"] == "circular":
        # one opening in the outer wall, the goal in the centre cell, and the opening is
        # the one with the longest route to the centre
        if not _on_boundary(rec, tuple(rec["entrance"])) or tuple(rec["exit"]) != (0, 0):
            problems.append("circular maze must run from the outer wall to the centre")
        dist = {(0, 0): 0}
        q = [(0, 0)]
        while q:
            cur = q.pop()
            for n in adj.get(cur, []):
                if n not in dist:
                    dist[n] = dist[cur] + 1
                    q.append(n)
        outer = [c for c in cells if _on_boundary(rec, c)]
        if outer and dist.get(tuple(rec["entrance"]), -1) != max(dist.get(c, -1) for c in outer):
            problems.append("entrance is not the outer cell farthest from the centre")
    elif not _on_boundary(rec, tuple(rec["entrance"])) or not _on_boundary(rec, tuple(rec["exit"])):
        problems.append("opening not on the boundary")
    return problems


def _on_boundary(rec, cell):
    kind = rec["kind"]
    if kind == "circular":
        return cell[0] == rec["rings"] - 1
    if kind == "hex":
        r, c = cell
        return r in (0, rec["rows"] - 1) or c in (0, rec["cols"] - 1)
    if kind == "heart":
        cells = set(tuple(c) for c in rec["cells"])
        r, c = cell
        return any(nb not in cells for nb in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)))
    return False


# ------------------------------------------------------------------ crossword grid


def crossword_grid(rng, n=15, blacks=(34, 42), tries=4000):
    """A blank crossword grid: 180-degree symmetric, white cells connected, every word
    (run of white cells) at least 3 long. Returns rows of '#' (black) and '.' (white)."""
    target = rng.randint(*blacks)
    best = None
    for _restart in range(12):
        g = [[False] * n for _ in range(n)]
        count = 0
        for _ in range(tries):
            if count >= target:
                break
            # of a few random white cells, block the one on the longest runs
            r, c = max(
                ((rng.randrange(n), rng.randrange(n)) for _k in range(6)),
                key=lambda rc: _runs_through(g, rc[0], rc[1]),
            )
            r2, c2 = n - 1 - r, n - 1 - c
            if g[r][c]:
                continue
            g[r][c] = g[r2][c2] = True
            if crossword_ok(g):
                count += 1 if (r, c) == (r2, c2) else 2
            else:
                g[r][c] = g[r2][c2] = False
        if count >= target - 2:
            rows = ["".join("#" if v else "." for v in row) for row in g]
            if not crossword_problems(rows) and (best is None or max_run(rows) < max_run(best)):
                best = rows
    if best:
        return best
    raise RuntimeError("no crossword grid")


def _runs_through(g, r, c):
    """Length of the across run plus the down run through a white cell (0 if black)."""
    n = len(g)
    if g[r][c]:
        return 0
    total = 0
    for dr, dc in ((0, 1), (1, 0)):
        k = 1
        for sign in (1, -1):
            rr, cc = r + sign * dr, c + sign * dc
            while 0 <= rr < n and 0 <= cc < n and not g[rr][cc]:
                k += 1
                rr, cc = rr + sign * dr, cc + sign * dc
        total += k
    return total


def max_run(rows):
    best = 0
    for line in list(rows) + ["".join(col) for col in zip(*rows)]:
        for run in line.split("#"):
            best = max(best, len(run))
    return best


def crossword_ok(g):
    rows = ["".join("#" if v else "." for v in row) for row in g]
    return not crossword_problems(rows)


def crossword_problems(rows):
    n = len(rows)
    problems = []
    for r in range(n):
        for c in range(n):
            if rows[r][c] != rows[n - 1 - r][n - 1 - c]:
                problems.append("not symmetric")
                return problems
    for line in list(rows) + ["".join(col) for col in zip(*rows)]:
        for run in line.split("#"):
            if 0 < len(run) < 3:
                problems.append("word shorter than 3")
                return problems
    whites = [(r, c) for r in range(n) for c in range(n) if rows[r][c] == "."]
    if not whites:
        return ["no white cells"]
    seen = {whites[0]}
    q = [whites[0]]
    while q:
        r, c = q.pop()
        for nr, nc in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
            if 0 <= nr < n and 0 <= nc < n and rows[nr][nc] == "." and (nr, nc) not in seen:
                seen.add((nr, nc))
                q.append((nr, nc))
    if len(seen) != len(whites):
        problems.append("white cells not connected")
    return problems


def crossword_numbers(rows):
    """Standard numbering: a white cell starting an across or a down word gets the next
    number, reading row by row. Returns {(r, c): number}."""
    n = len(rows)
    out = {}
    k = 0
    for r in range(n):
        for c in range(n):
            if rows[r][c] != ".":
                continue
            across = (c == 0 or rows[r][c - 1] == "#") and c + 1 < n and rows[r][c + 1] == "."
            down = (r == 0 or rows[r - 1][c] == "#") and r + 1 < n and rows[r + 1][c] == "."
            if across or down:
                k += 1
                out[(r, c)] = k
    return out


# ------------------------------------------------------------------ magic squares

_FAMOUS_4 = (16, 3, 2, 13, 5, 10, 11, 8, 9, 6, 7, 12, 4, 15, 14, 1)


def _dihedral(sq, n):
    grids = []
    g = [list(sq[r * n:(r + 1) * n]) for r in range(n)]
    for _ in range(4):
        g = [list(row) for row in zip(*g[::-1])]
        grids.append(tuple(v for row in g for v in row))
        grids.append(tuple(v for row in g for v in row[::-1]))
    return set(grids)


def magic_square_4(rng):
    """A random 4x4 magic square of 1..16 (sum 34) found by backtracking, never one of
    the eight positions of the best known historical square."""
    famous = _dihedral(_FAMOUS_4, 4)
    target = 34
    for _ in range(200):
        nums = list(range(1, 17))
        rng.shuffle(nums)
        sq = [0] * 16
        used = [False] * 17

        def ok_partial(i):
            r, c = divmod(i, 4)
            if c == 3 and sum(sq[r * 4:r * 4 + 4]) != target:
                return False
            if r == 3 and sum(sq[c::4]) != target:
                return False
            if i == 15 and sum(sq[0::5]) != target:
                return False
            if i == 12 and sq[3] + sq[6] + sq[9] + sq[12] != target:
                return False
            if c < 3 and sum(sq[r * 4:r * 4 + c + 1]) >= target:
                return False
            return True

        def fill(i):
            if i == 16:
                return True
            for v in nums:
                if not used[v]:
                    sq[i] = v
                    used[v] = True
                    if ok_partial(i) and fill(i + 1):
                        return True
                    used[v] = False
            sq[i] = 0
            return False

        if fill(0) and tuple(sq) not in famous:
            return sq
    raise RuntimeError("no magic square")


def magic_square_3(rng):
    """The 3x3 magic square of 1..9 (there is only one, up to rotation and reflection),
    in one of its eight positions."""
    base = (2, 7, 6, 9, 5, 1, 4, 3, 8)
    options = sorted(_dihedral(base, 3))
    return list(options[rng.randrange(len(options))])


def magic_problems(sq):
    n = int(round(len(sq) ** 0.5))
    if n * n != len(sq) or sorted(sq) != list(range(1, n * n + 1)):
        return ["numbers are not 1..n*n, each once"]
    target = n * (n * n + 1) // 2
    lines = [sq[r * n:(r + 1) * n] for r in range(n)] + [sq[c::n] for c in range(n)]
    lines += [[sq[i * n + i] for i in range(n)], [sq[i * n + n - 1 - i] for i in range(n)]]
    return [] if all(sum(l) == target for l in lines) else ["sums differ"]


# ------------------------------------------------------------------ tangram

# the seven pieces on a square of side 4 (y down), areas 4 4 2 1 1 2 2
TANGRAM = {
    "large-1": [(0, 0), (4, 0), (2, 2)],
    "large-2": [(0, 0), (2, 2), (0, 4)],
    "medium": [(4, 2), (4, 4), (2, 4)],
    "small-1": [(4, 0), (4, 2), (3, 1)],
    "square": [(3, 1), (4, 2), (3, 3), (2, 2)],
    "small-2": [(2, 2), (3, 3), (1, 3)],
    "parallelogram": [(1, 3), (3, 3), (2, 4), (0, 4)],
}
TANGRAM_KIND = {
    "large-1": "large",
    "large-2": "large",
    "medium": "medium",
    "small-1": "small",
    "small-2": "small",
    "square": "square",
    "parallelogram": "parallelogram",
}

# a swan from the seven pieces (y up while designing, flipped on drawing)
# y up. The body narrows to a raised tail on the left, the neck rises from the breast, and
# the beak hangs from the head pointing forward and down
TANGRAM_SWAN = {
    "large-1": [(0, 2), (2, 0), (4, 2)],
    "large-2": [(2, 0), (6, 0), (4, 2)],
    "medium": [(4, 2), (6, 0), (6, 2)],
    "small-1": [(4, 2), (6, 2), (5, 3)],
    "parallelogram": [(5, 3), (6, 2), (6, 4), (5, 5)],
    "square": [(5, 5), (6, 4), (7, 5), (6, 6)],
    "small-2": [(6, 4), (8, 4), (7, 5)],
}


def _sides(pts):
    return sorted(round(math.dist(pts[i], pts[(i + 1) % len(pts)]), 6) for i in range(len(pts)))


def _area(pts):
    s = 0.0
    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        s += x0 * y1 - x1 * y0
    return abs(s) / 2


def tangram_problems(pieces):
    """pieces: {name: polygon points}. Checks the seven kinds, area ratio 4:4:2:1:1:2:2,
    congruence with the standard pieces (same side lengths and area) and overlaps."""
    from shapely.geometry import Polygon

    problems = []
    if sorted(pieces) != sorted(TANGRAM):
        return ["not the seven tangram pieces"]
    unit = _area(pieces["small-1"])
    for name, pts in pieces.items():
        ref = TANGRAM[name]
        scale = math.sqrt(_area(pts) / _area(ref)) if _area(ref) else 0
        want = [round(s * scale, 6) for s in _sides(ref)]
        got = _sides(pts)
        if len(got) != len(want) or any(abs(a - b) > 1e-3 * max(1, b) for a, b in zip(got, want)):
            problems.append("%s is not a %s" % (name, TANGRAM_KIND[name]))
        ratio = _area(pts) / unit
        expect = _area(ref) / _area(TANGRAM["small-1"])
        if abs(ratio - expect) > 1e-3:
            problems.append("%s area ratio %.3f != %.0f" % (name, ratio, expect))
    names = sorted(pieces)
    polys = {k: Polygon(pieces[k]) for k in names}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            ov = polys[a].intersection(polys[b]).area
            if ov > 0.001 * min(polys[a].area, polys[b].area):
                problems.append("%s overlaps %s" % (a, b))
    return problems


# ------------------------------------------------------------------ dots and boxes


def dots_and_boxes(rng, n=6, moves=34):
    """A game in progress on n x n dots: random but sensible play (a player takes a box
    when it can, otherwise avoids giving one away when possible). Returns lines and the
    boxes owned by player 0 or 1. A box is owned iff its four sides are drawn."""
    lines = []
    drawn = set()
    owner = {}
    allx = [("h", r, c) for r in range(n) for c in range(n - 1)] + [
        ("v", r, c) for r in range(n - 1) for c in range(n)
    ]

    def box_sides(r, c):
        return [("h", r, c), ("h", r + 1, c), ("v", r, c), ("v", r, c + 1)]

    def boxes_of(line):
        kind, r, c = line
        out = []
        if kind == "h":
            for br in (r - 1, r):
                if 0 <= br < n - 1:
                    out.append((br, c))
        else:
            for bc in (c - 1, c):
                if 0 <= bc < n - 1:
                    out.append((r, bc))
        return out

    def count(b):
        return sum(1 for s in box_sides(*b) if s in drawn)

    player = 0
    for _ in range(moves):
        free = [l for l in allx if l not in drawn]
        if not free:
            break
        taking = [l for l in free if any(count(b) == 3 for b in boxes_of(l))]
        safe = [l for l in free if all(count(b) < 2 for b in boxes_of(l))]
        pool = taking or safe or free
        line = pool[rng.randrange(len(pool))]
        drawn.add(line)
        lines.append({"line": list(line), "player": player})
        took = False
        for b in boxes_of(line):
            if count(b) == 4 and b not in owner:
                owner[b] = player
                took = True
        if not took:
            player = 1 - player
    return {
        "n": n,
        "lines": lines,
        "boxes": sorted([[r, c, p] for (r, c), p in owner.items()]),
    }


def dots_problems(rec):
    n = rec["n"]
    drawn = set(tuple(l["line"]) for l in rec["lines"])
    owned = {(r, c) for r, c, _p in rec["boxes"]}
    problems = []
    for r in range(n - 1):
        for c in range(n - 1):
            full = all(
                s in drawn for s in [("h", r, c), ("h", r + 1, c), ("v", r, c), ("v", r, c + 1)]
            )
            if full != ((r, c) in owned):
                problems.append("box %d,%d owner does not match its sides" % (r, c))
    return problems


# ------------------------------------------------------------------ nonograms

TEACUP = [
    "...#....#....#.",
    "....#....#..#..",
    "...#....#....#.",
    "...............",
    ".############..",
    ".##############",
    ".############.#",
    ".############.#",
    ".##############",
    "..##########...",
    "...########....",
    "....######.....",
    "...............",
    "###############",
    "..###########..",
]

CAT = [
    "..#.....#......",
    "..##...##......",
    "..#######......",
    "..#.#.#.#......",
    "..#######......",
    "...#####.......",
    "..#######......",
    ".#########.....",
    ".#########...#.",
    ".##########..#.",
    ".##########..#.",
    ".###########.#.",
    ".############..",
    "..##########...",
    ".############..",
]


def nonogram_data(picture):
    grid = nonogram.parse(picture)
    rows, cols = nonogram.clues(grid)
    return grid, [list(r) for r in rows], [list(c) for c in cols]


def nonogram_partial(picture, fraction=0.5):
    """The grid after the line solver has done about `fraction` of its steps:
    a believable half-solved state. Values: 1 filled, 0 crossed out, -1 unknown."""
    grid, rows, cols = nonogram_data(picture)
    _solved, steps, _ = nonogram.solve(rows, cols, record=True)
    h, w = len(rows), len(cols)
    state = [[nonogram.UNKNOWN] * w for _ in range(h)]
    total = h * w
    for step in steps:
        kind, n1 = step["line"]
        n = n1 - 1
        for i, v in enumerate(step["after"]):
            if kind == "row":
                state[n][i] = v
            else:
                state[i][n] = v
        known = sum(1 for row in state for v in row if v != nonogram.UNKNOWN)
        if known >= fraction * total:
            break
    return state


def nonogram_problems(picture, rows, cols):
    grid, want_rows, want_cols = nonogram_data(picture)
    problems = []
    if [list(r) for r in rows] != want_rows or [list(c) for c in cols] != want_cols:
        problems.append("clues do not match the picture")
    solved, _steps, _ = nonogram.solve(want_rows, want_cols)
    if not nonogram.finished(solved) or solved != grid:
        problems.append("line solver does not finish to the picture")
    return problems


def random_seeded(seed, name):
    return random.Random("%s:%s" % (seed, name))
