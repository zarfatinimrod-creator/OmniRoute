"""The acceptance checks of spec section 5, item 3 (a-o). Each check returns (ok, detail)."""
import io
import json
import os
import re
import subprocess
import tempfile
import zipfile

import numpy as np
from fontTools.pens.basePen import BasePen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from shapely.geometry import Polygon
from shapely.strtree import STRtree

from . import params as P
from .docs import COVERS
from .fontbuild import COPYRIGHT, DESCRIPTION, LICENSE_SHORT, name_strings
from .layout import _shift, layout_all, source_strokes
from .pipeline import HERE, SAMPLE_NAME, ZIP_NAME, zip_entries

LETTERS = [chr(c) for c in range(0x05D0, 0x05EB)]
CODEPOINTS = sorted([0x20, 0x05BE, 0x05F3, 0x05F4, 0x2E, 0x2C] + list(range(0x30, 0x3A))
                    + list(range(0x05D0, 0x05EB)))
FORMATS = (("OTF", "otf", False), ("TTF", "ttf", True))


def font_paths(out):
    return [(st, ttf, os.path.join(out, "fonts", d, "%s-%s.%s" % (P.PS_FAMILY, st, ext)))
            for d, ext, ttf in FORMATS for st in P.STYLES]


class ContourPen(BasePen):
    """Flatten a glyph into contours: [(points, kinds)], kinds = set of segment types."""

    def __init__(self, glyphset=None, steps=12):
        super().__init__(glyphset)
        self.contours, self.cur, self.kinds, self.steps = [], [], set(), steps

    def _moveTo(self, p):
        self.cur, self.kinds = [p], set()

    def _lineTo(self, p):
        self.cur.append(p)
        self.kinds.add("line")

    def _curveToOne(self, p1, p2, p3):
        p0 = self.cur[-1]
        for i in range(1, self.steps + 1):
            t = i / self.steps
            u = 1 - t
            self.cur.append((u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                             u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]))
        self.kinds.add("curve")

    def _qCurveToOne(self, p1, p2):
        p0 = self.cur[-1]
        for i in range(1, self.steps + 1):
            t = i / self.steps
            u = 1 - t
            self.cur.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                             u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))
        self.kinds.add("curve")

    def _closePath(self):
        pts = self.cur
        if len(pts) > 1 and pts[0] == pts[-1]:
            pts = pts[:-1]
        self.contours.append((pts, frozenset(self.kinds)))
        self.cur = []

    _endPath = _closePath


def contours(font, name):
    gs = font.getGlyphSet()
    pen = ContourPen(gs)
    gs[name].draw(pen)
    return pen.contours


def signed_area(pts):
    a = 0.0
    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        a += x0 * y1 - x1 * y0
    return a / 2


def fit_circle(pts):
    """Least-squares circle; returns (cx, cy, r, max radial deviation)."""
    a = np.array(pts, dtype=float)
    x, y = a[:, 0], a[:, 1]
    m = np.column_stack([x, y, np.ones_like(x)])
    b = x * x + y * y
    c, *_ = np.linalg.lstsq(m, b, rcond=None)
    cx, cy = c[0] / 2, c[1] / 2
    r = np.sqrt(c[2] + cx * cx + cy * cy)
    dev = np.abs(np.hypot(x - cx, y - cy) - r).max()
    return cx, cy, r, dev


def glyph_names(font):
    return [n for n in font.getGlyphOrder() if n not in (".notdef", "space")]


# ---------- the checks ----------

def check_a(out, fonts):
    bad = []
    for st, ttf, path in font_paths(out):
        cps = sorted(fonts[path].getBestCmap())
        if cps != CODEPOINTS:
            bad.append("%s: %d code points" % (os.path.basename(path), len(cps)))
    return not bad, "6 files open; cmap = the 43 code points in each" if not bad else "; ".join(bad)


