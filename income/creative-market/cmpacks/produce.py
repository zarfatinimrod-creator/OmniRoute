"""Pack files from a tile SVG: the Chromium renders, the JPG and PNG finish, the seam check and
the flat-SVG check. Rendering goes through design-catalog's renderer (designcat.render)."""

import io
import re

import numpy as np
from PIL import Image, ImageCms

JPG_PX = 3600
PNG_PX = 1200
SVG_PX = 1200
DPI = 300
JPG_QUALITY = 92

# Pillow's sRGB profile (LittleCMS) stamps its creation time into the ICC header (bytes 24-35);
# the date is fixed so two builds give the same bytes.
_FIXED_ICC_DATE = bytes([0x07, 0xEA, 0, 1, 0, 1, 0, 0, 0, 0, 0, 0])  # 2026-01-01 00:00:00


def srgb_icc():
    raw = bytearray(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
    raw[24:36] = _FIXED_ICC_DATE
    return bytes(raw)


def icc_description(icc_bytes):
    return ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(io.BytesIO(icc_bytes))).strip()


def finish_jpg(src_png, dst, quality=JPG_QUALITY, dpi=DPI):
    """JPG from a Chromium capture: RGB, sRGB profile, DPI in the JFIF header, no chroma
    subsampling (thin lines keep their colour)."""
    with Image.open(src_png) as im:
        rgb = im.convert("RGB")
    rgb.save(dst, format="JPEG", quality=quality, subsampling=0, optimize=True,
             dpi=(dpi, dpi), icc_profile=srgb_icc())
    return dst


def finish_png(src_png, dst, dpi=DPI):
    with Image.open(src_png) as im:
        rgb = im.convert("RGB")
    rgb.save(dst, format="PNG", dpi=(dpi, dpi), icc_profile=srgb_icc(), compress_level=9)
    return dst


def seam_stats(rgb):
    """design-catalog's S9 rule on an RGB array: for each axis, the mean difference between
    the last and the first pixel line (where the repeat joins) against the 95th percentile of
    the differences between neighbouring lines inside the tile.
    Returns {"x": (edge, p95), "y": (edge, p95)}."""
    im = np.asarray(rgb).astype(np.float64)
    out = {}
    for name, arr in (("x", im), ("y", im.transpose(1, 0, 2))):
        diffs = np.abs(arr[:, 1:] - arr[:, :-1]).mean(axis=(0, 2))
        edge = float(np.abs(arr[:, -1] - arr[:, 0]).mean())
        out[name] = (edge, float(np.percentile(diffs, 95)))
    return out


def seam_ok(rgb):
    return all(edge <= p95 for edge, p95 in seam_stats(rgb).values())


def repeat(tile, nx, ny):
    """nx x ny copies of a PIL image, edge to edge."""
    w, h = tile.size
    out = Image.new("RGB", (w * nx, h * ny))
    for j in range(ny):
        for i in range(nx):
            out.paste(tile, (i * w, j * h))
    return out


FORBIDDEN_SVG = re.compile(
    r"<(image|use|filter|mask|clipPath|foreignObject|script|style|pattern|text)\b|"
    r"xlink:href|\bhref=|data:|url\(",
    re.I,
)


def svg_problems(svg_text):
    """Why an SVG is not a flat vector tile (empty list when it is): no embedded or linked
    images, no filters, masks, clip paths, patterns, scripts, styles or text."""
    found = sorted({m.group(0).lower() for m in FORBIDDEN_SVG.finditer(svg_text)})
    return found


def image_diff(a, b):
    """Mean absolute difference (0-255) and the share of pixels that differ by more than 48
    in any channel, between two same-size RGB images."""
    x = np.asarray(a.convert("RGB")).astype(np.int16)
    y = np.asarray(b.convert("RGB")).astype(np.int16)
    if x.shape != y.shape:
        raise ValueError("sizes differ: %s %s" % (x.shape, y.shape))
    d = np.abs(x - y)
    return float(d.mean()), float((d.max(axis=2) > 48).mean())
