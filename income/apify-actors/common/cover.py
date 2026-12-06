"""KDP cover numbers and cover templates (a guide layer, never artwork).

numbers() gives every size and money figure for one book. geometry() places
every guide of the full-wrap cover in inches from the bottom-left corner of the
file. guide_ops() turns that into a short list of drawing operations, which
write_pdf() and write_png() render the same way, so the PDF and the PNG cannot
drift apart. The template holds guide lines, tints and fixed guide labels only:
no title, no text from the user.
"""
import os

from puzzlebooks import kdp, layout, pdf_cover

from . import kdp_rules as rules

INCH = 72.0
KDP_TEXT_SAFE_IN = 0.125        # G201953020: text at least 0.125 in inside the trim lines
SPINE_CLEAR_IN = kdp.SPINE_TEXT_CLEARANCE_IN
FONT = "Sans"

# r, g, b, alpha. Tints are see-through so the template can sit over artwork.
COLOURS = {
    "bleed": (0.93, 0.27, 0.27, 0.30),
    "spine": (0.20, 0.45, 0.90, 0.16),
    "hinge": (0.40, 0.40, 0.40, 0.20),
    "barcode": (1.00, 0.78, 0.00, 0.50),
    "trim": (0.00, 0.40, 0.75, 1.0),
    "safe": (0.05, 0.55, 0.20, 1.0),
    "spinebox": (0.60, 0.15, 0.70, 1.0),
    "barcodeline": (0.75, 0.48, 0.00, 1.0),
    "label": (0.30, 0.30, 0.30, 1.0),
    "faint": (0.50, 0.50, 0.50, 1.0),
    "warn": (0.70, 0.10, 0.10, 1.0),
}
TEMPLATE_NOTE = ("TEMPLATE: guide layer only. Hide or delete it before you export the cover "
                 "for upload.")


def fonts_dir():
    """The vendored fonts folder beside this package (an Actor image), else None,
    which makes puzzlebooks.layout look in the system font folders."""
    here = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts")
    return here if os.path.isdir(here) else None


# ------------------------------------------------------------------ numbers


def _money(value, currency):
    return int(round(value)) if currency == "JPY" else round(value, 4)


def market_rows(binding, width_in, height_in, pages, paper, codes):
    """Printing cost and lowest list price in each marketplace, black ink only."""
    rows = []
    for code in codes:
        site, currency, _ = kdp.market(code)
        row = {"marketplace": code, "site": site, "currency": currency,
               "printingCost": None, "minListPrice": None, "note": None}
        if paper not in rules.BLACK_INK_PAPERS:
            row["note"] = "colour printing costs are not covered"
        elif code not in kdp.MARKETS[binding]:
            row["note"] = "KDP sells no %s through %s" % (binding, site)
        else:
            row["printingCost"] = _money(
                kdp.printing_cost(pages, width_in, height_in, binding, code), currency)
            row["minListPrice"] = _money(
                kdp.min_list_price(pages, width_in, height_in, binding, code), currency)
        rows.append(row)
    return rows


