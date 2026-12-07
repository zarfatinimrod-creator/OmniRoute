"""Write the six font files (3 styles x OTF/TTF) from the glyph layouts (spec 4.4-4.5)."""
import math
import os

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.ttGlyphPen import TTGlyphPen

from . import params as P
from .layout import layout_all

LICENSE_SHORT = ("Personal and classroom use. Worksheets, printables and books made with these "
                 "fonts may be sold. No resale or sharing of the font files. Full text: "
                 "LICENSE.txt in the download.")
COPYRIGHT = "Copyright 2026 the font authors"
DESCRIPTION = "Hebrew print letters drawn as dotted pen paths for tracing practice."


def glyph_name(ch):
    return "uni%04X" % ord(ch)


def draw_circle(pen, cx, cy, r):
    """Counter-clockwise circle of 4 cubic segments."""
    k = int(round(r * P.KAPPA))
    pen.moveTo((cx + r, cy))
    pen.curveTo((cx + r, cy + k), (cx + k, cy + r), (cx, cy + r))
    pen.curveTo((cx - k, cy + r), (cx - r, cy + k), (cx - r, cy))
    pen.curveTo((cx - r, cy - k), (cx - k, cy - r), (cx, cy - r))
    pen.curveTo((cx + k, cy - r), (cx + r, cy - k), (cx + r, cy))
    pen.closePath()


def draw_poly(pen, pts):
    pen.moveTo(pts[0])
    for p in pts[1:]:
        pen.lineTo(p)
    pen.closePath()


def draw_glyph(g, pen):
    """Draw a layout into a pen with counter-clockwise outer contours (CFF direction)."""
    for cx, cy, r, _ in g.circles:
        draw_circle(pen, cx, cy, r)
    for ext, holes in g.polys:
        draw_poly(pen, ext)
        for h in holes:
            draw_poly(pen, h)


def draw_notdef(pen):
    draw_poly(pen, [(50, 0), (450, 0), (450, 700), (50, 700)])
    draw_poly(pen, [(100, 50), (100, 650), (400, 650), (400, 50)])


NOTDEF_ADVANCE = 500


def family_metrics(layouts_by_style):
    ymax = max(g.bounds()[3] for L in layouts_by_style.values() for g in L.values())
    ymin = min(g.bounds()[1] for L in layouts_by_style.values() for g in L.values())
    ymax = max(ymax, 700)  # the .notdef box
    return int(math.ceil(ymax + P.LINE_PAD)), int(math.floor(ymin - P.LINE_PAD))


def name_strings(style):
    sub = P.STYLE_NAMES[style]
    full = "%s %s" % (P.FAMILY, sub)
    ps = "%s-%s" % (P.PS_FAMILY, style)
    return {
        "copyright": COPYRIGHT,
        "familyName": full,
        "styleName": "Regular",
        "uniqueFontIdentifier": "%s;NONE;%s" % (P.VERSION, ps),
        "fullName": full,
        "version": "Version %s" % P.VERSION,
        "psName": ps,
        "manufacturer": "The font authors",
        "designer": "The font authors",
        "description": DESCRIPTION,
        "licenseDescription": LICENSE_SHORT,
        "typographicFamily": P.FAMILY,
        "typographicSubfamily": sub,
    }


def epoch():
    return int(os.environ.get("SOURCE_DATE_EPOCH", P.DEFAULT_EPOCH))


def _mac_epoch_seconds(unix):
    from fontTools.misc.timeTools import epoch_diff
    return unix - epoch_diff


def build_font(style, layout, ascender, descender, ttf):
    chars = sorted(layout)
    order = [".notdef", "space"] + [glyph_name(c) for c in chars]
    fb = FontBuilder(P.UPM, isTTF=ttf)
    fb.font.recalcTimestamp = False
    fb.setupGlyphOrder(order)
    cmap = {0x20: "space"}
    cmap.update({ord(c): glyph_name(c) for c in chars})
    fb.setupCharacterMap(cmap)
    metrics = {".notdef": (NOTDEF_ADVANCE, 50), "space": (P.SPACE_ADVANCE, 0)}
    drawers = {".notdef": draw_notdef, "space": None}
    for c in chars:
        g = layout[c]
        drawers[glyph_name(c)] = (lambda pen, g=g: draw_glyph(g, pen))
    if ttf:
        glyphs = {}
        for name in order:
            tpen = TTGlyphPen(None)
            if drawers[name]:
                drawers[name](Cu2QuPen(ReverseContourPen(tpen), P.CU2QU_MAX_ERR, all_quadratic=True))
            glyphs[name] = tpen.glyph()
        fb.setupGlyf(glyphs)
    else:
        charstrings = {}
        for name in order:
            adv = metrics[name][0] if name in metrics else layout[_char(name)].advance
            cpen = T2CharStringPen(adv, None)
            if drawers[name]:
                drawers[name](cpen)
            charstrings[name] = cpen.getCharString()
        names = name_strings(style)
        fb.setupCFF(names["psName"], {"FullName": names["fullName"], "FamilyName": P.FAMILY,
                                      "Weight": "Regular", "Copyright": COPYRIGHT,
                                      "version": P.VERSION}, charstrings, {})
    hmtx = {}
    for name in order:
        if name in metrics:
            hmtx[name] = metrics[name]
        else:
            g = layout[_char(name)]
            hmtx[name] = (g.advance, int(math.floor(g.bounds()[0])))
    fb.setupHorizontalMetrics(hmtx)
    fb.setupHorizontalHeader(ascent=ascender, descent=descender, lineGap=0)
    fb.setupNameTable(name_strings(style), windows=True, mac=True)
    fb.setupOS2(
        version=4, usWeightClass=400, usWidthClass=5, fsType=4, achVendID="NONE",
        fsSelection=(1 << 6) | (1 << 7),
        sTypoAscender=ascender, sTypoDescender=descender, sTypoLineGap=0,
        usWinAscent=ascender, usWinDescent=-descender,
        sxHeight=P.X_HEIGHT, sCapHeight=P.X_HEIGHT,
        ulUnicodeRange1=(1 << 0) | (1 << 11), ulUnicodeRange2=0, ulUnicodeRange3=0,
        ulUnicodeRange4=0, ulCodePageRange1=(1 << 0) | (1 << 5), ulCodePageRange2=0,
        usDefaultChar=0, usBreakChar=0x20, usMaxContext=0,
    )
    fb.setupPost(keepGlyphNames=ttf)
    stamp = _mac_epoch_seconds(epoch())
    fb.setupHead(unitsPerEm=P.UPM, fontRevision=1.0, created=stamp, modified=stamp)
    return fb.font


def _char(name):
    return chr(int(name[3:], 16))


def build_all(out_dir, strokes_data=None):
    """Lay out the 3 styles, then write fonts/OTF and fonts/TTF under out_dir."""
    layouts = {st: layout_all(st, strokes_data) for st in P.STYLES}
    asc, desc = family_metrics(layouts)
    paths = []
    for ext, ttf in (("OTF", False), ("TTF", True)):
        d = os.path.join(out_dir, "fonts", ext)
        os.makedirs(d, exist_ok=True)
        for st in P.STYLES:
            font = build_font(st, layouts[st], asc, desc, ttf)
            path = os.path.join(d, "%s-%s.%s" % (P.PS_FAMILY, st, ext.lower()))
            font.save(path)
            paths.append(path)
    return layouts, (asc, desc), paths
