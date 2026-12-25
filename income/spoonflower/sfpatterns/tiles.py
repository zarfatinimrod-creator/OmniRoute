"""Rendering, the print PNG finish, the seam check and the repeat previews.

Rendering goes through design-catalog's Chromium renderer (designcat.render, read-only)."""

import hashlib
import io

import numpy as np
from PIL import Image, ImageCms

# Pillow's built-in sRGB profile (LittleCMS) stamps its creation time into the ICC header
# (bytes 24-35), so two builds a second apart would differ. The date is fixed instead.
_FIXED_ICC_DATE = bytes([0x07, 0xEA, 0, 1, 0, 1, 0, 0, 0, 0, 0, 0])  # 2026-01-01 00:00:00


def srgb_icc():
    raw = bytearray(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
    raw[24:36] = _FIXED_ICC_DATE
    return bytes(raw)


def icc_description(icc_bytes):
    return ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(io.BytesIO(icc_bytes))).strip()


def finish_png(src, dst, dpi=150):
    """A print file from a Chromium capture: 8-bit RGB (no alpha), sRGB profile, DPI in pHYs."""
    with Image.open(src) as im:
        rgb = im.convert("RGB")
    rgb.save(dst, format="PNG", dpi=(dpi, dpi), icc_profile=srgb_icc(), optimize=False, compress_level=9)
    return dst


def seam_stats(rgb):
    """The design-catalog S9 rule on an RGB array: for each axis, the mean difference between
    the last and the first pixel line (where the repeat joins) against the 95th percentile of
    the differences between neighbouring lines inside the tile. Returns
    {"x": (edge, p95), "y": (edge, p95)}."""
    im = np.asarray(rgb).astype(np.float64)
    out = {}
    for name, arr in (("x", im), ("y", im.transpose(1, 0, 2))):
        diffs = np.abs(arr[:, 1:] - arr[:, :-1]).mean(axis=(0, 2))
        edge = float(np.abs(arr[:, -1] - arr[:, 0]).mean())
        out[name] = (edge, float(np.percentile(diffs, 95)))
    return out


def seam_ok(rgb):
    return all(edge <= p95 for edge, p95 in seam_stats(rgb).values())


def repeat_preview(tile, n, factor):
    """n x n copies of the tile, each reduced by an exact integer factor (box filter). With
    the tile size a multiple of the factor, this equals reducing the n x n repeat itself:
    every pixel block lies inside one copy, so nothing at the joins is resampled."""
    w, h = tile.size
    if w % factor or h % factor:
        raise ValueError("tile size must be a multiple of the reduction factor")
    cell = tile.reduce(factor) if factor > 1 else tile.copy()
    cw, ch = cell.size
    out = Image.new("RGB", (cw * n, ch * n))
    for i in range(n):
        for j in range(n):
            out.paste(cell, (i * cw, j * ch))
    return out


def save_preview(img, path):
    img.save(path, format="PNG", optimize=False, compress_level=6)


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


def most_common(cover):
    return sorted(cover.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]


def load_rgb(path):
    with Image.open(path) as im:
        return np.array(im.convert("RGB"))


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
    """The mask-hash render: identical to design-catalog verify S10 and build, so the bits are
    comparable with the Adobe manifest."""
    from designcat import maskhash

    return dict(
        svg=svg, out=out, width=maskhash.SIZE, height=maskhash.SIZE, stretch=True, background="#ffffff"
    )


def hash_bits(png):
    from designcat import maskhash

    return maskhash.mask_bits(load_rgb(png))