def check_b(out, fonts):
    bad = []
    ref = None
    for st, ttf, path in font_paths(out):
        f = fonts[path]
        h, o = f["hhea"], f["OS/2"]
        vm = (h.ascent, h.descent, h.lineGap, o.sTypoAscender, o.sTypoDescender, o.sTypoLineGap,
              o.usWinAscent, -o.usWinDescent)
        if vm[:3] != (vm[3], vm[4], vm[5]) or (vm[0], vm[1]) != (vm[6], vm[7]):
            bad.append("%s: hhea/typo/win differ" % os.path.basename(path))
        ref = ref or vm
        if vm != ref:
            bad.append("%s: metrics differ from the other files" % os.path.basename(path))
        gs = f.getGlyphSet()
        for name in glyph_names(f):
            bp = BoundsPen(gs)
            gs[name].draw(bp)
            if not bp.bounds:
                bad.append("%s %s: empty" % (os.path.basename(path), name))
                continue
            x0, y0, x1, y1 = bp.bounds
            adv = f["hmtx"][name][0]
            if y1 > h.ascent or y0 < h.descent or x0 < 0 or x1 > adv:
                bad.append("%s %s: bounds %s outside 0..%d / %d..%d"
                           % (os.path.basename(path), name, bp.bounds, adv, h.descent, h.ascent))
    advs = {}
    for st, ttf, path in font_paths(out):
        advs[path] = {n: m[0] for n, m in fonts[path]["hmtx"].metrics.items()}
    first = list(advs.values())[0]
    for path, a in advs.items():
        if a != first:
            bad.append("%s: advances differ from the other styles" % os.path.basename(path))
    detail = ("hhea = typo = win in all 6 files (ascender %d, descender %d); every glyph inside its "
              "advance and the line; advances equal across styles" % (ref[0], ref[1]))
    return not bad, detail if not bad else "; ".join(bad[:8])


def check_c(out, fonts):
    bad, pairs = [], 0
    for st, ttf, path in font_paths(out):
        f = fonts[path]
        for name in glyph_names(f):
            polys = [Polygon(p).buffer(0) for p, _ in contours(f, name) if len(p) >= 3]
            tree = STRtree(polys)
            for i, pg in enumerate(polys):
                for j in tree.query(pg):
                    if j <= i:
                        continue
                    pairs += 1
                    area = pg.intersection(polys[j]).area
                    if area > 0.5:
                        bad.append("%s %s: contours %d and %d overlap (%.1f)" % (os.path.basename(path), name, i, j, area))
    return not bad, "no two contours intersect (%d near pairs tested)" % pairs if not bad else "; ".join(bad[:8])


def check_d(out, fonts):
    worst, n, bad = 0.0, 0, []
    for st, ttf, path in font_paths(out):
        f = fonts[path]
        for name in glyph_names(f):
            for pts, kinds in contours(f, name):
                if kinds != frozenset(["curve"]):
                    continue
                cx, cy, r, dev = fit_circle(pts)
                n += 1
                worst = max(worst, dev)
                if dev > 1.0:
                    bad.append("%s %s: radius deviation %.2f" % (os.path.basename(path), name, dev))
    return not bad, "%d dot contours, worst radius deviation %.2f unit" % (n, worst) if not bad else "; ".join(bad[:8])


def _circles(f, name):
    out = []
    for pts, kinds in contours(f, name):
        if kinds == frozenset(["curve"]):
            out.append(fit_circle(pts)[:3])
    return out


