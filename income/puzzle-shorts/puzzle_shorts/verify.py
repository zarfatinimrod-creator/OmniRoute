"""Puzzle verifiers: one per format.

Every verifier takes the ``puzzle`` object of a script and returns
``{"solutions": [...], "details": {...}}``.  ``verify(script)`` then insists on
exactly one solution and on that solution being the script's stated answer.
The build stops on any mismatch: a wrong answer in a published video cannot be
taken back.
"""

from __future__ import annotations

import hashlib
import itertools
import json
from fractions import Fraction


class PuzzleError(ValueError):
    """The puzzle is malformed, ambiguous, or its stated answer is wrong."""


# --------------------------------------------------------------------------
# F1  number sequence
# --------------------------------------------------------------------------

def _generate(rule: dict, shown: list[int], count: int) -> list[int]:
    kind = rule.get("type")
    if kind == "poly":  # a(n) = c0 + c1*n + c2*n^2 + ..., n = 1, 2, 3, ...
        coeffs = rule["coeffs"]
        return [sum(c * n**k for k, c in enumerate(coeffs)) for n in range(1, count + 1)]
    if kind == "affine":  # a(n) = mul * a(n-1) + add
        out = [shown[0]]
        while len(out) < count:
            out.append(rule["mul"] * out[-1] + rule["add"])
        return out
    if kind == "sum2":  # a(n) = a(n-1) + a(n-2) + add
        out = list(shown[:2])
        while len(out) < count:
            out.append(out[-1] + out[-2] + rule.get("add", 0))
        return out
    raise PuzzleError(f"sequence: unknown rule type {kind!r}")


def _fit_quadratic(shown: list[int]):
    """Next term of the degree <= 2 polynomial through all shown terms, or None."""
    d1 = [b - a for a, b in zip(shown, shown[1:])]
    d2 = [b - a for a, b in zip(d1, d1[1:])]
    if len(set(d2)) != 1:
        return None
    return shown[-1] + d1[-1] + d2[0]


def _fit_affine(shown: list[int]):
    a, b, c = shown[:3]
    if b == a:
        return None
    mul = Fraction(c - b, b - a)
    add = b - mul * a
    if mul.denominator != 1 or add.denominator != 1:
        return None
    for x, y in zip(shown, shown[1:]):
        if mul * x + add != y:
            return None
    return int(mul * shown[-1] + add)


def _fit_sum2(shown: list[int]):
    add = shown[2] - shown[1] - shown[0]
    for i in range(2, len(shown)):
        if shown[i] != shown[i - 1] + shown[i - 2] + add:
            return None
    return shown[-1] + shown[-2] + add


def verify_sequence(puzzle: dict) -> dict:
    shown = puzzle["shown"]
    if len(shown) < 5 or not all(isinstance(x, int) for x in shown):
        raise PuzzleError("sequence: show at least 5 whole numbers")
    generated = _generate(puzzle["rule"], shown, len(shown) + 1)
    if generated[:-1] != shown:
        raise PuzzleError(f"sequence: declared rule gives {generated[:-1]}, script shows {shown}")
    # Ambiguity guard: every simple rule family that fits all shown terms must
    # agree on the next term.
    fits = {"declared": generated[-1]}
    for name, fn in (("quadratic", _fit_quadratic), ("affine", _fit_affine), ("sum2", _fit_sum2)):
        nxt = fn(shown)
        if nxt is not None:
            fits[name] = nxt
    jumps = [b - a for a, b in zip(shown, shown[1:])]
    return {
        "solutions": sorted(set(fits.values())),
        "details": {"fits": fits, "jumps": jumps, "next_jump": generated[-1] - shown[-1],
                    "next": generated[-1]},
    }


# --------------------------------------------------------------------------
# F2  matchstick equation
# --------------------------------------------------------------------------

SEGMENTS = {  # canonical seven-segment digits (a top, b top-right, c bottom-right,
    "0": "abcdef", "1": "bc", "2": "abdeg", "3": "abcdg", "4": "bcfg",  # d bottom, e bottom-left,
    "5": "acdfg", "6": "acdefg", "7": "abc", "8": "abcdefg", "9": "abcdfg",  # f top-left, g middle)
}
# Shapes a viewer could also read as a digit.  Accepting them when READING a
# result makes the "only one solution" claim stronger, not weaker.
ALT_SEGMENTS = {"cdefg": "6", "abcfg": "9", "abcf": "7", "ef": "1"}
DIGIT_READ = {frozenset(v): k for k, v in SEGMENTS.items()} | {
    frozenset(k): v for k, v in ALT_SEGMENTS.items()}
