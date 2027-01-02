"""The cover, drawn by code: 1600 x 2560 px JPEG, RGB, 300 ppi.

Shapes, a pattern of large outlined Hebrew letters and text; no photographs, no faces, no
stock or scraped images. Latin text uses Liberation Serif / Sans Bold (SIL OFL). The pointed
Hebrew phrase is shaped with HarfBuzz from the static Noto Serif Hebrew instance and filled
by a small nonzero-winding rasteriser (the approach of income/hebrew-books, hebtext.py and
crossrender.py), so the same pixels can be compared with Chromium's rendering of the phrase.
"""
import io
import json
import os
import subprocess
import tempfile

import numpy as np
import uharfbuzz as hb
from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import CODE, SERIES, SUBTITLE, VOLUME
from .text import nfc

W, H = 1600, 2560
DPI = 300
PHRASE = "סִפּוּרִים קַלִּים"          # "easy stories"
PATTERN_LETTERS = "אבגדהוזחטיכלמנסעפצקרשתךםןףץ"
COLORS = {
    "background": (21, 48, 76), "pattern": (30, 64, 98), "panel": (247, 240, 226),
    "ink": (21, 48, 76), "gold": (244, 212, 140), "rule": (190, 150, 80),
}
FONT_DIR = "/usr/share/fonts/truetype/liberation"
SERIF_BOLD = os.path.join(FONT_DIR, "LiberationSerif-Bold.ttf")
SANS_BOLD = os.path.join(FONT_DIR, "LiberationSans-Bold.ttf")
TITLE_SIZE = 214           # px: Liberation Serif Bold cap height 1341/2048 em -> 140 px
SUBTITLE_SIZE = 66
SIDE_MARGIN = 110          # px: the panel's inset; text lines must fit inside it
PHRASE_PX = 250            # px per em of the Hebrew phrase
SCRIPT = os.path.join(CODE, "tools", "render.cjs")


def subtitle_lines(text=SUBTITLE):
    """The cover's two subtitle lines, made from the listing subtitle (lower case, broken
    after its first comma), so the cover and the KDP subtitle field always match."""
    first, rest = text.lower().split(", ", 1)
    return [first + ",", rest]


# ------------------------------------------------------------------ colour and metrics


