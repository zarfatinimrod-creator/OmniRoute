"""The interior PDF: every page kind, drawn in black on white, vectors only.

Each page is drawn in local coordinates whose origin is the bottom-left corner of the
mirrored safe area (layout.py); only the page number (and, in a proof, the proof line)
sits outside it. Hebrew is never set as text: hebrew.Shaper turns it into outlines.
"""
import math

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas as rl_canvas
from shapely.geometry import box
from shapely.geometry.polygon import orient

from . import art, art_purim, hebrew, hidden, library, maze, plan
from . import book as bookmod
from .layout import (BOLD, BOTTOM, PAGE_H, PAGE_W, PIC, PIC_GAP, REGULAR, SAFE_H, SAFE_W,
                     SMALL_SIZE, STRIP_GAP, STRIP_H, TEXT_SIZE, TITLE_SIZE, header_bottom,
                     safe_x0, width, wrap)
from .shapes import (Drawing, circle, fit_transform, line_strings, lines_of, paint,
                     painted_ink, place, polygons, transform_geom)

LW = 2.0             # line weight of a part with weight 1, and the thinnest line printed
WALL = 3.0           # maze walls
PATH_GREY = 0.6      # solution paths in the answers
FILL_GREY = 0.85     # the 15% grey behind found words
PROOF_LINE = "PROOF - Hebrew not yet checked"
# The page number's baseline: its lowest ink (a 14 pt digit dips 0.17 pt) sits 0.34 in above
# the bottom trim and its top stays below the safe area. checks.edge_ink holds every glyph
# and path 0.25 in from the trim (0.375 in on the gutter side).
NUMBER_BASELINE = 25.0
PROOF_DROP = 30.0


class Context:
    def __init__(self, c, book, content, pages, font_paths, author, approved):
        self.c, self.book, self.content, self.pages = c, book, content, pages
        noto = font_paths["NotoSansHebrew-Variable.ttf"]
        self.heb = hebrew.Shaper(noto, 400)
        self.heb_bold = hebrew.Shaper(noto, 700)
        self.author, self.approved = author, approved
        self.t = book["text"]
        self.hebrew_drawn = []          # every Hebrew string drawn, for the checks
        self.badges = []                # every answer badge, for checks.badges


# ------------------------------------------------------------------ small helpers


def text(c, s, x, y, size=TEXT_SIZE, font=REGULAR, align="left"):
    c.setFont(font, size)
    c.setFillGray(0)
    if align == "center":
        c.drawCentredString(x, y, s)
    elif align == "right":
        c.drawRightString(x, y, s)
    else:
        c.drawString(x, y, s)


def para(c, s, x, y_top, max_w, size=TEXT_SIZE, font=REGULAR, leading=None, align="left"):
    """Wrapped text whose first line's top is y_top; returns the y below the last line."""
    leading = leading or size * 1.28
    y = y_top - size
    for ln in wrap(s, size, max_w, font):
        xx = x + max_w / 2 if align == "center" else x
        text(c, ln, xx, y, size, font, align)
        y -= leading
    return y + leading - size * 0.3


def fit_size(s, size, max_w, font=REGULAR, floor=SMALL_SIZE):
    w = width(s, size, font)
    return size if w <= max_w else max(floor, size * max_w / w)


def rrect(c, x0, y0, x1, y1, r=8, lw=LW, fill=None):
    c.setLineWidth(lw)
    c.setStrokeGray(0)
    if fill is not None:
        c.setFillGray(fill)
    c.roundRect(x0, y0, x1 - x0, y1 - y0, r, stroke=1, fill=1 if fill is not None else 0)


def hline(c, x0, x1, y, lw=LW):
    c.setLineWidth(lw)
    c.setStrokeGray(0)
    c.line(x0, y, x1, y)


def draw(c, drawing, x, y, w, h, lw=LW, silhouette=False):
    """Paint a drawing fitted in the box (x, y, w, h)."""
    return paint(c, drawing, (x, y, w, h), lw=lw, silhouette=silhouette, min_lw=LW)


def pic(c, name, x, y, w, h, **kw):
    return draw(c, library.get(name), x, y, w, h, **kw)


def heb(ctx, s, x, y, size, align="right", bold=False):
    shaper = ctx.heb_bold if bold else ctx.heb
    hebrew.draw_ops(ctx.c, shaper.outline(s, size, x, y, align), 0.0)
    ctx.hebrew_drawn.append(s)


def heb_fit(ctx, s, size, max_w, bold=False):
    shaper = ctx.heb_bold if bold else ctx.heb
    return shaper.fit_size(s, size, max_w)


def pencils(c, level, x_right, y_top):
    """`level` pencils, top right of the header."""
    size, step = 40.0, 30.0
    for k in range(level):
        cx = x_right - 16 - k * step
        draw(c, place(art.pencil(), 0, 0, size, 60), cx - 14, y_top - 34, 28, 34)


def header(ctx, title, instruction=None, level=None):
    c = ctx.c
    title_w = SAFE_W - (100 if level else 0)
    size = fit_size(title, TITLE_SIZE, title_w, BOLD, floor=20)
    text(c, title, 0, SAFE_H - 24, size, BOLD)
    if level:
        pencils(c, level, SAFE_W, SAFE_H)
    if instruction:
        for i, ln in enumerate(wrap(instruction, TEXT_SIZE, SAFE_W)):
            text(c, ln, 0, SAFE_H - 36 - 23 * i - 17, TEXT_SIZE)
    return header_bottom(instruction)


def strip(ctx, english):
    """The Hebrew word strip at the foot: English | Hebrew | how to say it."""
    if not english:
        return
    c = ctx.c
    entry = bookmod.hebrew_entry(ctx.book, english)
    pad = 12.0
    e_size, t_size, h_size = 18.0, 18.0, 26.0
    e_w = width(english, e_size, BOLD)
    t_w = width(entry["translit"], t_size)
    h_w = ctx.heb.width(entry["hebrew"], h_size)
    room = SAFE_W - 6 * pad
    if e_w + t_w + h_w > room:
        f = room / (e_w + t_w + h_w)
        e_size, t_size, h_size = e_size * f, t_size * f, h_size * f
        e_w, t_w, h_w = e_w * f, t_w * f, h_w * f
    if min(e_size, t_size) < SMALL_SIZE - 0.01:
        raise ValueError("strip for %r does not fit" % english)
    extra = (SAFE_W - 6 * pad - e_w - t_w - h_w) / 3
    rrect(c, 0, 0, SAFE_W, STRIP_H, 10)
    x1 = 2 * pad + e_w + extra
    x2 = x1 + 2 * pad + h_w + extra
    hline_v(c, x1, 8, STRIP_H - 8)
    hline_v(c, x2, 8, STRIP_H - 8)
    mid = STRIP_H / 2
    text(c, english, x1 / 2, mid - e_size * 0.33, e_size, BOLD, "center")
    heb(ctx, entry["hebrew"], (x1 + x2) / 2, mid - h_size * 0.22, h_size, "center")
    text(c, entry["translit"], (x2 + SAFE_W) / 2, mid - t_size * 0.33, t_size, REGULAR, "center")