def numbers(binding, width_in, height_in, pages, paper, dpi=300, marketplaces=("US",),
            list_price_usd=None):
    """Every number for one book whose page count is already valid and even. Returns a
    dict whose keys are the dataset fields of the cover Actor."""
    notes = []
    spine = rules.spine_width(binding, pages, paper)
    row = {"binding": binding, "trim": rules.trim_name(width_in, height_in), "paper": paper,
           "pagesUsed": pages, "spineWidthIn": round(spine, 6),
           "spineWidthMm": round(spine * 25.4, 3)}
    if binding == rules.HARDCOVER:
        g = kdp.hc_cover_geometry(width_in, height_in, pages, paper)
        width, height = g["width"], g["height"]
        row.update({"bleedIn": None, "spineTextAllowed": True,
                    "boardWidthIn": round(g["board_w"], 4), "boardHeightIn": round(g["board_h"], 4),
                    "wrapIn": round(g["wrap"], 4), "hingeIn": round(g["hinge"], 4)})
        notes.append("hardcover: the file has a %.3f in wrap round the boards instead of bleed"
                     % g["wrap"])
    else:
        width, height = rules.paperback_cover_size(width_in, height_in, pages, paper)
        allowed = kdp.spine_text_allowed(pages)
        row.update({"bleedIn": kdp.BLEED_IN, "spineTextAllowed": allowed})
        if not allowed:
            notes.append("no spine text under %d pages" % kdp.SPINE_TEXT_MIN_PAGES)
    row.update({
        "coverWidthIn": round(width, 6), "coverHeightIn": round(height, 6),
        "coverWidthPx": px(width, dpi), "coverHeightPx": px(height, dpi), "pngDpi": dpi,
        "insideMarginMinIn": rules.inside_margin(pages),
        "outsideMarginMinIn": rules.OUTSIDE_MARGIN_IN,
        "outsideMarginMinWithBleedIn": rules.OUTSIDE_MARGIN_BLEED_IN,
        "interiorPageWithBleedIn": [round(width_in + rules.INTERIOR_BLEED_IN[0], 4),
                                    round(height_in + rules.INTERIOR_BLEED_IN[1], 4)],
        "printingCostUsd": None, "minListPriceUsd": None,
        "listPriceUsd": list_price_usd, "royaltyUsd": None,
    })
    if paper in rules.BLACK_INK_PAPERS:
        row["printingCostUsd"] = round(kdp.printing_cost(pages, width_in, height_in, binding), 4)
        row["minListPriceUsd"] = kdp.min_list_price(pages, width_in, height_in, binding)
    else:
        notes.append("printing cost, lowest list price and royalty cover black ink only")
    if list_price_usd is not None and row["printingCostUsd"] is not None:
        if list_price_usd < row["minListPriceUsd"]:
            notes.append("list price %.2f USD is below KDP's lowest %.2f USD" % (
                list_price_usd, row["minListPriceUsd"]))
        elif list_price_usd > kdp.MAX_LIST_PRICE["USD"]:
            notes.append("list price %.2f USD is above KDP's highest %d USD" % (
                list_price_usd, kdp.MAX_LIST_PRICE["USD"]))
        else:
            try:
                priced = kdp.price_row(list_price_usd, pages, width_in, height_in, binding, "US")
                row["royaltyUsd"] = priced["royalty"]
                row["royaltyRate"] = priced["royalty_rate"]
            except ValueError as error:
                notes.append(str(error))
    row["marketplaces"] = market_rows(binding, width_in, height_in, pages, paper, marketplaces)
    row["notes"] = notes
    row["rulesReadOn"] = rules.RULES_READ_ON
    return row


def px(inches, dpi):
    """Pixels for a length in inches at `dpi`, halves rounded up."""
    return int(inches * dpi + 0.5)


# ------------------------------------------------------------------ geometry


def geometry(binding, width_in, height_in, pages, paper):
    """Every guide of the cover file in inches, origin at the bottom-left corner."""
    if binding == rules.HARDCOVER:
        return _hc_geometry(width_in, height_in, pages, paper)
    width, height = rules.paperback_cover_size(width_in, height_in, pages, paper)
    b = kdp.BLEED_IN
    spine = rules.spine_width(binding, pages, paper)
    back = (b, b, b + width_in, b + height_in)
    spine_box = (back[2], b, back[2] + spine, b + height_in)
    front = (spine_box[2], b, width - b, b + height_in)
    s = KDP_TEXT_SAFE_IN
    zw, zh = pdf_cover.BARCODE_ZONE_IN
    off = pdf_cover.BARCODE_OFFSET_IN
    # KDP prints the barcode at the lower right of the back cover, beside the spine
    barcode = (spine_box[0] - off - zw, b + off, spine_box[0] - off, b + off + zh)
    text_box = None
    if kdp.spine_text_allowed(pages):
        text_box = (spine_box[0] + SPINE_CLEAR_IN, b + s, spine_box[2] - SPINE_CLEAR_IN,
                    b + height_in - s)
    return {
        "binding": binding, "trim": (width_in, height_in), "pages": pages, "paper": paper,
        "width": width, "height": height, "edge": b, "edge_name": "bleed",
        "content": (b, b, width - b, height - b),  # the part that stays after trimming
        "back": back, "spine": spine_box, "front": front, "spine_width": spine,
        "back_safe": (back[0] + s, back[1] + s, back[2] - s, back[3] - s),
        "front_safe": (front[0] + s, front[1] + s, front[2] - s, front[3] - s),
        "spine_text_box": text_box, "hinges": [],
        "barcode": barcode,
    }


