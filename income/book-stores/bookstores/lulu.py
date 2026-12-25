"""Lulu Bookstore paperbacks: interior and cover files at Lulu's sizes, and the listing.

Bookstore only: no ISBN, no retail distribution, no proof copy. Rules read from
Lulu's Book Creation Guide and help pages on 2026-12-06 (sources in the README):
- interior page = trim (no bleed); safety margin 0.5 in; inside margin at least
  0.5 in + 0.2 in gutter (recommended total 0.625 in for 61-150 pages, 1 in for
  151-400); fonts embedded.
- cover: one page, back + spine + front, 0.125 in bleed; spine = pages / 444 + 0.06 in;
  text inside the 0.5 in safety margin; spine text at least 0.125 in from each spine
  edge and none at 80 pages or fewer; the barcode area is optional off retail.
"""
import math
import os
import re
import shutil

from . import money

INCH = 72.0
# pdfplumber boxes a character from its font size, not its ink: a 30 pt title set at the
# generator's 0.50 in top margin has a box reaching 0.45 in. 0.55 in keeps every box below
# Lulu's 0.50 in safety line.
TOP_IN = 0.55
COVER_SAFETY_IN = 0.5
SPINE_CLEARANCE_IN = 0.125
SPINE_PAD_IN = 0.005  # rendered ink spreads about a pixel past the outline at print resolution
SPINE_TEXT_MIN_PAGES = 81
SPINE_MAX_PT = 12.0
SPINE_MIN_PT = 6.5
SPINE_END_IN = 0.6       # spine text starts this far from the top and bottom trim
AUTHOR_SCALE = 0.78      # the author on the spine is set smaller, as on the KDP cover


class LuluError(Exception):
    pass


# ------------------------------------------------------------------ interior


def build_interior(mods, pb, folder, gutters, font_dir=None):
    """The Lulu interior: the first inside margin in `gutters` that the generator lays
    out with the paperback's page count and every reader text at 16 pt or more.
    If that margin is the KDP paperback's own, its interior is copied byte for byte."""
    path = os.path.join(folder, "interior.pdf")
    kdp_gutter = pb["info"]["interior"]["gutter_in"]
    pages = pb["info"]["interior"]["pages"]
    tried = []
    for gutter in gutters:
        if abs(gutter - kdp_gutter) < 1e-9:
            shutil.copyfile(pb["interior"], path)
            tried.append({"gutter_in": gutter, "result": "the KDP interior, copied byte for byte"})
            return path, dict(pb["info"]["interior"], copied_from_kdp=True), tried
        scratch = path + ".try"
        try:
            summary = mods_render(mods, pb, scratch, gutter, font_dir)
        except Exception as error:  # the generator refuses a layout that does not fit
            tried.append({"gutter_in": gutter, "result": "refused: %s" % error})
            continue
        if summary["pages"] != pages:
            tried.append({"gutter_in": gutter, "result": "%d pages, not %d" % (summary["pages"], pages)})
        elif summary.get("min_reader_text_pt", 16) < 16:
            tried.append({"gutter_in": gutter, "result": "smallest reader text %s pt, below 16" %
                          summary.get("min_reader_text_pt")})
        else:
            os.replace(scratch, path)
            tried.append({"gutter_in": gutter, "result": "kept"})
            return path, dict(summary, copied_from_kdp=False), tried
        if os.path.exists(scratch):
            os.remove(scratch)
    raise LuluError("%s: no inside margin in %s gives a clean layout: %s" % (
        pb["slug"], gutters, tried))


def mods_render(mods, pb, path, gutter, font_dir):
    from . import pkg
    return pkg.render_interior(mods, pb, path, gutter_in=gutter, font_dir=font_dir, top_in=TOP_IN)


# ------------------------------------------------------------------ cover geometry