# Operator slot positions: h = middle horizontal, v = vertical, t / u = the
# upper and lower match of an equals sign.
OPERATORS = {"+": "hv", "-": "h", "=": "tu"}
OP_READ = {frozenset("hv"): "+", frozenset("tu"): "=", frozenset("ht"): "=", frozenset("hu"): "=",
           frozenset("h"): "-", frozenset("t"): "-", frozenset("u"): "-"}
DIGIT_POS, OP_POS = "abcdefg", "hvtu"


def parse_equation(text: str) -> list[str]:
    glyphs = [ch for ch in text if not ch.isspace()]
    if len(glyphs) != 5 or not (glyphs[0] in SEGMENTS and glyphs[2] in SEGMENTS
                                and glyphs[4] in SEGMENTS and glyphs[1] in OPERATORS
                                and glyphs[3] in OPERATORS):
        raise PuzzleError(f"matchstick: equation must look like '6+4=4', got {text!r}")
    return glyphs


def _state(glyphs: list[str]) -> list[frozenset]:
    return [frozenset(SEGMENTS[g]) if i % 2 == 0 else frozenset(OPERATORS[g])
            for i, g in enumerate(glyphs)]


def _read(state: list[frozenset]):
    out = []
    for i, slot in enumerate(state):
        glyph = (DIGIT_READ if i % 2 == 0 else OP_READ).get(slot)
        if glyph is None:
            return None
        out.append(glyph)
    return out


def equation_true(glyphs: list[str]) -> bool:
    a, op1, b, op2, c = glyphs
    a, b, c = int(a), int(b), int(c)
    calc = {"+": lambda x, y: x + y, "-": lambda x, y: x - y}
    if op1 == "=" and op2 == "=":
        return a == b == c
    if op2 == "=":
        return calc[op1](a, b) == c
    if op1 == "=":
        return a == calc[op2](b, c)
    return False  # no equals sign left: not an equation


def matchstick_moves(text: str) -> list[dict]:
    """Every single-match move that turns the equation into a true one."""
    start = _state(parse_equation(text))
    found: dict[str, dict] = {}
    for si, src in enumerate(start):
        for seg in sorted(src):
            for di in range(len(start)):
                for pos in (DIGIT_POS if di % 2 == 0 else OP_POS):
                    if pos in start[di] or (di == si and pos == seg):
                        continue
                    state = list(start)
                    state[si] = state[si] - {seg}
                    state[di] = state[di] | {pos}
                    glyphs = _read(state)
                    if glyphs is None or not equation_true(glyphs):
                        continue
                    result = "".join(glyphs)
                    canonical = state == _state(glyphs)
                    move = {"from": {"slot": si, "seg": seg}, "to": {"slot": di, "seg": pos},
                            "result": result, "canonical": canonical}
                    if result not in found or (canonical and not found[result]["canonical"]):
                        found[result] = move
    return [found[k] for k in sorted(found)]


def verify_matchstick(puzzle: dict) -> dict:
    glyphs = parse_equation(puzzle["equation"])
    if equation_true(glyphs):
        raise PuzzleError("matchstick: the starting equation is already true")
    moves = matchstick_moves(puzzle["equation"])
    return {"solutions": [m["result"] for m in moves],
            "details": {"start": "".join(glyphs), "moves": moves,
                        "segments": ["".join(sorted(s)) for s in _state(glyphs)],
                        "matches": sum(len(s) for s in _state(glyphs))}}


# --------------------------------------------------------------------------
# F3  odd one out
# --------------------------------------------------------------------------