def check_e(out, fonts, strokes_data=None):
    bad = []
    src = source_strokes(strokes_data)
    for d, ext, ttf in FORMATS:
        start_f = fonts[os.path.join(out, "fonts", d, "%s-DottedStart.%s" % (P.PS_FAMILY, ext))]
        arrows_f = fonts[os.path.join(out, "fonts", d, "%s-Arrows.%s" % (P.PS_FAMILY, ext))]
        cmap = start_f.getBestCmap()
        for ch, (kind, strokes) in src.items():
            if kind not in ("letter", "digit"):
                continue
            name = cmap[ord(ch)]
            shifted, _ = _shift(strokes)
            big = [c for c in _circles(start_f, name) if abs(c[2] - P.START_R) < 1.5]
            for k, s in enumerate(shifted):
                if not any(np.hypot(c[0] - s[0][0], c[1] - s[0][1]) <= 1.0 for c in big):
                    bad.append("%s %s stroke %d: no start circle at its first point" % (ext, ch, k + 1))
            a_contours = contours(arrows_f, name)
            polys = [p for p, kinds in a_contours if kinds == frozenset(["line"])]
            circles_a = len(_circles(arrows_f, name))
            circles_s = len(_circles(start_f, name))
            if circles_a != circles_s:
                bad.append("%s %s: Arrows has %d dots, Dotted Start %d" % (ext, ch, circles_a, circles_s))
            if len(polys) < len(strokes):
                bad.append("%s %s: %d strokes but %d arrow/label shapes" % (ext, ch, len(strokes), len(polys)))
    for ch, g in layout_all("Arrows", strokes_data).items():
        if g.kind in ("letter", "digit") and g.labels != len(g.strokes):
            bad.append("%s: %d labels for %d strokes" % (ch, g.labels, len(g.strokes)))
    return not bad, ("every stroke of every letter and digit has a start circle on its first point "
                     "(OTF and TTF); Arrows: one label per stroke") if not bad else "; ".join(bad[:8])


def check_f(out, fonts):
    bad, n = [], 0
    for st, ttf, path in font_paths(out):
        f = fonts[path]
        for name in glyph_names(f):
            for pts, _ in contours(f, name):
                n += 1
                a = signed_area(pts)
                if (ttf and a >= 0) or (not ttf and a <= 0):
                    bad.append("%s %s: wrong direction" % (os.path.basename(path), name))
    return not bad, "%d contours: CFF counter-clockwise, glyf clockwise" % n if not bad else "; ".join(bad[:8])


def expected_names(style):
    s = name_strings(style)
    return {0: COPYRIGHT, 1: s["familyName"], 2: "Regular", 3: s["uniqueFontIdentifier"],
            4: s["fullName"], 5: s["version"], 6: s["psName"], 8: "The font authors",
            9: "The font authors", 10: DESCRIPTION, 13: LICENSE_SHORT, 16: P.FAMILY,
            17: P.STYLE_NAMES[style]}


def check_g(out, fonts):
    bad = []
    name_pat = _hygiene_module().NAME_PATTERN
    for st, ttf, path in font_paths(out):
        f = fonts[path]
        want = expected_names(st)
        got = {}
        for rec in f["name"].names:
            text = rec.toUnicode()
            if re.search(name_pat, text, re.I):
                bad.append("%s: name %d contains a forbidden string" % (os.path.basename(path), rec.nameID))
            if rec.platformID == 3:
                got[rec.nameID] = text
        if got != want:
            diff = sorted(set(got.items()) ^ set(want.items()))
            bad.append("%s: names differ %s" % (os.path.basename(path), diff[:3]))
        o = f["OS/2"]
        if (o.fsType != 4 or o.version != 4 or o.usWeightClass != 400 or o.usWidthClass != 5
                or o.achVendID != "NONE" or o.ulUnicodeRange1 != 0x801 or o.ulCodePageRange1 != 0x21
                or o.fsSelection & 0xC0 != 0xC0 or o.sxHeight != 545 or o.sCapHeight != 545
                or o.usFirstCharIndex != 0x20 or o.usLastCharIndex != 0x05F4):
            bad.append("%s: OS/2 fields differ" % os.path.basename(path))
        post = f["post"].formatType
        if post != (2.0 if ttf else 3.0):
            bad.append("%s: post format %s" % (os.path.basename(path), post))
    return not bad, "names, OS/2 bits, fsType 4 and post formats as specified" if not bad else "; ".join(bad[:6])


