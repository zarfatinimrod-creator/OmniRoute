"""Turns a book definition (books/*.json) and a seed into the puzzles of the book.

Everything here is decided by the seed: the same seed gives the same puzzles in
the same order, whatever the number of worker processes.
"""
import collections
import json
import multiprocessing
import os
import random

from . import grader, sudoku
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


def look_for(step):
    if step["t"] == "x_wing":
        return "an X-wing on the digit %d" % step["digits"][0]
    if step["t"] == "y_wing":
        return "a Y-wing with its pivot in %s" % cell_name(step["cells"][0])
    return "%s in %s" % (LOOK_FOR[step["t"]], where(step))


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


def graded(givens_text):
    """Grade a puzzle given as text, in the shape sudoku.make_puzzle returns."""
    givens = sudoku.from_string(givens_text)
    result = grader.grade(givens)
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


def generate_ladder(book, seed, jobs=1, log=None):
    """All puzzles of a sudoku ladder book, numbered, with hints."""
    pool = multiprocessing.Pool(jobs) if jobs > 1 else None
    seen = set()
    puzzles = []
    try:
        for rung in book["rungs"]:
            chosen = pick_rung(seed, rung, seen, pool)
            if log:
                log("rung %d: %d puzzles, scores %d-%d" % (
                    rung["level"], len(chosen), chosen[0]["score"], chosen[-1]["score"]))
            for puzzle in chosen:
                puzzles.append(ladder_entry(len(puzzles) + 1, rung["level"], puzzle))
    finally:
        if pool:
            pool.terminate()
            pool.join()
    return {"kind": "sudoku", "puzzles": puzzles}


def check_ladder(data):
    """Re-prove every puzzle from the stored strings. Raises on any fault."""
    marks = set()
    for p in data["puzzles"]:
        givens = sudoku.from_string(p["givens"])
        solution = sudoku.from_string(p["solution"])
        if sudoku.count_solutions(givens, 2) != 1:
            raise AssertionError("puzzle %d does not have exactly one solution" % p["number"])
        if sudoku.solve(givens) != solution or not sudoku.is_valid_solution(solution):
            raise AssertionError("puzzle %d: stored solution is wrong" % p["number"])
        result = grader.grade(givens)
        if result is None or result["level"] != p["rung"]:
            raise AssertionError("puzzle %d is not a rung %d puzzle" % (p["number"], p["rung"]))
        mark = sudoku.fingerprint(solution)
        if mark in marks:
            raise AssertionError("puzzle %d repeats an earlier solution grid" % p["number"])
        marks.add(mark)
    return len(marks)


def ladder_hashes(data):
    out = []
    for p in data["puzzles"]:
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


def lesson_example(data, rung, technique):
    """A worked example for `technique` from the first puzzle of the rung that has
    one: the grid and pencil marks just before the move, and the move itself.
    Moves that fit in one band of three rows are preferred, because the lesson can
    print them large. For a hidden triple the solver rarely needs one (it sees the
    matching naked triple first), so the example may be a naked triple read from
    the other side.
    """
    fallback = None
    for p in data["puzzles"]:
        if p["rung"] != rung:
            continue
        givens = sudoku.from_string(p["givens"])
        steps = grader.grade(givens)["steps"]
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
            if fits_band(found) or technique in ("naked_single", "hidden_single", "x_wing", "y_wing"):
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