def luminance(rgb):
    def lin(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def cap_height(font_path, size):
    font = TTFont(font_path)
    return font["OS/2"].sCapHeight * size / font["head"].unitsPerEm


# ---------------------------------------------------------------- Hebrew shaping & fill


def shaped_contours(font_bytes, text):
    """Contours of the shaped run in font units, y up, glyphs placed as HarfBuzz lays them
    out for right-to-left text (visual order, left to right on the page)."""
    tt = TTFont(io.BytesIO(font_bytes))
    glyphset, order = tt.getGlyphSet(), tt.getGlyphOrder()
    font = hb.Font(hb.Face(hb.Blob(font_bytes)))
    buf = hb.Buffer()
    buf.add_str(nfc(text))
    buf.direction, buf.script, buf.language = "rtl", "Hebr", "he"
    hb.shape(font, buf, {})
    pen = _FlattenPen(glyphset)
    pen_x = 0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        if info.codepoint == 0:
            raise ValueError("missing glyph in %r" % text)
        pen.dx, pen.dy = pen_x + pos.x_offset, pos.y_offset
        glyphset[order[info.codepoint]].draw(pen)
        pen_x += pos.x_advance
    return pen.contours, tt["head"].unitsPerEm


class _FlattenPen(BasePen):
    """Collects glyph contours as point lists, curves flattened, moved by (dx, dy)."""

    STEPS = 12

    def __init__(self, glyphset):
        super().__init__(glyphset)
        self.contours, self.current, self.dx, self.dy = [], [], 0, 0

    def _pt(self, p):
        return (p[0] + self.dx, p[1] + self.dy)

    def _moveTo(self, p):
        self.current = [self._pt(p)]

    def _lineTo(self, p):
        self.current.append(self._pt(p))

    def _curveToOne(self, p1, p2, p3):
        p0 = self._getCurrentPoint()
        for k in range(1, self.STEPS + 1):
            t = k / float(self.STEPS)
            m = 1 - t
            self.current.append(self._pt((
                m ** 3 * p0[0] + 3 * m * m * t * p1[0] + 3 * m * t * t * p2[0] + t ** 3 * p3[0],
                m ** 3 * p0[1] + 3 * m * m * t * p1[1] + 3 * m * t * t * p2[1] + t ** 3 * p3[1])))

    def _qCurveToOne(self, p1, p2):
        p0 = self._getCurrentPoint()
        for k in range(1, self.STEPS + 1):
            t = k / float(self.STEPS)
            m = 1 - t
            self.current.append(self._pt((m * m * p0[0] + 2 * m * t * p1[0] + t * t * p2[0],
                                          m * m * p0[1] + 2 * m * t * p1[1] + t * t * p2[1])))

    def _closePath(self):
        if len(self.current) > 2:
            self.contours.append(self.current)
        self.current = []

    _endPath = _closePath


def fill(contours, upem, px):
    """Boolean ink image (y down) of contours at `px` pixels per em, nonzero winding.
    The scanline method is the one of income/hebrew-books crossrender.py `ours()`."""
    s = px / float(upem)
    pts = [[(x * s, -y * s) for x, y in poly] for poly in contours]
    xs = [p[0] for poly in pts for p in poly]
    ys = [p[1] for poly in pts for p in poly]
    x0, y0 = min(xs) - 2, min(ys) - 2
    w, h = int(max(xs) - x0 + 3), int(max(ys) - y0 + 3)
    edges = []
    for poly in pts:
        for i in range(len(poly)):
            (ax, ay), (bx, by) = poly[i], poly[(i + 1) % len(poly)]
            if ay != by:
                edges.append((ax - x0, ay - y0, bx - x0, by - y0))
    e = np.array(edges, dtype=float)
    img = np.zeros((h, w), dtype=bool)
    centres = np.arange(w) + 0.5
    lo, hi = np.minimum(e[:, 1], e[:, 3]), np.maximum(e[:, 1], e[:, 3])
    for row in range(h):
        yc = row + 0.5
        hit = (lo <= yc) & (yc < hi)
        if not hit.any():
            continue
        sub = e[hit]
        t = (yc - sub[:, 1]) / (sub[:, 3] - sub[:, 1])
        xc = sub[:, 0] + t * (sub[:, 2] - sub[:, 0])
        d = np.where(sub[:, 3] > sub[:, 1], 1, -1)
        order = np.argsort(xc)
        xc, d = xc[order], d[order]
        right = np.concatenate([np.cumsum(d[::-1])[::-1], [0]])
        img[row] = right[np.searchsorted(xc, centres)] != 0
    return img


def text_mask(font_bytes, text, px, supersample=4):
    """Anti-aliased 'L' mask of a Hebrew run at `px` pixels per em."""
    contours, upem = shaped_contours(font_bytes, text)
    big = fill(contours, upem, px * supersample)
    img = Image.fromarray((big * 255).astype(np.uint8), "L")
    return img.resize((max(1, img.width // supersample), max(1, img.height // supersample)),
                      Image.BOX)


def outline_mask(font_bytes, letter, px, ring=7):
    """'L' mask of the outer edge of a letter: the fill minus its erosion."""
    m = text_mask(font_bytes, letter, px, supersample=2)
    eroded = m.filter(ImageFilter.MinFilter(ring * 2 + 1))
    return Image.fromarray(np.clip(np.asarray(m, int) - np.asarray(eroded, int), 0, 255)
                           .astype(np.uint8), "L")


# -------------------------------------------------------------------------- the drawing


def _centered(draw, y, text, font, fill_rgb):
    draw.text((W / 2, y), text, font=font, fill=fill_rgb, anchor="ms")


def draw(author, font_regular, font_bold):
    """The cover as an RGB PIL image."""
    img = Image.new("RGB", (W, H), COLORS["background"])
    # pattern: a grid of large outlined letters, low contrast, behind everything
    cell, col = 400, 0
    for row in range(7):
        for c in range(4):
            letter = PATTERN_LETTERS[(row * 4 + c) % len(PATTERN_LETTERS)]
            ring = outline_mask(font_regular, letter, 330)
            x = c * cell + (cell - ring.width) // 2 + (100 if row % 2 else -100)
            y = row * cell - 120 + (cell - ring.height) // 2
            img.paste(COLORS["pattern"], (x, y), ring)
            col += 1
    d = ImageDraw.Draw(img)
    series = ImageFont.truetype(SANS_BOLD, 50)
    _centered(d, 190, "%s  ·  BOOK %d" % (SERIES.upper(), VOLUME), series, COLORS["gold"])
    # the light panel with the Hebrew phrase and the title
    d.rounded_rectangle((110, 280, W - 110, 1500), radius=36, fill=COLORS["panel"])
    phrase = text_mask(font_bold, PHRASE, PHRASE_PX)
    img.paste(COLORS["ink"], ((W - phrase.width) // 2, 360), phrase)
    rule_y = 360 + phrase.height + 70
    d.rectangle((W / 2 - 260, rule_y, W / 2 + 260, rule_y + 6), fill=COLORS["rule"])
    title = ImageFont.truetype(SERIF_BOLD, TITLE_SIZE)
    base = rule_y + 70 + cap_height(SERIF_BOLD, TITLE_SIZE)
    _centered(d, base, "Easy Hebrew", title, COLORS["ink"])
    _centered(d, base + 250, "Stories", title, COLORS["ink"])
    small = ImageFont.truetype(SERIF_BOLD, 112)
    _centered(d, base + 430, "for Beginners", small, COLORS["ink"])
    # the level badge
    cx, cy, r = W // 2, 1735, 165
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=COLORS["gold"])
    _centered(d, cy - 40, "LEVEL", ImageFont.truetype(SANS_BOLD, 52), COLORS["ink"])
    _centered(d, cy + 95, "A1", ImageFont.truetype(SANS_BOLD, 150), COLORS["ink"])
    sub = ImageFont.truetype(SERIF_BOLD, SUBTITLE_SIZE)
    for n, line in enumerate(subtitle_lines()):
        _centered(d, 2050 + n * 92, line, sub, COLORS["panel"])
    _centered(d, 2400, author, ImageFont.truetype(SERIF_BOLD, 76), COLORS["panel"])
    return img


def checks():
    """Numbers from the drawing parameters: cap heights and the worst contrasts."""
    pairs = {
        "title on panel": (COLORS["ink"], COLORS["panel"]),
        "Hebrew phrase on panel": (COLORS["ink"], COLORS["panel"]),
        "subtitle and author on background": (COLORS["panel"], COLORS["background"]),
        "subtitle and author on pattern lines": (COLORS["panel"], COLORS["pattern"]),
        "series line on background": (COLORS["gold"], COLORS["background"]),
        "series line on pattern lines": (COLORS["gold"], COLORS["pattern"]),
        "badge text on badge": (COLORS["ink"], COLORS["gold"]),
    }
    sub = ImageFont.truetype(SERIF_BOLD, SUBTITLE_SIZE)
    return {
        "title_cap_height_px": round(cap_height(SERIF_BOLD, TITLE_SIZE), 1),
        "subtitle_cap_height_px": round(cap_height(SERIF_BOLD, SUBTITLE_SIZE), 1),
        "subtitle_size_px": SUBTITLE_SIZE,
        "subtitle_lines": subtitle_lines(),
        "subtitle_max_width_px": round(max(sub.getlength(x) for x in subtitle_lines()), 1),
        "text_width_limit_px": W - 2 * SIDE_MARGIN,
        "contrast": {k: round(contrast(*v), 2) for k, v in pairs.items()},
        "min_contrast": round(min(contrast(*v) for v in pairs.values()), 2),
        "light_background": luminance(COLORS["background"]) > 0.5,
    }


def save(img, path, thumb_path=None):
    img.save(path, "JPEG", quality=92, dpi=(DPI, DPI), optimize=True)
    if thumb_path:
        img.resize((160, 256), Image.LANCZOS).save(thumb_path, "PNG", optimize=True)


# ------------------------------------------------------------------ Chromium cross-check


def iou(a, b, search=4):
    """Best intersection over union of two boolean images after aligning their ink boxes."""
    def crop(m):
        rows, cols = np.where(m)
        return m[rows.min():rows.max() + 1, cols.min():cols.max() + 1]
    if not a.any() or not b.any():
        return 0.0
    a, b = crop(a), crop(b)
    pad = search + 1
    h = max(a.shape[0], b.shape[0]) + 2 * pad
    w = max(a.shape[1], b.shape[1]) + 2 * pad
    pa = np.zeros((h, w), bool)
    pa[pad:pad + a.shape[0], pad:pad + a.shape[1]] = a
    best = 0.0
    for dy in range(-search, search + 1):
        for dx in range(-search, search + 1):
            pb = np.zeros((h, w), bool)
            pb[pad + dy:pad + dy + b.shape[0], pad + dx:pad + dx + b.shape[1]] = b
            union = (pa | pb).sum()
            if union:
                best = max(best, float((pa & pb).sum()) / union)
    return best


def crosscheck(font_bytes, text=PHRASE, px=400):
    """IoU of our fill of `text` against headless Chromium's rendering of it (same font
    file, same size). Returns (iou, mirror iou): the mirror must score lower."""
    work = tempfile.mkdtemp(prefix="ehs-x-")
    font_path = os.path.join(work, "font.ttf")
    with open(font_path, "wb") as out:
        out.write(font_bytes)
    png = os.path.join(work, "run.png")
    jobs = [{"type": "runs", "font": font_path, "size": px, "items": [{"text": text, "out": png}]}]
    spec = os.path.join(work, "jobs.json")
    with open(spec, "w", encoding="utf-8") as handle:
        json.dump(jobs, handle, ensure_ascii=False)
    run = subprocess.run(["node", SCRIPT, spec], capture_output=True, text=True, timeout=300)
    if run.returncode:
        raise RuntimeError("chromium render failed: " + run.stderr[-400:])
    theirs = np.asarray(Image.open(png).convert("L")) < 128
    contours, upem = shaped_contours(font_bytes, text)
    mine = fill(contours, upem, px)
    return round(iou(mine, theirs), 4), round(iou(mine, theirs[:, ::-1]), 4)
