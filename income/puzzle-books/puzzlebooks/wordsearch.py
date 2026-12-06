"""Word-search grids: placement, filler letters, and the checks that make a grid fair.

A fair grid holds every listed word exactly once, holds no other word from the
book's word list by accident, and holds no word from the offensive-word list
unless it sits wholly inside one listed word (a real bird is called Dickcissel).
"""
import codecs
import hashlib
import os
import re

# name -> (row step, column step)
DIRECTIONS = {
    "right": (0, 1),
    "down": (1, 0),
    "down-right": (1, 1),
    "up-right": (-1, 1),
    "left": (0, -1),
    "up": (-1, 0),
    "up-left": (-1, -1),
    "down-left": (1, -1),
}
BANDS = {
    1: ["right", "down"],
    2: ["right", "down", "down-right", "up-right"],
    3: list(DIRECTIONS),
}
AXIS = {"right": 0, "left": 0, "down": 1, "up": 1, "down-right": 2, "up-left": 2,
        "up-right": 3, "down-left": 3}
DIAGONAL = {"down-right", "up-right", "up-left", "down-left"}
BACKWARD = {"left", "up", "up-left", "down-left"}
# What a band asks for, best first: at least this many (diagonal words, backward
# words, words on the less used of the two straight axes). Bird names are long, so
# the builder tries the first rule and eases down the list when a set of names
# cannot be laid out that way.
QUOTAS = {
    1: [(0, 0, 4), (0, 0, 3), (0, 0, 2), (0, 0, 1), (0, 0, 0)],
    2: [(3, 0, 0), (2, 0, 0), (1, 0, 0)],
    3: [(3, 4, 0), (2, 4, 0), (2, 3, 0), (1, 2, 0)],
}
STRAIGHT_AXIS = {"right": 0, "left": 0, "down": 1, "up": 1}
MAX_TWINS = 2  # same letter side by side in two parallel words, at most this often
MAX_SHARED = 3
MIN_LEN, MAX_LEN = 4, 15


def hidden_form(name):
    """How a name is written in the grid: capitals, no spaces, hyphens or apostrophes."""
    text = re.sub(r"[^A-Za-z]", "", name).upper()
    if not MIN_LEN <= len(text) <= MAX_LEN:
        raise ValueError("%r hides as %d letters; allowed %d-%d" % (name, len(text), MIN_LEN, MAX_LEN))
    return text


def load_blocklist(path=None):
    """Offensive words, stored ROT13 so the repository does not show them in clear."""
    path = path or os.path.join(os.path.dirname(__file__), "blocklist.rot13.txt")
    words = []
    with open(path, encoding="ascii") as handle:
        for line in handle:
            line = line.strip()
            if line and not line.startswith("#"):
                words.append(codecs.decode(line, "rot13").upper())
    return sorted(set(words))


def lines_of(size):
    """Every straight line of cells in the grid, in the 4 forward directions."""
    out = []
    for r in range(size):
        out.append([(r, c) for c in range(size)])
    for c in range(size):
        out.append([(r, c) for r in range(size)])
    for shift in range(-(size - 1), size):
        diag = [(r, r - shift) for r in range(size) if 0 <= r - shift < size]
        if len(diag) >= 2:
            out.append(diag)
        anti = [(r, shift + size - 1 - r) for r in range(size) if 0 <= shift + size - 1 - r < size]
        if len(anti) >= 2:
            out.append(anti)
    return out


def readings(grid):
    """Every line of the grid read both ways: a list of (cells, text)."""
    out = []
    for line in lines_of(len(grid)):
        text = "".join(grid[r][c] for r, c in line)
        out.append((line, text))
        out.append((line[::-1], text[::-1]))
    return out


def find_all(grid, word, lines=None):
    """Every place `word` can be read in any of the 8 directions, as lists of cells."""
    hits = []
    for cells, string in lines if lines is not None else readings(grid):
        start = string.find(word)
        while start >= 0:
            hits.append(cells[start:start + len(word)])
            start = string.find(word, start + 1)
    return hits


def word_cells(placement):
    dr, dc = DIRECTIONS[placement["direction"]]
    return [
        (placement["row"] + k * dr, placement["col"] + k * dc)
        for k in range(len(placement["word"]))
    ]


def _spots(grid, axes, word, name, size):
    """Every place `word` fits in direction `name`: a list of (shared letters, row,
    column). Words may cross but never run along the same line, and a word may not
    lie beside a parallel word with the same letters next to each other (COMMON
    under COMMON would show at a glance)."""
    dr, dc = DIRECTIONS[name]
    axis = AXIS[name]
    sides = ((dc, dr), (-dc, -dr)) if axis < 2 else ((0, 1), (1, 0), (0, -1), (-1, 0))
    spots = []
    for r in range(size):
        if not 0 <= r + dr * (len(word) - 1) < size:
            continue
        for c in range(size):
            if not 0 <= c + dc * (len(word) - 1) < size:
                continue
            shared = twins = 0
            for k, ch in enumerate(word):
                rr, cc = r + k * dr, c + k * dc
                cell = grid[rr][cc]
                if cell is not None:
                    if cell != ch or axis in axes[rr][cc]:
                        shared = -1
                        break
                    shared += 1
                for sr, sc in sides:
                    nr, nc = rr + sr, cc + sc
                    if 0 <= nr < size and 0 <= nc < size and grid[nr][nc] == ch \
                            and axis in axes[nr][nc]:
                        twins += 1
                        break
            if 0 <= shared <= MAX_SHARED and twins <= MAX_TWINS:
                spots.append((shared, r, c))
    return spots


