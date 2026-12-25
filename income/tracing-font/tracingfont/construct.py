"""Clean-room construction rules for the 27 Hebrew print letters.

Every letter below is drawn on a blank 1000-unit grid from the written rules in RULES and
the per-letter note. No font file, font render, skeleton or other stroke table was opened
to make them; the per-letter log is data/PROVENANCE.md (generated from the notes here).

Run `python3 -m tracingfont.construct --write` to regenerate data/strokes.json and the log
table in data/PROVENANCE.md. A stroke is a polyline in font units (y up, baseline 0); it
starts at point 0 and its direction is the writing direction.

The stroke-order questions for the owner (spec section 7, Q1-Q5) are switches in VARIANTS,
so his answers change a setting and a rebuild, not the drawing work.
"""
import json
import os
import sys

from .geometry import arc, lerp, rounded

TOP, BASE, ASC, DESC = 545, 0, 710, -160
RC = 90    # radius of a rounded top-right corner (resh, kaf, qof, pe)
RB = 150   # radius of a round bottom corner (tet, shin)

RULES = [
    "Grid: 1000 units per em, baseline y=0, letter top (x-height band) y=545, "
    "lamed mast up to y=710, descenders (final kaf, nun, pe, tsadi and qof) down to y=-160.",
    "Strokes are straight segments and circular or elliptic arcs, given as numbers below; "
    "corners are sharp or rounded with a stated radius (round top-right corner 90, "
    "round bottom corner 150).",
    "Default stroke order (written rule): every stroke starts at the top or at its right "
    "end; most horizontals run right to left, verticals top to bottom and slants from the top "
    "down; where a stroke turns a corner the pen keeps going, so the short heads of gimel, vav, "
    "yod, nun and final nun, the top of mem, the round top-right corners of kaf, final kaf, "
    "samekh, pe, final pe, qof and resh, the bottom of tet, the left halves of the round "
    "bottoms of samekh and shin and the feet of the pe hooks run left to right, and the curl "
    "of tet starts upward; the top bar comes first, except in mem (left leg first) and lamed "
    "(mast first).",
    "Letters that must not be confused get a visible difference: dalet has a top ear "
    "past its right side, resh a round corner; bet a base heel past its right side, kaf "
    "round corners; he a gap above its left leg, het none; tav a left leg set in with a "
    "foot; final mem is closed, mem open at the bottom left.",
]

VARIANTS = {
    # Q1: top bar + right side letters. "split" = bar right to left, then the side down.
    # "continuous" = one stroke: bar left to right, straight on down the right side.
    "q1": "split",
    # Q2: tet, samekh, pe, final pe, lamed. "split" = several strokes; "continuous" = one.
    "q2": "split",
    # Q3: alef. "diagonal-first" or "arm-first" (the upper right arm first).
    "q3": "diagonal-first",
    # Q4: arm order of shin, ayin, tsadi, final tsadi, mem. "default" or "reversed".
    "q4": "default",
    # Q5: digits 0, 4, 9. "fixed" (start at the top) or "as-drawn" (the label digits).
    "q5": "fixed",
}


def _line(*pts):
    return [tuple(p) for p in pts]


def _on(p, q, t):
    """The point at fraction t of the segment p->q (a junction on a straight stroke)."""
    return lerp(p, q, t)


def _alef(v):
    d0, d1 = (40, TOP), (400, BASE)
    diag = _line(d0, d1)
    arm = _line((400, TOP), _on(d0, d1, 0.40))
    leg = _line(_on(d0, d1, 0.55), (40, BASE))
    note = ("Diagonal from the top left (40,545) to the bottom right (400,0). Upper right "
            "arm from (400,545) straight to the diagonal at 40% of its length; lower left "
            "leg from the diagonal at 55% straight to (40,0). Arm and leg are parallel.")
    if v["q3"] == "arm-first":
        return [arm, diag, leg], note + " Q3 arm-first: the arm is stroke 1."
    return [diag, arm, leg], note