def _recording(font):
    gs = font.getGlyphSet()
    out = {}
    for name in font.getGlyphOrder():
        rp = RecordingPen()
        gs[name].draw(rp)
        out[name] = rp.value
    return out


def check_h(out, fonts):
    bad = []
    for st, ttf, path in font_paths(out):
        f = TTFont(path)
        xml = io.StringIO()
        f.saveXML(xml)
        g = TTFont()
        g.importXML(io.StringIO(xml.getvalue()))
        buf = io.BytesIO()
        g.save(buf)
        buf.seek(0)
        g2 = TTFont(buf)
        if (f.getBestCmap() != g2.getBestCmap() or f["hmtx"].metrics != g2["hmtx"].metrics
                or _recording(f) != _recording(g2)):
            bad.append(os.path.basename(path))
    return not bad, "ttx round trip keeps cmap, hmtx and every outline" if not bad else "differs: " + ", ".join(bad)


def check_i(out, fonts):
    import ots
    bad = []
    for st, ttf, path in font_paths(out):
        r = ots.sanitize(path, os.devnull, capture_output=True)
        if r.returncode != 0:
            bad.append("%s: %s" % (os.path.basename(path), r.stderr.decode(errors="replace")[:200]))
    return not bad, "OTS accepts all 6 files" if not bad else "; ".join(bad)


def check_j(out, fonts):
    bad = []
    chars = [chr(c) for c in CODEPOINTS if c != 0x20]
    for st, ttf, path in font_paths(out):
        f = ImageFont.truetype(path, 120, layout_engine=ImageFont.Layout.RAQM)
        seen = {}
        for ch in chars:
            im = Image.new("L", (300, 300), 0)
            ImageDraw.Draw(im).text((80, 60), ch, font=f, fill=255)
            box = im.getbbox()
            if not box:
                bad.append("%s %s: no ink" % (os.path.basename(path), ch))
                continue
            key = im.crop(box).tobytes() + repr(im.crop(box).size).encode()
            if ch in LETTERS:
                if key in seen:
                    bad.append("%s: %s and %s render the same" % (os.path.basename(path), seen[key], ch))
                seen[key] = ch
        hb = fonts[path]["hhea"]
        line = (hb.ascent - hb.descent) * 120 / P.UPM
        boxes = []
        for i, text in enumerate(["למשל שלום", "קף ץן ךף"]):
            im = Image.new("L", (1400, 600), 0)
            ImageDraw.Draw(im).text((1350, 40 + i * line), text, font=f, fill=255, anchor="ra",
                                    direction="rtl", language="he")
            boxes.append(im.getbbox())
        if boxes[0][3] > boxes[1][1]:
            bad.append("%s: lines overlap (%s, %s)" % (os.path.basename(path), boxes[0], boxes[1]))
    return not bad, ("Pillow with raqm: all 42 visible characters draw ink at 120 px, no two letters "
                     "alike, two lines at the font's line height do not overlap") if not bad else "; ".join(bad[:6])


def check_k(out, fonts):
    entries, adv = [], {}
    for st, ttf, path in font_paths(out):
        fam = "chk-%s-%s" % (st, "ttf" if ttf else "otf")
        entries.append({"family": fam, "path": path})
        f = fonts[path]
        cmap = f.getBestCmap()
        adv[fam] = {chr(c): f["hmtx"][cmap[c]][0] for c in CODEPOINTS}
    data = {"fonts": entries, "chars": [chr(c) for c in CODEPOINTS], "advances": adv, "upm": P.UPM}
    with tempfile.TemporaryDirectory() as tmp:
        inp = os.path.join(tmp, "in.json")
        with open(inp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False)
        r = subprocess.run(["node", os.path.join(HERE, "tools", "render_check.cjs"), inp],
                           capture_output=True, text=True)
    if r.returncode != 0:
        return False, "render_check failed: " + r.stderr[-300:]
    res = json.loads(r.stdout)
    bad = []
    for fam, v in res.items():
        if not (v["loaded"] and v["check"]):
            bad.append("%s not loaded" % fam)
        if v["same_as_fallback"]:
            bad.append("%s: %s same as the fallback" % (fam, "".join(v["same_as_fallback"])))
        if not v["rtl_order"]:
            bad.append("%s: RTL order %s" % (fam, v["rtl_xs"]))
        if v["advance_errors"]:
            bad.append("%s: advances off %s" % (fam, v["advance_errors"][:3]))
    return not bad, ("Chromium: 6 faces load, every character differs from the fallback, א is "
                     "rightmost in a dir=rtl span, advances match hmtx within 1 px") if not bad else "; ".join(bad[:6])


