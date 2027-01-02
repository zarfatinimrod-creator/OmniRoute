"""Checks on finished files: alpha, size, DPI, clear margin, contrast, near-duplicates."""
import hashlib
import json
import os

import numpy as np
from PIL import Image


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def alpha_values(path):
    """The distinct alpha values of a PNG (a file without alpha gives [255])."""
    with Image.open(path) as im:
        if "A" not in im.getbands():
            return [255]
        a = np.array(im.getchannel("A"))
    return sorted(int(v) for v in np.unique(a))


def png_dpi(path):
    """The DPI a PNG records in its pHYs chunk (None when it has none)."""
    with Image.open(path) as im:
        dpi = im.info.get("dpi")
    return None if dpi is None else (float(dpi[0]), float(dpi[1]))


def save_png_dpi(im, path, dpi):
    """Save with a pHYs chunk that reads back as at least `dpi` (300 dpi is 11811.02 pixels
    per metre; 11811 would read back as 299.9994, so the count is rounded up)."""
    import math

    ppm = math.ceil(dpi / 0.0254)
    im.save(path, format="PNG", dpi=(ppm * 0.0254, ppm * 0.0254), optimize=False, compress_level=9)


def clear_margin(path, background):
    """For each side, how many pixel rows or columns from that edge hold only the background
    colour (exact match). Returns {'left', 'top', 'right', 'bottom'}."""
    with Image.open(path) as im:
        rgb = np.array(im.convert("RGB")).astype(np.int16)
    bg = np.array([int(background[i:i + 2], 16) for i in (1, 3, 5)], dtype=np.int16)
    other = (rgb != bg[None, None, :]).any(axis=2)
    cols = np.where(other.any(axis=0))[0]
    rows = np.where(other.any(axis=1))[0]
    h, w = other.shape
    if len(cols) == 0:
        return {"left": w, "top": h, "right": w, "bottom": h}
    return {"left": int(cols[0]), "top": int(rows[0]), "right": int(w - 1 - cols[-1]), "bottom": int(h - 1 - rows[-1])}


def luminance(rgb):
    """WCAG relative luminance of sRGB values in 0..255 (array of shape (..., 3))."""
    c = np.asarray(rgb, dtype=np.float64) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]


def contrast(l1, l2):
    hi, lo = np.maximum(l1, l2), np.minimum(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def hex_rgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def low_contrast_share(path, garment_hex, ratio=3.0, sample=600):
    """The share of a print file's opaque pixels whose contrast with the garment colour is
    below `ratio` (the art is scaled to `sample` px first)."""
    with Image.open(path) as im:
        im = im.convert("RGBA")
        im.thumbnail((sample, sample), Image.NEAREST)
        a = np.array(im)
    opaque = a[:, :, 3] == 255
    if not opaque.any():
        return 0.0
    lum = luminance(a[:, :, :3][opaque])
    g = luminance(np.array(hex_rgb(garment_hex)))
    return float((contrast(lum, g) < ratio).mean())


def ink_groups(path, sample=600, near=12, floor=0.005):
    """The inks of a transparent print file: [(hex, share of opaque pixels, luminance)],
    largest first. Colours within `near` per channel of a larger ink count as that ink (edge
    pixels); inks under `floor` of the opaque pixels are left out."""
    with Image.open(path) as im:
        im = im.convert("RGBA")
        im.thumbnail((sample, sample), Image.NEAREST)
        a = np.array(im)
    rgb = a[:, :, :3][a[:, :, 3] == 255].reshape(-1, 3)
    if len(rgb) == 0:
        return []
    cols, counts = np.unique(rgb, axis=0, return_counts=True)
    groups = []  # [rgb, count]
    for i in counts.argsort()[::-1]:
        c = cols[i].astype(int)
        for g in groups:
            if np.abs(g[0] - c).max() <= near:
                g[1] += int(counts[i])
                break
        else:
            groups.append([c, int(counts[i])])
    total = float(len(rgb))
    out = []
    for c, n in groups:
        if n / total >= floor:
            out.append(("#%02x%02x%02x" % tuple(int(v) for v in c), n / total, float(luminance(c))))
    return out


# ------------------------------------------------------------------ near-duplicates


def catalog_hashes(catalog_dir):
    """{id: (bits, is_pattern)} for every file of a design-catalog build, from its
    manifest.json. Each file's sha256 is checked against the manifest first, so the hashes
    belong to the files that are really there."""
    from designcat import maskhash

    with open(os.path.join(catalog_dir, "manifest.json"), encoding="utf-8") as fh:
        man = json.load(fh)
    out = {}
    for fid, e in man["files"].items():
        path = os.path.join(catalog_dir, e["file"])
        if not os.path.isfile(path) or sha256(path) != e["sha256"]:
            raise SystemExit("catalogue file changed or missing: %s" % e["file"])
        out[fid] = (maskhash.from_hex(e["mask_hash"]), e["kind"] == "pattern")
    return out, man


def bits_of(path):
    """The catalogue mask hash of a 256 x 256 render."""
    from designcat import maskhash

    with Image.open(path) as im:
        return maskhash.mask_bits(np.array(im.convert("RGB")))


def bits_of_image(path):
    """The catalogue mask hash of any image file, resized to 256 x 256 over white with
    Pillow (how anyone holding only the finished file would compute it)."""
    from designcat import maskhash

    with Image.open(path) as im:
        im = im.convert("RGBA")
        white = Image.new("RGBA", im.size, (255, 255, 255, 255))
        im = Image.alpha_composite(white, im).convert("RGB").resize((maskhash.SIZE, maskhash.SIZE), Image.LANCZOS)
        return maskhash.mask_bits(np.array(im))


def distance(a, b, shifts=False):
    """The catalogue distance, both ways round (variants of each)."""
    from designcat import maskhash

    return min(maskhash.distance(a, b, shifts=shifts), maskhash.distance(b, a, shifts=shifts))


def closest(bits, others, skip=()):
    """(distance, id) of the nearest file in others {id: (bits, is_pattern)}."""
    best = (10 ** 6, None)
    for fid, (ob, pattern) in sorted(others.items()):
        if fid in skip:
            continue
        d = distance(bits, ob, shifts=pattern)
        if d < best[0]:
            best = (d, fid)
    return best


def pairwise_min(hashes):
    """(distance, a, b) of the closest pair in {name: bits}."""
    names = sorted(hashes)
    best = (10 ** 6, None, None)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            d = distance(hashes[a], hashes[b])
            if d < best[0]:
                best = (d, a, b)
    return best
