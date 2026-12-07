#!/usr/bin/env python3
"""Independent check of the two week-2 books, as a reader would do it.

    python3 tools/verify_batch2.py OUT BOOK1_OUT

OUT holds sudoku-ladder-2/ and garden-nonograms/; BOOK1_OUT holds sudoku-ladder/
(for the "no grid of Book 1 again" check). Needs poppler's pdftotext.

Everything below shares no code with the generator (only the standard library),
except section C4, which re-runs the repository's grader on the stored puzzles and
checks each of its steps against the solution found here independently.
"""
import collections
import json
import os
import re
import subprocess
import sys


def words(pdf, first, last):
    xml = subprocess.run(["pdftotext", "-bbox", "-f", str(first), "-l", str(last), pdf, "-"],
                         capture_output=True, text=True, check=True).stdout
    pages = []
    for page in re.split(r"<page ", xml)[1:]:
        pages.append([(float(a), float(b), float(c), float(d), t) for a, b, c, d, t in re.findall(
            r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>',
            page)])
    return pages


def ok(text):
    print("  ok  " + text)


# ------------------------------------------------------------------ sudoku


def sudoku_solutions(grid, limit=2):
    """A naive depth-first search, written separately from the generator."""
    g = list(grid)
    found = []

    def allowed(i, d):
        r, c = divmod(i, 9)
        if any(g[r * 9 + k] == d or g[k * 9 + c] == d for k in range(9)):
            return False
        br, bc = r - r % 3, c - c % 3
        return all(g[(br + a) * 9 + bc + b] != d for a in range(3) for b in range(3))

    def go():
        if len(found) >= limit:
            return
        best, options = -1, None
        for i in range(81):
            if g[i] == 0:
                o = [d for d in range(1, 10) if allowed(i, d)]
                if options is None or len(o) < len(options):
                    best, options = i, o
                    if len(o) <= 1:
                        break
        if best < 0:
            found.append("".join(map(str, g)))
            return
        for d in options:
            g[best] = d
            go()
            g[best] = 0

    go()
    return found


def sudoku_canonical(solution):
    best = None
    for flip in (False, True):
        for turns in range(4):
            out, rename = [], {}
            for r in range(9):
                for c in range(9):
                    rr, cc = (c, r) if flip else (r, c)
                    for _ in range(turns):
                        rr, cc = cc, 8 - rr
                    d = solution[rr * 9 + cc]
                    rename.setdefault(d, str(len(rename) + 1))
                    out.append(rename[d])
            text = "".join(out)
            best = text if best is None or text < best else best
    return best


def fit_offset(values, step, count, low, high):
    """The grid edge, between low and high, that puts the printed digits nearest to
    cell centres."""
    best = None
    edge = low
    while edge <= high:
        err = sum(min(abs(v - (edge + (k + 0.5) * step)) for k in range(count)) for v in values)
        if best is None or err < best[0]:
            best = (err, edge)
        edge += 0.25
    return best[1]


