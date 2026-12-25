"""Turns a book definition (books/*.json) and a seed into the puzzles of the book.

Everything here is decided by the seed: the same seed gives the same puzzles in
the same order, whatever the number of worker processes.
"""
import collections
import json
import multiprocessing
import os
import random

from . import grader, nonogram, sudoku
from . import wordsearch as ws

HERE = os.path.dirname(os.path.abspath(__file__))
BOOKS_DIR = os.path.join(HERE, "..", "books")


def load_book(slug):
    with open(os.path.join(BOOKS_DIR, slug + ".json"), encoding="utf-8") as handle:
        book = json.load(handle)
    book["slug"] = slug
    return book


def cell_name(cell):
    return "row %d, column %d" % (cell // 9 + 1, cell % 9 + 1)


def join_words(items):
    items = [str(i) for i in items]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


# ---------------------------------------------------------------- sudoku ladder


def _attempt(job):
    seed_text, level, low, high = job
    return sudoku.make_puzzle(seed_text, level, low, high)


def _stream(seed, rung, pool, batch):
    """Generation attempts for one rung, in attempt order."""
    level = rung["level"]
    low, high = rung["clues"]
    start = 0
    while True:
        jobs = [
            ("%s:rung%d:%d" % (seed, level, k), level, low, high)
            for k in range(start, start + batch)
        ]
        results = pool.map(_attempt, jobs, chunksize=16) if pool else map(_attempt, jobs)
        for puzzle in results:
            if puzzle is not None:
                yield puzzle
        start += batch


def pick_rung(seed, rung, seen, pool=None, batch=256):
    """The first `count` puzzles of the stream, keeping room for the techniques the
    rung's lesson teaches (`quota`: technique -> how many puzzles must use it)."""
    count = rung["count"]
    need = dict(rung.get("quota", {}))
    chosen = []
    for puzzle in _stream(seed, rung, pool, batch):
        mark = sudoku.fingerprint(sudoku.from_string(puzzle["solution"]))
        if mark in seen:
            continue
        helps = [t for t, n in need.items() if n > 0 and t in puzzle["techniques"]]
        reserved = sum(n for n in need.values() if n > 0)
        if helps or count - len(chosen) - reserved > 0:
            for t in helps:
                need[t] -= 1
            seen.add(mark)
            chosen.append(puzzle)
            if len(chosen) == count:
                break
    # easiest first inside the rung; the givens string breaks ties the same way every time
    chosen.sort(key=lambda p: (p["score"], p["givens"]))
    return chosen


def max_level(data):
    """The highest grader level a ladder book needs: 5 for Book 1, so it is graded
    exactly as before, and 10 for Book 2."""
    return max([5] + [p["rung"] for p in data["puzzles"]])


def where(step):
    t = step["t"]
    if t in ("naked_single", "hidden_single"):
        return cell_name(step["place"][0])
    if t == "x_wing":
        return "the digit %d" % step["digits"][0]
    if t == "y_wing":
        return cell_name(step["cells"][0])
    return "%s %d" % step["unit"]


# how a hint names the thing to look for
LOOK_FOR = {
    "pointing": "a pointing digit",
    "claiming": "a claiming digit",
    "naked_pair": "a naked pair",
    "hidden_pair": "a hidden pair",
    "naked_triple": "a naked triple",
    "hidden_triple": "a hidden triple",
}


# Book 2: techniques named by their digit
ON_DIGIT = {
    "skyscraper": "a skyscraper",
    "two_string_kite": "a two-string kite",
    "swordfish": "a swordfish",
    "color_wrap": "a coloring chain",
    "color_trap": "a coloring chain",
}


def look_for(step):
    t = step["t"]
    if t == "x_wing":
        return "an X-wing on the digit %d" % step["digits"][0]
    if t == "y_wing":
        return "a Y-wing with its pivot in %s" % cell_name(step["cells"][0])
    if t in ON_DIGIT:
        return "%s on the digit %d" % (ON_DIGIT[t], step["digits"][0])
    if t == "xyz_wing":
        return "an XYZ-wing with its pivot in %s" % cell_name(step["cells"][0])
    if t == "w_wing":
        return "a W-wing on %s and %s" % (cell_name(step["cells"][0]), cell_name(step["cells"][1]))
    if t == "xy_chain":
        return "an XY-chain from %s to %s" % (cell_name(step["cells"][0]), cell_name(step["cells"][-1]))
    return "%s in %s" % (LOOK_FOR[t], where(step))


def hint_for(puzzle):
    """One sentence to get started, and for rung 3 and up where the first hard move is."""
    steps = puzzle["steps"]
    first = steps[0]
    if first.get("place"):
        text = "Hint: start with %s." % cell_name(first["place"][0])
    else:
        text = "Hint: there is no single to start with. Look for %s." % look_for(first)
    level = puzzle["level"]
    if level >= 3:
        index = grader.first_step(steps, [t for t, lv in grader.LEVEL.items() if lv == level])
        if index:
            text += " When you are stuck, look for %s." % look_for(steps[index])
    return text


def solves_with(techniques, level):
    if level >= 6:
        new = [grader.NAMES[t] for t in techniques if grader.LEVEL[t] >= 6]
        return "Book 1 moves, " + join_words(new) if len(new) > 1 else "Book 1 moves and " + new[0]
    if level == 1:
        return "single candidates"
    if level == 2:
        return "single candidates and hidden singles"
    hard = [grader.NAMES[t] for t in techniques if grader.LEVEL[t] >= 3]
    return "singles, " + join_words(hard) if len(hard) > 1 else "singles and " + hard[0]


def ladder_entry(number, rung, puzzle):
    """The stored form of one puzzle. `puzzle` comes from sudoku.make_puzzle."""
    return {
        "number": number,
        "rung": rung,
        "givens": puzzle["givens"],
        "solution": puzzle["solution"],
        "clues": puzzle["clues"],
        "score": puzzle["score"],
        "techniques": puzzle["techniques"],
        "solves_with": solves_with(puzzle["techniques"], rung),
        "hint": hint_for(puzzle),
    }


def graded(givens_text, max_level=5):
    """Grade a puzzle given as text, in the shape sudoku.make_puzzle returns."""
    givens = sudoku.from_string(givens_text)
    result = grader.grade(givens, max_level)
    if result is None:
        raise ValueError("puzzle cannot be solved without guessing")
    return {
        "givens": sudoku.to_string(givens),
        "solution": sudoku.to_string(result["solution"]),
        "clues": sum(1 for d in givens if d),
        "level": result["level"],
        "score": result["score"],
        "techniques": result["techniques"],
        "steps": result["steps"],
    }


def generate_ladder(book, seed, jobs=1, log=None, avoid=()):
    """All puzzles of a sudoku ladder book, numbered, with hints. `avoid` holds
    solution fingerprints of other books: no puzzle of this book may use one of
    those grids. A book with "cover_sample" also gets one puzzle that is not in the
    book, for the back cover."""
    pool = multiprocessing.Pool(jobs) if jobs > 1 else None
    seen = set(avoid)
    puzzles = []
    sample = None
    try:
        for rung in book["rungs"]:
            chosen = pick_rung(seed, rung, seen, pool)
            if log:
                log("rung %d: %d puzzles, scores %d-%d" % (
                    rung["level"], len(chosen), chosen[0]["score"], chosen[-1]["score"]))
            for puzzle in chosen:
                puzzles.append(ladder_entry(len(puzzles) + 1, rung["level"], puzzle))
        if "cover_sample" in book:
            wish = dict(book["cover_sample"], count=1)
            found = pick_rung(seed + ":cover", wish, seen, pool)[0]
            sample = {"rung": wish["level"], "givens": found["givens"], "solution": found["solution"]}
    finally:
        if pool:
            pool.terminate()
            pool.join()
    data = {"kind": "sudoku", "puzzles": puzzles}
    if sample:
        data["cover_sample"] = sample
    return data


def check_ladder(data):
    """Re-prove every puzzle from the stored strings. Raises on any fault."""
    marks = set()
    top = max_level(data)
    for p in data["puzzles"]:
        givens = sudoku.from_string(p["givens"])
        solution = sudoku.from_string(p["solution"])
        if sudoku.count_solutions(givens, 2) != 1:
            raise AssertionError("puzzle %d does not have exactly one solution" % p["number"])
        if sudoku.solve(givens) != solution or not sudoku.is_valid_solution(solution):
            raise AssertionError("puzzle %d: stored solution is wrong" % p["number"])
        result = grader.grade(givens, top)
        if result is None or result["level"] != p["rung"]:
            raise AssertionError("puzzle %d is not a rung %d puzzle" % (p["number"], p["rung"]))
        mark = sudoku.fingerprint(solution)
        if mark in marks:
            raise AssertionError("puzzle %d repeats an earlier solution grid" % p["number"])
        marks.add(mark)
    sample = data.get("cover_sample")
    if sample:
        givens = sudoku.from_string(sample["givens"])
        if sudoku.solve(givens) != sudoku.from_string(sample["solution"]):
            raise AssertionError("the cover sample does not have exactly its stored solution")
        if sudoku.fingerprint(sudoku.from_string(sample["solution"])) in marks:
            raise AssertionError("the cover sample repeats a puzzle of the book")
    return len(marks)


def ladder_hashes(data):
    out = []
    for p in data["puzzles"] + ([data["cover_sample"]] if data.get("cover_sample") else []):
        out.append(sudoku.fingerprint(sudoku.from_string(p["solution"])))
        out.append(sudoku.puzzle_fingerprint(sudoku.from_string(p["givens"])))
    return out


def fits_band(step):
    """True when the whole move lies in three neighbouring rows, so a lesson can
    show just that band of the grid, enlarged."""
    t = step["t"]
    if t == "pointing":
        return step["line"][0] == "row"
    if t in ("claiming", "naked_pair", "hidden_pair", "naked_triple", "hidden_triple"):
        return step["unit"][0] != "column"
    return False


def _as_hidden_triple(step, state):
    """A naked triple in a unit with six open cells, read from the other side: the
    three cells outside it hold a hidden triple with exactly the same effect."""
    unit = next(u for u in grader.UNITS if (u[0], u[1]) == tuple(step["unit"]))
    open_cells = [i for i in unit[2] if state.cand[i]]
    if len(open_cells) != 6:
        return None
    mask = 0
    for i in open_cells:
        mask |= state.cand[i]
    for d in step["digits"]:
        mask &= ~(1 << (d - 1))
    return {
        "t": "hidden_triple",
        "cells": [i for i in open_cells if i not in step["cells"]],
        "digits": grader.digits_of(mask),
        "unit": step["unit"],
        "elim": step["elim"],
    }


def _explainable_hidden_single(step, state):
    """The example must be explainable from the digits on the page alone."""
    digit = step["place"][1]
    unit = next(u for u in grader.UNITS if (u[0], u[1]) == tuple(step["unit"]))
    rest = [i for i in unit[2] if state.vals[i] == 0 and i != step["place"][0]]
    return bool(rest) and all(
        any(state.vals[q] == digit for q in grader.PEERS[i]) for i in rest
    )


def lesson_example(data, rung, technique, nth=0):
    """A worked example for `technique` from the first puzzle of the rung that has
    one (Book 2: the last one): the grid and pencil marks just before the move, and
    the move itself.
    Moves that fit in one band of three rows are preferred, because the lesson can
    print them large. For a hidden triple the solver rarely needs one (it sees the
    matching naked triple first), so the example may be a naked triple read from
    the other side.
    """
    fallback = None
    skip = nth
    puzzles = data["puzzles"]
    if rung >= 6:
        # Book 2 shows each move part-way through a real puzzle, so it takes its examples
        # from the last puzzles of the rung: the reader meets the lesson long before them
        puzzles = list(reversed(puzzles))
    for p in puzzles:
        if p["rung"] != rung:
            continue
        givens = sudoku.from_string(p["givens"])
        steps = grader.grade(givens, max(5, rung))["steps"]
        if nth and not any(step["t"] == technique for step in steps):
            continue
        if skip:  # Book 2 shows a second example from another puzzle
            skip -= 1
            continue
        for index, step in enumerate(steps):
            state = grader.state_before(givens, steps, index)
            found = None
            if step["t"] == technique:
                found = dict(step)
            elif technique == "hidden_triple" and step["t"] == "naked_triple":
                found = _as_hidden_triple(step, state)
            if found is None:
                continue
            if technique == "hidden_single" and not _explainable_hidden_single(found, state):
                continue
            example = {
                "puzzle": p["number"],
                "givens": givens,
                "vals": list(state.vals),
                "cand": list(state.cand),
                "step": found,
                "index": index,
            }
            if fits_band(found) or technique in ("naked_single", "hidden_single", "x_wing", "y_wing") \
                    or grader.LEVEL.get(technique, 0) >= 6:
                return example
            fallback = fallback or example
    return fallback


# ---------------------------------------------------------------- word searches


def band_of(number, bands):
    for band, (first, last) in enumerate(bands, start=1):
        if first <= number <= last:
            return band
    raise ValueError("puzzle %d is in no band" % number)


def load_words(book):
    with open(os.path.join(BOOKS_DIR, book["words_file"]), encoding="utf-8") as handle:
        words = json.load(handle)
    plan = {h["id"]: h["puzzles"] for h in book["habitats"]}
    habitats = []
    for habitat in words["habitats"]:
        if habitat["id"] in plan:
            habitats.append(dict(habitat, puzzles=plan[habitat["id"]]))
    if [h["id"] for h in habitats] != [h["id"] for h in book["habitats"]]:
        raise ValueError("habitats in the book and in the word file do not match")
    return habitats


def name_lists(book, seed, habitats=None):
    """The bird names of every puzzle, before any grid is made: a list of
    (habitat, puzzle number, names), in book order."""
    out = []
    for habitat in habitats or load_words(book):
        first = len(out) + 1
        numbers = list(range(first, first + habitat["puzzles"]))
        counts = [book["names_per_puzzle"][band_of(n, book["bands"]) - 1] for n in numbers]
        lists = ws.deal(habitat["birds"], counts, random.Random("%s:deal:%s" % (seed, habitat["id"])))
        out += [(habitat, number, sorted(names)) for number, names in zip(numbers, lists)]
    return out


def check_uses(book, lists):
    """The book may say in print how often a bird turns up ("Each one turns up in
    two or three puzzles"); its definition then carries "uses_per_bird": [fewest,
    most]. `lists` holds the names of every puzzle. Raises when a bird of the word
    file is used more or less often: the habitat sizes in the book file are wrong."""
    if "uses_per_bird" not in book:
        return
    fewest, most = book["uses_per_bird"]
    uses = collections.Counter(name for names in lists for name in names)
    for habitat in load_words(book):
        for name in habitat["birds"]:
            if not fewest <= uses[name] <= most:
                raise AssertionError(
                    "%s (%s) is in %d puzzles, but the book says %d to %d: change the number "
                    "of puzzles of that habitat" % (name, habitat["id"], uses[name], fewest, most))


def generate_wordsearch(book, seed, log=None):
    """All puzzles of a habitat word-search book."""
    habitats = load_words(book)
    all_hidden = sorted({ws.hidden_form(n) for h in habitats for n in h["birds"]})
    blocklist = ws.load_blocklist()
    puzzles = []
    lists = name_lists(book, seed, habitats)
    check_uses(book, [names for _, _, names in lists])  # before the slow part
    for index, (habitat, number, names) in enumerate(lists):
        hidden = [ws.hidden_form(n) for n in names]
        band = band_of(number, book["bands"])
        made = ws.make(
            hidden,
            random.Random("%s:grid:%d" % (seed, number)),
            size=book["grid_size"],
            band=band,
            other_words=all_hidden,
            blocklist=blocklist,
        )
        by_word = dict(zip(hidden, names))
        puzzles.append({
            "number": number,
            "habitat": habitat["id"],
            "habitat_title": habitat["title"],
            "band": band,
            "names": names,
            "grid": made["grid"],
            "placements": [dict(p, name=by_word[p["word"]]) for p in made["placements"]],
            "diagonal": made["diagonal"],
            "backward": made["backward"],
            "across": made["across"],
            "down": made["down"],
        })
        if log and (index + 1 == len(lists) or lists[index + 1][0] is not habitat):
            log("%s: puzzles %d-%d" % (habitat["id"], number - habitat["puzzles"] + 1, number))
    demo_names = book["demo_names"]
    demo = ws.make(
        [ws.hidden_form(n) for n in demo_names],
        random.Random("%s:demo" % seed),
        size=book["demo_size"],
        band=3,
        other_words=all_hidden,
        blocklist=blocklist,
    )
    demo["names"] = demo_names
    species = sorted({n for p in puzzles for n in p["names"]})
    return {
        "kind": "wordsearch",
        "puzzles": puzzles,
        "demo": demo,
        "habitats": [
            {"id": h["id"], "title": h["title"], "blurb": h["blurb"], "puzzles": h["puzzles"]}
            for h in habitats
        ],
        "totals": {
            "puzzles": len(puzzles),
            "names_to_find": sum(len(p["names"]) for p in puzzles),
            "different_birds": len(species),
        },
    }


def check_wordsearch(data, book):
    """Re-check every grid from the stored rows and placements. Raises on any fault."""
    habitats = load_words(book)
    all_hidden = sorted({ws.hidden_form(n) for h in habitats for n in h["birds"]})
    allowed = {h["id"]: set(h["birds"]) for h in habitats}
    blocklist = ws.load_blocklist()
    check_uses(book, [p["names"] for p in data["puzzles"]])
    marks = set()
    for p in data["puzzles"]:
        grid = p["grid"]
        if set(p["names"]) - allowed[p["habitat"]]:
            raise AssertionError("puzzle %d lists a name outside its habitat" % p["number"])
        if sorted(pl["name"] for pl in p["placements"]) != sorted(p["names"]):
            raise AssertionError("puzzle %d: list and grid differ" % p["number"])
        for pl in p["placements"]:
            if ws.hidden_form(pl["name"]) != pl["word"]:
                raise AssertionError("puzzle %d: %s hidden wrongly" % (p["number"], pl["name"]))
            if pl["direction"] not in ws.BANDS[p["band"]]:
                raise AssertionError("puzzle %d: direction outside its band" % p["number"])
        faults = ws.problems(grid, p["placements"], all_hidden, blocklist)
        if faults:
            raise AssertionError("puzzle %d: %s" % (p["number"], faults[0][:2]))
        mark = ws.fingerprint(grid)
        if mark in marks:
            raise AssertionError("puzzle %d repeats a grid" % p["number"])
        marks.add(mark)
    return len(marks)


def wordsearch_hashes(data):
    return [ws.fingerprint(p["grid"]) for p in data["puzzles"]]


# ---------------------------------------------------------------- nonograms


def load_pictures(path):
    """A picture library: {"pictures": [{"name": ..., "rows": [...]}, ...]}."""
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    pictures = data["pictures"]
    for picture in pictures:
        nonogram.parse(picture["rows"])  # raises on a bad picture
    return pictures


def load_demo(book):
    with open(os.path.join(BOOKS_DIR, book["demo_pictures"]), encoding="utf-8") as handle:
        return json.load(handle)["pictures"]


def nonogram_hint(grade):
    start = grade["start"]
    if start["shaded"]:
        return "Hint: start with %s %d. Counting from both ends shades %d of its squares." % (
            start["line"], start["number"], start["shaded"])
    return "Hint: start with %s %d. Counting from both ends decides %d of its squares." % (
        start["line"], start["number"], start["decided"])


def nonogram_entry(number, picture, grade):
    return {
        "number": number,
        "level": grade["level"],
        "size": grade["size"],
        "name": picture["name"],
        "solution": list(picture["rows"]),
        "row_clues": grade["row_clues"],
        "col_clues": grade["col_clues"],
        "score": grade["score"],
        "rule_steps": grade["rule_steps"],
        "hint": nonogram_hint(grade),
    }


def empty_lines(rows):
    """How many rows and columns of a picture hold no shaded square (clue 0)."""
    row_clues, col_clues = nonogram.clues(nonogram.parse(rows))
    return sum(1 for clue in row_clues + col_clues if not clue)


def max_empty_lines(book):
    """The most empty rows and columns a picture of each grid size may have, from the
    book definition ({"10": 2, ...}); an empty dict when the book sets no limit."""
    return {int(size): limit for size, limit in book.get("max_empty_lines", {}).items()}


def grade_pictures(pictures, fits=None, exclude=(), max_empty=None):
    """Grade every picture of the library. Returns (usable, rejected): usable is a
    list of (picture, grade); rejected maps a reason to picture names. A picture is
    rejected when the line rules cannot finish it, when its size and rules match no
    level, when it has more empty rows and columns than `max_empty` allows for its
    size (a "20 x 20" puzzle that is really 14 x 18 looks padded), when its clues do
    not fit the page (`fits(grade)` false), or when it repeats an earlier picture or
    one in `exclude` (fingerprints) under the eight turns and mirrors."""
    usable = []
    rejected = collections.defaultdict(list)
    seen = set(exclude)
    max_empty = max_empty or {}
    for picture in pictures:
        grade = nonogram.grade(picture["rows"])
        mark = nonogram.fingerprint(picture["rows"])
        if grade is None:
            rejected["needs more than one line at a time"].append(picture["name"])
        elif grade["level"] is None:
            rejected["size and rules match no level"].append(picture["name"])
        elif grade["size"] in max_empty and empty_lines(picture["rows"]) > max_empty[grade["size"]]:
            rejected["too many empty rows and columns"].append(picture["name"])
        elif fits is not None and not fits(grade):
            rejected["clues do not fit the page at 16 pt"].append(picture["name"])
        elif mark in seen:
            rejected["repeats another picture"].append(picture["name"])
        else:
            seen.add(mark)
            usable.append((picture, grade))
    return usable, dict(rejected)


def generate_nonograms(book, seed, pictures, demo, fits=None, log=None, avoid=()):
    """The puzzles of a nonogram book: `count` pictures per level, picked from the
    library by the seed and sorted by score inside a level. `demo` holds the
    pictures for the how-to page and the cover; they never appear as puzzles."""
    demo_marks = {nonogram.fingerprint(d["rows"]) for d in demo}
    limits = max_empty_lines(book)
    usable, rejected = grade_pictures(pictures, fits, exclude=demo_marks | set(avoid),
                                      max_empty=limits)
    puzzles = []
    names = set()
    for level in book["levels"]:
        pool = [(p, g) for p, g in usable if g["level"] == level["level"]]
        if len(pool) < level["count"]:
            raise ValueError("level %d needs %d pictures, the library has %d" % (
                level["level"], level["count"], len(pool)))
        random.Random("%s:level%d" % (seed, level["level"])).shuffle(pool)
        # a subject is never repeated inside a level; a subject the book already has (say a
        # second acorn, drawn bigger) comes only when the level runs out of new subjects
        picked, here = [], set()
        for allow_repeat in (False, True):
            for pg in pool:
                name = pg[0]["name"]
                if len(picked) == level["count"]:
                    break
                if name in here or (name in names and not allow_repeat):
                    continue
                picked.append(pg)
                here.add(name)
        if len(picked) < level["count"]:
            raise ValueError("level %d needs %d different subjects, the library has %d" % (
                level["level"], level["count"], len(picked)))
        names.update(here)
        chosen = sorted(picked, key=lambda pg: (pg[1]["score"], pg[0]["name"]))
        for picture, grade in chosen:
            puzzles.append(nonogram_entry(len(puzzles) + 1, picture, grade))
        if log:
            log("level %d: %d of %d pictures" % (level["level"], level["count"], len(pool)))
    extras = {}
    for d in demo:
        rows = d["rows"]
        row_clues, col_clues = nonogram.clues(nonogram.parse(rows))
        grade = nonogram.grade(rows)
        if grade is None:
            raise ValueError("demo picture %s cannot be solved one line at a time" % d["name"])
        extras[d["role"]] = {"name": d["name"], "solution": list(rows), "row_clues": row_clues,
                             "col_clues": col_clues}
    return {
        "kind": "nonogram",
        "puzzles": puzzles,
        "levels": [dict(l) for l in book["levels"]],
        "max_empty_lines": {str(k): v for k, v in sorted(limits.items())},
        "demo": extras,
        "library": {"pictures": len(pictures), "usable": len(usable),
                    "rejected": {k: len(v) for k, v in rejected.items()}},
    }


def check_nonograms(data):
    """Re-prove every puzzle from the stored picture. Raises on any fault."""
    marks, subjects = set(), set()
    demo_marks = {nonogram.fingerprint(d["solution"]) for d in data["demo"].values()}
    limits = max_empty_lines(data)
    for p in data["puzzles"]:
        grid = nonogram.parse(p["solution"])
        row_clues, col_clues = nonogram.clues(grid)
        if [row_clues, col_clues] != [p["row_clues"], p["col_clues"]]:
            raise AssertionError("puzzle %d: stored clues do not match the picture" % p["number"])
        grade = nonogram.grade(p["solution"])
        if grade is None or grade["level"] != p["level"]:
            raise AssertionError("puzzle %d is not a level %d puzzle" % (p["number"], p["level"]))
        count, solution = nonogram.count_solutions(row_clues, col_clues, 2)
        if count != 1 or solution != grid:
            raise AssertionError("puzzle %d does not have exactly one solution" % p["number"])
        mark = nonogram.fingerprint(p["solution"])
        if mark in marks or mark in demo_marks:
            raise AssertionError("puzzle %d repeats a picture" % p["number"])
        marks.add(mark)
        if empty_lines(p["solution"]) > limits.get(p["size"], len(p["solution"]) * 2):
            raise AssertionError("puzzle %d has too many empty rows and columns" % p["number"])
        if (p["level"], p["name"]) in subjects:
            raise AssertionError("puzzle %d repeats a subject of level %d" % (p["number"], p["level"]))
        subjects.add((p["level"], p["name"]))
    return len(marks)


def nonogram_hashes(data):
    return [nonogram.fingerprint(p["solution"]) for p in data["puzzles"]] + [
        nonogram.fingerprint(d["solution"]) for d in data["demo"].values()]


# What each nonogram lesson shows: the rule of the step, a test the step must pass,
# and a preference among the steps that pass (the highest wins; the first of equal ones).
def _blank(step):
    return all(v == nonogram.UNKNOWN for v in step["before"])


def _unfinished(step):
    return step["before"].count(nonogram.FILLED) < sum(step["clue"])


def _new(step, value):
    return sum(1 for i in step["new"] if step["after"][i] == value)


def _moves(example):
    return example["left"] != example["right"]


def _covered(step, example):
    """The pushes that ignore shaded squares already cover every one of them, so the
    picture shows no shaded square outside the blocks before the pull lesson."""
    return (nonogram.leftmost(step["clue"], step["before"]) == example["left"]
            and nonogram.rightmost(step["clue"], step["before"]) == example["right"])


LESSON_STEPS = {
    "overlap": ("B", lambda st, ex: _blank(st) and _new(st, nonogram.FILLED) > 0,
                lambda st, ex: (len(st["clue"]) >= 2, _new(st, nonogram.FILLED) <= 6, _moves(ex))),
    "unreachable": ("B", lambda st, ex: _unfinished(st) and nonogram.EMPTY in st["before"]
                    and _new(st, nonogram.EMPTY) > 0 and _covered(st, ex),
                    lambda st, ex: (_moves(ex), _new(st, nonogram.FILLED) > 0, len(st["clue"]) >= 2)),
    "pull": ("S", lambda st, ex: nonogram.FILLED in st["before"] and _moves(ex),
             lambda st, ex: (_new(st, nonogram.FILLED) > 0, _new(st, nonogram.EMPTY) > 0, len(st["new"]))),
    "big": ("B", lambda st, ex: _unfinished(st) and nonogram.EMPTY in st["before"]
            and nonogram.FILLED in st["before"] and len(st["new"]) >= 3 and _covered(st, ex),
            lambda st, ex: (_moves(ex), _new(st, nonogram.FILLED) > 0 and _new(st, nonogram.EMPTY) > 0)),
    "room": ("S", lambda st, ex: len(st["clue"]) >= 3 and _moves(ex),
             lambda st, ex: (_new(st, nonogram.FILLED) > 0, len(st["clue"]), len(st["new"]))),
}


def nonogram_lesson_example(data, level, kind):
    """A real line state of the level that shows the lesson's move: the line before
    and after one step, and the placements the rule used. All steps of all puzzles
    of the level are looked at; the most telling one is kept."""
    rule, wanted, prefer = LESSON_STEPS[kind]
    best, best_key = None, None
    for p in data["puzzles"]:
        if p["level"] != level:
            continue
        _, steps, _ = nonogram.solve(p["row_clues"], p["col_clues"], record=True)
        for step in steps:
            if step["rule"] != rule:
                continue
            line = step["before"] if rule == "S" else [
                nonogram.EMPTY if v == nonogram.EMPTY else nonogram.UNKNOWN for v in step["before"]]
            example = {
                "puzzle": p["number"],
                "line": step["line"],
                "clue": step["clue"],
                "rule": rule,
                "before": step["before"],
                "after": step["after"],
                "new": step["new"],
                "left": nonogram.leftmost(step["clue"], line),
                "right": nonogram.rightmost(step["clue"], line),
            }
            if not wanted(step, example):
                continue
            key = prefer(step, example)
            if best is None or key > best_key:
                best, best_key = example, key
    return best