def hline_v(c, x, y0, y1, lw=LW):
    c.setLineWidth(lw)
    c.setStrokeGray(0)
    c.line(x, y0, x, y1)


def answer_box(c, x, y, w=72, h=58):
    rrect(c, x, y, x + w, y + h, 10, 2.5)


BADGE_R = 12.0
BADGE_SIZE = 16


def badge(ctx, page, cx, cy, number):
    """An answer number on a white disc with a 2 pt ring, painted after everything near
    it, and recorded so checks.badges can read it back from the PDF."""
    c = ctx.c
    c.setLineWidth(2)
    c.setStrokeGray(0)
    c.setFillGray(1)
    c.circle(cx, cy, BADGE_R, stroke=1, fill=1)
    base = cy - BADGE_SIZE * 0.36
    text(c, str(number), cx, base, BADGE_SIZE, BOLD, "center")
    x0 = safe_x0(page["number"])
    ctx.badges.append({"page": page["number"], "cx": x0 + cx, "cy": BOTTOM + cy, "r": BADGE_R,
                       "text": str(number), "w": pdfmetrics.stringWidth(str(number), BOLD,
                                                                      BADGE_SIZE),
                       "base": BOTTOM + base, "size": BADGE_SIZE})


COUNT_ROW_Y = 84
COUNT_FRAME_PAD = 6


def count_row(ctx, art_name, y=COUNT_ROW_Y):
    """"Count these:" [small picture in its own box] = [answer box], centred above the strip
    and below the framed scene, so the picture is not counted as one more."""
    c = ctx.c
    cx = SAFE_W / 2
    d = art_name if isinstance(art_name, Drawing) else library.get(art_name)
    text(c, ctx.t["count_these"], cx - 96, y + 20, 20, BOLD, "right")
    rrect(c, cx - 86, y + 2, cx - 34, y + 54, 8, 1.5)
    draw(c, d, cx - 80, y + 8, 40, 40)
    text(c, "=", cx - 14, y + 18, 28, BOLD, "center")
    answer_box(c, cx + 8, y - 1)


def count_frame(c, x0, y0, x1, y1):
    """The frame round the things to count."""
    rrect(c, x0, y0, x1, y1, 10, 2.5)


# ------------------------------------------------------------------ front matter


def title_page(ctx, page):
    c, b = ctx.c, ctx.book
    y = SAFE_H - 20
    for ln in wrap(b["title"], 44, SAFE_W - 20, BOLD):
        y -= 50
        text(c, ln, SAFE_W / 2, y, 44, BOLD, "center")
    short = b["subtitle"].split(":")[0]
    y = para(c, short, 20, y - 26, SAFE_W - 40, 22, REGULAR, align="center")
    pic(c, b["cover_art"][0], 70, 130, SAFE_W - 140, y - 170)
    text(c, ctx.author, SAFE_W / 2, 60, 20, REGULAR, "center")


def copyright_page(ctx, page):
    c, b = ctx.c, ctx.book
    lines = [(b["title"], BOLD), (b["subtitle"].split(":")[0], REGULAR), ("", REGULAR),
             ("Copyright © %s. All rights reserved." % ctx.author, REGULAR),
             ("Every picture, puzzle and page in this book was made for it.", REGULAR)]
    if ctx.approved:
        lines.append(("Hebrew words checked by a native speaker.", REGULAR))
    lines.append(("Set in Andika and Noto Sans Hebrew (SIL Open Font License 1.1).", REGULAR))
    y = 300
    for s, font in lines:
        if s:
            y = para(c, s, 0, y, SAFE_W, SMALL_SIZE, font) - 6
        else:
            y -= 14


def howto_page(ctx, page):
    c = ctx.c
    bottom = header(ctx, "How to Use This Book")
    y = bottom - 4
    labels = ["easy", "a little harder", "harder"]
    for k in range(3):
        x = 20 + k * 175
        for j in range(k + 1):
            draw(c, place(art.pencil(), 0, 0, 40, 60), x + j * 30, y - 44, 28, 34)
        text(c, labels[k], x, y - 66, 16, BOLD)
    y -= 92
    for item in ctx.t["howto"]:
        draw(c, place(art.star_shape(), 0, 0, 14), 0, y - 16, 12, 12)
        y = para(c, item, 22, y, SAFE_W - 22, TEXT_SIZE) - 16


def glossary_page(ctx, page):
    c, b = ctx.c, ctx.book
    bottom = header(ctx, ctx.t["glossary_title"], ctx.t["glossary_note"])
    items = b["glossary"]
    rows = (len(items) + 1) // 2
    gap = 8
    cw = (SAFE_W - gap) / 2
    ch = (bottom - 6 - gap * (rows - 1)) / rows
    for i, item in enumerate(items):
        col, row = i % 2, i // 2
        x0 = col * (cw + gap)
        y1 = bottom - 6 - row * (ch + gap)
        y0 = y1 - ch
        rrect(c, x0, y0, x0 + cw, y1, 10)
        pic(c, item["art"], x0 + 8, y0 + 8, 72, ch - 16)
        entry = bookmod.hebrew_entry(b, item["english"])
        tx, tw = x0 + 90, cw - 98
        e_lines = wrap(item["english"], 16, tw, BOLD)
        yy = y1 - 22
        for ln in e_lines[:2]:
            text(c, ln, tx, yy, 16, BOLD)
            yy -= 18
        hs = heb_fit(ctx, entry["hebrew"], 24, tw)
        heb(ctx, entry["hebrew"], tx + tw, yy - 12, hs, "right")
        text(c, entry["translit"], tx, y0 + 10, fit_size(entry["translit"], 16, tw))


# ------------------------------------------------------------------ mazes


def _maze_xy(g, x, y):
    return g["left"] + x * g["cell"], g["top"] - y * g["cell"]


def _opening(g, cell, side):
    r, col = cell
    s, left, top = g["cell"], g["left"], g["top"]
    return {"top": (left + (col + 0.5) * s, top - r * s),
            "bottom": (left + (col + 0.5) * s, top - (r + 1) * s),
            "left": (left + col * s, top - (r + 0.5) * s),
            "right": (left + (col + 1) * s, top - (r + 0.5) * s)}[side]


