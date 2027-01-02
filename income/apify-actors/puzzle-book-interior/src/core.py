"""The logic of the Puzzle Book Interior Generator, free of the Apify SDK and of any
network code: input checks, puzzle generation, the independent checks, the price,
and the files of one book.

Puzzles come from puzzlebooks (income/puzzle-books): sudoku graded by the hardest
technique a person needs (grader.py) and proven unique by a separate backtracking
counter; word searches laid out by wordsearch.make with every word exactly once and
an offensive-word screen; nonograms from the user's pictures, accepted only when the
line solver finishes them (which proves one solution) and a separate counter agrees.
Same seed and same input give the same PDF, byte for byte.
"""
import datetime
import json
import multiprocessing
import os
import random
import re
import secrets

from common import cover  # first: in the repository it puts puzzlebooks on the path
from common import kdp_rules as rules
from puzzlebooks import books, grader, kdp, layout, nonogram, pdfcheck, sudoku
from puzzlebooks import wordsearch as ws

from . import interior

MAX_PUZZLES = 200
MAX_EXPERT = 30
EXPERT_FROM = 7
MAX_SUDOKU = 200
MAX_LISTS = 200
MAX_NONOGRAMS = 100
WORDS_PER_LIST = (8, 24)
TITLE_MAX, SUBTITLE_MAX, AUTHOR_MAX, LIST_TITLE_MAX, NAME_MAX = 80, 120, 80, 60, 40
GRID = 15
NONOGRAM_SIZES = (10, 15, 20)
DIRECTIONS = {"forward": 1, "diagonal": 2, "all": 3}
TRIMS = {rules.PAPERBACK: ("6x9", "8.5x11"), rules.HARDCOVER: ("6x9", "8.25x11")}

EVENT_PUZZLE = "puzzle"
EVENT_EXPERT = "expert-sudoku"
PRICES_USD = {EVENT_PUZZLE: 0.01, EVENT_EXPERT: 0.06}  # the Store prices; see the README

# clue ranges per level: the two ladder books of income/puzzle-books (rungs 1-10)
CLUES = {1: (38, 42), 2: (32, 36), 3: (24, 81), 4: (24, 81), 5: (22, 81),
         6: (20, 81), 7: (20, 81), 8: (20, 81), 9: (20, 81), 10: (20, 81)}
# generation attempts allowed for one puzzle before its slot is skipped (reported,
# never charged): 1.5 x the 99th percentile of 50 puzzles per level measured with
# tools/bench_sudoku.py, at least 200. Attempts, not seconds, so a seed gives the
# same book on any machine.
ATTEMPT_BUDGET = {1: 200, 2: 200, 3: 200, 4: 3572, 5: 200, 6: 200, 7: 3423, 8: 200,
                  9: 2085, 10: 200}
NONOGRAM_LEVEL = {(10, True): 1, (10, False): 2, (15, True): 2, (15, False): 3, (20, True): 4,
                  (20, False): 5}


class InputError(ValueError):
    """The input cannot be used; the run fails with this message and charges nothing."""


class CheckError(AssertionError):
    """A finished book failed a check; the run fails and charges nothing."""


# ------------------------------------------------------------------ input


def _text(raw, key, limit, required=False, default=""):
    value = raw.get(key, default)
    if value is None:
        value = default
    if not isinstance(value, str):
        raise InputError("%s must be text" % key)
    value = " ".join(value.split())
    if required and not value:
        raise InputError("%s is required" % key)
    if len(value) > limit:
        raise InputError("%s is longer than %d characters" % (key, limit))
    return value