def _is_square(n): return n >= 0 and int(n**0.5 + 0.5) ** 2 == n
def _is_cube(n): return n >= 0 and round(n ** (1 / 3)) ** 3 == n
def _is_prime(n): return n > 1 and all(n % d for d in range(2, int(n**0.5) + 1))
def _is_triangular(n): return _is_square(8 * n + 1)
def _is_fibonacci(n): return _is_square(5 * n * n + 4) or _is_square(5 * n * n - 4)
def _is_palindrome(n): return str(n) == str(n)[::-1]
def _digits_rising(n): return len(str(n)) > 1 and all(a < b for a, b in zip(str(n), str(n)[1:]))
def _digits_falling(n): return len(str(n)) > 1 and all(a > b for a, b in zip(str(n), str(n)[1:]))
def _digit_sum(n): return sum(int(c) for c in str(abs(n)))


def predicate(rule: dict):
    name, arg = rule.get("name"), rule.get("arg")
    table = {
        "multiple_of": lambda n: n % arg == 0,
        "is_even": lambda n: n % 2 == 0,
        "is_square": _is_square,
        "is_cube": _is_cube,
        "is_prime": _is_prime,
        "is_triangular": _is_triangular,
        "is_fibonacci": _is_fibonacci,
        "is_palindrome": _is_palindrome,
        "digits_rising": _digits_rising,
        "digits_falling": _digits_falling,
        "digit_count": lambda n: len(str(abs(n))) == arg,
        "digit_sum_even": lambda n: _digit_sum(n) % 2 == 0,
        "digit_sum_multiple_of": lambda n: _digit_sum(n) % arg == 0,
        "ends_in": lambda n: abs(n) % 10 == arg,
        "greater_than": lambda n: n > arg,
    }
    if name not in table:
        raise PuzzleError(f"odd one out: unknown rule {name!r}")
    return table[name]


# Properties a viewer notices at a glance.  A tile that is the ONLY one with
# such a property is a rival "odd one"; for every other rule only the
# "four share it, one does not" direction counts.
_NOTABLE = ("is_even", "is_square", "is_cube", "is_prime", "is_palindrome", "digit_count",
            "multiple_of(5)", "multiple_of(10)")


def _library() -> list[dict]:
    rules = [{"name": n} for n in ("is_even", "is_square", "is_cube", "is_prime", "is_triangular",
                                   "is_fibonacci", "is_palindrome", "digits_rising",
                                   "digits_falling", "digit_sum_even")]
    rules += [{"name": "multiple_of", "arg": k} for k in range(3, 13)]
    rules += [{"name": "digit_sum_multiple_of", "arg": k} for k in range(3, 10)]
    rules += [{"name": "digit_count", "arg": k} for k in range(1, 5)]
    rules += [{"name": "ends_in", "arg": k} for k in range(10)]
    return rules


def _rule_label(rule: dict) -> str:
    return rule["name"] + (f"({rule['arg']})" if "arg" in rule else "")


def _tile_tag(rule: dict, n: int) -> str:
    if rule["name"] == "multiple_of":
        q, r = divmod(n, rule["arg"])
        return f"{rule['arg']} × {q}" + (f" + {r}" if r else "")
    if rule["name"] == "is_square":
        root = int(n**0.5)
        return f"{root} × {root}" if root * root == n else f"{root}² < {n} < {root + 1}²"
    return ""


def verify_odd_one_out(puzzle: dict) -> dict:
    tiles, rule = puzzle["tiles"], puzzle["rule"]
    if len(tiles) != 5 or len(set(tiles)) != 5:
        raise PuzzleError("odd one out: use exactly 5 different tiles")
    test = predicate(rule)
    failing = [n for n in tiles if not test(n)]
    singled_same, splits = [], {}
    if len(failing) == 1:
        odd = failing[0]
        declared = list(puzzle.get("distractors", []))
        for other in _library() + declared:
            if other == rule:
                continue
            label = _rule_label(other)
            passing = [n for n in tiles if predicate(other)(n)]
            splits[label] = len(passing)
            notable = other in declared or label in _NOTABLE or other["name"] in _NOTABLE
            lone = []
            if len(passing) == len(tiles) - 1:
                lone = [n for n in tiles if n not in passing]
            elif len(passing) == 1 and notable:
                lone = passing
            if lone and lone[0] != odd:
                raise PuzzleError(
                    f"odd one out: ambiguous, rule {label} singles out {lone[0]}"
                    f" while the stated rule singles out {odd}")
            if lone:
                singled_same.append(label)
        # the smallest and largest tile are always "odd" by size: keep the odd one in the middle
        if odd in (min(tiles), max(tiles)):
            raise PuzzleError("odd one out: the odd tile is also the smallest or largest tile")
    return {"solutions": failing,
            "details": {"rule": _rule_label(rule), "ok": [test(n) for n in tiles],
                        "tags": [_tile_tag(rule, n) for n in tiles],
                        "also_singled_by": sorted(set(singled_same)),
                        "distractor_splits": {_rule_label(d): splits.get(_rule_label(d))
                                              for d in puzzle.get("distractors", [])}}}