def _place_words(words, size, band, quota, rng, budget=300):
    """One search for a layout of the words. None when it runs out of budget.

    Diagonal words go in first, while the grid is empty: a long name only fits on
    a diagonal near the middle, and later there is no room left. In a band with
    straight words only, a few of the shorter names are stood in one corner, on
    the axis the long names do not use, in neighbouring lines like a staircase;
    that leaves whole lines free for the long names. Then the rest follow, longest
    first. When a word has no place, the search steps back and tries another place
    for the word before it."""
    want_diagonal, want_backward, want_minor = quota
    grid = [[None] * size for _ in range(size)]
    axes = [[set() for _ in range(size)] for _ in range(size)]
    used = {name: 0 for name in BANDS[band]}
    # the shorter names take the diagonals: pick among the few shortest
    short = sorted(words, key=lambda w: (len(w), rng.random()))[:want_diagonal + 2]
    rng.shuffle(short)
    diagonal_words = sorted(short[:want_diagonal], key=len, reverse=True)
    straight = [n for n in BANDS[band] if n not in DIAGONAL]
    slanted = [n for n in BANDS[band] if n in DIAGONAL]
    rest = sorted(
        (w for w in words if w not in diagonal_words), key=lambda w: (-len(w), rng.random())
    )
    anchored = {}
    major = None
    if want_minor:
        major = rng.randrange(2)                       # axis of the long names
        far_side, far_end = rng.random() < 0.5, rng.random() < 0.5
        pool = sorted(rest, key=lambda w: (len(w), rng.random()))[:want_minor + 2]
        rng.shuffle(pool)
        corner = sorted(pool[:want_minor], key=len, reverse=True)
        for step, word in enumerate(corner):           # longest at the edge
            line = size - 1 - step if far_side else step
            anchored[word] = (line, far_end)
        rest = corner + [w for w in rest if w not in corner]
    order = diagonal_words + rest
    placements = []
    left = [budget]

    def options_for(index, word):
        options = []
        if word in anchored:
            line, far_end = anchored[word]
            name = "down" if major == 0 else "right"
            room = size - len(word)
            for shared, r, c in _spots(grid, axes, word, name, size):
                across, along = (c, r) if name == "down" else (r, c)
                if across == line and (along >= room - 2 if far_end else along <= 2):
                    options.append((name, r, c))
            rng.shuffle(options)
            return options
        if index < len(diagonal_words):
            names = [slanted]
        elif major is not None:
            first = [n for n in straight if STRAIGHT_AXIS[n] == major]
            names = [first, [n for n in straight if n not in first]]
        else:
            names = [straight]
        for group in names:
            # least-used direction first, so every allowed direction really shows up
            for name in sorted(group, key=lambda n: (used[n], rng.random())):
                spots = _spots(grid, axes, word, name, size)
                if not spots:
                    continue
                # prefer crossings a little: they make the grid tighter
                crossing = [s for s in spots if s[0]]
                for pool in (crossing, spots):
                    if pool:
                        _, r, c = pool[rng.randrange(len(pool))]
                        if (name, r, c) not in options:
                            options.append((name, r, c))
            if options:
                break
        return options

    def search(index):
        if index == len(order):
            if sum(1 for p in placements if p["direction"] in BACKWARD) < want_backward:
                return False
            lines = [STRAIGHT_AXIS[p["direction"]] for p in placements
                     if p["direction"] in STRAIGHT_AXIS]
            return min(lines.count(0), lines.count(1)) >= want_minor
        word = order[index]
        for name, r, c in options_for(index, word)[:4]:
            dr, dc = DIRECTIONS[name]
            axis = AXIS[name]
            fresh = []
            for k, ch in enumerate(word):
                rr, cc = r + k * dr, c + k * dc
                if grid[rr][cc] is None:
                    grid[rr][cc] = ch
                    fresh.append((rr, cc))
                axes[rr][cc].add(axis)
            used[name] += 1
            placements.append({"word": word, "row": r, "col": c, "direction": name})
            if search(index + 1):
                return True
            placements.pop()
            used[name] -= 1
            for k in range(len(word)):
                axes[r + k * dr][c + k * dc].discard(axis)
            for rr, cc in fresh:
                grid[rr][cc] = None
            left[0] -= 1
            if left[0] <= 0:
                return False
        return False

    if not search(0):
        return None
    return grid, placements