def _bet(v):
    base = _line((460, BASE), (30, BASE))
    note = ("Box 40..380 wide with square corners; the base runs on past the right side to "
            "x=460 (the heel that tells bet from kaf).")
    if v["q1"] == "continuous":
        return [_line((40, TOP), (380, TOP), (380, BASE)), base], note
    return [_line((380, TOP), (40, TOP)), _line((380, TOP), (380, BASE)), base], note


def _gimel(v):
    note = ("Head (100,545)->(190,545), stem down to (190,0); the foot leaves the stem at "
            "y=200 and runs straight to (40,0).")
    return [_line((100, TOP), (190, TOP), (190, BASE)), _line((190, 200), (40, BASE))], note


def _dalet(v):
    note = ("Top bar from x=470 to x=30; the right side stands at x=370, so the bar ends in "
            "an ear 100 units past it (dalet versus resh).")
    if v["q1"] == "continuous":
        return [_line((30, TOP), (470, TOP)), _line((370, TOP), (370, BASE))], (
            note + " Q1 continuous: the ear stops one stroke, so the bar runs left to right "
            "and the side is stroke 2.")
    return [_line((470, TOP), (30, TOP)), _line((370, TOP), (370, BASE))], note


def _he(v):
    leg = _line((60, 360), (60, BASE))
    note = ("Top bar x=40..420, right side at x=420 to the baseline, square corner; the "
            "left leg at x=60 starts at y=360, leaving a gap under the bar.")
    if v["q1"] == "continuous":
        return [_line((40, TOP), (420, TOP), (420, BASE)), leg], note
    return [_line((420, TOP), (40, TOP)), _line((420, TOP), (420, BASE)), leg], note


def _vav(v):
    note = "Head (40,545)->(130,545), then the stem straight down to the baseline."
    return [_line((40, TOP), (130, TOP), (130, BASE))], note


def _zayin(v):
    note = "Top bar x=30..225; the stem drops from its middle (125) to the baseline."
    return [_line((225, TOP), (30, TOP)), _line((125, TOP), (125, BASE))], note


def _het(v):
    left = _line((40, TOP), (40, BASE))
    note = "Top bar x=40..420 with both sides full height, square corners, no gap."
    if v["q1"] == "continuous":
        return [_line((40, TOP), (420, TOP), (420, BASE)), left], note
    return [_line((420, TOP), (40, TOP)), _line((420, TOP), (420, BASE)), left], note


def _tet(v):
    cx, cy, r = 340, 455, 100  # the inner curl: a half circle over the top right
    note = ("U-shaped body: left side at x=40 and right side at x=440, round bottom corners "
            "of radius 150. The right side stops at y=455 and turns over a half circle "
            "(centre (340,455), radius 100) into the inner curl, which ends at (240,340).")
    curl = arc(cx, cy, r, 0, 180) + [(cx - r, 340)]
    if v["q2"] == "continuous":
        body = rounded([(40, TOP), (40, BASE), (440, BASE), (440, cy)], [RB, RB])
        return [body + curl[1:]], note + " Q2 continuous: one stroke, up the right side."
    body = rounded([(40, TOP), (40, BASE), (440, BASE), (440, RB)], [RB, RB])
    return [body, _line((440, cy), (440, RB)), curl], note


def _yod(v):
    note = "Head (40,545)->(130,545), then a short stem down to y=320 (hangs from the top)."
    return [_line((40, TOP), (130, TOP), (130, 320))], note


def _kaf(v):
    note = ("Top bar from x=40, round corners of radius 90 at the top right and bottom "
            "right, right side at x=440, base back to x=30 (no heel).")
    if v["q1"] == "continuous":
        return [rounded([(40, TOP), (440, TOP), (440, BASE), (30, BASE)], [RC, RC])], note
    return [_line((350, TOP), (40, TOP)),
            rounded([(350, TOP), (440, TOP), (440, BASE), (30, BASE)], [RC, RC])], note


