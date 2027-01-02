"""Perfect mazes on a square grid, optionally clipped to a shape.

A perfect maze is a spanning tree of the cells: exactly one path joins any two
cells, so the path from START to FINISH is the one intended path. Cells are
(row, col) with row 0 at the top. Start and finish sit in the extreme row or column
of the shape on their side, so the opening and its picture face open space.
"""
import hashlib
import json
from collections import deque

SIDES = {"left": (0, -1), "right": (0, 1), "top": (-1, 0), "bottom": (1, 0)}
MIN_RATIO = 1.5


def rect_mask(cols, rows):
    return frozenset((r, c) for r in range(rows) for c in range(cols))


def circle_mask(n):
    """Cells whose centres lie inside a circle n cells across."""
    half = n / 2.0
    return frozenset((r, c) for r in range(n) for c in range(n)
                     if (r + 0.5 - half) ** 2 + (c + 0.5 - half) ** 2 <= (half * 0.98) ** 2)


def triangle_mask(cols, rows):
    """Cells inside a triangle pointing up (a hamantasch), apex at the top middle."""
    out = set()
    for r in range(rows):
        half = (0.5 + (cols - 1) * 0.5 * (r + 0.5) / rows) if rows > 1 else cols / 2
        for c in range(cols):
            if abs(c + 0.5 - cols / 2.0) <= half:
                out.add((r, c))
    return frozenset(out)


def party_mask(cols, rows):
    """Cells inside the party-mask outline of the drawings, minus the eye holes."""
    from shapely.geometry import Point

    from .art_purim import mask_shape

    outer, holes = mask_shape()
    x0, y0, x1, y1 = outer.bounds
    out = set()
    for r in range(rows):
        for c in range(cols):
            x = x0 + (c + 0.5) / cols * (x1 - x0)
            y = y1 - (r + 0.5) / rows * (y1 - y0)
            p = Point(x, y)
            if outer.contains(p) and not holes.buffer(1.0).contains(p):
                out.add((r, c))
    return frozenset(_largest_part(out))


def neighbours(cell, cells):
    r, c = cell
    for dr, dc in ((0, 1), (1, 0), (0, -1), (-1, 0)):
        n = (r + dr, c + dc)
        if n in cells:
            yield n


def _largest_part(cells):
    cells = set(cells)
    best = set()
    while cells:
        seed = next(iter(cells))
        part, todo = {seed}, [seed]
        while todo:
            for n in neighbours(todo.pop(), cells):
                if n not in part:
                    part.add(n)
                    todo.append(n)
        cells -= part
        if len(part) > len(best):
            best = part
    return best


def connected(cells):
    return len(_largest_part(cells)) == len(cells) > 0


def edge(a, b):
    return frozenset((tuple(a), tuple(b)))


def generate(cells, rng):
    """Passages of a perfect maze over `cells`: a randomised depth-first search, which
    makes long winding corridors. Returns a set of frozenset({cell, cell})."""
    cells = frozenset(cells)
    order = sorted(cells)
    start = order[rng.randrange(len(order))]
    seen, stack, passages = {start}, [start], set()
    while stack:
        cell = stack[-1]
        options = [n for n in sorted(neighbours(cell, cells)) if n not in seen]
        if not options:
            stack.pop()
            continue
        nxt = options[rng.randrange(len(options))]
        passages.add(edge(cell, nxt))
        seen.add(nxt)
        stack.append(nxt)
    return passages


def spanning(cells, passages):
    """True when the passages form a spanning tree of the cells (a perfect maze)."""
    cells = set(cells)
    if len(passages) != len(cells) - 1:
        return False
    graph = {c: [] for c in cells}
    for e in passages:
        a, b = tuple(e)
        if a not in graph or b not in graph or abs(a[0] - b[0]) + abs(a[1] - b[1]) != 1:
            return False
        graph[a].append(b)
        graph[b].append(a)
    start = next(iter(cells))
    seen, todo = {start}, [start]
    while todo:
        for n in graph[todo.pop()]:
            if n not in seen:
                seen.add(n)
                todo.append(n)
    return len(seen) == len(cells)


def solve(cells, passages, start, finish):
    """The path from start to finish (breadth-first search), as a list of cells."""
    graph = {c: [] for c in cells}
    for e in passages:
        a, b = tuple(e)
        graph[a].append(b)
        graph[b].append(a)
    start, finish = tuple(start), tuple(finish)
    back = {start: None}
    todo = deque([start])
    while todo:
        cell = todo.popleft()
        if cell == finish:
            break
        for n in sorted(graph[cell]):
            if n not in back:
                back[n] = cell
                todo.append(n)
    if finish not in back:
        return None
    path, cell = [], finish
    while cell is not None:
        path.append(cell)
        cell = back[cell]
    return path[::-1]


