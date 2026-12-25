"""Small books for the tests: quick to make, built from fixed public puzzles."""
import copy
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from puzzlebooks import books, sudoku  # noqa: E402

# One fixed puzzle per rung (the same ones test_sudoku.py checks).
RUNG = {
    1: "069054008100906070704008396007580100006207900005043700693800401070405009500390620",
    2: "070058903052943607000000050000500001049201870100007000080000000304895760905370080",
    3: "001000090600003010040092800030200040700406008050008020005980070060700001070000500",
    4: "009020800000900750700000192090004600000259000004700010962000003075008000008040900",
    5: "018000000000540080900600007000050320600000005097020000300002001050078000000000640",
}
# the one lesson each rung of the small book keeps (the fixtures hold these moves)
LESSON = {1: "naked_single", 2: "hidden_single", 3: "pointing", 4: "naked_triple", 5: "y_wing"}


def small_ladder(extra_rung1=8, extra_rung2=4):
    """A sudoku ladder book of 5 rungs and a handful of puzzles: (book, data)."""
    book = copy.deepcopy(books.load_book("sudoku-ladder"))
    for rung in book["rungs"]:
        rung["lessons"] = [l for l in rung["lessons"] if l["technique"] == LESSON[rung["level"]]]
        assert rung["lessons"], rung["level"]
    by_rung = {level: [books.graded(text)] for level, text in RUNG.items()}
    for level, low, high, wanted in ((1, 38, 42, extra_rung1), (2, 32, 36, extra_rung2)):
        k = 0
        while len(by_rung[level]) < wanted + 1:
            puzzle = sudoku.make_puzzle("helper:%d:%d" % (level, k), level, low, high)
            k += 1
            if puzzle:
                by_rung[level].append(puzzle)
    puzzles = []
    for level in sorted(by_rung):
        for puzzle in by_rung[level]:
            puzzles.append(books.ladder_entry(len(puzzles) + 1, level, puzzle))
    return book, {"kind": "sudoku", "puzzles": puzzles}


def small_birds(seed="helper", per_habitat=2):
    """A word-search book with two puzzles per habitat: (book, data)."""
    book = copy.deepcopy(books.load_book("birdwatcher"))
    del book["uses_per_bird"]  # a few puzzles cannot show every bird two or three times
    for habitat in book["habitats"]:
        habitat["puzzles"] = per_habitat
    total = per_habitat * len(book["habitats"])
    third = total // 3
    book["bands"] = [[1, third], [third + 1, 2 * third], [2 * third + 1, total]]
    return book, books.generate_wordsearch(book, seed)
