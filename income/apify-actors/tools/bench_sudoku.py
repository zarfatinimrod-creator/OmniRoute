"""Measure what one sudoku of each level costs to generate: generation attempts
and CPU seconds per accepted puzzle, the way the Puzzle Book Interior Actor
generates them (puzzlebooks.sudoku.make_puzzle with the Actor's clue ranges).

    python3 tools/bench_sudoku.py --per-level 50 --jobs 4 --out FILE.json

The result sets the Actor's attempt budget per puzzle (ATTEMPT_BUDGET in
puzzle-book-interior/src/core.py) and the price check in the build report.
FILE must be outside the repository.
"""
import argparse
import json
import multiprocessing
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

import common  # noqa: E402,F401  (puts puzzle-books on the path)
from puzzlebooks import sudoku  # noqa: E402

from tools import outside_repo  # noqa: E402

# the clue ranges the Actor uses (the two ladder books' rungs)
CLUES = {1: (38, 42), 2: (32, 36), 3: (24, 81), 4: (24, 81), 5: (22, 81),
         6: (20, 81), 7: (20, 81), 8: (20, 81), 9: (20, 81), 10: (20, 81)}


def attempt(job):
    seed_text, level = job
    low, high = CLUES[level]
    start = time.process_time()
    puzzle = sudoku.make_puzzle(seed_text, level, low, high)
    return puzzle is not None, time.process_time() - start


def percentile(values, share):
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round(share * (len(ordered) - 1)))))
    return ordered[index]


def bench_level(pool, level, wanted, batch=64):
    per_puzzle = []  # (attempts, cpu seconds) for each accepted puzzle
    attempts, cpu, k = 0, 0.0, 0
    while len(per_puzzle) < wanted:
        jobs = [("bench:L%d:%d" % (level, i), level) for i in range(k, k + batch)]
        k += batch
        for ok, seconds in pool.imap(attempt, jobs, chunksize=4):
            attempts += 1
            cpu += seconds
            if ok:
                per_puzzle.append((attempts, cpu))
                attempts, cpu = 0, 0.0
                if len(per_puzzle) == wanted:
                    break
    tries = [a for a, _ in per_puzzle]
    secs = [s for _, s in per_puzzle]
    return {
        "level": level, "puzzles": wanted,
        "attempts": {"mean": round(sum(tries) / wanted, 2), "p50": percentile(tries, 0.5),
                     "p95": percentile(tries, 0.95), "p99": percentile(tries, 0.99),
                     "max": max(tries)},
        "cpu_s": {"mean": round(sum(secs) / wanted, 3), "p50": round(percentile(secs, 0.5), 3),
                  "p95": round(percentile(secs, 0.95), 3), "p99": round(percentile(secs, 0.99), 3),
                  "max": round(max(secs), 3)},
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--per-level", type=int, default=50)
    parser.add_argument("--levels", default="1-10")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    out = outside_repo(args.out)
    first, last = (int(v) for v in args.levels.split("-"))
    results = []
    with multiprocessing.Pool(args.jobs) as pool:
        for level in range(first, last + 1):
            started = time.time()
            row = bench_level(pool, level, args.per_level)
            row["wall_s"] = round(time.time() - started, 1)
            results.append(row)
            print(json.dumps(row), flush=True)
            with open(out, "w", encoding="utf-8") as handle:
                json.dump({"python": sys.version.split()[0], "jobs": args.jobs,
                           "levels": results}, handle, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