def _int(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise InputError("%s must be a whole number from %d to %d" % (name, low, high))
    return value


def level_counts(count, low, high):
    """Spread `count` sudoku evenly over the levels low..high; the easier levels get
    the remainder."""
    levels = list(range(low, high + 1))
    share, extra = divmod(count, len(levels))
    return {level: share + (1 if k < extra else 0) for k, level in enumerate(levels)}


def clean_word(word):
    """(display form, hidden form) of a word, or raise ValueError with the reason."""
    if not isinstance(word, str):
        raise ValueError("not text")
    shown = " ".join(word.split())
    letters = re.sub(r"[\s\-'’.]", "", shown)
    if not letters.isascii() or not letters.isalpha():
        raise ValueError("only the letters A to Z, spaces, hyphens and apostrophes are allowed")
    if not ws.MIN_LEN <= len(letters) <= ws.MAX_LEN:
        raise ValueError("needs %d to %d letters, has %d" % (ws.MIN_LEN, ws.MAX_LEN, len(letters)))
    return shown, letters.upper()


def check_list(index, item, rejected, band=3):
    """A word-search list made usable, or None (with the reasons in `rejected`)."""
    if not isinstance(item, dict) or not isinstance(item.get("words"), list):
        rejected.append({"type": "word-search", "item": index, "reason":
                         "each word search needs a title and a list of words"})
        return None
    title = item.get("title") if isinstance(item.get("title"), str) else ""
    title = " ".join(title.split())[:LIST_TITLE_MAX] or "Word search %d" % index
    words, hidden = [], []
    for word in item["words"]:
        try:
            shown, letters = clean_word(word)
        except ValueError as error:
            rejected.append({"type": "word", "item": index, "title": title, "word": word,
                             "reason": str(error)})
            continue
        if letters in hidden:
            rejected.append({"type": "word", "item": index, "title": title, "word": word,
                             "reason": "repeats a word of the same list"})
            continue
        if band == DIRECTIONS["all"] and letters == letters[::-1]:
            rejected.append({"type": "word", "item": index, "title": title, "word": word,
                             "reason": "reads the same backwards, so with backwards words "
                                       "allowed it would be found twice"})
            continue
        words.append(shown)
        hidden.append(letters)
    # a word inside another word of the same list would be found twice: drop the shorter
    for k in sorted(range(len(hidden)), key=lambda i: len(hidden[i])):
        inside = [o for o in hidden if o is not hidden[k] and o is not None and hidden[k] and
                  (hidden[k] in o or hidden[k][::-1] in o)]
        if inside:
            rejected.append({"type": "word", "item": index, "title": title, "word": words[k],
                             "reason": "sits inside %s, so it would be found twice" % inside[0]})
            hidden[k] = None
    keep = [k for k, h in enumerate(hidden) if h]
    words, hidden = [words[k] for k in keep], [hidden[k] for k in keep]
    low, high = WORDS_PER_LIST
    if not low <= len(words) <= high:
        rejected.append({"type": "word-search", "item": index, "title": title, "reason":
                         "needs %d to %d usable words, has %d" % (low, high, len(words))})
        return None
    return {"index": index, "title": title, "words": words, "hidden": hidden}


def check_picture(index, item, seen, rejected):
    """A nonogram made usable, or None (with the reason in `rejected`)."""
    name = item.get("name") if isinstance(item, dict) else None
    name = " ".join(name.split())[:NAME_MAX] if isinstance(name, str) and name.strip() else (
        "Picture %d" % index)

    def reject(reason):
        rejected.append({"type": "nonogram", "item": index, "name": name, "reason": reason})

    rows = item.get("rows") if isinstance(item, dict) else None
    if not isinstance(rows, list) or not all(isinstance(r, str) for r in rows):
        return reject("rows must be a list of strings of # and .")
    try:
        grid = nonogram.parse(rows)
    except ValueError as error:
        return reject(str(error))
    size = len(grid)
    if size not in NONOGRAM_SIZES or len(grid[0]) != size:
        return reject("must be square, 10, 15 or 20 squares a side")
    if not any(any(row) for row in grid):
        return reject("the picture is empty")
    grade = nonogram.grade(rows)
    if grade is None:
        return reject("cannot be solved one line at a time, so it may have more than one "
                      "solution")
    count, _ = nonogram.count_solutions(grade["row_clues"], grade["col_clues"], 2)
    if count != 1:
        return reject("has %d solutions" % count)
    mark = nonogram.fingerprint(rows)
    if mark in seen:
        return reject("repeats an earlier picture (turned or mirrored)")
    seen.add(mark)
    return {"index": index, "name": name, "rows": list(rows), "size": size, "grade": grade,
            "level": NONOGRAM_LEVEL[(size, grade["basic_only"])], "fingerprint": mark}


def validate(raw):
    """Check the input. Returns (spec, rejected): `spec` drives the build, `rejected`
    lists word lists, words and pictures that cannot be used (never charged).
    Raises InputError when the book as a whole cannot be made."""
    if not isinstance(raw, dict):
        raise InputError("the input must be a JSON object")
    rejected = []
    spec = {"title": _text(raw, "title", TITLE_MAX, required=True),
            "subtitle": _text(raw, "subtitle", SUBTITLE_MAX),
            "author": _text(raw, "author", AUTHOR_MAX, required=True)}
    year = raw.get("year")
    spec["year"] = _int(datetime.date.today().year if year is None else year, "year", 1900, 2200)
    binding = raw.get("binding") or rules.PAPERBACK
    if binding not in TRIMS:
        raise InputError("binding must be paperback or hardcover")
    trim = raw.get("trim") or "6x9"
    if trim not in TRIMS[binding]:
        raise InputError("trim for a %s must be one of %s" % (binding, ", ".join(TRIMS[binding])))
    paper = raw.get("paper") or "white"
    if paper not in rules.BLACK_INK_PAPERS:
        raise InputError("paper must be white or cream")
    spec.update({"binding": binding, "trimName": trim, "paper": paper,
                 "trim": rules.parse_trim(trim, binding)})
    for key in ("includeHowTo", "coverTemplate"):
        value = raw.get(key)
        value = True if value is None else value
        if not isinstance(value, bool):
            raise InputError("%s must be true or false" % key)
        spec[key] = value
    directions = raw.get("wordSearchDirections") or "all"
    if directions not in DIRECTIONS:
        raise InputError("wordSearchDirections must be forward, diagonal or all")
    spec["band"] = DIRECTIONS[directions]
    seed = raw.get("seed") or ""
    if not isinstance(seed, str) or len(seed) > 100:
        raise InputError("seed must be text of at most 100 characters")
    spec["seed"] = seed.strip() or secrets.token_hex(8)

    sudo = raw.get("sudoku") or {}
    if not isinstance(sudo, dict):
        raise InputError("sudoku must be an object like {\"count\": 20, \"minLevel\": 1, "
                         "\"maxLevel\": 5}")
    count = _int(sudo.get("count", 0), "sudoku.count", 0, MAX_SUDOKU)
    low = _int(sudo.get("minLevel", 1), "sudoku.minLevel", 1, 10)
    high = _int(sudo.get("maxLevel", low), "sudoku.maxLevel", 1, 10)
    if low > high:
        raise InputError("sudoku.minLevel is above sudoku.maxLevel")
    spec["sudoku"] = level_counts(count, low, high) if count else {}
    expert = sum(n for level, n in spec["sudoku"].items() if level >= EXPERT_FROM)
    if expert > MAX_EXPERT:
        raise InputError("at most %d sudoku of level %d to 10 per run; this input asks for %d"
                         % (MAX_EXPERT, EXPERT_FROM, expert))

    lists = raw.get("wordSearches") or []
    if not isinstance(lists, list) or len(lists) > MAX_LISTS:
        raise InputError("wordSearches must be a list of at most %d word lists" % MAX_LISTS)
    spec["lists"] = [x for x in (check_list(i, item, rejected, spec["band"]) for i, item in
                                 enumerate(lists, 1)) if x]
    pictures = raw.get("nonograms") or []
    if not isinstance(pictures, list) or len(pictures) > MAX_NONOGRAMS:
        raise InputError("nonograms must be a list of at most %d pictures" % MAX_NONOGRAMS)
    seen = set()
    spec["pictures"] = [x for x in (check_picture(i, item, seen, rejected) for i, item in
                                    enumerate(pictures, 1)) if x]
    total = count + len(spec["lists"]) + len(spec["pictures"])
    if total > MAX_PUZZLES:
        raise InputError("at most %d puzzles per run; this input has %d" % (MAX_PUZZLES, total))
    if total == 0:
        raise InputError("the book has no usable puzzle; see the reasons: %s" % "; ".join(
            "%s %s: %s" % (r["type"], r.get("title") or r.get("name") or r.get("item"),
                           r["reason"]) for r in rejected[:5]))
    return spec, rejected


def requested(spec):
    """(standard puzzles, expert sudoku) the book will hold at most."""
    expert = sum(n for level, n in spec["sudoku"].items() if level >= EXPERT_FROM)
    standard = sum(spec["sudoku"].values()) - expert + len(spec["lists"]) + len(spec["pictures"])
    return standard, expert


def price(standard, expert, prices=None):
    prices = prices or PRICES_USD
    return round(standard * prices[EVENT_PUZZLE] + expert * prices[EVENT_EXPERT], 6)


# ------------------------------------------------------------------ generation


def _attempts(seed, level, start, stop):
    low, high = CLUES[level]
    return [("%s:sudoku:L%d:%d" % (seed, level, k), level, low, high) for k in range(start, stop)]


def make_sudoku(spec, rejected, jobs=1, log=None):
    """The book's sudoku, easiest first. Each level is a stream of seeded attempts;
    a slot that finds no puzzle within ATTEMPT_BUDGET attempts is skipped and
    reported. Worker processes change the speed, never the result."""
    chosen, seen = [], set()
    # forkserver, not fork: the Actor generates in a worker thread, and fork() from a
    # threaded process can deadlock
    pool = (multiprocessing.get_context("forkserver").Pool(jobs)
            if jobs > 1 and spec["sudoku"] else None)
    try:
        for level, count in sorted(spec["sudoku"].items()):
            found, skipped, misses, k = [], 0, 0, 0
            batch = 1 if pool is None else jobs * 4
            while len(found) + skipped < count:
                attempts = _attempts(spec["seed"], level, k, k + batch)
                k += batch
                results = (pool.map(books._attempt, attempts) if pool
                           else map(books._attempt, attempts))
                for puzzle in results:
                    if len(found) + skipped == count:
                        break
                    misses += 1
                    if puzzle is not None:
                        mark = sudoku.fingerprint(sudoku.from_string(puzzle["solution"]))
                        if mark not in seen:
                            seen.add(mark)
                            puzzle["fingerprint"] = mark
                            found.append(puzzle)
                            misses = 0
                            continue
                    if misses >= ATTEMPT_BUDGET[level]:
                        skipped += 1
                        misses = 0
                        rejected.append({"type": "sudoku", "level": level, "reason":
                                         "no new level %d puzzle within %d attempts" % (
                                             level, ATTEMPT_BUDGET[level])})
            found.sort(key=lambda p: (p["score"], p["givens"]))
            chosen.extend(found)
            if log:
                log("sudoku level %d: %d of %d" % (level, len(found), count))
    finally:
        if pool:
            pool.close()
            pool.join()
    return [{"type": "sudoku", "level": p["level"], "givens": p["givens"],
             "solution": p["solution"], "score": p["score"],
             "techniques": [grader.NAMES[t] for t in p["techniques"]],
             "fingerprint": p["fingerprint"], "title": "Sudoku, level %d" % p["level"]}
            for p in chosen]


def make_wordsearches(spec, rejected, blocklist):
    out = []
    for item in spec["lists"]:
        rng = random.Random("%s:wordsearch:%d" % (spec["seed"], item["index"]))
        try:
            made = ws.make(item["hidden"], rng, size=GRID, band=spec["band"], blocklist=blocklist)
        except (RuntimeError, ValueError) as error:
            rejected.append({"type": "word-search", "item": item["index"], "title": item["title"],
                             "reason": "could not lay out the words in a %d x %d grid (%s)" % (
                                 GRID, GRID, error)})
            continue
        out.append({"type": "word-search", "title": item["title"], "words": item["words"],
                    "hidden": item["hidden"], "grid": made["grid"],
                    "placements": made["placements"], "band": spec["band"],
                    "fingerprint": ws.fingerprint(made["grid"])})
    return out


def make_nonograms(spec, area, rejected):
    out = []
    for item in sorted(spec["pictures"], key=lambda p: (p["level"], p["grade"]["score"],
                                                        p["index"])):
        grade = item["grade"]
        if interior.nonogram_fit(grade["row_clues"], grade["col_clues"], area) is None:
            rejected.append({"type": "nonogram", "item": item["index"], "name": item["name"],
                             "reason": "its clues are too long to print at a readable size "
                                       "on this trim"})
            continue
        out.append({"type": "nonogram", "name": item["name"], "title": item["name"],
                    "size": item["size"], "level": item["level"], "solution": item["rows"],
                    "row_clues": grade["row_clues"], "col_clues": grade["col_clues"],
                    "fingerprint": item["fingerprint"]})
    return out


def number(puzzles):
    for k, p in enumerate(puzzles, 1):
        p["number"] = k
    return puzzles


def generate(spec, rejected, jobs=1, log=None):
    """Every puzzle of the book, numbered: sudoku (easiest first), word searches (input
    order), nonograms (easiest first)."""
    blocklist = ws.load_blocklist()
    puzzles = make_sudoku(spec, rejected, jobs, log) + make_wordsearches(spec, rejected, blocklist)
    # the gutter grows with the page count: plan with every picture that fits the
    # widest text area, then keep those that fit at that page count's gutter. The
    # final book has no more pages, so its gutter is no wider and they all still fit.
    pictures = make_nonograms(spec, interior.safe_area(spec["trim"], kdp.MIN_PAGES), [])
    pages = len(interior.plan(spec, number(puzzles + pictures)))
    pictures = make_nonograms(spec, interior.safe_area(spec["trim"], pages), rejected)
    return number(puzzles + pictures)


# ------------------------------------------------------------------ checks


def check(puzzles, blocklist=None):
    """Re-prove every puzzle by a second path. Raises CheckError listing every fault;
    returns the names of the checks passed."""
    blocklist = ws.load_blocklist() if blocklist is None else blocklist
    faults, marks = [], set()
    for p in puzzles:
        n = p["number"]
        if p["type"] == "sudoku":
            givens = sudoku.from_string(p["givens"])
            if sudoku.count_solutions(givens, 2) != 1:
                faults.append("puzzle %d: the sudoku does not have exactly one solution" % n)
            graded = grader.grade(givens, 10)
            if graded is None or graded["level"] != p["level"]:
                faults.append("puzzle %d: the sudoku is not level %d" % (n, p["level"]))
            elif sudoku.to_string(graded["solution"]) != p["solution"]:
                faults.append("puzzle %d: the stored solution is wrong" % n)
        elif p["type"] == "word-search":
            lines = ws.readings(p["grid"])
            for word in p["hidden"]:
                hits = ws.find_all(p["grid"], word, lines)
                if len(hits) != 1:
                    faults.append("puzzle %d: %s is found %d times" % (n, word, len(hits)))
            for kind, word, _ in ws.problems(p["grid"], p["placements"], blocklist=blocklist):
                faults.append("puzzle %d: %s word %s" % (n, kind, word))
        else:
            grade = nonogram.grade(p["solution"])
            if grade is None:
                faults.append("puzzle %d: the line solver cannot finish the nonogram" % n)
            elif [grade["row_clues"], grade["col_clues"]] != [p["row_clues"], p["col_clues"]]:
                faults.append("puzzle %d: the clues do not match the picture" % n)
            count, _ = nonogram.count_solutions(p["row_clues"], p["col_clues"], 2)
            if count != 1:
                faults.append("puzzle %d: the nonogram has %d solutions" % (n, count))
        if p["fingerprint"] in marks:
            faults.append("puzzle %d repeats an earlier puzzle" % n)
        marks.add(p["fingerprint"])
    if faults:
        raise CheckError("; ".join(faults))
    return ["sudoku: one solution each (backtracking counter) and the stated level (grader)",
            "word search: every word found exactly once, no offensive word outside a listed word",
            "nonogram: finished by the line solver and one solution (independent counter)",
            "no puzzle repeated"]


def check_pdf(path, pages, trim):
    faults = pdfcheck.problems(path, pages=pages, size=(trim[0] * 72.0, trim[1] * 72.0))
    if faults:
        raise CheckError("the interior PDF is not print-ready: " + "; ".join(faults))
    return "interior PDF: %d pages of %g x %g in, fonts embedded, black ink, vector only" % (
        pages, trim[0], trim[1])


# ------------------------------------------------------------------ rows and files


def dataset_row(p, where):
    page, solution_page = where[p["number"]]
    row = {"number": p["number"], "type": p["type"], "level": p.get("level"),
           "techniques": p.get("techniques", []), "page": page, "solutionPage": solution_page,
           "fingerprint": p["fingerprint"], "title": p["title"]}
    if p["type"] == "sudoku":
        row.update({"puzzle": p["givens"], "solution": p["solution"]})
    elif p["type"] == "word-search":
        row.update({"puzzle": {"grid": p["grid"], "words": p["words"], "hidden": p["hidden"]},
                    "solution": [{"word": q["word"], "row": q["row"] + 1, "column": q["col"] + 1,
                                  "direction": q["direction"]} for q in p["placements"]]})
    else:
        row.update({"puzzle": {"size": p["size"], "rowClues": p["row_clues"],
                               "colClues": p["col_clues"]}, "solution": p["solution"]})
    return row


def counts(puzzles):
    expert = sum(1 for p in puzzles if p["type"] == "sudoku" and p["level"] >= EXPERT_FROM)
    return len(puzzles) - expert, expert


def workers():
    """Worker processes: one per 4 GB of Actor memory on Apify (one CPU core each);
    every core when run locally."""
    memory = os.environ.get("ACTOR_MEMORY_MBYTES") or os.environ.get("APIFY_MEMORY_MBYTES")
    cores = os.cpu_count() or 1
    if memory and memory.isdigit():
        return max(1, min(cores, int(memory) // 4096))
    return cores


def make_book(spec, rejected, folder, jobs=1, log=None, font_dir=None):
    """Generate, check and write the book into `folder`. Returns (puzzles, rows, output,
    file names). Raises CheckError when any check fails."""
    font_dir = font_dir or cover.fonts_dir()
    puzzles = generate(spec, rejected, jobs, log)
    if not puzzles:
        raise CheckError("no puzzle could be made; see OUTPUT.rejected")
    passed = check(puzzles)
    path = os.path.join(folder, "interior.pdf")
    try:
        pages, gutter, items, where = interior.build(spec, puzzles, path, font_dir)
    except layout.LayoutError as error:
        raise CheckError("layout check failed: %s" % error) from error
    passed.append(check_pdf(path, pages, spec["trim"]))
    if gutter != kdp.min_gutter(pages):
        raise CheckError("gutter %.3f in does not match KDP's %.3f in" % (
            gutter, kdp.min_gutter(pages)))
    passed.append("inside margin: KDP's minimum gutter of %.3f in for %d pages plus 2 pt, so no "
                  "line reaches it" % (gutter, pages))
    low, high = rules.page_range(spec["binding"], spec["trim"][0], spec["trim"][1], spec["paper"])
    if not low <= pages <= high or pages % 2:
        raise CheckError("%d pages is outside KDP's %d-%d for this trim" % (pages, low, high))
    rows = [dataset_row(p, where) for p in puzzles]
    files = ["interior.pdf", "puzzles.json"]
    with open(os.path.join(folder, "puzzles.json"), "w", encoding="utf-8") as handle:
        json.dump(rows, handle, indent=1, ensure_ascii=False)
        handle.write("\n")
    if spec["coverTemplate"]:
        width, height = spec["trim"]
        cover.build_template(spec["binding"], width, height, pages, spec["paper"],
                             os.path.join(folder, "cover-template.pdf"),
                             os.path.join(folder, "cover-template.png"), 300, font_dir)
        files += ["cover-template.pdf", "cover-template.png"]
    standard, expert = counts(puzzles)
    notes = sum(1 for kind, _ in items if kind == "notes")
    output = {
        "seed": spec["seed"], "title": spec["title"], "author": spec["author"],
        "binding": spec["binding"], "trim": spec["trimName"], "paper": spec["paper"],
        "pages": pages, "gutterIn": gutter, "notesPages": notes,
        "solutionsStartPage": next(i for i, (k, _) in enumerate(items) if k == "solutions") + 1,
        "counts": {"sudoku": sum(1 for p in puzzles if p["type"] == "sudoku"),
                   "wordSearch": sum(1 for p in puzzles if p["type"] == "word-search"),
                   "nonogram": sum(1 for p in puzzles if p["type"] == "nonogram"),
                   "standardPuzzles": standard, "expertSudoku": expert},
        "sudokuLevels": {str(level): sum(1 for p in puzzles if p["type"] == "sudoku"
                                         and p["level"] == level)
                         for level in sorted(spec["sudoku"])},
        "checksPassed": passed, "rejected": rejected, "files": files,
        "cover": cover.numbers(spec["binding"], spec["trim"][0], spec["trim"][1], pages,
                               spec["paper"]) if spec["coverTemplate"] else None,
        "rulesReadOn": rules.RULES_READ_ON,
    }
    if spec["binding"] == rules.HARDCOVER and notes > 2:
        output["note"] = ("%d notes pages were added to reach KDP's hardcover minimum of %d "
                          "pages" % (notes, kdp.HC_MIN_PAGES))
    return puzzles, rows, output, files