OUTWARD = {"top": (0, 1), "bottom": (0, -1), "left": (-1, 0), "right": (1, 0)}


def maze_walls(c, m, g, lw):
    c.setLineWidth(lw)
    c.setStrokeGray(0)
    c.setLineCap(1)
    for (x0, y0), (x1, y1) in maze.merged_walls(m):
        ax, ay = _maze_xy(g, x0, y0)
        bx, by = _maze_xy(g, x1, y1)
        c.line(ax, ay, bx, by)


def maze_path(c, m, g, lw):
    pts = [(g["left"] + (col + 0.5) * g["cell"], g["top"] - (r + 0.5) * g["cell"])
           for r, col in m["solution"]]
    sx, sy = _opening(g, m["start"], m["start_side"])
    fx, fy = _opening(g, m["finish"], m["finish_side"])
    dx, dy = OUTWARD[m["start_side"]]
    ex, ey = OUTWARD[m["finish_side"]]
    k = min(g["cell"] * 0.5, 14.0)
    pts = [(sx + dx * k, sy + dy * k)] + pts + [(fx + ex * k, fy + ey * k)]
    c.saveState()
    c.setLineWidth(lw)
    c.setStrokeGray(PATH_GREY)
    c.setLineCap(1)
    c.setLineJoin(1)
    p = c.beginPath()
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    c.drawPath(p, stroke=1, fill=0)
    c.restoreState()


def maze_page(ctx, page):
    c = ctx.c
    m = ctx.content["mazes"][page["ref"]]
    g = m["geom"]
    bottom = header(ctx, "%s %d" % (ctx.t["maze_title"], m["number"]), m["instruction"],
                    m["level"])
    maze_walls(c, m, g, WALL)
    for which, label in (("start", "START"), ("finish", "FINISH")):
        side = m[which + "_side"]
        ox, oy = _opening(g, m[which], side)
        dx, dy = OUTWARD[side]
        cx = ox + dx * (PIC_GAP + PIC / 2)
        cy = oy + dy * (PIC_GAP + PIC / 2)
        cx = min(max(cx, PIC / 2 + 2), SAFE_W - PIC / 2 - 2)   # a corner opening: stay inside
        pic(c, m[which + "_pic"], cx - PIC / 2, cy - PIC / 2, PIC, PIC)
        if side in ("left", "right"):
            ly = cy + PIC / 2 + 5
            if ly + 14 > bottom:
                ly = cy - PIC / 2 - 17
            text(c, label, cx, ly, SMALL_SIZE, BOLD, "center")
        else:
            lw_ = width(label, SMALL_SIZE, BOLD)
            lx = cx - PIC / 2 - 6
            if lx - lw_ < 0:
                text(c, label, cx + PIC / 2 + 6, cy - 5, SMALL_SIZE, BOLD)
            else:
                text(c, label, lx, cy - 5, SMALL_SIZE, BOLD, "right")
    strip(ctx, page.get("strip"))


def answers_maze(ctx, page):
    c = ctx.c
    bottom = header(ctx, "%s: Mazes" % ctx.t["answers_title"])
    boxes = grid_boxes(bottom - 6, 2, 2)
    for ref, (x0, y0, x1, y1) in zip(page["refs"], boxes):
        m = ctx.content["mazes"][ref]
        text(c, "%s %d" % (ctx.t["maze_title"], m["number"]), (x0 + x1) / 2, y1 - 18, 16, BOLD,
             "center")
        cols, rows = m["geom"]["cols"], m["geom"]["rows"]
        s = min((x1 - x0 - 36) / cols, (y1 - y0 - 60) / rows)
        g = {"cell": s, "left": (x0 + x1) / 2 - cols * s / 2,
             "top": (y0 + y1 - 26) / 2 + rows * s / 2}
        maze_path(c, m, g, min(8.0, max(4.0, s * 0.3)))
        maze_walls(c, m, g, LW)


def grid_boxes(top, cols, rows, gap=10, bottom=0):
    w = (SAFE_W - gap * (cols - 1)) / cols
    h = (top - bottom - gap * (rows - 1)) / rows
    out = []
    for r in range(rows):
        for k in range(cols):
            x0 = k * (w + gap)
            y1 = top - r * (h + gap)
            out.append((x0, y1 - h, x0 + w, y1))
    return out


# ------------------------------------------------------------------ word searches

WS_CELL = {8: 46.0, 9: 40.0, 10: 36.0}
WS_LETTER = {8: 24.0, 9: 22.0, 10: 20.0}


def ws_title(ctx, ws, ref):
    return ws["label"]


def ws_grid(c, ws, x0, y_top, cell, size, found=False):
    n = ws["size"]
    if found:
        for p in ws["placements"]:
            r, col, k = p["row"], p["col"], len(p["word"])
            if p["direction"] == "right":
                bx0, by1, bx1, by0 = col * cell, -r * cell, (col + k) * cell, -(r + 1) * cell
            else:
                bx0, by1, bx1, by0 = col * cell, -r * cell, (col + 1) * cell, -(r + k) * cell
            inset = cell * 0.1
            rrect(c, x0 + bx0 + inset, y_top + by0 + inset, x0 + bx1 - inset,
                  y_top + by1 - inset, (cell - 2 * inset) / 2, LW, FILL_GREY)
    for r, row in enumerate(ws["grid"]):
        for col, ch in enumerate(row):
            text(c, ch, x0 + (col + 0.5) * cell, y_top - (r + 0.5) * cell - size * 0.35, size,
                 REGULAR, "center")
    pad = 8
    rrect(c, x0 - pad, y_top - n * cell - pad, x0 + n * cell + pad, y_top + pad, 12, 2.5)


def wordsearch_page(ctx, page):
    c, b = ctx.c, ctx.book
    ref = page["ref"]
    ws = ctx.content["wordsearches"][ref]
    bottom = header(ctx, ws_title(ctx, ws, ref), ws["instruction"], ws["level"])
    n = ws["size"]
    words = ws["words"]
    rows = (len(words) + 1) // 2
    row_h = 36.0
    list_h = rows * row_h
    floor = STRIP_H + STRIP_GAP + 4
    room = bottom - 14 - floor - list_h - 26
    cell = min(WS_CELL[n], room / n)
    size = min(WS_LETTER[n], cell * 0.6)
    x0 = (SAFE_W - n * cell) / 2
    y_top = bottom - 14
    ws_grid(c, ws, x0, y_top, cell, size)
    y = y_top - n * cell - 26
    icons = b.get("word_icons", {})
    for i, w in enumerate(words):
        col, row = i % 2, i // 2
        x = 40 + col * (SAFE_W / 2)
        yy = y - row * row_h
        if w in icons:
            pic(c, icons[w], x, yy - 30, 30, 28)
        text(c, w, x + 38, yy - 23, TEXT_SIZE, BOLD)
    strip(ctx, page.get("strip"))


