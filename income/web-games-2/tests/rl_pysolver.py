"""Independent Rootlace solver for the tests (no shared code with game/js/engine.js).

Counts the solutions of a garden as sets of joined edges by plain backtracking in reading order:
each square takes one of its distinct turns (fixed squares keep theirs), the arm toward the square
above and to the left must agree, nothing may point off the board or into a pebble, and a
union-find on the joined edges rejects loops, two seeds meeting and gold meeting violet. A complete
board is a solution when every group holds exactly one seed.
"""

N_, E_, S_, W_ = 1, 2, 4, 8


def rot(m):
    return ((m << 1) | (m >> 3)) & 15


def turns(m):
    out = []
    for _ in range(4):
        if m not in out:
            out.append(m)
        m = rot(m)
    return out


def solve(level, limit=2):
    w, h = level["w"], level["h"]
    n = w * h
    kinds, cols = level["k"], level["c"]
    pins = set(level["pins"])
    options = []
    for i in range(n):
        k = kinds[i]
        if k == "O":
            options.append([0])
        elif k == "X" or i in pins:
            options.append([level["sol"][i]])
        else:
            options.append(turns(level["sol"][i]))
    # node ids: cell i (a bridge's north-south pass) and n + i (a bridge's east-west pass)
    def node(i, horizontal):
        return n + i if kinds[i] == "X" and horizontal else i

    seeds_at = {i for i in range(n) if kinds[i] == "S"}
    colour = {i: int(cols[i]) for i in range(n) if cols[i] != "."}
    sols = []
    masks = [0] * n

    def find(par, x):
        while par[x] != x:
            x = par[x]
        return x

    def rec(i, par, seedc, colc):
        if len(sols) >= limit:
            return
        if i == n:
            roots = set()
            for c in range(n):
                if kinds[c] == "O":
                    continue
                roots.add(find(par, c))
                if kinds[c] == "X":
                    roots.add(find(par, n + c))
            if all(seedc.get(r, 0) == 1 for r in roots):
                sols.append(tuple(masks))
            return
        r, c = divmod(i, w)
        for m in options[i]:
            if r == 0 and m & N_:
                continue
            if r == h - 1 and m & S_:
                continue
            if c == 0 and m & W_:
                continue
            if c == w - 1 and m & E_:
                continue
            up = masks[i - w] if r > 0 else 0
            left = masks[i - 1] if c > 0 else 0
            if r > 0 and bool(m & N_) != bool(up & S_):
                continue
            if c > 0 and bool(m & W_) != bool(left & E_):
                continue
            p2, s2, c2 = list(par), dict(seedc), dict(colc)
            ok = True
            joins = []
            if m & N_:
                joins.append((node(i, False), node(i - w, False)))
            if m & W_:
                joins.append((node(i, True), node(i - 1, True)))
            for a, b in joins:
                ra, rb = find(p2, a), find(p2, b)
                if ra == rb:
                    ok = False
                    break
                p2[ra] = rb
                s2[rb] = s2.get(rb, 0) + s2.pop(ra, 0)
                c2[rb] = c2.get(rb, 0) | c2.pop(ra, 0)
                if s2[rb] > 1 or c2[rb] == 3:
                    ok = False
                    break
            if not ok:
                continue
            masks[i] = m
            rec(i + 1, p2, s2, c2)
            masks[i] = 0

    par = list(range(2 * n))
    seedc = {i: 1 for i in seeds_at}
    colc = {i: 1 << colour[i] for i in colour}
    rec(0, par, seedc, colc)
    return sols