def _final_kaf(v):
    note = ("Top bar from x=30, round top-right corner of radius 90, right side at x=410 "
            "down to the descender y=-160.")
    if v["q1"] == "continuous":
        return [rounded([(30, TOP), (410, TOP), (410, DESC)], [RC])], note
    return [_line((320, TOP), (30, TOP)), rounded([(320, TOP), (410, TOP), (410, DESC)], [RC])], note


def _lamed(v):
    note = ("Mast at x=50 from the ascender y=710 down to y=500; bar at y=500 to x=380; "
            "the body is a quarter ellipse (centre (140,500), radii 240 and 500) from "
            "(380,500) down to (140,0).")
    body = arc(140, 500, 240, 0, -90, ry=500)
    if v["q2"] == "continuous":
        return [_line((50, ASC), (50, 500), (380, 500)) + body[1:]], note
    return [_line((50, ASC), (50, 500)), _line((380, 500), (50, 500)), body], note


def _mem(v):
    leg = _line((40, TOP), (70, BASE))
    body = rounded([(40, TOP), (440, TOP), (440, BASE), (200, BASE)], [RC, RC])
    note = ("Left leg from (40,545) to (70,0). From the same top-left point the top runs "
            "right, round corners of radius 90, right side at x=440, base back to x=200, "
            "leaving a 130-unit opening at the bottom left (mem versus final mem).")
    if v["q4"] == "reversed":
        return [body, leg], note + " Q4 reversed: the top and right side first."
    return [leg, body], note


def _final_mem(v):
    left = _line((40, TOP), (40, BASE))
    note = "Closed square box x=40..420, y=0..545, sharp corners."
    if v["q1"] == "continuous":
        return [_line((40, TOP), (420, TOP), (420, BASE), (40, BASE)), left], note
    return [_line((420, TOP), (40, TOP)), _line((420, TOP), (420, BASE), (40, BASE)), left], note


def _nun(v):
    note = "Head (110,545)->(200,545), stem down to the baseline, base back to x=40."
    return [_line((110, TOP), (200, TOP), (200, BASE), (40, BASE))], note


def _final_nun(v):
    note = "Head (40,545)->(130,545), stem straight down to the descender y=-160."
    return [_line((40, TOP), (130, TOP), (130, DESC))], note


def _samekh(v):
    rb = 190  # a half-round bottom: two quarter circles across the 380-unit width
    note = ("Flat top x=50..350, round top-right corner of radius 80, sides at x=50 and "
            "x=430, and a round bottom of two quarter circles of radius 190 meeting at "
            "(240,0). The top-left corner is sharp.")
    if v["q2"] == "continuous":
        loop = rounded([(50, TOP), (430, TOP), (430, BASE), (50, BASE), (50, TOP)], [80, rb, rb])
        return [loop], note + " Q2 continuous: one closed loop from the top left, clockwise."
    return [_line((350, TOP), (50, TOP)),
            rounded([(350, TOP), (430, TOP), (430, BASE), (240, BASE)], [80, rb]),
            rounded([(50, TOP), (50, BASE), (240, BASE)], [rb])], note


def _ayin(v):
    p0, p1 = (430, TOP), (250, BASE)
    right = rounded([p0, p1, (30, BASE)], [160])
    left = _line((60, TOP), _on(p0, p1, (TOP - 260) / TOP))
    note = ("Right arm from (430,545) slanting to (250,0), turning on a radius 160 into a "
            "short base tail to (30,0); the left arm runs from (60,545) to the right arm "
            "at y=260.")
    if v["q4"] == "reversed":
        return [left, right], note + " Q4 reversed: left arm first."
    return [right, left], note