def answers_wordsearch(ctx, page):
    c = ctx.c
    bottom = header(ctx, "%s: Word Searches" % ctx.t["answers_title"])
    for ref, (x0, y0, x1, y1) in zip(page["refs"], grid_boxes(bottom - 6, 2, 2, 14)):
        ws = ctx.content["wordsearches"][ref]
        text(c, ws_title(ctx, ws, ref), (x0 + x1) / 2, y1 - 18, 16, BOLD, "center")
        n = ws["size"]
        cell = min((x1 - x0 - 30) / n, (y1 - y0 - 46) / n)
        gx = (x0 + x1) / 2 - n * cell / 2
        ws_grid(c, ws, gx, y1 - 34, cell, max(SMALL_SIZE, cell * 0.6), found=True)


# ------------------------------------------------------------------ hidden pictures


def scene(c, items, transform=None):
    for it in items:
        d = hidden.placed(library.get, it)
        paint(c, d, lw=LW, min_lw=LW, transform=transform)


def hidden_page(ctx, page):
    c = ctx.c
    hp = ctx.content["hidden"][page["ref"]]
    spec = ctx.book["hidden"]
    header(ctx, "%s %d" % (spec["title"], hp["number"]), spec["instruction"], hp["level"])
    x0, y0, x1, y1 = hp["scene_box"]
    c.saveState()
    p = c.beginPath()
    p.rect(x0, y0, x1 - x0, y1 - y0)
    c.clipPath(p, stroke=0, fill=0)
    scene(c, hp["items"])
    c.restoreState()
    rrect(c, x0 - 2, y0 - 2, x1 + 2, y1 + 2, 10, 2.5)
    px0, py0, px1, py1 = hp["panel"]
    rrect(c, px0, py0, px1, py1, 10)
    text(c, ctx.t["hidden_find"], px0 + 12, (py0 + py1) / 2 - 7, 20, BOLD)
    names = hp["targets"]
    slot = (px1 - px0 - 80) / len(names)
    for k, name in enumerate(names):
        sx = px0 + 76 + k * slot
        pic(c, name, sx, py0 + 10, min(56, slot - 46), py1 - py0 - 20)
        text(c, "× %d" % hp["counts"][name], sx + min(56, slot - 46) + 4,
             (py0 + py1) / 2 - 7, 20, BOLD)
    strip(ctx, page.get("strip"))


def answers_hidden(ctx, page):
    c = ctx.c
    spec = ctx.book["hidden"]
    bottom = header(ctx, "%s: Hidden Pictures" % ctx.t["answers_title"])
    for ref, (x0, y0, x1, y1) in zip(page["refs"], grid_boxes(bottom - 6, 1, 2, 14, bottom=5)):
        hp = ctx.content["hidden"][ref]
        text(c, "%s %d" % (spec["title"], hp["number"]), (x0 + x1) / 2, y1 - 18, 16, BOLD,
             "center")
        sx0, sy0, sx1, sy1 = hp["scene_box"]
        s = min((x1 - x0) / (sx1 - sx0), (y1 - y0 - 28) / (sy1 - sy0))
        ox = (x0 + x1) / 2 - (sx0 + sx1) / 2 * s
        oy = (y0 + y1 - 28) / 2 - (sy0 + sy1) / 2 * s
        c.saveState()
        p = c.beginPath()
        p.rect(ox + sx0 * s, oy + sy0 * s, (sx1 - sx0) * s, (sy1 - sy0) * s)
        c.clipPath(p, stroke=0, fill=0)
        scene(c, hp["items"], (s, ox, oy))
        c.setLineWidth(3)                   # the circles stay inside the scene's frame
        c.setStrokeGray(0)
        for cx, cy, r in hidden.key_circles(library.get, hp):
            c.circle(ox + cx * s, oy + cy * s, r * s, stroke=1, fill=0)
        c.restoreState()
        rrect(c, ox + sx0 * s - 2, oy + sy0 * s - 2, ox + sx1 * s + 2, oy + sy1 * s + 2, 8)


# ------------------------------------------------------------------ dot-to-dot


def dot_outline(dp):
    drawing = library.get(dp["art"])
    return drawing, plan.page_outline(drawing, dp["transform"], dp.get("close", 0.0))


def dot_details(drawing, transform, outline):
    """The lines pre-drawn inside a dot-to-dot (plan.page_lines: the answer picture's lines
    inside the inset) and the holes of the outline, as (geometry, line width)."""
    return [(g, LW * w) for g, w in plan.page_lines(drawing, transform, outline)]


def stroke_geom(c, g, lw):
    c.setLineWidth(max(lw, LW))
    c.setStrokeGray(0)
    for pts in line_strings(g):
        if len(pts) < 2:
            continue
        p = c.beginPath()
        p.moveTo(*pts[0])
        for q in pts[1:]:
            p.lineTo(*q)
        c.drawPath(p, stroke=1, fill=0)


def fill_geom(c, g):
    c.setFillGray(0)
    for poly in polygons(g):
        poly = orient(poly)
        p = c.beginPath()
        for ring in lines_of(poly):
            p.moveTo(*ring[0])
            for q in ring[1:]:
                p.lineTo(*q)
            p.close()
        c.drawPath(p, stroke=0, fill=1, fillMode=0)


def dots_page(ctx, page):
    c = ctx.c
    dp = ctx.content["dots"][page["ref"]]
    text_ = ctx.book["dots_text"]
    header(ctx, "%s %d" % (text_["title"], dp["number"]), text_["instruction"], dp["level"])
    drawing, outline = dot_outline(dp)
    lines = dot_details(drawing, dp["transform"], outline)
    c.setLineCap(1)
    c.setLineJoin(1)
    # black parts of the picture are drawn as outlines only (their edges are among the
    # lines): the dots and the star are the only solid black inside a dot-to-dot
    for g, lw in lines:
        stroke_geom(c, g, lw)
    from .dots import DOT_D, NUM_SIZE
    c.setFillGray(0)
    for i, (x, y) in enumerate(dp["dots"]):
        if i == 0:
            star = art.star_shape()
            draw(c, star, x - 6.5, y - 6.5, 13, 13)
            fill_geom(c, transform_geom(star[0].geom, *fit_transform(star, (x - 6.5, y - 6.5,
                                                                             13, 13))))
        else:
            c.circle(x, y, DOT_D / 2, stroke=0, fill=1)
    for i, (bx0, by0, bx1, by1) in enumerate(dp["labels"]):
        text(c, str(i + 1), (bx0 + bx1) / 2, by0, NUM_SIZE, REGULAR, "center")
    strip(ctx, page.get("strip"))


