"""Independent Bargeway solver for the tests (no shared code with game/js/engine.js).

A state is the tuple of every piece's top-left cell. A move slides one piece 1..k cells in one
direction (barges along their length, ferries any way) while every cell it enters is water. The
goal: the gold barge (piece 0) touches the gate, and when the basin has a winch, a boat stands on
it. Breadth-first search gives the fewest moves. Cells are bits of one integer, so a move costs a
few integer operations.
"""

from collections import deque

DR = (-1, 0, 1, 0)
DC = (0, 1, 0, -1)


class Basin:
    def __init__(self, level):
        n = self.n = level["n"]
        self.posts = frozenset(level["posts"])
        self.winch = level.get("winch", -1)
        if self.winch is None:
            self.winch = -1
        self.kinds = [p[0] for p in level["pieces"]]
        self.lens = [p[1] for p in level["pieces"]]
        self.horiz = [bool(p[2]) for p in level["pieces"]]
        self.start = tuple(level["start"])
        side, lane = level["gate"]
        glen = self.lens[0]
        # the gold barge's top-left cell when its bow touches the gate
        self.exit = {0: lane, 1: lane * n + n - glen, 2: (n - glen) * n + lane, 3: lane * n}[side]
        self.post_mask = 0
        for c in self.posts:
            self.post_mask |= 1 << c
        self.winch_bit = (1 << self.winch) if self.winch >= 0 else 0
        # per piece: anchor -> occupancy mask, and anchor -> list of (direction, [(enter_bit, anchor)])
        self.mask = []
        self.steps = []
        for i in range(len(self.lens)):
            masks, steps = {}, {}
            for a in range(n * n):
                cells = self._cells(i, a)
                if cells is None:
                    continue
                m = 0
                for c in cells:
                    m |= 1 << c
                masks[a] = m
            for a in masks:
                lst = []
                for d in self.directions(i):
                    seq = []
                    k = 1
                    while True:
                        na = self._shift(a, d, k)
                        if na is None or na not in masks:
                            break
                        enter = masks[na] & ~masks[self._shift(a, d, k - 1)]
                        seq.append((enter, na))
                        k += 1
                    if seq:
                        lst.append((d, seq))
                steps[a] = lst
            self.mask.append(masks)
            self.steps.append(steps)

    def _shift(self, a, d, k):
        n = self.n
        r, c = divmod(a, n)
        r, c = r + DR[d] * k, c + DC[d] * k
        if r < 0 or c < 0 or r >= n or c >= n:
            return None
        return r * n + c

    def _cells(self, i, a):
        n = self.n
        r, c = divmod(a, n)
        L = self.lens[i]
        if self.horiz[i]:
            if c + L > n:
                return None
            return [a + k for k in range(L)]
        if r + L > n:
            return None
        return [a + k * n for k in range(L)]

    def cells(self, i, a):
        return self._cells(i, a)

    def directions(self, i):
        if self.kinds[i] == "f":
            return (0, 1, 2, 3)
        return (1, 3) if self.horiz[i] else (0, 2)

    def occupancy(self, state):
        occ = self.post_mask
        mask = self.mask
        for i, a in enumerate(state):
            occ |= mask[i][a]
        return occ

    def occupied(self, state):
        occ = self.occupancy(state)
        return {c for c in range(self.n * self.n) if occ >> c & 1}

    def is_goal(self, state):
        if state[0] != self.exit:
            return False
        if not self.winch_bit:
            return True
        return bool(self.occupancy(state) & self.winch_bit)

    def moves(self, state):
        occ = self.occupancy(state)
        steps = self.steps
        for i, a in enumerate(state):
            for d, seq in steps[i][a]:
                k = 0
                for enter, na in seq:
                    if occ & enter:
                        break
                    k += 1
                    yield (i, d, k), state[:i] + (na,) + state[i + 1:]

    def neighbours(self, state):
        occ = self.occupancy(state)
        steps = self.steps
        out = []
        for i, a in enumerate(state):
            head, tail = state[:i], state[i + 1:]
            for _d, seq in steps[i][a]:
                for enter, na in seq:
                    if occ & enter:
                        break
                    out.append(head + (na,) + tail)
        return out

    def solve(self, start=None, cap=200000):
        """Fewest moves from `start` (default the level start) and the number of states seen."""
        s0 = self.start if start is None else tuple(start)
        if self.is_goal(s0):
            return 0, 1
        seen = {s0}
        frontier = [s0]
        depth = 0
        while frontier:
            depth += 1
            nxt = []
            for s in frontier:
                for t in self.neighbours(s):
                    if t in seen:
                        continue
                    if self.is_goal(t):
                        return depth, len(seen)
                    seen.add(t)
                    nxt.append(t)
            if len(seen) > cap:
                return -1, len(seen)
            frontier = nxt
        return -1, len(seen)

    def reachable(self, cap=200000):
        seen = {self.start}
        q = deque([self.start])
        while q:
            s = q.popleft()
            for t in self.neighbours(s):
                if t not in seen:
                    seen.add(t)
                    q.append(t)
            if len(seen) > cap:
                break
        return seen

    def distances(self, states):
        """Distance to the nearest goal for every state in a reachable set (moves are reversible)."""
        dist = {}
        frontier = []
        for s in states:
            if self.is_goal(s):
                dist[s] = 0
                frontier.append(s)
        d = 0
        while frontier:
            d += 1
            nxt = []
            for s in frontier:
                for t in self.neighbours(s):
                    if t not in dist:
                        dist[t] = d
                        nxt.append(t)
            frontier = nxt
        return dist

    def apply(self, state, mv):
        i, d, k = mv
        for m, t in self.moves(state):
            if m == (i, d, k):
                return t
        return None