def _hc_geometry(width_in, height_in, pages, paper):
    g = kdp.hc_cover_geometry(width_in, height_in, pages, paper)
    y0, y1 = g["board_y0"], g["board_y1"]
    zone = g["barcode_zones"][0]
    return {
        "binding": rules.HARDCOVER, "trim": (width_in, height_in), "pages": pages,
        "paper": paper, "width": g["width"], "height": g["height"], "edge": g["wrap"],
        "edge_name": "wrap", "content": (g["back_x0"], y0, g["front_x1"], y1),
        "back": (g["back_x0"], y0, g["back_x1"], y1),
        "spine": (g["spine_x0"], y0, g["spine_x1"], y1),
        "front": (g["front_x0"], y0, g["front_x1"], y1), "spine_width": g["spine"],
        "back_safe": g["back_safe"], "front_safe": g["front_safe"],
        "spine_text_box": g["spine_text_box"],
        "hinges": [(g["spine_x0"] - g["hinge"], y0, g["spine_x0"], y1),
                   (g["spine_x1"], y0, g["spine_x1"] + g["hinge"], y1)],
        # beside the hinge, where KDP prints it; puzzlebooks' zone starts at the file's
        # edge, the template shows only the part on the board (the wrap folds away)
        "barcode": (zone[0], max(zone[1], y0), zone[2], zone[3]),
        "board": (g["board_w"], g["board_h"]), "hinge": g["hinge"],
    }


# ------------------------------------------------------------------ drawing operations


def _ring(outer, inner):
    """Four rectangles that cover `outer` minus `inner`."""
    ox0, oy0, ox1, oy1 = outer
    ix0, iy0, ix1, iy1 = inner
    return [(ox0, oy0, ox1, iy0), (ox0, iy1, ox1, oy1), (ox0, iy0, ix0, iy1), (ix1, iy0, ox1, iy1)]


def describe(g):
    w, h = g["trim"]
    kind = "hardcover (case laminate)" if g["binding"] == rules.HARDCOVER else "paperback"
    return ("KDP %s %s in, %d pages, %s paper. Full cover %.3f x %.3f in, spine %.3f in. "
            "Rules read %s." % (kind, rules.trim_name(w, h), g["pages"], g["paper"],
                                g["width"], g["height"], g["spine_width"], rules.RULES_READ_ON))


def guide_ops(g):
    """The template as drawing operations, in inches:
    ("fill", rect, colour) / ("box", rect, colour, width_pt, dash) /
    ("line", (x0, y0, x1, y1), colour, width_pt, dash) /
    ("text", x, y, text, size_pt, colour, align, angle)."""
    ops = []
    W, H, e = g["width"], g["height"], g["edge"]
    content = g["content"]
    for rect in _ring((0, 0, W, H), content):
        ops.append(("fill", rect, "bleed"))
    ops.append(("fill", g["spine"], "spine"))
    for rect in g["hinges"]:
        ops.append(("fill", rect, "hinge"))
    ops.append(("fill", g["barcode"], "barcode"))
    ops.append(("box", g["barcode"], "barcodeline", 0.75, None))
    # trim lines (board edges on a hardcover) and the spine folds
    ops.append(("box", content, "trim", 0.75, None))
    for x in (g["spine"][0], g["spine"][2]):
        ops.append(("line", (x, 0, x, H), "trim", 0.6, None))
    for rect in g["hinges"]:
        x = rect[0] if rect[2] == g["spine"][0] else rect[2]
        ops.append(("line", (x, content[1], x, content[3]), "faint", 0.5, (2, 2)))
    for key in ("back_safe", "front_safe"):
        ops.append(("box", g[key], "safe", 0.6, (4, 2)))
    if g["spine_text_box"]:
        ops.append(("box", g["spine_text_box"], "spinebox", 0.5, (2, 1.5)))
    ops.extend(_labels(g))
    return ops