def read_grid(digits, size, left, top, slack=8.0):
    """Digits (x0, y0, x1, y1, text) of one 9 x 9 grid of side `size` whose top-left
    corner is near (left, top) -> 81-char string."""
    step = size / 9.0
    xs = [(w[0] + w[2]) / 2 for w in digits]
    ys = [(w[1] + w[3]) / 2 for w in digits]
    left = fit_offset(xs, step, 9, left - slack, left + slack)
    top = fit_offset(ys, step, 9, top - slack, top + slack)
    cells = ["0"] * 81
    for (x0, y0, x1, y1, t), cx, cy in zip(digits, xs, ys):
        c, r = int((cx - left) // step), int((cy - top) // step)
        if 0 <= r < 9 and 0 <= c < 9:
            cells[r * 9 + c] = t
    return "".join(cells)


def check_sudoku(out, book1):
    folder = os.path.join(out, "sudoku-ladder-2")
    data = json.load(open(os.path.join(folder, "puzzles.json")))
    info = json.load(open(os.path.join(folder, "build-info.json")))
    P = data["puzzles"]
    print("C. The Sudoku Ladder, Book 2: %d puzzles" % len(P))
    for p in P:
        givens = [int(ch) for ch in p["givens"]]
        assert sudoku_solutions(givens) == [p["solution"]], p["number"]
        assert all(g in ("0", s) for g, s in zip(p["givens"], p["solution"]))
    ok("C1 every puzzle has exactly one solution (naive search) and it is the stored one")
    sample = data["cover_sample"]
    assert sudoku_solutions([int(ch) for ch in sample["givens"]]) == [sample["solution"]]
    mine = {sudoku_canonical(p["solution"]) for p in P}
    assert len(mine) == len(P)
    assert sudoku_canonical(sample["solution"]) not in mine
    old = json.load(open(os.path.join(book1, "sudoku-ladder", "puzzles.json")))["puzzles"]
    theirs = {sudoku_canonical(p["solution"]) for p in old}
    assert not mine & theirs and sudoku_canonical(sample["solution"]) not in theirs
    ok("C2 no two grids alike, and none equal to any of Book 1's %d (8 turns x digit renaming); "
       "the back-cover puzzle has one solution and is not in the book" % len(old))
    rungs = collections.Counter(p["rung"] for p in P)
    assert rungs == {6: 20, 7: 20, 8: 20, 9: 20, 10: 20}, rungs
    quota = collections.Counter((p["rung"], t) for p in P for t in p["techniques"])
    for rung, pairs in ((6, [("skyscraper", 7), ("two_string_kite", 7)]),
                        (8, [("xyz_wing", 6), ("w_wing", 6)]),
                        (9, [("color_wrap", 6), ("color_trap", 6)])):
        for t, n in pairs:
            assert quota[(rung, t)] >= n, (rung, t, quota[(rung, t)])
    assert quota[(7, "swordfish")] == 20 and quota[(10, "xy_chain")] == 20
    ok("C3 20 per rung; quotas: rung 6 skyscraper %d / kite %d, rung 7 swordfish 20, rung 8 "
       "XYZ %d / W %d, rung 9 wrap %d / trap %d, rung 10 XY-chain 20" % (
           quota[(6, "skyscraper")], quota[(6, "two_string_kite")], quota[(8, "xyz_wing")],
           quota[(8, "w_wing")], quota[(9, "color_wrap")], quota[(9, "color_trap")]))
    # C4: the repository grader, checked against the independent solutions above
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    from puzzlebooks import grader  # noqa: E402
    steps = 0
    for p in P:
        result = grader.grade([int(ch) for ch in p["givens"]], 10)
        assert result and result["level"] == p["rung"], p["number"]
        for step in result["steps"]:
            if step.get("place"):
                assert p["solution"][step["place"][0]] == str(step["place"][1])
            for cell, digit in step.get("elim", ()):
                assert p["solution"][cell] != str(digit), (p["number"], step["t"])
            steps += 1
    ok("C4 the grader re-run on the stored givens gives each puzzle its rung; all %d steps "
       "place right digits and remove only wrong marks" % steps)
    pdf = os.path.join(folder, "interior.pdf")
    pages = words(pdf, 1, info["interior"]["pages"])
    page_of = {}
    for n, ws in enumerate(pages, start=1):
        text = " ".join(w[4] for w in sorted(ws, key=lambda w: (round(w[1]), w[0])))
        m = re.match(r"Puzzle (\d+) Rung (\d+)", text)
        if m:
            page_of[int(m.group(1))] = n
            assert int(m.group(2)) == P[int(m.group(1)) - 1]["rung"]
    assert sorted(page_of) == list(range(1, len(P) + 1)), len(page_of)
    for p in P:
        ws = pages[page_of[p["number"]] - 1]
        big = [w for w in ws if len(w[4]) == 1 and w[4].isdigit() and w[3] - w[1] > 25]
        # the 6.5 in grid is centred in the 7.375 in wide safe area; the gutter is on the left
        # of odd pages; the grid starts about 127 pt below the top of the page
        left = (45.0 if page_of[p["number"]] % 2 else 36.0) + (7.375 - 6.5) * 36
        assert read_grid(big, 6.5 * 72, left, 127.2) == p["givens"], p["number"]
    ok("C5 the givens printed on all %d puzzle pages equal the stored puzzles (pages %d-%d)" % (
        len(P), min(page_of.values()), max(page_of.values())))
    got = {}
    first = info["interior"]["solutions_page"]
    for n in range(first, len(pages) + 1):
        ws = pages[n - 1]
        labels = [(w, int(ws[k + 1][4])) for k, w in enumerate(ws[:-1])
                  if w[4] == "Puzzle" and ws[k + 1][4].isdigit()]
        digits = [w for w in ws if len(w[4]) == 1 and w[4].isdigit() and 8 < w[3] - w[1] < 20]
        for label, number in labels:
            inside = [w for w in digits if label[0] - 5 <= w[0] <= label[0] + 255
                      and label[3] < w[1] < label[3] + 262]
            got[number] = read_grid(inside, 3.45 * 72, label[0], label[1] + 24) if len(inside) == 81 else None
    bad = [p["number"] for p in P if got.get(p["number"]) != p["solution"]]
    assert not bad, bad[:5]
    ok("C6 the solutions printed from page %d equal the stored solutions" % first)
    return info


# ------------------------------------------------------------------ nonograms


def runs(line):
    out, n = [], 0
    for v in line:
        if v:
            n += 1
        elif n:
            out.append(n)
            n = 0
    return out + ([n] if n else [])


def placements(clue, size):
    """Every way to put the blocks of `clue` in a line of `size` squares."""
    if not clue:
        return [[0] * size]
    out = []

    def go(k, start, line):
        if k == len(clue):
            out.append(line + [0] * (size - len(line)))
            return
        rest = sum(clue[k + 1:]) + len(clue) - k - 1
        for s in range(start, size - clue[k] - rest + 1):
            go(k + 1, s + clue[k] + 1, line + [0] * (s - len(line)) + [1] * clue[k] + (
                [0] if k + 1 < len(clue) else []))
    go(0, 0, [])
    return out


def agrees(fill, line):
    return all(v is None or v == f for v, f in zip(line, fill))


def full_rule(fills, line):
    good = [f for f in fills if agrees(f, line)]
    if not good:
        return None
    return [good[0][i] if all(f[i] == good[0][i] for f in good) else line[i] for i in range(len(line))]


def basic_rule(clue, fills, line):
    """Counting from the ends: placements that keep off known-empty squares only."""
    if sum(1 for v in line if v == 1) == sum(clue):
        return [1 if v == 1 else 0 for v in line]
    blind = [None if v == 1 else v for v in line]
    good = [f for f in fills if agrees(f, blind)]
    starts = []
    for f in good:
        s, k = [], 0
        while k < len(f):
            if f[k] and (k == 0 or not f[k - 1]):
                s.append(k)
            k += 1
        starts.append(s)
    out = list(line)
    if not clue:
        return [0] * len(line)
    left, right = min(starts), max(starts)
    for i, length in enumerate(clue):
        for c in range(right[i], left[i] + length):
            out[c] = 1
    gaps = [(0, left[0])] + [(right[i] + clue[i], left[i + 1]) for i in range(len(clue) - 1)]
    gaps.append((right[-1] + clue[-1], len(line)))
    for a, b in gaps:
        for c in range(a, b):
            out[c] = 0
    return out


def line_solve(rows, cols, basic_only):
    h, w = len(rows), len(cols)
    rf = [placements(c, w) for c in rows]
    cf = [placements(c, h) for c in cols]
    grid = [[None] * w for _ in range(h)]
    changed = True
    while changed:
        changed = False
        for r in range(h):
            new = basic_rule(rows[r], rf[r], grid[r]) if basic_only else full_rule(rf[r], grid[r])
            if new is None:
                return None
            if new != grid[r]:
                grid[r], changed = new, True
        for c in range(w):
            col = [grid[r][c] for r in range(h)]
            new = basic_rule(cols[c], cf[c], col) if basic_only else full_rule(cf[c], col)
            if new is None:
                return None
            if new != col:
                for r in range(h):
                    grid[r][c] = new[r]
                changed = True
    return grid


def count_pictures(rows, cols, limit=2):
    """Backtracking with full line propagation; stops at `limit` solutions."""
    h, w = len(rows), len(cols)
    rf = [placements(c, w) for c in rows]
    cf = [placements(c, h) for c in cols]
    found = []

    def settle(grid):
        changed = True
        while changed:
            changed = False
            for r in range(h):
                new = full_rule(rf[r], grid[r])
                if new is None:
                    return False
                if new != grid[r]:
                    grid[r], changed = new, True
            for c in range(w):
                col = [grid[r][c] for r in range(h)]
                new = full_rule(cf[c], col)
                if new is None:
                    return False
                if new != col:
                    for r in range(h):
                        grid[r][c] = new[r]
                    changed = True
        return True

    def go(grid):
        if len(found) >= limit or not settle(grid):
            return
        for r in range(h):
            for c in range(w):
                if grid[r][c] is None:
                    for v in (1, 0):
                        copy = [list(x) for x in grid]
                        copy[r][c] = v
                        go(copy)
                    return
        found.append(grid)

    go([[None] * w for _ in range(h)])
    return found


def picture_canonical(rows):
    g = [[ch == "#" for ch in r] for r in rows]
    forms = []
    for _ in range(4):
        g = [list(r) for r in zip(*g[::-1])]
        forms += [g, [r[::-1] for r in g]]
    return min("/".join("".join("#" if v else "." for v in r) for r in f) for f in forms)


def printed_clues(ws, size):
    """Row and column clues read back from one puzzle page."""
    date = next(w for w in ws if w[4] == "Date")
    header = max(w[3] for w in ws if w[4] == "Puzzle")
    nums = [w for w in ws if w[4].isdigit() and header + 2 < w[1] < date[1] - 2]
    lines = []
    for w in sorted(nums, key=lambda w: w[1]):
        if lines and abs(lines[-1][0][1] - w[1]) < 2:
            lines[-1].append(w)
        else:
            lines.append([w])
    row_lines, col_lines = lines[-size:], lines[:-size]
    rows = [[int(w[4]) for w in sorted(line, key=lambda w: w[0])] for line in row_lines]
    centres = sorted((w[0] + w[2]) / 2 for w in col_lines[-1])
    cols = [[] for _ in range(size)]
    for line in col_lines:
        for w in line:
            cx = (w[0] + w[2]) / 2
            cols[min(range(size), key=lambda k: abs(centres[k] - cx))].append(int(w[4]))
    heights = [w[3] - w[1] for line in lines for w in line]
    level = next(w for w in ws if w[4] == "Level")  # the header word, 16 pt Sans Bold
    return rows, cols, min(heights) / (level[3] - level[1])


def check_nonograms(out):
    folder = os.path.join(out, "garden-nonograms")
    data = json.load(open(os.path.join(folder, "puzzles.json")))
    info = json.load(open(os.path.join(folder, "build-info.json")))
    P = data["puzzles"]
    print("D. Garden Nonograms: %d puzzles" % len(P))
    size_of = {1: 10, 2: 15, 3: 15, 4: 20, 5: 20}
    marks = {}
    for p in P:
        rows = [runs([ch == "#" for ch in r]) for r in p["solution"]]
        cols = [runs([r[c] == "#" for r in p["solution"]]) for c in range(len(p["solution"]))]
        assert rows == p["row_clues"] and cols == p["col_clues"], p["number"]
        assert len(p["solution"]) == size_of[p["level"]] == p["size"]
        sols = count_pictures(rows, cols)
        want = [[1 if ch == "#" else 0 for ch in r] for r in p["solution"]]
        assert len(sols) == 1 and sols[0] == want, p["number"]
        assert line_solve(rows, cols, False) == want, p["number"]
        basic = line_solve(rows, cols, True) == want
        assert basic == (p["level"] in (1, 2, 4)), (p["number"], p["level"], basic)
        marks.setdefault(picture_canonical(p["solution"]), []).append(p["number"])
    for d in data["demo"].values():
        marks.setdefault(picture_canonical(d["solution"]), []).append(d["name"])
    assert all(len(v) == 1 for v in marks.values()), [v for v in marks.values() if len(v) > 1]
    ok("D1 clues recomputed from every stored picture equal the stored clues; sizes fit the levels")
    ok("D2 an independent backtracking counter finds exactly one solution for each, equal to the "
       "picture, and one-line-at-a-time reasoning finishes every grid")
    ok("D3 levels 1, 2, 4 finish by counting from the ends alone, levels 3 and 5 do not")
    ok("D4 no two pictures (nor the cover and how-to pictures) are equal under the 8 turns and mirrors")
    pdf = os.path.join(folder, "interior.pdf")
    pages = words(pdf, 1, info["interior"]["pages"])
    page_of, smallest = {}, 99.0  # smallest clue height / height of the 16 pt header word
    for n, ws in enumerate(pages, start=1):
        text = " ".join(w[4] for w in sorted(ws, key=lambda w: (round(w[1]), w[0]))[:6])
        m = re.match(r"Puzzle (\d+) Level (\d+)", text)
        if m:
            page_of[int(m.group(1))] = n
    assert sorted(page_of) == list(range(1, len(P) + 1)), len(page_of)
    for p in P:
        rows, cols, low = printed_clues(pages[page_of[p["number"]] - 1], p["size"])
        assert rows == [c or [0] for c in p["row_clues"]], p["number"]
        assert cols == [c or [0] for c in p["col_clues"]], p["number"]
        smallest = min(smallest, low)
    assert smallest > 0.99, smallest
    ok("D5 the clues printed on all %d puzzle pages equal the clues of the stored pictures; "
       "every clue number is as tall as the 16 pt header word (smallest ratio %.3f)" % (len(P), smallest))
    first = info["interior"]["solutions_page"]
    named = set()
    for n in range(first, len(pages) + 1):
        text = " ".join(w[4] for w in pages[n - 1])
        for p in P:
            if re.search(r"(^| )%d\. %s( |$)" % (p["number"], re.escape(p["name"])), text):
                named.add(p["number"])
    assert named == set(range(1, len(P) + 1)), sorted(set(range(1, len(P) + 1)) - named)[:5]
    ok("D6 every picture's name is printed with its number on the solution pages, from page %d" % first)
    puzzle_text = " ".join(w[4] for n in page_of.values() for w in pages[n - 1]).lower()
    leaks = sorted({p["name"] for p in P if re.search(r"\b%s\b" % re.escape(p["name"].lower()), puzzle_text)})
    assert not leaks, leaks
    ok("D7 no picture name appears on any puzzle page")
    return info


def main():
    out, book1 = sys.argv[1], sys.argv[2]
    check_sudoku(out, book1)
    check_nonograms(out)
    banned = re.compile(r"picross|pic-a-pix|griddler|hanjie|hidden picture|nintendo|conceptis", re.I)
    for slug in ("sudoku-ladder-2", "garden-nonograms"):
        folder = os.path.join(out, slug)
        text = open(os.path.join(folder, "metadata.md")).read()
        text += subprocess.run(["pdftotext", os.path.join(folder, "interior.pdf"), "-"],
                               capture_output=True, text=True).stdout
        text += subprocess.run(["pdftotext", os.path.join(folder, "cover.pdf"), "-"],
                               capture_output=True, text=True).stdout
        assert not banned.search(text), (slug, banned.search(text).group(0))
    ok("E  no banned brand name in either listing, interior or cover")
    print("all checks passed")


if __name__ == "__main__":
    main()