def answers_dots(ctx, page):
    c = ctx.c
    bottom = header(ctx, "%s: Dot-to-Dot" % ctx.t["answers_title"])
    title = ctx.book["dots_text"]["title"]
    for ref, (x0, y0, x1, y1) in zip(page["refs"], grid_boxes(bottom - 6, 2, 3, 14)):
        dp = ctx.content["dots"][ref]
        text(c, "%s %d" % (title, dp["number"]), (x0 + x1) / 2, y1 - 18, 16, BOLD, "center")
        draw_key(c, plan.answer_key(dp), x0 + 20, y0 + 6, x1 - x0 - 40, y1 - y0 - 34)


def draw_key(c, key, x, y, w, h):
    """A dot-to-dot's answer picture (plan.answer_key: lines in page points with their
    weights) fitted in the box (x, y, w, h), centred, each line in the width the page
    draws it."""
    lines = Drawing()
    for g, _ in key:
        lines.l(g)
    transform = fit_transform(lines, (x, y, w, h))
    c.saveState()
    c.setLineCap(1)
    c.setLineJoin(1)
    for g, weight in key:
        stroke_geom(c, transform_geom(g, *transform), LW * weight)
    c.restoreState()


# ------------------------------------------------------------------ coloring


def coloring_page(ctx, page):
    """The caption and the picture, lines only: every space in it is drawn at least
    0.15 sq in, so nothing is filled in for the child (checks.coloring)."""
    c = ctx.c
    item = ctx.book["coloring"][page["ref"]]
    size = fit_size(item["caption"], TITLE_SIZE, SAFE_W, BOLD, floor=20)
    text(c, item["caption"], SAFE_W / 2, SAFE_H - 26, size, BOLD, "center")
    pic(c, item["art"], *COLORING_BOX)


COLORING_BOX = (6, 10, SAFE_W - 12, SAFE_H - 60)


def coloring_back(ctx, page):
    c = ctx.c
    y = para(c, ctx.t["coloring_back"], 40, SAFE_H * 0.62, SAFE_W - 80, TEXT_SIZE,
             align="center")
    text(c, ctx.t["coloring_back_test"], SAFE_W / 2, y - 40, TEXT_SIZE, BOLD, "center")
    w, h, gap = 120.0, 84.0, 30.0
    x = (SAFE_W - 3 * w - 2 * gap) / 2
    for k in range(3):
        rrect(c, x + k * (w + gap), y - 70 - h, x + k * (w + gap) + w, y - 70, 12)


# ------------------------------------------------------------------ Passover specials


def seder_chart(ctx, page):
    c, b = ctx.c, ctx.book
    bottom = header(ctx, ctx.t["seder_chart_title"], ctx.t["seder_chart_note"])
    steps = b["hebrew"]["seder_steps_in_order"]
    meanings = b["seder_meanings"]
    row_h = (bottom - 4) / len(steps)
    for i, st in enumerate(steps):
        y1 = bottom - 4 - i * row_h
        y0 = y1 - row_h
        if i:
            hline(c, 0, SAFE_W, y1, LW)
        mid = (y0 + y1) / 2
        text(c, str(i + 1), 14, mid - 6, 16, BOLD, "center")
        text(c, st["translit"], 36, mid - 6, fit_size(st["translit"], 17, 138, BOLD), BOLD)
        hs = heb_fit(ctx, st["hebrew"], 22, 120)
        heb(ctx, st["hebrew"], 300, mid - 7, hs, "right")
        m = meanings[st["translit"]]
        lines = wrap(m, SMALL_SIZE, SAFE_W - 316)
        yy = mid + (len(lines) - 1) * 8.5 - 5
        for ln in lines:
            text(c, ln, 316, yy, SMALL_SIZE)
            yy -= 17


def seder_card(ctx, name, x0, y0, x1, y1, small=False):
    c, b = ctx.c, ctx.book
    """`small` (the answer page): picture and name only; the caller puts the answer badge
    under the card, clear of the picture."""
    rrect(c, x0, y0, x1, y1, 10)
    bs = 44
    if small:
        pic(c, b["seder_card_art"][name], x0 + 6, y0 + 26, x1 - x0 - 12, y1 - y0 - 32)
        text(c, name, (x0 + x1) / 2, y0 + 8, SMALL_SIZE, BOLD, "center")
        return
    pic(c, b["seder_card_art"][name], x0 + 14, y0 + 62, x1 - x0 - 28 - bs, y1 - y0 - 76)
    text(c, name, (x0 + x1) / 2, y0 + 34, 20, BOLD, "center")
    text(c, b["seder_card_text"][name], (x0 + x1) / 2, y0 + 12, 16, REGULAR, "center")
    answer_box(c, x1 - bs - 8, y1 - bs - 8, bs, bs)


def seder_order(ctx, page):
    sp = ctx.content["specials"]["seder_order"]
    bottom = header(ctx, ctx.t["seder_order_title"], ctx.t["seder_order_instruction"])
    floor = STRIP_H + STRIP_GAP + 4
    for name, (x0, y0, x1, y1) in zip(sp["cards"], grid_boxes(bottom - 6, 2, 3, 12, floor)):
        seder_card(ctx, name, x0, y0, x1, y1)
    strip(ctx, page.get("strip"))


def plagues_list(ctx, page):
    c, b = ctx.c, ctx.book
    bottom = header(ctx, ctx.t["plagues_title"], ctx.t["plagues_note"])
    plagues = b["hebrew"]["ten_plagues_in_order"]
    for i, (pl, (x0, y0, x1, y1)) in enumerate(zip(plagues, grid_boxes(bottom - 6, 2, 5, 8))):
        rrect(c, x0, y0, x1, y1, 10)
        text(c, str(i + 1), x0 + 16, y1 - 24, 18, BOLD, "center")
        art_name = b["plague_art"].get(pl["english"])
        tx = x0 + 30
        if art_name:                    # the tenth plague is named only, never drawn
            pic(c, art_name, x0 + 30, y0 + 10, 64, y1 - y0 - 20)
            tx = x0 + 104
        tw = x1 - tx - 8
        yy = y1 - 24
        for ln in wrap(pl["english"], 16, tw, BOLD)[:2]:
            text(c, ln, tx, yy, 16, BOLD)
            yy -= 18
        hs = heb_fit(ctx, pl["hebrew"], 22, tw)
        heb(ctx, pl["hebrew"], x1 - 10, yy - 16, hs, "right")
        text(c, pl["translit"], tx, y0 + 10, fit_size(pl["translit"], 15, tw))