def _labels(g):
    ops = []
    W, H, e = g["width"], g["height"], g["edge"]
    hard = g["binding"] == rules.HARDCOVER
    # information in the bleed or wrap: it is cut off or folded away
    band = 5.0 if e < 0.3 else 7.0
    top = H - e / 2.0 - band * 0.35 / INCH
    ops.append(("text", 0.25, top, TEMPLATE_NOTE, band, "warn", "left", 0))
    ops.append(("text", W - 0.25, top, describe(g), band, "label", "right", 0))
    bottom = e / 2.0 - band * 0.35 / INCH
    if hard:
        edge_text = ("wrap %.3f in: art runs to the edge of the file and folds round the boards"
                     % e)
    else:
        edge_text = "bleed %.3f in: run background art to the edge of the file; it is cut off" % e
    ops.append(("text", W / 2.0, bottom, edge_text, band, "label", "center", 0))
    w, h = g["trim"]
    for key, title in (("back", "BACK COVER"), ("front", "FRONT COVER")):
        x0, y0, x1, y1 = g[key]
        cx = (x0 + x1) / 2.0
        y = y1 - 0.30 * (y1 - y0)
        ops.append(("text", cx, y, title, 14, "faint", "center", 0))
        sub = "board %.3f x %.3f in" % g["board"] if hard else "trim %g x %g in" % (w, h)
        ops.append(("text", cx, y - 0.22, sub, 8, "faint", "center", 0))
        if key == "back":
            ops.extend(_legend(g, cx, y - 0.55))
    sx0, sy0, sx1, sy1 = g["spine"]
    spine = sx1 - sx0
    if spine >= 0.18:
        size = min(9.0, spine * INCH * 0.45)
        ops.append(("text", (sx0 + sx1) / 2.0 + size * 0.35 / INCH, (sy0 + sy1) / 2.0,
                    "SPINE %.3f in" % spine, size, "faint", "center", 90))
    if not g["spine_text_box"]:
        x0, y0, x1, y1 = g["back"]
        ops.append(("text", (x0 + x1) / 2.0, y1 - 0.30 * (y1 - y0) + 0.30,
                    "No spine text: KDP needs at least %d pages" % kdp.SPINE_TEXT_MIN_PAGES,
                    8, "warn", "center", 0))
    zone = g["barcode"]
    ops.append(("text", (zone[0] + zone[2]) / 2.0, (zone[1] + zone[3]) / 2.0,
                "keep clear (barcode)", 7, "barcodeline", "center", 0))
    for rect in g["hinges"]:
        ops.append(("text", (rect[0] + rect[2]) / 2.0 + 2.0 / INCH, (rect[1] + rect[3]) / 2.0,
                    "hinge", 6, "faint", "center", 90))
    return ops


LEGEND = (("bleed", "wrap or bleed: cut off or folded away"), ("trim", "trim line, spine folds"),
          ("safe", "text safe area"), ("spinebox", "spine text area"),
          ("barcode", "barcode area: keep clear"))


def _legend(g, cx, y):
    ops = []
    size, step, swatch = 7.0, 0.16, 0.18
    width = 2.1
    x = cx - width / 2.0
    for colour, text in LEGEND:
        if colour == "spinebox" and not g["spine_text_box"]:
            continue
        if colour in ("bleed", "barcode"):
            ops.append(("fill", (x, y - 0.03, x + swatch, y + 0.08), colour))
        else:
            ops.append(("line", (x, y + 0.025, x + swatch, y + 0.025), colour, 1.2,
                        None if colour == "trim" else (2, 1.5)))
        ops.append(("text", x + swatch + 0.08, y, text, size, "label", "left", 0))
        y -= step
    return ops


def text_ops(ops):
    return [op for op in ops if op[0] == "text"]


# ------------------------------------------------------------------ renderers


def write_pdf(ops, g, path, title="Cover template", font_dir=None):
    """The template as a one-page PDF exactly the size of the cover file."""
    layout.register_fonts(font_dir)
    c = layout.new_canvas(path, g["width"] * INCH, g["height"] * INCH)
    c.setTitle(title)
    c.setCreator("kdp-cover-template")
    for op in ops:
        kind = op[0]
        if kind == "fill":
            r, gr, b, a = COLOURS[op[2]]
            c.setFillColorRGB(r, gr, b, alpha=a)
            x0, y0, x1, y1 = op[1]
            c.rect(x0 * INCH, y0 * INCH, (x1 - x0) * INCH, (y1 - y0) * INCH, stroke=0, fill=1)
        elif kind in ("box", "line"):
            r, gr, b, a = COLOURS[op[2]]
            c.setStrokeColorRGB(r, gr, b, alpha=a)
            c.setLineWidth(op[3])
            c.setDash(list(op[4]) if op[4] else [])
            x0, y0, x1, y1 = (v * INCH for v in op[1])
            if kind == "box":
                c.rect(x0, y0, x1 - x0, y1 - y0, stroke=1, fill=0)
            else:
                c.line(x0, y0, x1, y1)
            c.setDash([])
        elif kind == "text":
            _, x, y, text, size, colour, align, angle = op
            r, gr, b, a = COLOURS[colour]
            c.setFillColorRGB(r, gr, b, alpha=a)
            c.setFont(FONT, size)
            c.saveState()
            c.translate(x * INCH, y * INCH)
            c.rotate(angle)
            width = layout.text_width(text, FONT, size)
            start = {"left": 0.0, "center": -width / 2.0, "right": -width}[align]
            c.drawString(start, 0, layout.typeset(text))
            c.restoreState()
    c.showPage()
    c.save()