# --------------------------------------------------------------------------
# F4  logic riddle (everyone is always honest or always lying)
# --------------------------------------------------------------------------

def _claim(claim: dict, honest: tuple[bool, ...]) -> bool:
    op = claim["op"]
    if op == "liar":
        return not honest[claim["who"]]
    if op == "honest":
        return honest[claim["who"]]
    if op == "liars_eq":
        return honest.count(False) == claim["n"]
    if op == "honest_eq":
        return honest.count(True) == claim["n"]
    if op == "same":
        return honest[claim["a"]] == honest[claim["b"]]
    if op == "not":
        return not _claim(claim["arg"], honest)
    if op == "and":
        return all(_claim(c, honest) for c in claim["args"])
    if op == "or":
        return any(_claim(c, honest) for c in claim["args"])
    raise PuzzleError(f"logic: unknown claim op {op!r}")


def verify_logic(puzzle: dict) -> dict:
    names = [p["name"] for p in puzzle["people"]]
    statements = puzzle["statements"]
    if not 2 <= len(names) <= 4 or not statements:
        raise PuzzleError("logic: use 2 to 4 people and at least one statement")
    worlds = []
    for honest in itertools.product([True, False], repeat=len(names)):
        if all(honest[s["speaker"]] == _claim(s["claim"], honest) for s in statements):
            worlds.append(honest)
    solutions = [[n for n, h in zip(names, w) if h] for w in worlds]
    details = {"worlds_checked": 2 ** len(names), "consistent_worlds": len(worlds)}
    if len(worlds) == 1:
        details["honest"] = list(worlds[0])
    return {"solutions": solutions, "details": details}


# --------------------------------------------------------------------------
# F5  pattern grid (line figures; third tile = rule(first, second))
# --------------------------------------------------------------------------

GRID_SEGMENTS = ("top", "right", "bottom", "left", "diag_down", "diag_up", "mid_h", "mid_v")
GRID_RULES = {"xor": lambda a, b: a ^ b, "or": lambda a, b: a | b, "and": lambda a, b: a & b}


def _figure(cell) -> frozenset:
    fig = frozenset(cell)
    if not fig <= set(GRID_SEGMENTS):
        raise PuzzleError(f"grid: unknown segment in {sorted(fig)}")
    return fig


def verify_grid(puzzle: dict) -> dict:
    cells, options, declared = puzzle["cells"], puzzle["options"], puzzle["rule"]
    if declared not in GRID_RULES:
        raise PuzzleError(f"grid: unknown rule {declared!r}")
    if len(cells) != 3 or any(len(r) != 3 for r in cells) or cells[2][2] is not None:
        raise PuzzleError("grid: need a 3x3 grid whose bottom-right cell is null")
    grid = [[None if c is None else _figure(c) for c in row] for row in cells]
    if any(not grid[r][c] for r in range(3) for c in range(3) if (r, c) != (2, 2)):
        raise PuzzleError("grid: a filled cell is empty")
    if len(options) != 4 or len({_figure(o) for o in options}) != 4:
        raise PuzzleError("grid: need 4 different options")
    full_lines = [grid[0], grid[1], [grid[0][0], grid[1][0], grid[2][0]],
                  [grid[0][1], grid[1][1], grid[2][1]]]
    candidates = {}
    for name, fn in GRID_RULES.items():
        if not all(fn(a, b) == c for a, b, c in full_lines):
            continue
        by_row, by_col = fn(grid[2][0], grid[2][1]), fn(grid[0][2], grid[1][2])
        if by_row != by_col:
            if name == declared:
                raise PuzzleError("grid: row and column give different missing tiles")
            continue
        candidates[name] = by_row
    if declared not in candidates:
        raise PuzzleError(f"grid: declared rule {declared!r} does not hold for every filled line")
    figures = set(candidates.values())
    letters = "ABCD"
    solutions = sorted({letters[i] for i, o in enumerate(options) if _figure(o) in figures})
    if len(figures) != 1:
        solutions = sorted(solutions + ["(more than one rule fits)"])
    missing = candidates[declared]
    return {"solutions": solutions,
            "details": {"rules_that_fit": sorted(candidates),
                        "missing": [s for s in GRID_SEGMENTS if s in missing],
                        "cancelled": [s for s in GRID_SEGMENTS if s in (grid[2][0] & grid[2][1])]}}