def geometry(trim_in, pages):
    """Cover geometry in points. Panels are the back and front trims; the safe areas
    keep COVER_SAFETY_IN inside every edge of each panel, the spine fold included."""
    tw, th = trim_in
    w_in, h_in = money.lulu_cover_in(tw, th, pages)
    bleed = float(money.LULU_BLEED_IN) * INCH
    spine = float(money.lulu_spine_in(pages)) * INCH
    trim_w, trim_h = tw * INCH, th * INCH
    back_x, spine_x = bleed, bleed + trim_w
    front_x = spine_x + spine
    s = COVER_SAFETY_IN * INCH
    return {
        "width": float(w_in) * INCH, "height": float(h_in) * INCH, "bleed": bleed,
        "spine": spine, "trim_w": trim_w, "trim_h": trim_h,
        "back_x": back_x, "spine_x": spine_x, "front_x": front_x, "y": bleed,
        "back_safe": (back_x + s, bleed + s, back_x + trim_w - s, bleed + trim_h - s),
        "front_safe": (front_x + s, bleed + s, front_x + trim_w - s, bleed + trim_h - s),
        "barcode_zones": [],  # bookstore only: no barcode (Lulu guide: optional off retail)
    }


# ------------------------------------------------------------------ spine text


def glyph_extent(font_path, text):
    """Lowest and highest ink of `text` in em units, from the glyph outlines."""
    from fontTools.ttLib import TTFont

    font = TTFont(font_path, lazy=True)
    upm = font["head"].unitsPerEm
    cmap = font.getBestCmap()
    glyf = font["glyf"]
    low, high = 0.0, 0.0
    for ch in text:
        if ch.isspace():
            continue
        name = cmap.get(ord(ch))
        if name is None:
            raise LuluError("the font has no glyph for %r" % ch)
        glyph = glyf[name]
        if getattr(glyph, "numberOfContours", 0) == 0:
            continue
        glyph.recalcBounds(glyf)
        low, high = min(low, glyph.yMin / upm), max(high, glyph.yMax / upm)
    return low, high


def spine_plan(spine_pt, title_ext, author_ext, max_pt=SPINE_MAX_PT):
    """Size and baseline shifts for spine text whose ink keeps SPINE_CLEARANCE_IN from
    both spine edges. `*_ext` are (low, high) ink extents in em; the author, set at
    AUTHOR_SCALE, sits at the other end of the spine, so each string is centred across
    the spine on its own ink. Returns None when the text would be below SPINE_MIN_PT."""
    room = spine_pt - 2 * (SPINE_CLEARANCE_IN + SPINE_PAD_IN) * INCH
    need = [title_ext[1] - title_ext[0], (author_ext[1] - author_ext[0]) * AUTHOR_SCALE]
    size = min(max_pt, math.floor(room / max(need) * 4) / 4.0)
    if size < SPINE_MIN_PT:
        return None
    ink = max(need) * size
    return {"size": size,
            "title_shift": -(title_ext[0] + title_ext[1]) / 2.0 * size,
            "author_shift": -(author_ext[0] + author_ext[1]) / 2.0 * size * AUTHOR_SCALE,
            "ink_pt": ink, "clearance_in": round((spine_pt - ink) / 2.0 / INCH, 4)}


def draw_spine(c, g, pages, title, author, colour, accent, fonts, mods):
    layout = mods["layout"]
    if pages < SPINE_TEXT_MIN_PAGES:
        return None
    title = layout.typeset(title)
    plan = spine_plan(g["spine"], glyph_extent(fonts["Serif-Bold"], title),
                      glyph_extent(fonts["Sans-Bold"], author) if author else (0.0, 0.0))
    if plan is None:
        return None
    size = plan["size"]
    top = g["y"] + g["trim_h"] - SPINE_END_IN * INCH
    foot = g["y"] + SPINE_END_IN * INCH
    used = layout.text_width(title, "Serif-Bold", size)
    if author:
        used += layout.text_width(author, "Sans-Bold", size * AUTHOR_SCALE)
    if used + 0.5 * INCH > top - foot:
        raise LuluError("spine text is longer than the spine")
    cx = g["spine_x"] + g["spine"] / 2.0
    c.saveState()
    c.translate(cx, 0)
    c.rotate(-90)  # x now runs down the spine, y across it
    c.setFillColor(colour)
    c.setFont("Serif-Bold", size)
    c.drawString(-top, plan["title_shift"], title)
    if author:
        c.setFillColor(accent)
        c.setFont("Sans-Bold", size * AUTHOR_SCALE)
        c.drawRightString(-foot, plan["author_shift"], author)
    c.restoreState()
    return {"font_size": size, "ink_clearance_in": plan["clearance_in"],
            "rule_in": SPINE_CLEARANCE_IN}


