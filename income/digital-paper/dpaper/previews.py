"""The four product previews of a pack, 1200 x 800 (Creative Fabrica asks for 3:2 and recommends
1200 x 800). No text, no logo, no price: only the papers.

1 grid    all six colourways side by side
2 repeat  one paper repeated 2 x 2, the four copies meeting in the middle (seam proof)
3 mockup  a scrapbook page, a layered card and a gift tag covered with the papers, drawn here
4 swatch  one paper large enough to see the detail

Every function takes the finished sheets (PIL RGB images, 3600 x 3600) and returns an RGB image.
Shapes are drawn at twice the size and reduced, so rotated edges stay smooth."""

import math
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

W, H = 1200, 800
SS = 2  # supersampling factor
BACKDROP = (243, 240, 235)


def _shadow(layer, offset=(0, 10), blur=14, opacity=0.32):
    """A soft drop shadow for an RGBA layer: (shadow RGBA, offset)."""
    a = layer.getchannel("A")
    pad = blur * 3
    big = Image.new("L", (a.width + 2 * pad, a.height + 2 * pad), 0)
    big.paste(a, (pad, pad))
    big = big.filter(ImageFilter.GaussianBlur(blur))
    big = big.point(lambda v: int(v * opacity))
    sh = Image.new("RGBA", big.size, (40, 32, 24, 0))
    sh.putalpha(big)
    return sh, (offset[0] - pad, offset[1] - pad)


def _place(canvas, layer, centre, angle=0.0, shadow=True, blur=14, offset=(0, 10), opacity=0.32):
    """Rotate an RGBA layer about its centre and paste it centred at `centre`, with a shadow."""
    if angle:
        layer = layer.rotate(angle, resample=Image.BICUBIC, expand=True)
    x = int(round(centre[0] - layer.width / 2))
    y = int(round(centre[1] - layer.height / 2))
    if shadow:
        sh, (dx, dy) = _shadow(layer, (offset[0] * SS, offset[1] * SS), blur * SS, opacity)
        canvas.alpha_composite(sh, (x + dx, y + dy)) if x + dx >= 0 and y + dy >= 0 else _paste_any(canvas, sh, x + dx, y + dy)
    _paste_any(canvas, layer, x, y)


def _paste_any(canvas, layer, x, y):
    """alpha_composite that accepts negative or overflowing positions (clips the layer)."""
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(canvas.width, x + layer.width), min(canvas.height, y + layer.height)
    if x1 <= x0 or y1 <= y0:
        return
    crop = layer.crop((x0 - x, y0 - y, x1 - x, y1 - y))
    canvas.alpha_composite(crop, (x0, y0))


def _paper(sheet, size, region=None):
    """A piece of paper `size` (w, h) px cut from a sheet. `region` (x0, y0, x1, y1) in sheet
    pixels; default: the top-left part at the scale of the scrapbook page."""
    if region is None:
        region = (0, 0, sheet.width, sheet.height)
    return sheet.crop(region).resize(size, Image.LANCZOS).convert("RGBA")


def grid(sheets):
    """All colourways, 3 x 2, each showing the middle two thirds of its sheet."""
    canvas = Image.new("RGBA", (W * SS, H * SS), BACKDROP + (255,))
    side, gap = 344, 30
    left = (W - (3 * side + 2 * gap)) // 2
    top = (H - (2 * side + gap)) // 2
    for i, sh in enumerate(sheets[:6]):
        c, r = i % 3, i // 3
        m = sh.width // 6
        sw = _paper(sh, (side * SS, side * SS), (m, m, sh.width - m, sh.height - m))
        cx = (left + c * (side + gap) + side / 2) * SS
        cy = (top + r * (side + gap) + side / 2) * SS
        _place(canvas, sw, (cx, cy), 0, blur=8, offset=(0, 6), opacity=0.28)
    return canvas.convert("RGB").resize((W, H), Image.LANCZOS)


def repeat_2x2(sheet):
    """Four copies of one sheet, 600 px each, edge to edge; the middle 800 rows of the 1200 px
    square, so the four corners meet in the centre of the preview."""
    cell = sheet.resize((600, 600), Image.LANCZOS)
    big = Image.new("RGB", (1200, 1200))
    for x in (0, 600):
        for y in (0, 600):
            big.paste(cell, (x, y))
    return big.crop((0, 200, 1200, 1000))


