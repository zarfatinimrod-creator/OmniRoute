"""Sheets, rendering, the seam check and the file finish (JPG / PNG with 300 DPI).

Rendering goes through design-catalog's Chromium renderer (designcat.render, read-only); the
mask hash is design-catalog's (designcat.maskhash)."""

import hashlib
import io
import re

import numpy as np
from PIL import Image, ImageCms

SHEET_PX = 3600  # 12 in at 300 DPI
DPI = 300
TILE_PX = 1800  # longest side of the seamless PNG tile (6 in at 300 DPI)
JPEG_QUALITY = 93

# Pillow's built-in sRGB profile (LittleCMS) stamps its creation time into the ICC header
# (bytes 24-35); the date is fixed so two builds give the same bytes.
_FIXED_ICC_DATE = bytes([0x07, 0xEA, 0, 1, 0, 1, 0, 0, 0, 0, 0, 0])  # 2026-01-01 00:00:00


def srgb_icc():
    raw = bytearray(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
    raw[24:36] = _FIXED_ICC_DATE
    return bytes(raw)


def icc_description(icc_bytes):
    return ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(io.BytesIO(icc_bytes))).strip()


SVG_OPEN = re.compile(r"<svg\b[^>]*>", re.S)


def svg_size(svg_text):
    m = re.search(r'viewBox="0 0 ([0-9.]+) ([0-9.]+)"', svg_text)
    if not m:
        raise ValueError("no viewBox")
    return float(m.group(1)), float(m.group(2))


def repeat_svg(svg_text, nx, ny):
    """An SVG holding nx x ny copies of one seamless tile, side by side (a symbol drawn with
    <use>; the symbol's viewBox clips each copy to its own tile)."""
    if (nx, ny) == (1, 1):
        return svg_text
    w, h = svg_size(svg_text)
    body = SVG_OPEN.split(re.sub(r"^<\?xml[^>]*\?>\s*", "", svg_text), maxsplit=1)[1]
    body = body.rsplit("</svg>", 1)[0]
    W, H = w * nx, h * ny
    out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" version="1.1" '
        'width="%g" height="%g" viewBox="0 0 %g %g">' % (W, H, W, H),
        '<defs><symbol id="tile" viewBox="0 0 %g %g">' % (w, h),
        body.strip(),
        "</symbol></defs>",
    ]
    for j in range(ny):
        for i in range(nx):
            out.append('<use href="#tile" xlink:href="#tile" x="%g" y="%g" width="%g" height="%g"/>' % (i * w, j * h, w, h))
    out.append("</svg>")
    return "\n".join(out) + "\n"


def tile_px(svg_text, longest=TILE_PX):
    """Pixel size of the PNG tile: the longest side `longest`, the other in exact proportion."""
    w, h = svg_size(svg_text)
    if w >= h:
        out = (longest, round(longest * h / w))
    else:
        out = (round(longest * w / h), longest)
    if abs(out[0] / out[1] - w / h) > 1e-9:
        raise ValueError("tile does not scale to whole pixels")
    return out


def joins(size, n):
    """Pixel positions where copies meet inside a sheet of n copies (the wrap join excluded)."""
    if size % n:
        raise ValueError("copies must meet on whole pixels")
    return [size * k // n for k in range(1, n)]


def seam_stats(rgb, joins_x=(), joins_y=()):
    """design-catalog's S9 rule (verify.py, render_checks) on an RGB array, extended to the
    joins inside a sheet of several copies. For each axis: the mean difference across the
    wrap join (last line against first line) and across each inner join, against the 95th
    percentile of the differences between all neighbouring lines. Returns
    {"x": (worst join, p95), "y": (worst join, p95)}."""
    im = np.asarray(rgb).astype(np.int16)  # int16 holds every difference of two 8-bit values
    out = {}
    for name, arr, inner in (("x", im, joins_x), ("y", im.transpose(1, 0, 2), joins_y)):
        diffs = np.abs(arr[:, 1:] - arr[:, :-1]).mean(axis=(0, 2), dtype=np.float64)
        worst = float(np.abs(arr[:, -1] - arr[:, 0]).mean(dtype=np.float64))
        for j in inner:
            worst = max(worst, float(diffs[j - 1]))
        out[name] = (worst, float(np.percentile(diffs, 95)))
    return out


def seam_ratio(stats):
    """Worst join / p95 over both axes (at most 1.0 passes)."""
    return max(edge / p95 if p95 > 0 else (0.0 if edge == 0 else float("inf")) for edge, p95 in stats.values())


def seam_ok(rgb, joins_x=(), joins_y=()):
    return seam_ratio(seam_stats(rgb, joins_x, joins_y)) <= 1.0


def tiled(img, nx, ny):
    """nx x ny copies of a PIL image, edge to edge."""
    w, h = img.size
    out = Image.new("RGB", (w * nx, h * ny))
    for i in range(nx):
        for j in range(ny):
            out.paste(img, (i * w, j * h))
    return out


def save_jpg(src_png, dst, quality=JPEG_QUALITY):
    """The sheet: 8-bit RGB JPEG, 300 DPI in the JFIF header, sRGB profile, no chroma
    subsampling (keeps thin coloured lines crisp)."""
    with Image.open(src_png) as im:
        rgb = im.convert("RGB")
    rgb.save(dst, format="JPEG", quality=quality, subsampling=0, dpi=(DPI, DPI), icc_profile=srgb_icc(),
             optimize=True)
    return dst


def save_png(src_png, dst):
    """The seamless tile: 8-bit RGB PNG, 300 DPI in pHYs, sRGB profile."""
    with Image.open(src_png) as im:
        rgb = im.convert("RGB")
    rgb.save(dst, format="PNG", dpi=(DPI, DPI), icc_profile=srgb_icc(), optimize=False, compress_level=9)
    return dst


def load_rgb(path):
    with Image.open(path) as im:
        return np.array(im.convert("RGB"))


def coverage(rgb, colours):
    """Share of the pixels nearest to each colour (antialiased pixels go to the nearest one)."""
    arr = np.asarray(rgb).reshape(-1, 3).astype(np.int64)
    keys, n = np.unique((arr[:, 0] << 16) | (arr[:, 1] << 8) | arr[:, 2], return_counts=True)
    uniq = np.stack([(keys >> 16) & 255, (keys >> 8) & 255, keys & 255], axis=1)
    pal = np.array([[int(c[i : i + 2], 16) for i in (1, 3, 5)] for c in colours], dtype=np.int64)
    nearest = ((uniq[:, None, :] - pal[None, :, :]) ** 2).sum(axis=2).argmin(axis=1)
    counts = np.bincount(nearest, weights=n, minlength=len(colours))
    total = counts.sum()
    return {c: float(counts[i]) / total for i, c in enumerate(colours)}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def render(jobs, workers=3):
    """Render SVGs to PNG with design-catalog's Chromium renderer."""
    from designcat import render as dc_render

    dc_render.render(jobs, workers=workers)


def hash_job(svg, out):
    """The mask-hash render, identical to design-catalog's build and verify S10, so the bits
    compare with the Adobe manifest and the Spoonflower manifest."""
    from designcat import maskhash

    return dict(svg=svg, out=out, width=maskhash.SIZE, height=maskhash.SIZE, stretch=True, background="#ffffff")


def hash_bits(png):
    from designcat import maskhash

    return maskhash.mask_bits(load_rgb(png))
