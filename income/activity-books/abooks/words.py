"""Easy word searches for young children, built with the puzzle-books grid maker.

Across and down only (band 1). Level 1: 8 x 8 with 5 words, level 2: 9 x 9 with 6,
level 3: 10 x 10 with 8. Words are shared out so the least-used words come first and
no puzzle repeats the previous puzzle's words when it can avoid it.
"""
from . import book as bookmod
from . import reuse

LEVELS = {1: (8, 5), 2: (9, 6), 3: (10, 8)}


def _clash(a, b):
    return a in b or b in a or a[::-1] in b or b[::-1] in a


def deal(words, plan, rng):
    """Word lists for each (level, pool) in `plan`. `pool` is a list of candidate words
    (defaults to `words`); `fixed` words in an entry are always included."""
    used = {w: 0 for w in words}
    previous = set()
    lists = []
    for entry in plan:
        size, count = LEVELS[entry["level"]]
        chosen = [w for w in entry.get("fixed", [])]
        pool = [w for w in entry.get("pool", words) if len(w) <= size and w not in chosen]
        for w in pool:
            used.setdefault(w, 0)
        while len(chosen) < count:
            options = [w for w in pool if w not in chosen and not any(_clash(w, c) for c in chosen)]
            if not options:
                raise ValueError("not enough words for a %d x %d puzzle" % (size, size))
            fresh = [w for w in options if w not in previous] or options
            low = min(used[w] for w in fresh)
            best = sorted(w for w in fresh if used[w] == low)
            pick = best[rng.randrange(len(best))]
            chosen.append(pick)
        for w in chosen:
            used[w] = used.get(w, 0) + 1
        previous = set(chosen)
        lists.append(chosen)
    return lists


def build(book, rng):
    """All word searches of a book: a list of dicts with title, level, grid, placements."""
    ws = reuse.wordsearch()
    blocklist = ws.load_blocklist()
    words = list(book["words"])
    plan = book_plan(book)
    lists = deal(words, plan, rng)
    every = bookmod.all_words(book)
    out = []
    plain = 0
    for entry, chosen in zip(plan, lists):
        size, _ = LEVELS[entry["level"]]
        others = [w for w in every if w not in chosen]
        grid = ws.make(chosen, rng, size=size, band=1, other_words=others, blocklist=blocklist)
        kind = entry.get("kind", "words")
        if kind == "words":
            plain += 1
        label = entry["title"] if kind == "theme" else "%s %d" % (entry["title"], plain)
        out.append({"title": entry["title"], "label": label,
                    "instruction": entry["instruction"],
                    "level": entry["level"], "size": size, "words": chosen,
                    "grid": grid["grid"], "placements": grid["placements"], "kind": kind})
    return out


def book_plan(book):
    """Four puzzles per level. A book with themes puts them in the odd slots of levels 2
    and 3, in their order; each theme has its own title, instruction and words."""
    text = book["wordsearch"]
    plan = []
    themes = {1: [], 2: [], 3: []}
    for t in book.get("wordsearch_themes", []):
        themes[t["level"]].append(t)
    for level in (1, 2, 3):
        waiting = list(themes[level])
        for k in range(4):
            if waiting and k % 2 == 1:
                t = waiting.pop(0)
                size, count = LEVELS[level]
                if len(t["words"]) != count or any(len(w) > size for w in t["words"]):
                    raise ValueError("theme %r does not fit level %d" % (t["title"], level))
                plan.append({"level": level, "fixed": list(t["words"]), "pool": [],
                             "title": t["title"], "instruction": t["instruction"],
                             "kind": "theme"})
            else:
                plan.append({"level": level, "title": text["title"],
                             "instruction": text["instruction"]})
        if waiting:
            raise ValueError("too many themes at level %d" % level)
    return plan


def problems(puzzle, every_word):
    """Faults of a stored word search; empty when fair and easy."""
    ws = reuse.wordsearch()
    faults = []
    size, count = LEVELS[puzzle["level"]]
    if len(puzzle["grid"]) != size or any(len(row) != size for row in puzzle["grid"]):
        faults.append("grid is not %d x %d" % (size, size))
    if len(puzzle["words"]) != count:
        faults.append("%d words, level %d needs %d" % (len(puzzle["words"]), puzzle["level"], count))
    for p in puzzle["placements"]:
        if p["direction"] not in ("right", "down"):
            faults.append("%s runs %s" % (p["word"], p["direction"]))
    if sorted(p["word"] for p in puzzle["placements"]) != sorted(puzzle["words"]):
        faults.append("placements do not match the word list")
    others = [w for w in every_word if w not in puzzle["words"]]
    grid = [list(row) for row in puzzle["grid"]]
    for kind, word, cells in ws.problems(grid, puzzle["placements"], others, ws.load_blocklist()):
        faults.append("%s %s at %s" % (kind, word, cells[:1]))
    return faults