def write_png(ops, g, path, dpi=300, font_dir=None):
    """The same template as a transparent PNG at `dpi`."""
    from PIL import Image, ImageDraw, ImageFont

    width, height = px(g["width"], dpi), px(g["height"], dpi)
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    font_path = layout.find_fonts(font_dir)[FONT]
    fonts = {}

    def X(x):
        return x * dpi

    def Y(y):
        return (g["height"] - y) * dpi

    def rgba(colour):
        r, gr, b, a = COLOURS[colour]
        return (int(r * 255 + 0.5), int(gr * 255 + 0.5), int(b * 255 + 0.5), int(a * 255 + 0.5))

    def stroke(x0, y0, x1, y1, colour, width_pt, dash):
        w = max(1, int(round(width_pt / INCH * dpi)))
        if not dash:
            draw.line([(X(x0), Y(y0)), (X(x1), Y(y1))], fill=rgba(colour), width=w)
            return
        on, off = (d / INCH for d in dash)
        length = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
        if not length:
            return
        ux, uy = (x1 - x0) / length, (y1 - y0) / length
        t = 0.0
        while t < length:
            t1 = min(length, t + on)
            draw.line([(X(x0 + ux * t), Y(y0 + uy * t)), (X(x0 + ux * t1), Y(y0 + uy * t1))],
                      fill=rgba(colour), width=w)
            t = t1 + off

    for op in ops:
        kind = op[0]
        if kind == "fill":
            x0, y0, x1, y1 = op[1]
            draw.rectangle([X(x0), Y(y1), X(x1) - 1, Y(y0) - 1], fill=rgba(op[2]))
        elif kind == "box":
            x0, y0, x1, y1 = op[1]
            for seg in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
                stroke(*seg, op[2], op[3], op[4])
        elif kind == "line":
            stroke(*op[1], op[2], op[3], op[4])
        elif kind == "text":
            _, x, y, text, size, colour, align, angle = op
            size_px = max(6, int(round(size / INCH * dpi)))
            font = fonts.setdefault(size_px, ImageFont.truetype(font_path, size_px))
            text = layout.typeset(text)
            anchor = {"left": "ls", "center": "ms", "right": "rs"}[align]
            if angle == 0:
                draw.text((X(x), Y(y)), text, font=font, fill=rgba(colour), anchor=anchor)
            else:
                left, top, right, bottom = font.getbbox(text, anchor="ls")
                tile = Image.new("RGBA", (right - left + 4, bottom - top + 4), (0, 0, 0, 0))
                ImageDraw.Draw(tile).text((2 - left, 2 - top), text, font=font,
                                          fill=rgba(colour), anchor="ls")
                tile = tile.rotate(angle, expand=True)
                # turned a quarter left, the tile's top row becomes its left column, so
                # the baseline (2 - top px below the tile's top) is 2 - top px from its
                # left edge; put that column on X(x), as the PDF puts the baseline on x
                cx = X(x) + top - 2
                image.alpha_composite(tile, (int(cx), int(Y(y) - tile.size[1] / 2.0)))
                draw = ImageDraw.Draw(image)
    image.save(path, "PNG", dpi=(dpi, dpi), optimize=False, compress_level=6)


def build_template(binding, width_in, height_in, pages, paper, pdf_path=None, png_path=None,
                   dpi=300, font_dir=None):
    """Write the template PDF and/or PNG. Returns (geometry, ops)."""
    g = geometry(binding, width_in, height_in, pages, paper)
    ops = guide_ops(g)
    font_dir = font_dir or fonts_dir()
    if pdf_path:
        write_pdf(ops, g, pdf_path, "KDP cover template " + rules.trim_name(width_in, height_in),
                  font_dir)
    if png_path:
        write_png(ops, g, png_path, dpi, font_dir)
    return g, ops
