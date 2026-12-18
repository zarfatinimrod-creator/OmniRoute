"""Five listing previews per pack (2340 x 1560 JPG): the cover grid, a 3 x 3 repeat close-up, a
gift-wrap mock-up and a notebook mock-up drawn in code, and the palette and file card.

Each preview is an SVG document (shapes, gradients, Inter text and the pack's own tiles as
embedded PNG) rendered by design-catalog's Chromium renderer. Nothing comes from photos or an
image-generation model. Every word drawn is kept in previews.json for the spelling check."""

import base64
import io
import json
import os
from xml.sax.saxutils import escape

from PIL import Image

from . import colour, files, produce

PW, PH = 2340, 1560
MAX_BYTES = 5 * 1000 * 1000
NAMES = ["01-cover", "02-repeat", "03-gift-wrap", "04-notebook", "05-palette-files"]
# which designs (0-based slot) each preview shows
PICKS = {
    "cm1": dict(hero=0, wrap=[3, 0, 10], book=[1, 8, 9]),
    "cm2": dict(hero=0, wrap=[8, 2, 4], book=[6, 1, 9]),
    "cm3": dict(hero=0, wrap=[7, 1, 9], book=[3, 8, 11]),
    "cm4": dict(hero=0, wrap=[3, 6, 11], book=[2, 4, 9]),
    "cm5": dict(hero=0, wrap=[6, 9, 3], book=[10, 5, 8]),
    "cm6": dict(hero=0, wrap=[10, 0, 7], book=[6, 2, 11]),
}


class Canvas:
    def __init__(self, bg):
        self.parts = []
        self.defs = []
        self.words = []
        self.n = 0
        self.rect(0, 0, PW, PH, bg)

    def uid(self, kind):
        self.n += 1
        return "%s%d" % (kind, self.n)

    def add(self, s):
        self.parts.append(s)

    def rect(self, x, y, w, h, fill, rx=0, extra=""):
        self.add('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="%.2f" fill="%s" %s/>'
                 % (x, y, w, h, rx, fill, extra))

    def poly(self, pts, fill, extra=""):
        self.add('<polygon points="%s" fill="%s" %s/>'
                 % (" ".join("%.2f,%.2f" % p for p in pts), fill, extra))

    def text(self, x, y, s, size, fill, weight=400, anchor="start", spacing=0):
        self.words.append(s)
        self.add('<text x="%.1f" y="%.1f" font-family="Inter" font-size="%d" font-weight="%d" '
                 'fill="%s" text-anchor="%s" letter-spacing="%.1f">%s</text>'
                 % (x, y, size, weight, fill, anchor, spacing, escape(s)))

    def image(self, uri, x, y, w, h, clip=None, transform=None, extra=""):
        t = ' transform="%s"' % transform if transform else ""
        c = ' clip-path="url(#%s)"' % clip if clip else ""
        self.add('<g%s%s><image href="%s" x="%.2f" y="%.2f" width="%.2f" height="%.2f" '
                 'preserveAspectRatio="none" %s/></g>' % (t, c, uri, x, y, w, h, extra))

    def clip_rect(self, x, y, w, h, rx=0):
        cid = self.uid("c")
        self.defs.append('<clipPath id="%s"><rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="%.2f"/></clipPath>'
                         % (cid, x, y, w, h, rx))
        return cid

    def clip_poly(self, pts):
        cid = self.uid("c")
        self.defs.append('<clipPath id="%s"><polygon points="%s"/></clipPath>'
                         % (cid, " ".join("%.2f,%.2f" % p for p in pts)))
        return cid

    def gradient(self, stops, x1=0, y1=0, x2=0, y2=1, radial=False):
        gid = self.uid("g")
        s = "".join('<stop offset="%.3f" stop-color="%s" stop-opacity="%.3f"/>' % st for st in stops)
        if radial:
            self.defs.append('<radialGradient id="%s" cx="0.5" cy="0.5" r="0.5">%s</radialGradient>' % (gid, s))
        else:
            self.defs.append('<linearGradient id="%s" x1="%g" y1="%g" x2="%g" y2="%g">%s</linearGradient>'
                             % (gid, x1, y1, x2, y2, s))
        return "url(#%s)" % gid

    def svg(self):
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
                '<defs>%s</defs>%s</svg>' % (PW, PH, PW, PH, "".join(self.defs), "".join(self.parts)))