# --------------------------------------------------------------------------
# F6  balance scales
# --------------------------------------------------------------------------

def _side_weight(side: list, values: dict) -> int:
    return sum(item if isinstance(item, int) else values[item] for item in side)


def verify_balance(puzzle: dict, lo: int = 1, hi: int = 50) -> dict:
    scales = puzzle["scales"]
    asked = [s for s in scales if "?" in s["left"] + s["right"]]
    known = [s for s in scales if s not in asked]
    if len(asked) != 1 or (asked[0]["left"] + asked[0]["right"]).count("?") != 1:
        raise PuzzleError("balance: exactly one scale must carry a single '?'")
    shapes = sorted({i for s in scales for i in s["left"] + s["right"]
                     if isinstance(i, str) and i != "?"})
    if not 1 <= len(shapes) <= 3:
        raise PuzzleError("balance: use 1 to 3 different shapes")
    solutions, worlds = [], []
    for combo in itertools.product(range(lo, hi + 1), repeat=len(shapes)):
        values = dict(zip(shapes, combo))
        if all(_side_weight(s["left"], values) == _side_weight(s["right"], values) for s in known):
            q_side, other = ((asked[0]["left"], asked[0]["right"]) if "?" in asked[0]["left"]
                             else (asked[0]["right"], asked[0]["left"]))
            q = _side_weight(other, values) - _side_weight([i for i in q_side if i != "?"], values)
            worlds.append(values)
            solutions.append(q)
    details = {"shapes": shapes, "worlds": len(worlds)}
    if len(worlds) == 1:
        if solutions[0] < 1:
            raise PuzzleError("balance: the unknown weight is not a positive whole number")
        details["values"] = worlds[0]
        for n, step in enumerate(puzzle.get("steps", []), 1):
            if "left" in step and (_side_weight(step["left"], worlds[0])
                                   != _side_weight(step["right"], worlds[0])):
                raise PuzzleError(f"balance: explanation step {n} does not balance")
    return {"solutions": solutions if len(worlds) != 1 else solutions[:1], "details": details}


# --------------------------------------------------------------------------

VERIFIERS = {
    "sequence": verify_sequence,
    "matchstick": verify_matchstick,
    "odd_one_out": verify_odd_one_out,
    "logic": verify_logic,
    "grid": verify_grid,
    "balance": verify_balance,
}


def fingerprint(script: dict) -> str:
    """Stable id of the puzzle itself, used to refuse a repeated puzzle."""
    core = json.dumps({"format": script["format"], "puzzle": script["puzzle"]},
                      sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(core.encode()).hexdigest()[:16]


def verify(script: dict) -> dict:
    fmt = script.get("format")
    if fmt not in VERIFIERS:
        raise PuzzleError(f"unknown format {fmt!r}")
    try:
        result = VERIFIERS[fmt](script["puzzle"])
    except (KeyError, TypeError, IndexError) as exc:
        raise PuzzleError(f"{fmt}: puzzle data is incomplete or malformed ({exc!r})") from exc
    solutions = result["solutions"]
    if len(solutions) != 1:
        raise PuzzleError(f"{script.get('id')}: expected exactly 1 solution, found "
                          f"{len(solutions)}: {solutions}")
    if solutions[0] != script.get("answer"):
        raise PuzzleError(f"{script.get('id')}: script says the answer is {script.get('answer')!r}"
                          f" but the verifier found {solutions[0]!r}")
    return {"id": script.get("id"), "format": fmt, "answer": script["answer"],
            "solutions": solutions, "solution_count": 1, "unique": True,
            "fingerprint": fingerprint(script), "details": result["details"]}