def count_page(ctx, page, key, art_name, title_key):
    c = ctx.c
    sp = ctx.content["specials"][key]
    header(ctx, ctx.t[title_key + "_title"], ctx.t[title_key + "_instruction"])
    for it in sp["items"]:
        paint(c, hidden.placed(library.get, it), lw=LW, min_lw=LW)
    x0, y0, x1, y1 = plan.COUNT_BOX
    pad = COUNT_FRAME_PAD
    count_frame(c, x0 - pad, y0 - pad, x1 + pad, y1 + pad)
    count_row(ctx, art_name)
    strip(ctx, page.get("strip"))


def count_hail(ctx, page):
    c = ctx.c
    sp = ctx.content["specials"]["count_hail"]
    bottom = header(ctx, ctx.t["count_hail_title"], ctx.t["count_hail_instruction"])
    top = min(bottom - 6, 600)
    for k, x in enumerate((0.27, 0.73)):            # clouds without stones of their own
        draw(c, art.hail_cloud(0), SAFE_W * x - 120, top - 120, 240, 110)
    c.setLineWidth(LW)
    c.setStrokeGray(0)
    c.setFillGray(1)
    for x, y in sp["stones"]:
        c.circle(x, y, sp["r"], stroke=1, fill=1)
    x0, y0, x1, _ = plan.COUNT_BOX
    pad = COUNT_FRAME_PAD
    count_frame(c, x0 - pad, y0 - pad, x1 + pad, top + 2)
    count_row(ctx, hailstone())
    strip(ctx, page.get("strip"))


def hailstone():
    d = Drawing()
    d.o(circle(50, 50, 30), "w", 1.0)
    return d


def count_drops(ctx, page):
    c = ctx.c
    bottom = header(ctx, ctx.t["count_drops_title"], ctx.t["count_drops_instruction"])
    pic(c, "kiddush_cup", SAFE_W / 2 - 70, bottom - 170, 140, 160)
    n = ctx.content["specials"]["count_drops"]["count"]
    per = (n + 1) // 2
    for k in range(n):
        row, col = k // per, k % per
        cx = SAFE_W / 2 + (col - (per - 1) / 2) * 96
        cy = bottom - 250 - row * 110
        pic(c, "drop", cx - 32, cy - 40, 64, 80)
    x0, y0, x1, _ = plan.COUNT_BOX
    pad = COUNT_FRAME_PAD
    count_frame(c, x0 - pad, y0 - pad, x1 + pad, bottom - 4)
    count_row(ctx, "drop")
    strip(ctx, page.get("strip"))


def match_rows(n, top, bottom):
    h = (top - bottom) / n
    return [top - h * (i + 0.5) for i in range(n)], h


def dot(c, x, y, r=5.5):
    c.setFillGray(0)
    c.circle(x, y, r, stroke=0, fill=1)


def match_page(ctx, page, left, right, draw_left, draw_right, title_key):
    """Two columns to join with lines; the dots mark where a line starts and ends."""
    c = ctx.c
    bottom = header(ctx, ctx.t[title_key + "_title"], ctx.t[title_key + "_instruction"])
    floor = (STRIP_H + STRIP_GAP + 4) if page.get("strip") else 4
    ys, h = match_rows(len(left), bottom - 8, floor)
    for item, y in zip(left, ys):
        draw_left(item, 10, y, 210, h)
        dot(c, 232, y)
    for item, y in zip(right, ys):
        draw_right(item, SAFE_W - 220, y, 210, h)
        dot(c, SAFE_W - 232, y)
    strip(ctx, page.get("strip"))


def match_names(ctx, page):
    b, c = ctx.book, ctx.c
    sp = ctx.content["specials"]["match_names"]

    def left(name, x, y, w, h):
        pic(c, name, x + 60, y - h / 2 + 6, w - 70, h - 12)

    def right(name, x, y, w, h):
        text(c, b["match_names_text"][name], x + 30, y - 7, 22, BOLD)

    match_page(ctx, page, sp["left"], sp["right"], left, right, "match_names")


def _art_for(book, english):
    for e in book["match_hebrew"]:
        if e["english"] == english:
            return e["art"]
    raise KeyError(english)


def match_hebrew(ctx, page):
    b, c = ctx.book, ctx.c
    sp = ctx.content["specials"]["match_hebrew"]

    def left(english, x, y, w, h):
        e = bookmod.hebrew_entry(b, english)
        heb(ctx, e["hebrew"], x + w - 10, y + 2, heb_fit(ctx, e["hebrew"], 34, w - 20), "right")
        text(c, e["translit"], x + w - 10, y - 26, 16, REGULAR, "right")

    def right(english, x, y, w, h):
        pic(c, _art_for(b, english), x + 40, y - h / 2 + 8, w - 60, h - 16)

    match_page(ctx, page, sp["left"], sp["right"], left, right, "match_hebrew")


def draw_plate(ctx, page):
    c = ctx.c
    bottom = header(ctx, ctx.t["draw_plate_title"], ctx.t["draw_plate_instruction"])
    cx, cy, R = SAFE_W / 2, bottom - 230, 220
    c.setStrokeGray(0)
    c.setLineWidth(3)
    c.circle(cx, cy, R, stroke=1, fill=0)
    c.setLineWidth(LW)
    c.circle(cx, cy, R - 14, stroke=1, fill=0)
    for k in range(6):
        a = math.radians(90 + 60 * k)
        c.circle(cx + 128 * math.cos(a), cy + 128 * math.sin(a), 52, stroke=1, fill=0)
    ideas = [("egg", "egg"), ("bone", "shank bone"), ("maror_root", "bitter herbs"),
             ("charoset", "charoset"), ("parsley", "green vegetable"), ("lettuce", "lettuce")]
    y_top = cy - R - 14
    w = SAFE_W / len(ideas)
    for k, (name, label) in enumerate(ideas):
        x = k * w
        pic(c, name, x + w / 2 - 22, y_top - 46, 44, 44)
        yy = y_top - 62
        for ln in wrap(label, SMALL_SIZE, w - 4):
            text(c, ln, x + w / 2, yy, SMALL_SIZE, REGULAR, "center")
            yy -= 16
    strip(ctx, page.get("strip"))


def draw_table(ctx, page):
    c = ctx.c
    bottom = header(ctx, ctx.t["draw_table_title"], ctx.t["draw_table_instruction"])
    y0 = STRIP_H + STRIP_GAP + 6
    rrect(c, 0, y0, SAFE_W, bottom - 8, 14, 2.5)
    pic(c, "table", 50, y0 + 14, SAFE_W - 100, 150)
    strip(ctx, page.get("strip"))