def png_uri(im):
    buf = io.BytesIO()
    im.convert("RGB").save(buf, format="PNG", optimize=False, compress_level=6)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


class Tiles:
    """Reduced copies of the 1200 px PNG renders."""

    def __init__(self, pth):
        self.dir = os.path.join(pth["work"], "render")
        self.cache = {}

    def get(self, label, px):
        key = (label, px)
        if key not in self.cache:
            with Image.open(os.path.join(self.dir, label + "-1200.png")) as im:
                self.cache[key] = im.convert("RGB").resize((px, px), Image.LANCZOS)
        return self.cache[key]

    def sheet(self, label, px, nx, ny):
        return produce.repeat(self.get(label, px), nx, ny)


def scheme(pack):
    """Backdrop, text and soft-text colours for a pack."""
    pal = list(pack.palette.values())
    light = max(pal, key=colour.lightness)
    dark = min(pal, key=colour.lightness)
    if pack.mood == "dark":
        return dict(bg=dark, card="#232a3d", ink=light, soft="#b9b3a6", line="#3a4256", light=light, dark=dark)
    return dict(bg=light, card="#ffffff", ink="#2b2b2b", soft="#6b6b6b", line="#d9d4ca", light=light, dark=dark)


def accent_of(pack, avoid=()):
    """The most saturated palette colour that is not too light or too dark."""
    best, score = None, -1
    for h in pack.palette.values():
        if h in avoid:
            continue
        L, a, b = colour.lab(h)
        s = (a * a + b * b) ** 0.5
        if 30 < L < 80 and s > score:
            best, score = h, s
    return best or list(pack.palette.values())[1]


def shade(hexcode, f):
    """Darker (f < 1) or lighter (f > 1) version of a colour."""
    r, g, b = colour.rgb(hexcode)
    if f < 1:
        r, g, b = (int(c * f) for c in (r, g, b))
    else:
        t = f - 1
        r, g, b = (int(c + (255 - c) * t) for c in (r, g, b))
    return "#%02x%02x%02x" % (r, g, b)


# ------------------------------------------------------------------------- 1 cover