def _pe(v):
    hook = rounded([(80, TOP), (80, 330), (190, 330)], [60])
    note = ("Like kaf (top from x=80, round corners of radius 90, right side x=440, base "
            "to x=30) with an inner hook: from the top-left end (80,545) down to y=330, "
            "turning on a radius 60 into the counter to (190,330).")
    if v["q2"] == "continuous":
        body = rounded([(190, 330), (80, 330), (80, TOP), (440, TOP), (440, BASE), (30, BASE)],
                       [60, 0, RC, RC])
        return [body], note + " Q2 continuous: from the hook end, up, over and down."
    return [_line((350, TOP), (80, TOP)), hook,
            rounded([(350, TOP), (440, TOP), (440, BASE), (30, BASE)], [RC, RC])], note


def _final_pe(v):
    hook = rounded([(70, TOP), (70, 330), (180, 330)], [60])
    note = ("Top from x=70 with the pe hook (down to y=330, radius 60, to (180,330)); round "
            "top-right corner of radius 90; right side at x=410 down to y=-160.")
    if v["q2"] == "continuous":
        body = rounded([(180, 330), (70, 330), (70, TOP), (410, TOP), (410, DESC)], [60, 0, RC])
        return [body], note + " Q2 continuous: from the hook end, up, over and down."
    return [_line((320, TOP), (70, TOP)), hook,
            rounded([(320, TOP), (410, TOP), (410, DESC)], [RC])], note


def _tsadi(v):
    d0, d1 = (60, TOP), (400, BASE)
    main = rounded([d0, d1, (40, BASE)], [50])
    arm = _line((430, TOP), _on(d0, d1, 0.45))
    note = ("Main stroke from (60,545) slanting to the bottom right (400,0), turning on a "
            "radius 50 into the base back to (40,0); the right arm runs from (430,545) to "
            "the main stroke at 45% of its slant.")
    if v["q4"] == "reversed":
        return [main, arm], note + " Q4 reversed: main stroke first."
    return [arm, main], note


def _final_tsadi(v):
    d0, d1 = (60, TOP), (230, 300)
    stem = rounded([d0, d1, (230, DESC)], [80])
    arm = _line((430, TOP), _on(d0, d1, 0.88))
    note = ("Stem from (60,545) slanting to (230,300), turning on a radius 80 straight down "
            "to the descender y=-160; the right arm runs from (430,545) to the stem at 88% "
            "of its slant.")
    if v["q4"] == "reversed":
        return [stem, arm], note + " Q4 reversed: stem first."
    return [arm, stem], note


def _qof(v):
    leg = _line((70, 360), (70, DESC))
    note = ("Like resh (top from x=40, round top-right corner of radius 80, right side at "
            "x=440 to the baseline) plus a left leg at x=70 from y=360 down to y=-160.")
    if v["q1"] == "continuous":
        return [rounded([(40, TOP), (440, TOP), (440, BASE)], [80]), leg], note
    return [_line((360, TOP), (40, TOP)), rounded([(360, TOP), (440, TOP), (440, BASE)], [80]), leg], note


def _resh(v):
    note = ("Top bar from x=40, round top-right corner of radius 90, right side at x=420 "
            "down to the baseline; no ear.")
    if v["q1"] == "continuous":
        return [rounded([(40, TOP), (420, TOP), (420, BASE)], [RC])], note
    return [_line((330, TOP), (40, TOP)), rounded([(330, TOP), (420, TOP), (420, BASE)], [RC])], note


def _shin(v):
    right = rounded([(450, TOP), (450, BASE), (250, BASE)], [RB])
    mid = _line((250, TOP), (250, BASE))
    left = rounded([(50, TOP), (50, BASE), (250, BASE)], [RB])
    note = ("Three prongs on one round base: right arm at x=450 and left arm at x=50, each "
            "turning on a radius 150 into the base, meeting at (250,0); the middle arm "
            "drops from (250,545) to the same point.")
    if v["q4"] == "reversed":
        return [left, mid, right], note + " Q4 reversed: left arm first."
    return [right, mid, left], note