FODT = """<?xml version="1.0" encoding="UTF-8"?>
<office:document xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
 xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"
 xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"
 office:version="1.3" office:mimetype="application/vnd.oasis.opendocument.text">
 <office:font-face-decls>%(decls)s</office:font-face-decls>
 <office:automatic-styles>%(styles)s</office:automatic-styles>
 <office:body><office:text>%(paras)s</office:text></office:body>
</office:document>
"""


def check_l(out, fonts):
    fams = [("Alef Bet Steps %s" % P.STYLE_NAMES[st], "%s-%s" % (P.PS_FAMILY, st)) for st in P.STYLES]
    decls = "".join('<style:font-face style:name="F%d" svg:font-family="\'%s\'"/>' % (i, f)
                    for i, (f, _) in enumerate(fams))
    styles = "".join(
        '<style:style style:name="P%d" style:family="paragraph"><style:paragraph-properties '
        'style:writing-mode="rl-tb"/><style:text-properties style:font-name="F%d" fo:font-size="36pt" '
        'style:font-name-complex="F%d" style:font-size-complex="36pt" style:language-complex="he" '
        'style:country-complex="IL"/></style:style>' % (i, i, i) for i in range(len(fams)))
    paras = "".join('<text:p text:style-name="P%d">אבג שלום 123</text:p>' % i
                    for i in range(len(fams)))
    with tempfile.TemporaryDirectory() as tmp:
        doc = os.path.join(tmp, "families.fodt")
        with open(doc, "w", encoding="utf-8") as fh:
            fh.write(FODT % {"decls": decls, "styles": styles, "paras": paras})
        conf = os.path.join(tmp, "fonts.conf")
        with open(conf, "w", encoding="utf-8") as fh:
            fh.write('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig>'
                     '<include ignore_missing="yes">/etc/fonts/fonts.conf</include>'
                     '<dir>%s</dir><cachedir>%s</cachedir></fontconfig>'
                     % (os.path.join(out, "fonts", "TTF"), os.path.join(tmp, "fc-cache")))
        env = dict(os.environ, FONTCONFIG_FILE=conf, HOME=tmp)
        r = subprocess.run(["soffice", "-env:UserInstallation=file://" + os.path.join(tmp, "profile"),
                            "--headless", "--convert-to", "pdf", "--outdir", tmp, doc],
                           capture_output=True, text=True, env=env, timeout=240)
        pdf = os.path.join(tmp, "families.pdf")
        if r.returncode != 0 or not os.path.exists(pdf):
            return False, "LibreOffice conversion failed: " + (r.stderr or r.stdout)[-300:]
        rows = pdffonts(pdf)
    bad = []
    for fam, ps in fams:
        row = [x for x in rows if x["name"].split("+")[-1] == ps]
        if not row or row[0]["emb"] != "yes":
            bad.append("%s not embedded" % ps)
    others = [x["name"] for x in rows if P.PS_FAMILY not in x["name"]]
    if others:
        bad.append("other fonts used: %s" % ", ".join(others))
    return not bad, ("LibreOffice: an ODT in each family converts to a PDF that embeds all three, with "
                     "no substitute font") if not bad else "; ".join(bad)