def cover(pack, designs, tiles, sc):
    c = Canvas(sc["bg"])
    s, gap = 330, 28
    x0 = (PW - (6 * s + 5 * gap)) / 2
    y0 = 100
    for k, rec in enumerate(designs):
        x = x0 + (k % 6) * (s + gap)
        y = y0 + (k // 6) * (s + gap)
        c.rect(x + 6, y + 10, s, s, "#000000", rx=14, extra='opacity="0.10"')
        cid = c.clip_rect(x, y, s, s, rx=14)
        c.image(png_uri(tiles.get(rec["label"], s)), x, y, s, s, clip=cid)
    ty = y0 + 2 * s + gap + 220
    c.text(x0, ty, pack.name, 120, sc["ink"], 650)
    c.text(x0, ty + 92, "12 seamless patterns", 56, sc["ink"], 450)
    c.text(x0, ty + 172, "JPG 3600 px   |   PNG 1200 px   |   SVG vector tiles", 40, sc["soft"], 450)
    # palette chips on the right
    names = list(pack.palette.items())
    r = 34
    cx = PW - x0 - r
    for k, (n, h) in enumerate(reversed(names)):
        c.add('<circle cx="%.1f" cy="%.1f" r="%d" fill="%s" stroke="%s" stroke-width="2"/>'
              % (cx - k * (2 * r + 18), ty + 150, r, h, sc["line"]))
    return c


# ------------------------------------------------------------------------- 2 repeat


def repeat_view(pack, designs, tiles, sc, pick):
    c = Canvas(sc["bg"])
    rec = designs[pick["hero"]]
    t = 468
    x0, y0 = 78, 78
    c.rect(x0 + 8, y0 + 12, 3 * t, 3 * t, "#000000", extra='opacity="0.10"')
    c.image(png_uri(tiles.sheet(rec["label"], t, 3, 3)), x0, y0, 3 * t, 3 * t)
    x = x0 + 3 * t + 110
    c.text(x, 230, "3 x 3 REPEAT", 34, sc["soft"], 600, spacing=4)
    c.text(x, 330, rec["name"], 76, sc["ink"], 650)
    c.text(x, 410, "One tile shown nine times,", 40, sc["ink"], 400)
    c.text(x, 466, "edge to edge, with no seam.", 40, sc["ink"], 400)
    one = 330
    yy = 600
    c.rect(x + 6, yy + 10, one, one, "#000000", extra='opacity="0.10"')
    c.image(png_uri(tiles.get(rec["label"], one)), x, yy, one, one)
    c.rect(x, yy, one, one, "none", extra='stroke="%s" stroke-width="3"' % sc["ink"])
    c.text(x, yy + one + 70, "One tile", 40, sc["ink"], 600)
    c.text(x, yy + one + 130, "3600 x 3600 px JPG", 36, sc["soft"], 450)
    c.text(x, yy + one + 182, "1200 x 1200 px PNG", 36, sc["soft"], 450)
    c.text(x, yy + one + 234, "SVG vector file", 36, sc["soft"], 450)
    return c


# ------------------------------------------------------------------------- 3 gift wrap

C30, S30 = 0.8660254, 0.5


def iso_box(c, tiles, label, ox, oy, w, d, h, ribbon, bow, k=1.0):
    """An isometric box whose front-bottom corner is (ox, oy): right face w wide, left face d
    deep, h high. The faces carry the pattern; a ribbon runs round it."""
    O = (ox, oy)

    def add(p, q, s=1.0):
        return (p[0] + q[0] * s, p[1] + q[1] * s)

    R = (C30 * w, -S30 * w)
    L = (-C30 * d, -S30 * d)
    U = (0, -h)
    big = tiles.sheet(label, int(240 * k), 5, 5)
    uri = png_uri(big)
    size = big.size[0]
    # shadow
    sh = c.gradient([(0, "#000000", 0.28), (0.6, "#000000", 0.10), (1, "#000000", 0.0)], radial=True)
    cxs = ox + (R[0] + L[0]) / 2
    cys = oy + (R[1] + L[1]) / 2 + 10
    c.add('<ellipse cx="%.1f" cy="%.1f" rx="%.1f" ry="%.1f" fill="%s"/>'
          % (cxs + 40, cys + 20, (w + d) * 0.72, (w + d) * 0.36, sh))
    faces = [
        # (origin, x axis unit, y axis unit, width, height, overlay)
        (add(add(O, L), U), (C30, S30), (0, 1), d, h, ("#000000", 0.20)),
        (add(O, U), (C30, -S30), (0, 1), w, h, ("#000000", 0.07)),
        (add(add(O, U), L), (C30, -S30), (C30, S30), w, d, ("#ffffff", 0.06)),
    ]
    for (fx, fy), (ax, ay), (bx, by), fw, fh, (oc, oa) in faces:
        m = "matrix(%.6f %.6f %.6f %.6f %.2f %.2f)" % (ax, ay, bx, by, fx, fy)
        cid = c.clip_rect(0, 0, fw, fh)
        c.add('<g transform="%s"><g clip-path="url(#%s)">' % (m, cid))
        c.add('<image href="%s" x="0" y="0" width="%d" height="%d" preserveAspectRatio="none"/>' % (uri, size, size))
        c.add('<rect x="0" y="0" width="%.1f" height="%.1f" fill="%s" opacity="%.2f"/>' % (fw, fh, oc, oa))
        bw = min(fw, fh) * 0.0 + 46 * k
        if fh == h:  # side faces: one upright band in the middle
            c.add('<rect x="%.1f" y="0" width="%.1f" height="%.1f" fill="%s"/>' % (fw / 2 - bw / 2, bw, fh, ribbon))
            c.add('<rect x="%.1f" y="0" width="%.1f" height="%.1f" fill="#000000" opacity="%.2f"/>'
                  % (fw / 2 - bw / 2, bw, fh, oa if oc == "#000000" else 0))
        else:  # top: a cross
            c.add('<rect x="%.1f" y="0" width="%.1f" height="%.1f" fill="%s"/>' % (fw / 2 - bw / 2, bw, fh, ribbon))
            c.add('<rect x="0" y="%.1f" width="%.1f" height="%.1f" fill="%s"/>' % (fh / 2 - bw / 2, fw, bw, ribbon))
        c.add("</g></g>")
    # edge lines
    top = [add(O, U), add(add(O, U), R), add(add(add(O, U), R), L), add(add(O, U), L)]
    edges = '<polyline points="%s" fill="none" stroke="#000000" stroke-opacity="0.18" stroke-width="2"/>'
    c.add(edges % " ".join("%.1f,%.1f" % p for p in [add(O, L), O, add(O, R)]))
    c.add(edges % " ".join("%.1f,%.1f" % p for p in [add(O, U), O]))
    c.add(edges % " ".join("%.1f,%.1f" % p for p in top + [top[0]]))
    if bow:
        tc = add(add(add(O, U), R, 0.5), L, 0.5)
        dark = shade(ribbon, 0.78)
        s = 1.0 * k
        for sgn in (-1, 1):
            c.add('<path d="M %.1f %.1f C %.1f %.1f %.1f %.1f %.1f %.1f C %.1f %.1f %.1f %.1f %.1f %.1f Z" '
                  'fill="%s" stroke="%s" stroke-width="3"/>'
                  % (tc[0], tc[1],
                     tc[0] + sgn * 40 * s, tc[1] - 150 * s, tc[0] + sgn * 170 * s, tc[1] - 120 * s,
                     tc[0] + sgn * 150 * s, tc[1] - 40 * s,
                     tc[0] + sgn * 130 * s, tc[1] + 10 * s, tc[0] + sgn * 50 * s, tc[1] + 10 * s,
                     tc[0], tc[1], ribbon, dark))
            c.add('<path d="M %.1f %.1f L %.1f %.1f L %.1f %.1f Z" fill="%s"/>'
                  % (tc[0], tc[1], tc[0] + sgn * 90 * s, tc[1] + 120 * s, tc[0] + sgn * 40 * s,
                     tc[1] + 130 * s, dark))
        c.add('<ellipse cx="%.1f" cy="%.1f" rx="%.1f" ry="%.1f" fill="%s" stroke="%s" stroke-width="3"/>'
              % (tc[0], tc[1] - 8 * s, 34 * s, 26 * s, ribbon, dark))


def gift_wrap(pack, designs, tiles, sc, pick):
    wall = sc["bg"] if pack.mood != "dark" else shade(sc["dark"], 1.15)
    c = Canvas(wall)
    table = shade(wall, 0.93) if pack.mood != "dark" else shade(wall, 0.8)
    c.rect(0, 1040, PW, PH - 1040, table)
    c.rect(0, 1040, PW, 4, "#000000", extra='opacity="0.06"')
    a, b, d = (designs[i]["label"] for i in pick["wrap"])
    used = []
    rib = accent_of(pack)
    used.append(rib)
    rib2 = accent_of(pack, avoid=used)
    iso_box(c, tiles, b, 1640, 1080, 380, 360, 640, rib2, True, k=0.9)
    iso_box(c, tiles, a, 1010, 1390, 700, 560, 450, rib, True, k=1.0)
    iso_box(c, tiles, d, 1900, 1480, 400, 300, 250, rib, False, k=0.8)
    c.text(80, 120, "Gift wrap mock-up", 52, sc["ink"], 650)
    c.text(80, 186, "Mock-ups are not included in the pack.", 36, sc["soft"], 450)
    return c


# ------------------------------------------------------------------------- 4 notebook


def notebook(c, tiles, label, cx, cy, w, h, angle, band, spine, k=1.0):
    g = '<g transform="translate(%.1f %.1f) rotate(%.2f)">' % (cx, cy, angle)
    x, y = -w / 2, -h / 2
    c.add(g)
    for off, op in ((26, 0.05), (18, 0.07), (10, 0.08)):
        c.add('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="22" fill="#000000" opacity="%.2f"/>'
              % (x + off, y + off * 1.3, w, h, op))
    c.add('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="18" fill="#f6f2e8"/>' % (x + 8, y + 6, w, h))
    cid = c.clip_rect(x, y, w, h, rx=18)
    img = tiles.sheet(label, int(260 * k), 4, 5)
    c.add('<g clip-path="url(#%s)"><image href="%s" x="%.1f" y="%.1f" width="%d" height="%d" '
          'preserveAspectRatio="none"/>' % (cid, png_uri(img), x, y, img.size[0], img.size[1]))
    c.add('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s"/>' % (x, y, 64, h, spine))
    c.add('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="#000000" opacity="0.12"/>' % (x + 64, y, 6, h))
    c.add('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s"/>' % (x + w - 110, y, 30, h, band))
    shine = c.gradient([(0, "#ffffff", 0.16), (0.5, "#ffffff", 0.0), (1, "#000000", 0.10)], 0, 0, 1, 1)
    c.add('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s"/></g>' % (x, y, w, h, shine))
    c.add("</g>")


def pencil(c, x, y, length, angle, body, k=1.0):
    t = 46 * k
    c.add('<g transform="translate(%.1f %.1f) rotate(%.2f)">' % (x, y, angle))
    c.add('<rect x="10" y="14" width="%.1f" height="%.1f" rx="8" fill="#000000" opacity="0.10"/>' % (length, t))
    c.add('<rect x="0" y="0" width="%.1f" height="%.1f" fill="%s"/>' % (length - 120, t, body))
    c.add('<rect x="0" y="%.1f" width="%.1f" height="%.1f" fill="#ffffff" opacity="0.18"/>' % (t * 0.15, length - 120, t * 0.25))
    c.add('<rect x="0" y="%.1f" width="%.1f" height="%.1f" fill="#000000" opacity="0.12"/>' % (t * 0.7, length - 120, t * 0.3))
    c.add('<polygon points="%.1f,0 %.1f,%.1f %.1f,%.1f" fill="#e3c39a"/>' % (length - 120, length, t / 2, length - 120, t))
    c.add('<polygon points="%.1f,%.1f %.1f,%.1f %.1f,%.1f" fill="#3a3a3a"/>'
          % (length - 40, t / 2 - t / 6, length, t / 2, length - 40, t / 2 + t / 6))
    c.add('<rect x="-70" y="0" width="70" height="%.1f" fill="#b9b9b9"/>' % t)
    c.add('<rect x="-60" y="0" width="8" height="%.1f" fill="#8f8f8f"/>' % t)
    c.add('<rect x="-30" y="0" width="8" height="%.1f" fill="#8f8f8f"/>' % t)
    c.add('<rect x="-140" y="0" width="74" height="%.1f" rx="10" fill="#e8a3a3"/>' % t)
    c.add("</g>")


def notebooks(pack, designs, tiles, sc, pick):
    desk = sc["bg"] if pack.mood != "dark" else shade(sc["dark"], 1.2)
    c = Canvas(desk)
    a, b, d = (designs[i]["label"] for i in pick["book"])
    spine = sc["dark"]
    band = accent_of(pack)
    notebook(c, tiles, a, 820, 800, 720, 1000, -7, band, spine)
    notebook(c, tiles, b, 1470, 760, 720, 1000, 6, shade(spine, 1.0), accent_of(pack, avoid=[band]))
    # a small card with the third pattern
    c.add('<g transform="translate(1980 1200) rotate(-12)">')
    c.add('<rect x="-190" y="-130" width="380" height="270" rx="10" fill="#000000" opacity="0.10" transform="translate(12 16)"/>')
    cid = c.clip_rect(-190, -130, 380, 270, rx=10)
    c.add('<g clip-path="url(#%s)"><image href="%s" x="-190" y="-130" width="400" height="400" '
          'preserveAspectRatio="none"/></g>' % (cid, png_uri(tiles.sheet(d, 200, 2, 2))))
    c.add("</g>")
    pencil(c, 300, 1350, 820, -14, accent_of(pack, avoid=[band]))
    c.text(80, 120, "Notebook mock-up", 52, sc["ink"], 650)
    c.text(80, 186, "Mock-ups are not included in the pack.", 36, sc["soft"], 450)
    return c


# ------------------------------------------------------------------------- 5 palette and files


def palette_card(pack, designs, tiles, sc):
    c = Canvas(sc["bg"])
    c.rect(60, 60, PW - 120, PH - 120, sc["card"], rx=28,
           extra='stroke="%s" stroke-width="2"' % sc["line"])
    x0 = 150
    c.text(x0, 210, "Palette", 60, sc["ink"], 650)
    s, gx, gy = 196, 56, 120
    for k, (n, h) in enumerate(pack.palette.items()):
        x = x0 + (k % 4) * (s + gx)
        y = 270 + (k // 4) * (s + gy + 50)
        c.rect(x, y, s, s, h, rx=18, extra='stroke="%s" stroke-width="2"' % sc["line"])
        c.text(x, y + s + 50, n.title(), 32, sc["ink"], 600)
        c.text(x, y + s + 92, h.upper(), 30, sc["soft"], 450)
    x1 = 1290
    c.text(x1, 210, "Files", 60, sc["ink"], 650)
    lines = [
        "12 JPG tiles, 3600 x 3600 px, 300 DPI, sRGB",
        "12 PNG tiles, 1200 x 1200 px, 300 DPI, sRGB",
        "12 SVG vector tiles",
        "Help.pdf with sizes, palette and tile tips",
    ]
    for k, s_ in enumerate(lines):
        c.text(x1, 290 + k * 62, s_, 36, sc["ink"], 450)
    c.text(x1, 600, "Patterns", 60, sc["ink"], 650)
    for k, rec in enumerate(designs):
        x = x1 + (k // 6) * 470
        y = 650 + (k % 6) * 106
        c.image(png_uri(tiles.get(rec["label"], 84)), x, y, 84, 84)
        c.text(x + 108, y + 56, "%02d %s" % (rec["index"], rec["name"]), 32, sc["ink"], 450)
    c.text(x0, PH - 140, "Mock-ups are not included.", 34, sc["soft"], 450)
    return c


def save_jpg(png, dst):
    with Image.open(png) as im:
        rgb = im.convert("RGB")
    for q in (92, 88, 84, 80, 75):
        rgb.save(dst, format="JPEG", quality=q, optimize=True, subsampling=0, icc_profile=produce.srgb_icc())
        if os.path.getsize(dst) < MAX_BYTES:
            return q
    raise SystemExit("preview over 5 MB: %s" % dst)


def build_previews(packs, sel, pth, log=print):
    from designcat import render

    tiles = Tiles(pth)
    work = os.path.join(pth["work"], "previews")
    os.makedirs(work, exist_ok=True)
    record = {}
    jobs, outs = [], []
    for pack in packs:
        designs = files.designs_of(pack, sel)
        sc = scheme(pack)
        pick = PICKS[pack.pid]
        canv = [
            cover(pack, designs, tiles, sc),
            repeat_view(pack, designs, tiles, sc, pick),
            gift_wrap(pack, designs, tiles, sc, pick),
            notebooks(pack, designs, tiles, sc, pick),
            palette_card(pack, designs, tiles, sc),
        ]
        dest = os.path.join(pth["products"], pack.slug, "previews")
        os.makedirs(dest, exist_ok=True)
        for name, cv in zip(NAMES, canv):
            svg = os.path.join(work, "%s-%s.svg" % (pack.slug, name))
            with open(svg, "w", encoding="utf-8") as fh:
                fh.write(cv.svg())
            png = svg[:-4] + ".png"
            jobs.append(dict(svg=svg, out=png, width=PW, height=PH, background="#ffffff"))
            outs.append((pack, name, png, os.path.join(dest, "%s-%s.jpg" % (pack.slug, name)), cv.words))
    log("rendering %d previews" % len(jobs))
    render.render(jobs, workers=3)
    for pack, name, png, jpg, words in outs:
        q = save_jpg(png, jpg)
        record[os.path.relpath(jpg, pth["out"])] = dict(pack=pack.pid, preview=name, words=words,
                                                         quality=q, bytes=os.path.getsize(jpg))
    with open(os.path.join(pth["work"], "previews.json"), "w", encoding="utf-8") as fh:
        json.dump(record, fh, indent=1, sort_keys=True, ensure_ascii=False)
    log("previews done: %d" % len(record))