# ------------------------------------------------------------------ Purim specials


def story_read(ctx, page):
    c, b = ctx.c, ctx.book
    bottom = header(ctx, ctx.t["story_read_title"], ctx.t["story_read_note"])
    story = b["hebrew"]["purim_story_cards_in_order"]
    ys, h = match_rows(len(story), bottom - 6, 4)
    for i, (sentence, y) in enumerate(zip(story, ys)):
        c.setLineWidth(LW)
        c.setStrokeGray(0)
        c.circle(20, y, 17, stroke=1, fill=0)
        text(c, str(i + 1), 20, y - 7, 20, BOLD, "center")
        pic(c, b["story_art"][i], 46, y - h / 2 + 4, 110, h - 8)
        lines = wrap(sentence, 20, SAFE_W - 172)
        yy = y + (len(lines) - 1) * 12 - 7
        for ln in lines:
            text(c, ln, 172, yy, 20)
            yy -= 24


def story_card(ctx, k, x0, y0, x1, y1, small=False):
    c, b = ctx.c, ctx.book
    rrect(c, x0, y0, x1, y1, 10)
    bs = 44
    if small:                           # the answer page: the badge goes under the card
        pic(c, b["story_art"][k], x0 + 6, y0 + 6, x1 - x0 - 12, y1 - y0 - 12)
        return
    sentence = b["hebrew"]["purim_story_cards_in_order"][k]
    lines = wrap(sentence, 16, x1 - x0 - 20)
    pic(c, b["story_art"][k], x0 + 14, y0 + 16 + 19 * len(lines), x1 - x0 - 28 - bs,
        y1 - y0 - 30 - 19 * len(lines))
    yy = y0 + 12 + 19 * (len(lines) - 1)
    for ln in lines:
        text(c, ln, (x0 + x1) / 2, yy, 16, REGULAR, "center")
        yy -= 19
    answer_box(c, x1 - bs - 8, y1 - bs - 8, bs, bs)


def story_order(ctx, page):
    sp = ctx.content["specials"]["story_order"]
    bottom = header(ctx, ctx.t["story_order_title"], ctx.t["story_order_instruction"])
    floor = STRIP_H + STRIP_GAP + 4
    for k, box_ in zip(sp["cards"], grid_boxes(bottom - 6, 2, 3, 12, floor)):
        story_card(ctx, k, *box_)
    strip(ctx, page.get("strip"))


def basket(pattern):
    return art_purim.gift_basket(pattern)


def door(pattern):
    return art.house(pattern)


def match_baskets(ctx, page):
    c = ctx.c
    sp = ctx.content["specials"]["match_baskets"]

    def left(p, x, y, w, h):
        draw(c, basket(p), x + 40, y - h / 2 + 6, w - 50, h - 12)

    def right(p, x, y, w, h):
        draw(c, door(p), x + 20, y - h / 2 + 6, w - 60, h - 12)

    match_page(ctx, page, sp["left"], sp["right"], left, right, "match_baskets")


def match_mitzvot(ctx, page):
    b, c = ctx.book, ctx.c
    sp = ctx.content["specials"]["match_mitzvot"]

    def left(m, x, y, w, h):
        text(c, m, x, y + 2, fit_size(m, 20, w - 20, BOLD), BOLD)
        english = b["mitzvot_english"][m]
        if english != m:
            text(c, english, x, y - 20, fit_size(english, 16, w - 20))

    def right(m, x, y, w, h):
        pic(c, b["mitzvot_art"][m], x + 40, y - h / 2 + 8, w - 60, h - 16)

    match_page(ctx, page, sp["left"], sp["right"], left, right, "match_mitzvot")


def design_mask(ctx, page):
    c = ctx.c
    bottom = header(ctx, ctx.t["design_mask_title"], ctx.t["design_mask_instruction"])
    y0 = STRIP_H + STRIP_GAP + 30
    pic(c, "plain_mask", 10, y0, SAFE_W - 20, bottom - y0 - 30)
    strip(ctx, page.get("strip"))


def design_costume(ctx, page):
    c = ctx.c
    bottom = header(ctx, ctx.t["design_costume_title"], ctx.t["design_costume_instruction"])
    y0 = STRIP_H + STRIP_GAP + 12
    mid = (bottom + y0) / 2 + 40
    pic(c, "plain_hat", 20, mid + 10, 230, bottom - mid - 20)
    pic(c, "plain_crown", SAFE_W - 250, mid + 10, 230, bottom - mid - 20)
    pic(c, "plain_cape", SAFE_W / 2 - 150, y0, 300, mid - y0 - 10)
    strip(ctx, page.get("strip"))


# ------------------------------------------------------------------ answers: the rest


def mini_match(ctx, left, right, draw_left, draw_right, x0, y0, x1, y1, split=(0.42, 0.42)):
    c = ctx.c
    ys, h = match_rows(len(left), y1, y0)
    w = x1 - x0
    lx, rx = x0 + w * split[0], x1 - w * split[1]
    wl, wr = w * split[0] - 8, w * split[1] - 8
    for item, y in zip(left, ys):              # a picture (h - 4 square) fits its column
        draw_left(item, x0, y, wl, min(h, wl + 4))
    for item, y in zip(right, ys):
        draw_right(item, rx + 8, y, wr, min(h, wr + 4))
    c.setLineWidth(LW)
    c.setStrokeGray(0)
    for item, y in zip(left, ys):
        c.line(lx, y, rx, ys[right.index(item)])