def pdffonts(path):
    r = subprocess.run(["pdffonts", path], capture_output=True, text=True, check=True)
    rows = []
    for line in r.stdout.splitlines()[2:]:
        parts = line.split()
        if len(parts) < 7:
            continue
        # name type... encoding emb sub uni object ID
        rows.append({"name": parts[0], "emb": parts[-5], "sub": parts[-4]})
    return rows


def pdf_pages(path):
    info = subprocess.run(["pdfinfo", path], capture_output=True, text=True).stdout
    m = re.search(r"Pages:\s+(\d+)", info)
    return int(m.group(1)) if m else 0


def free_sample_fonts(path):
    """The free sample is given away, so it may embed DejaVu Sans and nothing else: no
    Alef Bet Steps font, not even a subset (a subset with a cmap is a usable font)."""
    bad = []
    for row in pdffonts(path):
        if P.PS_FAMILY in row["name"] or not row["name"].split("+")[-1].startswith("DejaVuSans"):
            bad.append("free sample embeds %s" % row["name"])
    with open(path, "rb") as f:
        if P.PS_FAMILY.encode() in f.read():
            bad.append("free sample names %s" % P.PS_FAMILY)
    return bad


def _gray(path, page, dpi=100):
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["pdftoppm", "-r", str(dpi), "-f", str(page), "-l", str(page), "-gray", "-png",
                        path, os.path.join(tmp, "p")], check=True, capture_output=True)
        name = sorted(os.listdir(tmp))[0]
        with Image.open(os.path.join(tmp, name)) as im:
            return np.asarray(im.convert("L"), dtype=np.int16)


def _ink(gray):
    """Ink mask and the same mask grown by 1 pixel (text and shapes rasterise a little apart)."""
    g = gray.astype(np.uint8)
    grown = np.asarray(Image.fromarray(g).filter(ImageFilter.MinFilter(3)))
    return g < 160, grown < 160


def sample_matches_worksheet(sample, worksheet):
    """Pages 1-2 of the free sample (letters drawn as shapes) against pages 1-2 of the A4
    worksheet (letters typed in the fonts), above the footer, whose words differ. Returns
    (page, share of ink pixels with no ink within 1 pixel on the other page)."""
    out = []
    for page in (1, 2):
        a, b = _gray(sample, page), _gray(worksheet, page)
        if a.shape != b.shape:
            out.append((page, 1.0))
            continue
        keep = int(a.shape[0] * 0.93)  # the footer sits in the bottom 8-11 mm of 297
        (ia, ga), (ib, gb) = _ink(a[:keep]), _ink(b[:keep])
        lone = (ia & ~gb) | (ib & ~ga)
        out.append((page, float(lone.sum()) / max(1, int((ia | ib).sum()))))
    return out


SAMPLE_MAX_DIFF = 0.02    # measured 0.6% at 100 dpi; a wrong page or letter gives 90%