def _tav(v):
    leg = _line((145, TOP), (145, BASE), (40, BASE))
    note = ("Top bar x=50..440, right side at x=440, square corner; the left leg is set in "
            "at x=145 and ends in a foot to (40,0) (tav versus het).")
    if v["q1"] == "continuous":
        return [_line((50, TOP), (440, TOP), (440, BASE)), leg], note
    return [_line((440, TOP), (50, TOP)), _line((440, TOP), (440, BASE)), leg], note


LETTERS = [
    ("א", "alef", _alef), ("ב", "bet", _bet), ("ג", "gimel", _gimel),
    ("ד", "dalet", _dalet), ("ה", "he", _he), ("ו", "vav", _vav),
    ("ז", "zayin", _zayin), ("ח", "het", _het), ("ט", "tet", _tet),
    ("י", "yod", _yod), ("ך", "final kaf", _final_kaf), ("כ", "kaf", _kaf),
    ("ל", "lamed", _lamed), ("ם", "final mem", _final_mem), ("מ", "mem", _mem),
    ("ן", "final nun", _final_nun), ("נ", "nun", _nun), ("ס", "samekh", _samekh),
    ("ע", "ayin", _ayin), ("ף", "final pe", _final_pe), ("פ", "pe", _pe),
    ("ץ", "final tsadi", _final_tsadi), ("צ", "tsadi", _tsadi), ("ק", "qof", _qof),
    ("ר", "resh", _resh), ("ש", "shin", _shin), ("ת", "tav", _tav),
]


def build(variants=None):
    """Return {"glyphs": {char: {"name", "strokes", "note"}}, ...} for the given variants."""
    v = dict(VARIANTS)
    v.update(variants or {})
    for key, val in v.items():
        if key not in VARIANTS:
            raise ValueError("unknown variant %s" % key)
    glyphs = {}
    for ch, name, fn in LETTERS:
        strokes, note = fn(v)
        glyphs[ch] = {
            "name": name,
            "note": note,
            "strokes": [[[round(x, 1), round(y, 1)] for x, y in s] for s in strokes],
        }
    return {
        "source": "clean-room construction rules, see PROVENANCE.md",
        "units_per_em": 1000,
        "rules": RULES,
        "variants": v,
        "glyphs": glyphs,
    }


def to_json(data):
    return json.dumps(data, ensure_ascii=False, indent=1, sort_keys=False) + "\n"


HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STROKES_PATH = os.path.join(HERE, "data", "strokes.json")
PROVENANCE_PATH = os.path.join(HERE, "data", "PROVENANCE.md")
LOG_BEGIN = "<!-- construct.py log: begin -->"
LOG_END = "<!-- construct.py log: end -->"


def log_table(data):
    lines = [LOG_BEGIN, "", "| Letter | Name | Strokes | Construction |", "|---|---|---|---|"]
    for ch, g in data["glyphs"].items():
        lines.append("| %s | %s | %d | %s |" % (ch, g["name"], len(g["strokes"]), g["note"]))
    lines += ["", "Variants used: " + ", ".join("%s=%s" % kv for kv in data["variants"].items()),
              "", LOG_END]
    return "\n".join(lines)


def load(path=STROKES_PATH):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main(argv):
    data = build()
    if "--write" not in argv:
        sys.stdout.write(to_json(data))
        return 0
    with open(STROKES_PATH, "w", encoding="utf-8") as f:
        f.write(to_json(data))
    with open(PROVENANCE_PATH, encoding="utf-8") as f:
        text = f.read()
    head, rest = text.split(LOG_BEGIN, 1)
    tail = rest.split(LOG_END, 1)[1]
    with open(PROVENANCE_PATH, "w", encoding="utf-8") as f:
        f.write(head + log_table(data) + tail)
    print("wrote data/strokes.json and the log table in data/PROVENANCE.md")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
