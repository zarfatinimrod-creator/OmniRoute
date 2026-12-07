"""Preview renderer: numpy z-buffer, orthographic camera, Lambert + ambient light, soft
contact shadow, 2x supersampling. The printed-look variant adds 0.2 mm layer banding along
the print Z axis and a small "RENDER" tag (DejaVu Sans, the only font used, never for
geometry). Images are computer renders and are labelled as such in every text.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BG_TOP = np.array([243.0, 242.0, 239.0])
BG_BOTTOM = np.array([223.0, 222.0, 219.0])
COLOURS = {
    "letters": (212, 118, 70),
    "holiday": (58, 128, 172),
    "organizers": (78, 150, 92),
}
AMBIENT = 0.36
TAG_FONT = "DejaVuSans.ttf"  # found by Pillow in the system font folders
CHROMA_MIN = 14  # verify: object pixels have max(rgb) - min(rgb) above this; background is grey


class Item:
    """One mesh in a scene: view-pose vertices, faces, colour, and per-vertex print-Z."""

    def __init__(self, v, f, colour, print_z=None):
        self.v = np.asarray(v, dtype=np.float64)
        self.f = np.asarray(f, dtype=np.int64)
        self.colour = np.asarray(colour, dtype=np.float64)
        self.print_z = None if print_z is None else np.asarray(print_z, dtype=np.float64)


def camera(az, el):
    a, e = math.radians(az), math.radians(el)
    cam = np.array([math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)])
    fwd = -cam
    if el >= 89.9:
        right = np.array([math.cos(a), math.sin(a), 0.0])
    else:
        right = np.cross(fwd, [0.0, 0.0, 1.0])
        right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    return cam, right, up


def _background(w, h):
    t = np.linspace(0.0, 1.0, h)[:, None, None]
    img = BG_TOP * (1 - t) + BG_BOTTOM * t
    return np.repeat(img, w, axis=1)


def _raster(px, py, depth, tri, attr, zbuf, ibuf, abuf, chunk=3_000_000):
    """Fill the z-buffer with triangles given in pixel space. px, py, depth: (m, 3)."""
    hgt, wid = zbuf.shape
    x0 = np.clip(np.floor(px.min(axis=1)).astype(np.int64), 0, wid)
    x1 = np.clip(np.ceil(px.max(axis=1)).astype(np.int64), 0, wid)
    y0 = np.clip(np.floor(py.min(axis=1)).astype(np.int64), 0, hgt)
    y1 = np.clip(np.ceil(py.max(axis=1)).astype(np.int64), 0, hgt)
    bw, bh = x1 - x0, y1 - y0
    keep = (bw > 0) & (bh > 0)
    idx = np.nonzero(keep)[0]
    counts = (bw * bh)[idx]
    # signed area for barycentrics
    ax, ay = px[:, 0], py[:, 0]
    bx, by = px[:, 1], py[:, 1]
    cx, cy = px[:, 2], py[:, 2]
    area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    start = 0
    while start < len(idx):
        csum = np.cumsum(counts[start:])
        stop = start + max(1, int(np.searchsorted(csum, chunk)))
        sel = idx[start:stop]
        cnt = counts[start:stop]
        start = stop
        tri_of = np.repeat(sel, cnt)
        offs = np.arange(cnt.sum()) - np.repeat(np.cumsum(cnt) - cnt, cnt)
        w_of = bw[tri_of]
        xs = x0[tri_of] + offs % w_of
        ys = y0[tri_of] + offs // w_of
        fx, fy = xs + 0.5, ys + 0.5
        ar = area[tri_of]
        w0 = ((bx[tri_of] - fx) * (cy[tri_of] - fy) - (by[tri_of] - fy) * (cx[tri_of] - fx)) / ar
        w1 = ((cx[tri_of] - fx) * (ay[tri_of] - fy) - (cy[tri_of] - fy) * (ax[tri_of] - fx)) / ar
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -1e-9) & (w1 >= -1e-9) & (w2 >= -1e-9)
        if not inside.any():
            continue
        tri_of, xs, ys = tri_of[inside], xs[inside], ys[inside]
        w0, w1, w2 = w0[inside], w1[inside], w2[inside]
        d = w0 * depth[tri_of, 0] + w1 * depth[tri_of, 1] + w2 * depth[tri_of, 2]
        a = w0 * attr[tri_of, 0] + w1 * attr[tri_of, 1] + w2 * attr[tri_of, 2]
        pix = ys * wid + xs
        order = np.lexsort((-d, pix))
        pix, d, tri_of, a = pix[order], d[order], tri_of[order], a[order]
        first = np.ones(len(pix), dtype=bool)
        first[1:] = pix[1:] != pix[:-1]
        pix, d, tri_of, a = pix[first], d[first], tri_of[first], a[first]
        zf = zbuf.reshape(-1)
        win = d > zf[pix]
        pix = pix[win]
        zf[pix] = d[win]
        ibuf.reshape(-1)[pix] = tri_of[win]
        abuf.reshape(-1)[pix] = a[win]


def render(items, az, el, size=(1200, 1200), fit=0.82, ss=2, printed_look=False, tag=False,
           shadow=True, frame=None):
    """Render a list of Items. Returns (PIL RGB image, coverage fraction of object pixels)."""
    w, h = size[0] * ss, size[1] * ss
    cam, right, up = camera(az, el)
    allv = np.vstack([it.v for it in items])
    sx_all, sy_all = allv @ right, allv @ up
    if frame is None:
        frame = (sx_all.min(), sx_all.max(), sy_all.min(), sy_all.max())
    fx0, fx1, fy0, fy1 = frame
    ext_x, ext_y = max(fx1 - fx0, 1e-6), max(fy1 - fy0, 1e-6)
    scale = fit * min(w / ext_x, h / ext_y)
    ccx, ccy = (fx0 + fx1) / 2, (fy0 + fy1) / 2

    def to_px(p):
        return (p @ right - ccx) * scale + w / 2, h / 2 - (p @ up - ccy) * scale

    img = _background(w, h)
    # soft contact shadow: the scene projected on z = 0 along a steep light, blurred
    if shadow:
        light = np.array([-0.18, 0.28, -1.0])
        mask = Image.new("L", (w // ss, h // ss), 0)
        dr = ImageDraw.Draw(mask)
        for it in items:
            p = it.v - np.outer(it.v[:, 2] / light[2], light)
            gx, gy = to_px(p)
            gx, gy = gx / ss, gy / ss
            tris = np.stack([gx[it.f], gy[it.f]], axis=-1)
            for t in tris:
                dr.polygon([tuple(q) for q in t], fill=255)
        rad = max(2.0, 0.012 * min(w, h) / ss)
        mask = mask.filter(ImageFilter.GaussianBlur(rad)).resize((w, h), Image.BILINEAR)
        m = np.asarray(mask, dtype=np.float64)[:, :, None] / 255.0
        img = img * (1.0 - 0.30 * m)

    zbuf = np.full((h, w), -np.inf)
    ibuf = np.full((h, w), -1, dtype=np.int64)
    abuf = np.zeros((h, w))
    colours, shades = [], []
    l1 = -0.45 * right + 0.62 * up + 0.64 * cam
    l1 /= np.linalg.norm(l1)
    l2 = 0.55 * right - 0.05 * up + 0.55 * cam
    l2 /= np.linalg.norm(l2)
    base = 0
    for it in items:
        v, f = it.v, it.f
        n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
        ln = np.linalg.norm(n, axis=1)
        ok = ln > 0
        n[ok] /= ln[ok, None]
        front = (n @ cam) > 1e-6
        f, n = f[front], n[front]
        px, py = to_px(v)
        depth = v @ cam
        attr = it.print_z if it.print_z is not None else v[:, 2]
        tri_px = np.stack([px[f[:, 0]], px[f[:, 1]], px[f[:, 2]]], axis=1)
        tri_py = np.stack([py[f[:, 0]], py[f[:, 1]], py[f[:, 2]]], axis=1)
        tri_d = np.stack([depth[f[:, 0]], depth[f[:, 1]], depth[f[:, 2]]], axis=1)
        tri_a = np.stack([attr[f[:, 0]], attr[f[:, 1]], attr[f[:, 2]]], axis=1)
        zb = np.full((h, w), -np.inf)
        ib = np.full((h, w), -1, dtype=np.int64)
        ab = np.zeros((h, w))
        _raster(tri_px, tri_py, tri_d, None, tri_a, zb, ib, ab)
        win = zb > zbuf
        zbuf[win] = zb[win]
        ibuf[win] = ib[win] + base
        abuf[win] = ab[win]
        shade = AMBIENT + 0.62 * np.clip(n @ l1, 0, None) + 0.22 * np.clip(n @ l2, 0, None)
        shades.append(shade)
        colours.append(np.repeat(it.colour[None, :], len(f), axis=0))
        base += len(f)
    obj = ibuf >= 0
    if base:
        shade = np.concatenate(shades)
        col = np.concatenate(colours)
        s = shade[ibuf[obj]]
        if printed_look:
            period = 0.2 * scale
            amp = 0.10 * float(np.clip((period - 2.0) / 4.0, 0.0, 1.0))
            band = 1.0 - amp * (0.5 + 0.5 * np.cos(2 * math.pi * abuf[obj] / 0.2))
            s = s * band
        img[obj] = np.clip(col[ibuf[obj]] * s[:, None], 0, 255)
        # thin dark outline where depth jumps (silhouettes, steps)
        z = np.where(obj, zbuf, zbuf[obj].min() - 50.0 if obj.any() else 0.0)
        jump = np.zeros_like(obj)
        thr = 1.2 / scale * ss * 2
        jump[:, 1:] |= np.abs(z[:, 1:] - z[:, :-1]) > thr
        jump[1:, :] |= np.abs(z[1:, :] - z[:-1, :]) > thr
        wide = jump.copy()  # two supersampled pixels wide, so low steps (raised text) show
        wide[:, 1:] |= jump[:, :-1]
        wide[1:, :] |= jump[:-1, :]
        img[wide & obj] *= 0.66
    out = img.reshape(h // ss, ss, w // ss, ss, 3).mean(axis=(1, 3))
    im = Image.fromarray(np.clip(np.rint(out), 0, 255).astype(np.uint8), "RGB")
    if tag:
        im = add_tag(im)
    cov = float(obj.reshape(h // ss, ss, w // ss, ss).any(axis=(1, 3)).mean())
    return im, cov


def add_tag(im, text="RENDER"):
    """Small grey label in the lower right corner."""
    dr = ImageDraw.Draw(im)
    size = max(12, im.size[1] // 50)
    font = ImageFont.truetype(TAG_FONT, size)
    l, t, r, b = dr.textbbox((0, 0), text, font=font)
    pad = size // 2
    x1, y1 = im.size[0] - pad, im.size[1] - pad
    x0, y0 = x1 - (r - l) - 2 * pad, y1 - (b - t) - 2 * pad
    dr.rectangle([x0, y0, x1, y1], fill=(250, 250, 250), outline=(150, 150, 150))
    dr.text((x0 + pad - l, y0 + pad - t), text, fill=(70, 70, 70), font=font)
    return im


def object_bbox_fraction(im):
    """Area fraction of the frame covered by the bounding box of coloured (object) pixels."""
    a = np.asarray(im.convert("RGB"), dtype=np.int16)
    chroma = a.max(axis=2) - a.min(axis=2)
    ys, xs = np.nonzero(chroma > CHROMA_MIN)
    if len(xs) == 0:
        return 0.0
    return float((xs.max() - xs.min() + 1) * (ys.max() - ys.min() + 1)) / (a.shape[0] * a.shape[1])


def pad_to(im, size):
    """Place an image on a larger canvas with the same background gradient (centred)."""
    w, h = size
    bg = Image.fromarray(np.clip(np.rint(_background(w, h)), 0, 255).astype(np.uint8), "RGB")
    if im.size[1] != h:
        k = h / im.size[1]
        im = im.resize((round(im.size[0] * k), h), Image.LANCZOS)
    bg.paste(im, ((w - im.size[0]) // 2, 0))
    return bg