def check_m(out, fonts):
    bad = []
    docs = [os.path.join(out, "specimen", n) for n in
            ("AlefBetSteps-Specimen.pdf", "Sample-Worksheet-A4.pdf", "Sample-Worksheet-Letter.pdf")]
    for path in docs:
        if not os.path.exists(path):
            bad.append("missing " + os.path.basename(path))
            continue
        rows = pdffonts(path)
        for st in P.STYLES:
            ps = "%s-%s" % (P.PS_FAMILY, st)
            row = [x for x in rows if x["name"].split("+")[-1] == ps]
            if not row or row[0]["emb"] != "yes" or row[0]["sub"] != "yes":
                bad.append("%s: %s not an embedded subset" % (os.path.basename(path), ps))
    spec = docs[0]
    if pdf_pages(spec) != 4:
        bad.append("specimen pages: %d" % pdf_pages(spec))
    text = subprocess.run(["pdftotext", spec, "-"], capture_output=True, text=True).stdout
    if COPYRIGHT not in text:
        bad.append("specimen lacks the copyright line")
    sample = os.path.join(out, "free-sample", SAMPLE_NAME)
    worst = 0.0
    if not os.path.exists(sample):
        bad.append("missing " + SAMPLE_NAME)
    else:
        bad += free_sample_fonts(sample)
        if pdf_pages(sample) != 3:
            bad.append("free sample pages: %d" % pdf_pages(sample))
        for page, share in sample_matches_worksheet(sample, docs[1]):
            worst = max(worst, share)
            if share > SAMPLE_MAX_DIFF:
                bad.append("free sample page %d differs from the worksheet in %.2f%% of its ink"
                           % (page, 100 * share))
    return not bad, ("specimen (4 pages, copyright line) and both worksheets embed all three families "
                     "as subsets; the free sample embeds DejaVu Sans only (no Alef Bet Steps font) "
                     "and its pages 1-2 match the A4 worksheet (%.2f%% of ink off by more than 1 px at 100 dpi)"
                     % (100 * worst)) if not bad else "; ".join(bad)


def check_n(out, fonts):
    bad = []
    zpath = os.path.join(out, "zip", ZIP_NAME)
    with zipfile.ZipFile(zpath) as z:
        names = z.namelist()
        total = sum(i.file_size for i in z.infolist())
    if sorted(names) != sorted(zip_entries()):
        bad.append("zip entries differ: %s" % sorted(set(names) ^ set(zip_entries())))
    size = os.path.getsize(zpath)
    if size >= 20 * 1024 * 1024:
        bad.append("zip is %d bytes" % size)
    for name, w, h in COVERS:
        p = os.path.join(out, "covers", name)
        if not re.fullmatch(r"[a-z0-9.-]+", name):
            bad.append("bad file name " + name)
        if not os.path.exists(p):
            bad.append("missing " + name)
            continue
        with Image.open(p) as im:
            if im.format != "PNG" or im.size != (w, h):
                bad.append("%s is %s %s" % (name, im.format, im.size))
        if os.path.getsize(p) >= 50 * 1024 * 1024:
            bad.append(name + " too large")
    return not bad, ("zip holds exactly the %d files of section 3 (%d bytes, %d unpacked); 6 covers at "
                     "their sizes" % (len(names), size, total)) if not bad else "; ".join(bad)


HYGIENE_TEST = os.path.join(HERE, "tests", "test_hygiene.py")


def _hygiene_module():
    """The forbidden-string patterns live only in the hygiene test (spec 3o)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("tracingfont_hygiene", HYGIENE_TEST)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check_o(out, fonts):
    mod = _hygiene_module()
    found = mod.matches(HERE)
    extra = [p for p in found if p != mod.SELF]
    return not extra, ("grep for scratch paths, e-mail addresses and the old font's name matches only "
                       "the hygiene test") if not extra else "unexpected matches: " + ", ".join(extra)


CHECKS = [("3a", check_a), ("3b", check_b), ("3c", check_c), ("3d", check_d), ("3e", check_e),
          ("3f", check_f), ("3g", check_g), ("3h", check_h), ("3i", check_i), ("3j", check_j),
          ("3k", check_k), ("3l", check_l), ("3m", check_m), ("3n", check_n), ("3o", check_o)]


def load_fonts(out):
    return {path: TTFont(path) for _, _, path in font_paths(out)}


def run(out, only=None, strokes_data=None):
    """Run the checks on a build folder; strokes_data = the stroke set the build used."""
    fonts = load_fonts(out)
    results = []
    for key, fn in CHECKS:
        if only and key not in only:
            continue
        try:
            if fn is check_e:
                ok, detail = fn(out, fonts, strokes_data)
            else:
                ok, detail = fn(out, fonts)
        except Exception as e:  # a crashing check is a failed check, with its reason
            ok, detail = False, "%s: %s" % (type(e).__name__, e)
        results.append((key, ok, detail))
    return results
