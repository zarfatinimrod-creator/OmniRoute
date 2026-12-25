"""Hebrew text as shaped glyph outlines.

reportlab writes text left to right with no bidi and no mark positioning, which breaks
Hebrew (reversed words, vowel points in the wrong place). Here HarfBuzz shapes each
string alone (direction rtl, script Hebr, language he) with Noto Sans Hebrew, and every
glyph outline is drawn as a filled path. The English and the transliteration always sit
in their own boxes, so a Hebrew string never mixes directions.
"""
import unicodedata

import uharfbuzz as hb

FINALS = {"כ": "ך", "מ": "ם", "נ": "ן", "פ": "ף",
          "צ": "ץ"}            # kaf, mem, nun, pe, tsadi -> final forms
FINAL_FORMS = set(FINALS.values())
LETTERS = {chr(c) for c in range(0x05D0, 0x05EB)}
POINTS = {chr(c) for c in range(0x05B0, 0x05C8)} - {"־", "׀", "׃", "׆"}


def is_hebrew(text):
    return any(ch in LETTERS for ch in text)


def letters_only(word):
    return "".join(ch for ch in word if ch in LETTERS)


def spelling_problems(text):
    """Faults in a pointed Hebrew string: a non-final form at a word end, a final form
    inside a word, or a word without vowel points."""
    faults = []
    for word in text.replace("־", " ").split():
        bare = letters_only(word)
        if not bare:
            continue
        if bare[-1] in FINALS:
            faults.append("%s: ends in %s, needs the final form" % (word, bare[-1]))
        for ch in bare[:-1]:
            if ch in FINAL_FORMS:
                faults.append("%s: final form %s inside the word" % (word, ch))
        if len(bare) > 1 and not any(ch in POINTS for ch in word):
            faults.append("%s: no vowel points" % word)
    return faults


class _Pen:
    """Collects one glyph outline as path commands, scaled and moved into place."""

    def __init__(self, ops, scale, dx, dy):
        self.ops, self.s, self.dx, self.dy = ops, scale, dx, dy
        self.last = (0.0, 0.0)

    def _p(self, x, y):
        return (self.dx + x * self.s, self.dy + y * self.s)

    def moveTo(self, p):
        self.last = p
        self.ops.append(("M", self._p(*p)))

    def lineTo(self, p):
        self.last = p
        self.ops.append(("L", self._p(*p)))

    def curveTo(self, *points):
        c1, c2, end = points[-3:]
        self.last = end
        self.ops.append(("C", self._p(*c1), self._p(*c2), self._p(*end)))

    def qCurveTo(self, *points):
        # quadratic segments (TrueType): implied on-curve points between off-curve ones
        start = self.last
        offs, end = points[:-1], points[-1]
        for i, ctrl in enumerate(offs):
            nxt = end if i == len(offs) - 1 else (
                (ctrl[0] + offs[i + 1][0]) / 2, (ctrl[1] + offs[i + 1][1]) / 2)
            c1 = (start[0] + 2 / 3 * (ctrl[0] - start[0]), start[1] + 2 / 3 * (ctrl[1] - start[1]))
            c2 = (nxt[0] + 2 / 3 * (ctrl[0] - nxt[0]), nxt[1] + 2 / 3 * (ctrl[1] - nxt[1]))
            self.ops.append(("C", self._p(*c1), self._p(*c2), self._p(*nxt)))
            start = nxt
        self.last = end

    def closePath(self):
        self.ops.append(("Z",))

    endPath = closePath


class Shaper:
    """Shapes Hebrew with one font file at one weight."""

    def __init__(self, font_path, weight=400):
        with open(font_path, "rb") as handle:
            self.blob = hb.Blob(handle.read())
        self.face = hb.Face(self.blob)
        self.font = hb.Font(self.face)
        self.font.set_variations({"wght": float(weight)})
        self.upem = self.face.upem
        self.weight = weight

    def shape(self, text):
        """[(glyph id, x offset, y offset, x advance)] in visual order, font units."""
        text = unicodedata.normalize("NFC", text)
        buf = hb.Buffer()
        buf.add_str(text)
        buf.direction = "rtl"
        buf.script = "Hebr"
        buf.language = "he"
        hb.shape(self.font, buf, {"kern": True, "mark": True, "mkmk": True})
        return [(info.codepoint, pos.x_offset, pos.y_offset, pos.x_advance)
                for info, pos in zip(buf.glyph_infos, buf.glyph_positions)]

    def width(self, text, size):
        return sum(g[3] for g in self.shape(text)) * size / self.upem

    def outline(self, text, size, x, y, align="right"):
        """Path commands for `text` at `size` pt with its baseline at y. With
        align="right" x is the right edge (Hebrew reads from there), "center" the
        middle, "left" the left edge."""
        glyphs = self.shape(text)
        scale = size / self.upem
        total = sum(g[3] for g in glyphs) * scale
        left = {"right": x - total, "center": x - total / 2, "left": x}[align]
        ops = []
        pen_x = left
        for gid, xo, yo, adv in glyphs:
            self.font.draw_glyph_with_pen(gid, _Pen(ops, scale, pen_x + xo * scale, y + yo * scale))
            pen_x += adv * scale
        return ops

    def fit_size(self, text, size, max_width):
        """The largest size not above `size` at which `text` fits `max_width`."""
        width = self.width(text, size)
        return size if width <= max_width else size * max_width / width


def draw_ops(canvas, ops, gray=0.0):
    """Fill path commands on a reportlab canvas (non-zero winding, as fonts expect)."""
    if not ops:
        return
    path = canvas.beginPath()
    for op in ops:
        if op[0] == "M":
            path.moveTo(*op[1])
        elif op[0] == "L":
            path.lineTo(*op[1])
        elif op[0] == "C":
            path.curveTo(op[1][0], op[1][1], op[2][0], op[2][1], op[3][0], op[3][1])
        else:
            path.close()
    canvas.saveState()
    canvas.setFillGray(gray)
    canvas.drawPath(path, stroke=0, fill=1, fillMode=1)
    canvas.restoreState()


def bbox(ops):
    xs = [p[0] for op in ops for p in op[1:]]
    ys = [p[1] for op in ops for p in op[1:]]
    if not xs:
        return None
    return min(xs), min(ys), max(xs), max(ys)