def extremes(cells, side):
    """Cells in the shape's outermost row or column on `side`."""
    if side in ("left", "right"):
        cols = [c for _, c in cells]
        edge_col = min(cols) if side == "left" else max(cols)
        return sorted(cell for cell in cells if cell[1] == edge_col)
    rows = [r for r, _ in cells]
    edge_row = min(rows) if side == "top" else max(rows)
    return sorted(cell for cell in cells if cell[0] == edge_row)


def manhattan(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def make(cells, rng, start_side, finish_side, min_ratio=MIN_RATIO, tries=400):
    """One maze over `cells` with its ends on the given sides and a solution at least
    `min_ratio` times longer than the straight distance between the ends."""
    cells = frozenset(cells)
    if not connected(cells):
        raise ValueError("the shape is not connected")
    starts, finishes = extremes(cells, start_side), extremes(cells, finish_side)
    for _ in range(tries):
        passages = generate(cells, rng)
        a = starts[rng.randrange(len(starts))]
        b = finishes[rng.randrange(len(finishes))]
        if a == b:
            continue
        path = solve(cells, passages, a, b)
        if len(path) - 1 >= min_ratio * manhattan(a, b):
            return {
                "cells": [list(c) for c in sorted(cells)],
                "passages": sorted([list(min(tuple(e))) + list(max(tuple(e)))
                                    for e in passages]),
                "start": list(a), "finish": list(b),
                "start_side": start_side, "finish_side": finish_side,
                "solution": [list(c) for c in path],
            }
    raise RuntimeError("no maze met the rules in %d tries" % tries)


def _parts(m):
    cells = {tuple(c) for c in m["cells"]}
    passages = {edge(p[:2], p[2:]) for p in m["passages"]}
    return cells, passages


def problems(m, min_ratio=MIN_RATIO):
    """Faults of a stored maze; empty when it is perfect, solved and fair."""
    faults = []
    cells, passages = _parts(m)
    if len(passages) != len(m["passages"]) or not spanning(cells, passages):
        faults.append("not a perfect maze (passages %d, cells %d)" % (len(m["passages"]),
                                                                       len(cells)))
        return faults
    start, finish = tuple(m["start"]), tuple(m["finish"])
    if start not in extremes(cells, m["start_side"]):
        faults.append("start is not on the %s edge" % m["start_side"])
    if finish not in extremes(cells, m["finish_side"]):
        faults.append("finish is not on the %s edge" % m["finish_side"])
    path = solve(cells, passages, start, finish)
    if [list(c) for c in path] != m["solution"]:
        faults.append("stored solution differs from the only path")
    if len(path) - 1 < min_ratio * manhattan(start, finish):
        faults.append("solution too short: %d steps for distance %d" % (
            len(path) - 1, manhattan(start, finish)))
    return faults


def walls(m):
    """Wall segments in cell units ((x0, y0), (x1, y1)), x = column, y = row (down).
    Every edge of a cell is a wall unless it is a passage or one of the two openings."""
    cells, passages = _parts(m)
    openings = {(tuple(m["start"]), m["start_side"]), (tuple(m["finish"]), m["finish_side"])}
    out = set()
    for r, c in cells:
        for side, (dr, dc) in SIDES.items():
            n = (r + dr, c + dc)
            if n in cells and edge((r, c), n) in passages:
                continue
            if ((r, c), side) in openings:
                continue
            if side == "top":
                seg = ((c, r), (c + 1, r))
            elif side == "bottom":
                seg = ((c, r + 1), (c + 1, r + 1))
            elif side == "left":
                seg = ((c, r), (c, r + 1))
            else:
                seg = ((c + 1, r), (c + 1, r + 1))
            out.add(seg)
    return sorted(out)


def merged_walls(m):
    """The same walls joined into the longest straight runs (cleaner to draw)."""
    segs = walls(m)
    horiz = {}
    vert = {}
    for (x0, y0), (x1, y1) in segs:
        if y0 == y1:
            horiz.setdefault(y0, []).append(x0)
        else:
            vert.setdefault(x0, []).append(y0)
    out = []
    for y, xs in sorted(horiz.items()):
        xs = sorted(xs)
        run = xs[0]
        for a, b in zip(xs, xs[1:] + [None]):
            if b != a + 1:
                out.append(((run, y), (a + 1, y)))
                run = b
    for x, ys in sorted(vert.items()):
        ys = sorted(ys)
        run = ys[0]
        for a, b in zip(ys, ys[1:] + [None]):
            if b != a + 1:
                out.append(((x, run), (x, a + 1)))
                run = b
    return out


def fingerprint(m):
    data = json.dumps([m["cells"], m["passages"], m["start"], m["finish"]], separators=(",", ":"))
    return hashlib.sha256(("maze:" + data).encode("ascii")).hexdigest()