# ------------------------------------------------------------------ cover


def cover_view(book):
    """The book with "6 x 9" and the like kept on one line on the back cover (non-breaking
    spaces, as the generator's hardcover does). The words are not changed."""
    nbsp = "\u00a0"
    paragraphs = [re.sub(r"(\d) x (\d)", r"\1%sx%s\2" % (nbsp, nbsp), p)
                  for p in book["back_cover"]["paragraphs"]]
    return dict(book, back_cover=dict(book["back_cover"], paragraphs=paragraphs))


def build_cover(mods, pb, pages, path, font_dir=None):
    """Write the Lulu cover of a paperback: the KDP cover's own drawings (the
    generator's functions), laid on Lulu's spine width and safety margins."""
    cover_mod, layout = mods["pdf_cover"], mods["layout"]
    book, data, author = cover_view(pb["book"]), pb["data"], pb["info"]["author"]
    layout.register_fonts(font_dir)
    fonts = layout.find_fonts(font_dir)
    g = geometry(book["trim_in"], pages)
    pal = cover_mod.PALETTES[book["cover"]]
    c = layout.new_canvas(path, g["width"], g["height"])
    c.setTitle(book["title"] + " (cover)")
    c.setAuthor(author)
    c.setCreator("puzzlebooks")
    c.setFillColor(pal["ground"])
    c.rect(0, 0, g["width"], g["height"], stroke=0, fill=1)
    # design panels: the safe area grown by the generator's own text inset, so a
    # layout that keeps that inset keeps Lulu's 0.5 in from every panel edge
    back = cover_mod.design_panel(c, g["back_safe"], "back cover")
    front = cover_mod.design_panel(c, g["front_safe"], "front cover")
    values = {"puzzles": len(data["puzzles"]), "pages": pages}
    totals = data.get("totals", {})
    values.update({"names": "{:,}".format(totals.get("names_to_find", 0)),
                   "birds": totals.get("different_birds", "")})
    kind = book["cover"]
    scale = 1.0
    if kind in ("ladder", "birds"):
        draw_back = cover_mod.ladder_back if kind == "ladder" else cover_mod.birds_back
        scale = cover_mod.back_scale(draw_back, g, book, data, pal, values)
        if kind == "ladder":
            step = g["trim_w"] / 9.0  # half a step off, as on the KDP cover
            cover_mod.lattice(c, g["front_x"], 0, g["width"], g["height"],
                              g["front_x"] + step / 2.0, g["y"] - step / 2.0, step, pal["ground2"])
            cover_mod.ladder_front(front, book, author, pal)
        else:
            cover_mod.birds_front(front, book, data, author, pal)
        draw_back(back, book, data, pal, values, s=scale)
        title = book["title"]
    elif kind in cover_mod.BOOK2_COVERS:
        cover_mod.BOOK2_COVERS[kind](c, g, front, back, book, data, author, pal, values)
        title = book.get("cover_title", book["title"])
    else:
        raise LuluError("unknown cover kind %r" % kind)
    spine = draw_spine(c, g, pages, title, author, pal["paper"], pal["accent"], fonts, mods)
    front.check_rect(g["front_safe"])
    back.check_rect(g["back_safe"], g["barcode_zones"])
    c.showPage()
    c.save()
    return {
        "width_in": round(g["width"] / INCH, 4), "height_in": round(g["height"] / INCH, 4),
        "width_pt": round(g["width"], 2), "height_pt": round(g["height"], 2),
        "spine_in": round(g["spine"] / INCH, 4), "bleed_in": float(money.LULU_BLEED_IN),
        "back_scale": scale, "spine_text": spine,
        "front_safe_pt": [round(v, 2) for v in g["front_safe"]],
        "back_safe_pt": [round(v, 2) for v in g["back_safe"]],
        "text_safety_in": COVER_SAFETY_IN, "barcode": "none (bookstore only)",
    }