def swatch(sheet):
    """One paper at half its pixel size, the middle 1200 x 800."""
    half = sheet.resize((sheet.width // 2, sheet.height // 2), Image.LANCZOS)
    x0 = (half.width - W) // 2
    y0 = (half.height - H) // 2
    return half.crop((x0, y0, x0 + W, y0 + H))


def _surface(seed):
    """A warm linen desk: a flat colour with a faint woven grain (deterministic)."""
    rnd = np.random.default_rng(seed)
    w, h = W * SS, H * SS
    base = np.empty((h, w, 3), np.float64)
    base[:] = (233, 228, 220)
    rows = rnd.normal(0, 1.6, (h, 1))
    cols = rnd.normal(0, 1.6, (1, w))
    grain = np.repeat(rows, w, axis=1) + np.repeat(cols, h, axis=0) + rnd.normal(0, 1.0, (h, w))
    img = np.clip(base + grain[:, :, None], 0, 255).astype(np.uint8)
    return Image.fromarray(img, "RGB").filter(ImageFilter.GaussianBlur(0.6)).convert("RGBA")


def _solid(size, colour):
    return Image.new("RGBA", size, tuple(colour) + (255,))


def _mat(inner, border, colour=(252, 250, 246)):
    """`inner` (RGBA) mounted on a plain mat `border` px wide."""
    m = _solid((inner.width + 2 * border, inner.height + 2 * border), colour)
    m.alpha_composite(inner, (border, border))
    return m


def _journal_card(size, colour, line_colour):
    """A blank journaling card: a solid card with thin ruled lines and no writing."""
    card = _solid(size, colour)
    d = ImageDraw.Draw(card)
    w, h = size
    top, step = int(h * 0.28), int(h * 0.13)
    y = top
    while y < h - step * 0.6:
        d.line([(int(w * 0.1), y), (int(w * 0.9), y)], fill=tuple(line_colour) + (255,), width=max(2, SS))
        y += step
    return card


def _tag(paper, hole_colour):
    """A gift tag: the top corners clipped, a punched hole with an eyelet ring."""
    w, h = paper.size
    cut = int(w * 0.26)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).polygon([(cut, 0), (w - cut, 0), (w, cut), (w, h), (0, h), (0, cut)], fill=255)
    r = int(w * 0.09)
    cx, cy = w // 2, int(cut * 0.95)
    tag = paper.copy()
    d = ImageDraw.Draw(tag)
    d.ellipse([cx - r - 7 * SS, cy - r - 7 * SS, cx + r + 7 * SS, cy + r + 7 * SS], fill=tuple(hole_colour) + (255,))
    ImageDraw.Draw(mask).ellipse([cx - r, cy - r, cx + r, cy + r], fill=0)
    tag.putalpha(ImageChops.multiply(tag.getchannel("A"), mask))
    return tag, (cx, cy)


def _tape(paper, angle_seed):
    """A strip of washi tape: the paper at 85 % opacity with zigzag torn ends."""
    w, h = paper.size
    mask = Image.new("L", (w, h), 0)
    teeth = 7
    pts = []
    for i in range(teeth + 1):
        pts.append((int((i % 2) * h * 0.08), int(i * h / teeth)))
    right = [(w - x, y) for x, y in reversed(pts)]
    ImageDraw.Draw(mask).polygon(pts + right, fill=int(255 * 0.86))
    tape = paper.copy()
    tape.putalpha(mask)
    return tape


def _button(radius, colour):
    """A sewing button with four holes."""
    s = radius * 2
    b = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(b)
    d.ellipse([0, 0, s - 1, s - 1], fill=tuple(colour) + (255,))
    rim = max(2, radius // 9)
    shade = tuple(max(0, c - 28) for c in colour) + (255,)
    d.ellipse([rim * 2, rim * 2, s - 1 - rim * 2, s - 1 - rim * 2], outline=shade, width=rim)
    hr = max(2, radius // 7)
    for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        cx, cy = radius + dx * radius * 0.28, radius + dy * radius * 0.28
        d.ellipse([cx - hr, cy - hr, cx + hr, cy + hr], fill=shade)
    return b


def _string(canvas, points, colour, width):
    """A thin twine line through `points` (smoothed)."""
    d = ImageDraw.Draw(canvas)
    pts = []
    for i in range(len(points) - 1):
        (x0, y0), (x1, y1) = points[i], points[i + 1]
        for t in range(12):
            u = t / 12
            pts.append((x0 + (x1 - x0) * u, y0 + (y1 - y0) * u + math.sin(u * math.pi) * 6 * SS))
    pts.append(points[-1])
    d.line(pts, fill=tuple(colour) + (255,), width=width, joint="curve")


def mockup(sheets, accent, ink, seed=0):
    """A scrapbook page (paper 1), a journaling card on it, a layered card (papers 2 and 3), a gift
    tag (paper 4), washi tape (paper 5) and a button in the pack's accent colour. Scale: the
    12 in page is 640 px, so every paper shows its motif at the same size as on the page."""
    rnd = random.Random(seed)
    canvas = _surface(seed)
    px_per_in = 640 / 12.0
    S = SS

    def piece(sheet, w_in, h_in, x_in=0.0, y_in=0.0):
        sp = sheet.width / 12.0  # sheet pixels per inch
        region = (int(x_in * sp), int(y_in * sp), int((x_in + w_in) * sp), int((y_in + h_in) * sp))
        return _paper(sheet, (int(w_in * px_per_in * S), int(h_in * px_per_in * S)), region)

    # 1. the page
    page = piece(sheets[0], 12, 12)
    # a journaling card and a matted panel on the page
    jc = _journal_card((int(3.4 * px_per_in * S), int(4.4 * px_per_in * S)), (251, 248, 242), ink)
    page_layer = page.copy()
    panel = _mat(piece(sheets[5], 4.6, 3.4, 3.0, 3.0), int(0.18 * px_per_in * S))
    sh_panel, d_panel = _shadow(panel, (0, 4 * S), 6 * S, 0.30)
    px, py = int(5.6 * px_per_in * S), int(1.4 * px_per_in * S)
    page_layer.alpha_composite(sh_panel, (px + d_panel[0], py + d_panel[1]))
    page_layer.alpha_composite(panel, (px, py))
    jcr = jc.rotate(4, resample=Image.BICUBIC, expand=True)
    sh_jc, d_jc = _shadow(jcr, (0, 4 * S), 6 * S, 0.30)
    jx, jy = int(1.2 * px_per_in * S), int(5.4 * px_per_in * S)
    page_layer.alpha_composite(sh_jc, (jx + d_jc[0], jy + d_jc[1]))
    page_layer.alpha_composite(jcr, (jx, jy))
    tape1 = _tape(piece(sheets[4], 2.6, 0.75, 1.0, 1.0), rnd.random()).rotate(-8, resample=Image.BICUBIC, expand=True)
    page_layer.alpha_composite(tape1, (jx + int(0.6 * px_per_in * S), jy - int(0.25 * px_per_in * S)))
    btn = _button(int(0.42 * px_per_in * S), accent)
    sh_b, d_b = _shadow(btn, (0, 3 * S), 4 * S, 0.35)
    bx, by = int(7.6 * px_per_in * S), int(8.6 * px_per_in * S)
    page_layer.alpha_composite(sh_b, (bx + d_b[0], by + d_b[1]))
    page_layer.alpha_composite(btn, (bx, by))
    _place(canvas, page_layer, (410 * S, 400 * S), angle=3.5, blur=16, offset=(0, 10), opacity=0.30)

    # 2. a layered card: paper 2 front, a matted panel of paper 3
    card = piece(sheets[1], 4.25, 5.5)
    inner = _mat(piece(sheets[2], 3.0, 4.2, 2.0, 2.0), int(0.14 * px_per_in * S))
    card.alpha_composite(inner, ((card.width - inner.width) // 2, (card.height - inner.height) // 2))
    _place(canvas, card, (935 * S, 285 * S), angle=-7, blur=12, offset=(2, 9), opacity=0.32)

    # 3. a gift tag of paper 4 with a twine string
    tag, hole = _tag(piece(sheets[3], 2.5, 4.4, 4.0, 4.0), (236, 230, 220))
    tag_angle = 13
    t_centre = (925 * S, 615 * S)
    _place(canvas, tag, t_centre, angle=tag_angle, blur=10, offset=(2, 7), opacity=0.32)
    a = math.radians(tag_angle)
    hx, hy = hole[0] - tag.width / 2, hole[1] - tag.height / 2
    hole_xy = (t_centre[0] + hx * math.cos(a) + hy * math.sin(a), t_centre[1] - hx * math.sin(a) + hy * math.cos(a))
    _string(canvas, [hole_xy, (hole_xy[0] + 70 * S, hole_xy[1] - 30 * S), (W * S + 20 * S, hole_xy[1] - 10 * S)],
            (176, 146, 106), 3 * S)

    # 4. a loose strip of washi tape on the desk
    tape2 = _tape(piece(sheets[4], 3.2, 0.8, 5.0, 6.0), rnd.random())
    _place(canvas, tape2, (745 * S, 735 * S), angle=-16, shadow=True, blur=4, offset=(0, 2), opacity=0.18)
    return canvas.convert("RGB").resize((W, H), Image.LANCZOS)