def answers_misc(ctx, page):
    c, b = ctx.c, ctx.book
    sp = ctx.content["specials"]
    bottom = header(ctx, "%s: More Puzzles" % ctx.t["answers_title"])
    y = bottom - 4
    if b["slug"] == "passover":
        order = sp["seder_order"]
        text(c, ctx.t["seder_order_title"], 0, y - 16, 16, BOLD)
        w = SAFE_W / 6
        for k, name in enumerate(order["cards"]):
            seder_card(ctx, name, k * w + 3, y - 112, (k + 1) * w - 3, y - 24, small=True)
            badge(ctx, page, (k + 0.5) * w, y - 128, order["answer"].index(name) + 1)
        y -= 146
        counts = [("count_frogs", "frog", sp["count_frogs"]["count"]),
                  ("count_hail", hailstone(), sp["count_hail"]["count"]),
                  ("count_drops", "drop", sp["count_drops"]["count"])]
    else:
        order = sp["story_order"]
        text(c, ctx.t["story_order_title"], 0, y - 16, 16, BOLD)
        w = SAFE_W / 6
        for k, card in enumerate(order["cards"]):
            story_card(ctx, card, k * w + 3, y - 112, (k + 1) * w - 3, y - 24, small=True)
            badge(ctx, page, (k + 0.5) * w, y - 128, order["answer"].index(card) + 1)
        y -= 146
        counts = [("count_hamantaschen", "hamantasch", sp["count_hamantaschen"]["count"]),
                  ("count_groggers", "grogger", sp["count_groggers"]["count"])]
    w = SAFE_W / len(counts)
    for k, (key, name, n) in enumerate(counts):
        x = k * w
        text(c, ctx.t[key + "_title"], x + w / 2, y - 16, SMALL_SIZE, BOLD, "center")
        draw(c, name if isinstance(name, Drawing) else library.get(name), x + w / 2 - 50,
             y - 70, 44, 44)
        text(c, "= %d" % n, x + w / 2 + 2, y - 56, 22, BOLD)
    y -= 92
    half = (SAFE_W - 20) / 2
    if b["slug"] == "passover":
        mn, mh = sp["match_names"], sp["match_hebrew"]
        text(c, ctx.t["match_names_title"], 0, y - 16, SMALL_SIZE, BOLD)
        text(c, ctx.t["match_hebrew_title"], half + 20, y - 16, SMALL_SIZE, BOLD)
        mini_match(ctx, mn["left"], mn["right"],
                   lambda n, x, yy, w_, h: pic(c, n, x + w_ - h + 4, yy - h / 2 + 2, h - 4, h - 4),
                   lambda n, x, yy, w_, h: text(c, b["match_names_text"][n], x, yy - 5,
                                                fit_size(b["match_names_text"][n], 15, w_)),
                   0, 0, half, y - 26)

        def heb_left(e, x, yy, w_, h):
            entry = bookmod.hebrew_entry(b, e)
            heb(ctx, entry["hebrew"], x + w_, yy - 6, heb_fit(ctx, entry["hebrew"], 20, w_),
                "right")

        mini_match(ctx, mh["left"], mh["right"], heb_left,
                   lambda e, x, yy, w_, h: pic(c, _art_for(b, e), x, yy - h / 2 + 2, h - 4, h - 4),
                   half + 20, 0, SAFE_W, y - 26)
    else:
        mb, mm = sp["match_baskets"], sp["match_mitzvot"]
        text(c, ctx.t["match_baskets_title"], 0, y - 16, SMALL_SIZE, BOLD)
        text(c, ctx.t["match_mitzvot_title"], half + 20, y - 16, SMALL_SIZE, BOLD)
        mini_match(ctx, mb["left"], mb["right"],
                   lambda p, x, yy, w_, h: draw(c, basket(p), x + w_ - h + 4, yy - h / 2 + 2,
                                                h - 4, h - 4),
                   lambda p, x, yy, w_, h: draw(c, door(p), x, yy - h / 2 + 2, h - 4, h - 4),
                   0, 0, half, y - 26)
        mini_match(ctx, mm["left"], mm["right"],
                   lambda m, x, yy, w_, h: text(c, m, x, yy - 5, fit_size(m, 15, w_, BOLD), BOLD),
                   lambda m, x, yy, w_, h: pic(c, b["mitzvot_art"][m], x, yy - h / 2 + 2, h - 4,
                                               h - 4),
                   half + 20, 0, SAFE_W, y - 26, split=(0.62, 0.28))


def certificate(ctx, page):
    c, b = ctx.c, ctx.book
    motif = "flower" if b["slug"] == "passover" else "star"
    paint(c, library.border(SAFE_W, SAFE_H, motif), (0, 0, SAFE_W, SAFE_H), lw=LW, min_lw=LW)
    text(c, "Certificate", SAFE_W / 2, SAFE_H - 110, 44, BOLD, "center")
    y = para(c, ctx.t["certificate_line"], 50, SAFE_H - 150, SAFE_W - 100, 26, REGULAR,
             align="center")
    pic(c, b["cover_art"][0], SAFE_W / 2 - 130, y - 300, 260, 260)
    text(c, ctx.t["certificate_name"], 60, 150, 22, BOLD)
    hline(c, 140, SAFE_W - 60, 148, LW)


RENDER = {
    "title": title_page, "copyright": copyright_page, "howto": howto_page,
    "glossary": glossary_page, "maze": maze_page, "wordsearch": wordsearch_page,
    "hidden": hidden_page, "dots": dots_page, "coloring": coloring_page,
    "coloring_back": coloring_back, "seder_chart": seder_chart, "seder_order": seder_order,
    "plagues_list": plagues_list,
    "count_frogs": lambda ctx, p: count_page(ctx, p, "count_frogs", "frog", "count_frogs"),
    "count_hail": count_hail, "count_drops": count_drops, "match_names": match_names,
    "match_hebrew": match_hebrew, "draw_plate": draw_plate, "draw_table": draw_table,
    "story_read": story_read, "story_order": story_order,
    "count_hamantaschen": lambda ctx, p: count_page(ctx, p, "count_hamantaschen", "hamantasch",
                                                    "count_hamantaschen"),
    "count_groggers": lambda ctx, p: count_page(ctx, p, "count_groggers", "grogger",
                                                "count_groggers"),
    "match_baskets": match_baskets, "match_mitzvot": match_mitzvot,
    "design_mask": design_mask, "design_costume": design_costume,
    "answers_maze": answers_maze, "answers_wordsearch": answers_wordsearch,
    "answers_hidden": answers_hidden, "answers_dots": answers_dots,
    "answers_misc": answers_misc, "certificate": certificate,
}


def render(path, book, content, pages, font_paths, author, approved, only=None):
    """Write the interior PDF. Returns the Context (it lists the Hebrew drawn)."""
    c = rl_canvas.Canvas(path, pagesize=(PAGE_W, PAGE_H), invariant=1, pageCompression=1,
                         initialFontName=REGULAR)
    c.setTitle(book["title"])
    c.setAuthor(author)
    c.setSubject(book["subtitle"])
    c.setCreator("activity-books")
    ctx = Context(c, book, content, pages, font_paths, author, approved)
    for page in pages:
        if only is not None and page["number"] not in only:
            continue
        c.saveState()
        c.translate(safe_x0(page["number"]), BOTTOM)
        RENDER[page["kind"]](ctx, page)
        c.restoreState()
        if page["number"] > 1:
            text(c, str(page["number"]), safe_x0(page["number"]) + SAFE_W / 2, NUMBER_BASELINE,
                 SMALL_SIZE, REGULAR, "center")
        if not approved:
            text(c, PROOF_LINE, PAGE_W / 2, PAGE_H - PROOF_DROP, 11, BOLD, "center")
        c.showPage()
    c.save()
    return ctx
