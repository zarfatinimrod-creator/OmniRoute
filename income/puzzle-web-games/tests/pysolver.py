"""Independent Margin Line solver in Python (written apart from the JS engine, bitmask based).

count_solutions(puzzle, limit=2) -> (count, solutions, nodes)
A puzzle is the dict stored in levels.js: size, doors [[r, c, side], ...], rows, cols, marks
[[r, c, 't'|'s'], ...]. Sides and directions: 0 up, 1 right, 2 down, 3 left.
"""

import json
import re
import sys

STEP = ((-1, 0), (0, 1), (1, 0), (0, -1))


def count_solutions(p, limit=2, node_budget=20_000_000):
    n = p["size"]
    w = n + 1  # one guard column per row so bit shifts never wrap
    rows = list(p["rows"])
    cols = list(p["cols"])
    total = sum(rows)
    if total != sum(cols) or total < 2:
        return 0, [], 0
    (ar, ac, sa), (br, bc, sb) = p["doors"]
    if (ar, ac) == (br, bc):
        return 0, [], 0
    marks = {(r, c): k for r, c, k in p.get("marks", [])}

    def bit(r, c):
        return 1 << (r * w + c)

    full = 0
    row_mask = [0] * n
    col_mask = [0] * n
    for r in range(n):
        for c in range(n):
            full |= bit(r, c)
            row_mask[r] |= bit(r, c)
            col_mask[c] |= bit(r, c)
    b_bit = bit(br, bc)
    mark_mask = 0
    for (r, c) in marks:
        mark_mask |= bit(r, c)

    def spread(m):
        return ((m << 1) | (m >> 1) | (m << w) | (m >> w)) & full

    state = {"nodes": 0}
    sols = []
    path = [(ar, ac)]
    visited = bit(ar, ac)
    rows[ar] -= 1
    cols[ac] -= 1

    def allowed_mask():
        m = full & ~visited
        for i in range(n):
            if rows[i] == 0:
                m &= ~row_mask[i]
            if cols[i] == 0:
                m &= ~col_mask[i]
        return m

    def possible(r, c, remaining):
        if abs(r - br) + abs(c - bc) > remaining:
            return False
        allowed = allowed_mask()
        if not allowed & b_bit:
            return False
        inner = allowed & ~b_bit
        reach = bit(r, c)
        while True:
            grown = (reach | spread(reach)) & (inner | bit(r, c))
            if grown == reach:
                break
            reach = grown
        reach &= ~bit(r, c)
        touches_b = bool(spread(reach | bit(r, c)) & b_bit)
        if not touches_b:
            return False
        reach_all = reach | b_bit
        if reach_all.bit_count() < remaining:
            return False
        for i in range(n):
            if (reach_all & row_mask[i]).bit_count() < rows[i]:
                return False
            if (reach_all & col_mask[i]).bit_count() < cols[i]:
                return False
        if mark_mask & ~visited & ~reach_all:
            return False
        return True

    def kind(din, dout):
        return "s" if din == dout else "t"

    def walk(r, c, din, remaining):
        nonlocal visited
        state["nodes"] += 1
        if state["nodes"] > node_budget:
            raise RuntimeError("node budget exceeded")
        mk = marks.get((r, c))
        if (r, c) == (br, bc):
            if mk and kind(din, sb) != mk:
                return
            if mark_mask & ~visited:
                return
            sols.append(list(path))
            return
        for dout in range(4):
            if dout == (din + 2) % 4:
                continue
            if mk and kind(din, dout) != mk:
                continue
            nr, nc = r + STEP[dout][0], c + STEP[dout][1]
            if not (0 <= nr < n and 0 <= nc < n):
                continue
            b = bit(nr, nc)
            if visited & b or rows[nr] == 0 or cols[nc] == 0:
                continue
            at_b = (nr, nc) == (br, bc)
            if at_b != (remaining == 1):
                continue
            visited |= b
            rows[nr] -= 1
            cols[nc] -= 1
            path.append((nr, nc))
            if at_b or possible(nr, nc, remaining - 1):
                walk(nr, nc, dout, remaining - 1)
            path.pop()
            visited &= ~b
            rows[nr] += 1
            cols[nc] += 1
            if len(sols) >= limit:
                return

    if rows[ar] >= 0 and cols[ac] >= 0 and possible(ar, ac, total - 1):
        walk(ar, ac, (sa + 2) % 4, total - 1)
    return len(sols), [[r * n + c for r, c in s] for s in sols], state["nodes"]


def load_levels(path):
    """Read the JSON object out of levels.js without executing it."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    m = re.search(r"var QPP_LEVELS = (\{.*?\});\n", text, re.S)
    return json.loads(m.group(1))


if __name__ == "__main__":
    data = load_levels(sys.argv[1])
    for lv in data["levels"]:
        cnt, sols, nodes = count_solutions(lv)
        print(lv["id"], cnt, nodes, sols and sols[0] == lv["solution"])