def problems(grid, placements, other_words=(), blocklist=()):
    """List of faults in a finished grid; empty means the grid is fair.

    Each fault is (kind, word, cells). Faults: a listed word missing or found more
    than once, another book word present, an offensive word present outside a
    listed word.
    """
    faults = []
    lines = readings(grid)
    placed = [frozenset(word_cells(p)) for p in placements]
    listed = {p["word"] for p in placements}
    for p in placements:
        hits = find_all(grid, p["word"], lines)
        want = word_cells(p)
        if want not in hits:
            faults.append(("missing", p["word"], want))
        for cells in hits:
            if cells != want:
                faults.append(("repeat", p["word"], cells))
    for kind, extra in (("stray", other_words), ("offensive", blocklist)):
        for word in extra:
            if word in listed:
                continue
            for cells in find_all(grid, word, lines):
                if not any(set(cells) <= span for span in placed):
                    faults.append((kind, word, cells))
    return faults


def make(words, rng, size=15, band=1, other_words=(), blocklist=(), searches=40):
    """Build one fair grid for `words` (hidden forms). Returns a dict or raises.

    The result is fully decided by the state of `rng`.
    """
    words = list(words)
    for a in words:
        if not MIN_LEN <= len(a) <= min(MAX_LEN, size):
            raise ValueError("word %r does not fit" % a)
        for b in words:
            if a is not b and (a in b or a[::-1] in b):
                raise ValueError("%r is inside %r; they cannot share a puzzle" % (a, b))
    alphabet = "".join(words)
    for quota in QUOTAS[band]:
        for _ in range(searches):
            placed = _place_words(words, size, band, quota, rng)
            if placed is None:
                continue
            grid, placements = placed
            fixed = {cell for p in placements for cell in word_cells(p)}
            for r in range(size):
                for c in range(size):
                    if grid[r][c] is None:
                        grid[r][c] = alphabet[rng.randrange(len(alphabet))]
            # repair: re-roll the filler letters taking part in each fault
            for _ in range(200):
                faults = problems(grid, placements, other_words, blocklist)
                if not faults:
                    placements.sort(key=lambda p: words.index(p["word"]))
                    return {
                        "size": size,
                        "band": band,
                        "grid": ["".join(row) for row in grid],
                        "placements": placements,
                        "diagonal": sum(1 for p in placements if p["direction"] in DIAGONAL),
                        "backward": sum(1 for p in placements if p["direction"] in BACKWARD),
                        "across": sum(1 for p in placements if AXIS[p["direction"]] == 0),
                        "down": sum(1 for p in placements if AXIS[p["direction"]] == 1),
                    }
                loose = sorted(
                    {cell for _, _, cells in faults for cell in cells if cell not in fixed}
                )
                if not loose:
                    break  # the fault is made of placed words only: lay out again
                for r, c in loose:
                    grid[r][c] = alphabet[rng.randrange(len(alphabet))]
    raise RuntimeError("could not build a fair grid for %s" % ", ".join(words))


def fingerprint(grid_rows):
    return hashlib.sha256(("wordsearch:" + "/".join(grid_rows)).encode("ascii")).hexdigest()


def _balanced_deck(names, hidden, rng):
    """All names once, shuffled, but with long and short names spread evenly so
    that no puzzle gets a pile of 15-letter names and another none."""
    classes = [[], [], []]
    for name in names:
        size = len(hidden[name])
        classes[0 if size >= 14 else 1 if size >= 11 else 2].append(name)
    for group in classes:
        rng.shuffle(group)
    deck = []
    # take from each class in proportion: always the class furthest behind
    taken = [0, 0, 0]
    for _ in range(len(names)):
        best = max(
            (k for k in range(3) if taken[k] < len(classes[k])),
            key=lambda k: (len(classes[k]) * (len(deck) + 1) / len(names) - taken[k], -k),
        )
        deck.append(classes[best][taken[best]])
        taken[best] += 1
    return deck


def deal(names, counts, rng):
    """Share out `names` over puzzles; counts[i] is the number of names in puzzle i.

    The names go round like a shuffled deck: nobody appears a second time before
    everyone has appeared once, never twice in one puzzle or in two puzzles in a
    row, and never together with a name whose hidden form contains it.
    """
    most = max(counts)
    if len(names) < 2 * most + 4:
        raise ValueError("need at least %d names, got %d" % (2 * most + 4, len(names)))
    hidden = {name: hidden_form(name) for name in names}

    def clash(name, chosen):
        a = hidden[name]
        for other in chosen:
            b = hidden[other]
            if a in b or b in a or a[::-1] in b or b[::-1] in a:
                return True
        return False

    deck = []
    lists = []
    for per_puzzle in counts:
        chosen = []
        recent = set(lists[-1]) if lists else set()
        at = 0
        refills = 0
        while len(chosen) < per_puzzle:
            if at >= len(deck):
                deck.extend(_balanced_deck(names, hidden, rng))
                refills += 1
                if refills > 20:
                    raise RuntimeError("cannot deal the names without a clash")
            name = deck[at]
            if name in chosen or name in recent or clash(name, chosen):
                at += 1
            else:
                chosen.append(deck.pop(at))
        lists.append(chosen)
    return lists
