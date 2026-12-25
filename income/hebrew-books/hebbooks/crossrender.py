"""Cross-render check: our HarfBuzz path rendering of a Hebrew run against headless
Chromium's rendering of the same text in the same font file (acceptance checks 4 and 18).

Both renderings are drawn at the same scale (SIZE pixels per em), reduced to their ink,
cropped to the ink box and compared by intersection over union (IoU), taking the best of
small shifts (up to 4 px) after aligning the top-left corners of the ink boxes; nothing is
rescaled. The mirror check flips Chromium's image left to right: a letter drawn the right
way round overlaps the true render more than the mirror does.
"""
import json
import os
import shutil
import subprocess
import tempfile

import numpy as np
from PIL import Image

from . import data

SCRIPT = os.path.join(data.CODE, "tools", "crossrender.cjs")
SIZE = 400          # pixels per em for both renderings


class CrossRenderError(RuntimeError):
    pass


def available():
    return shutil.which("node") is not None


def ours(font, text, px=None):
    """Binary image (numpy bool) of the run's outlines, nonzero winding, y down."""
    px = px or SIZE
    contours = font.outline(text)
    s = px / float(font.upem)
    pts = [[(x * s, -y * s) for x, y in poly] for poly in contours]
    xs = [p[0] for poly in pts for p in poly]
    ys = [p[1] for poly in pts for p in poly]
    x0, y0 = min(xs) - 2, min(ys) - 2
    w, h = int(max(xs) - x0 + 3), int(max(ys) - y0 + 3)
    edges = []
    for poly in pts:
        for i in range(len(poly)):
            (ax, ay), (bx, by) = poly[i], poly[(i + 1) % len(poly)]
            if ay != by:
                edges.append((ax - x0, ay - y0, bx - x0, by - y0))
    e = np.array(edges, dtype=float)
    img = np.zeros((h, w), dtype=bool)
    xs_pix = np.arange(w) + 0.5
    for row in range(h):
        yc = row + 0.5
        lo, hi = np.minimum(e[:, 1], e[:, 3]), np.maximum(e[:, 1], e[:, 3])
        hit = (lo <= yc) & (yc < hi)
        if not hit.any():
            continue
        sub = e[hit]
        t = (yc - sub[:, 1]) / (sub[:, 3] - sub[:, 1])
        xc = sub[:, 0] + t * (sub[:, 2] - sub[:, 0])
        d = np.where(sub[:, 3] > sub[:, 1], 1, -1)
        order = np.argsort(xc)
        xc, d = xc[order], d[order]
        # winding of a pixel = sum of directions of crossings to its right
        right = np.concatenate([np.cumsum(d[::-1])[::-1], [0]])
        idx = np.searchsorted(xc, xs_pix)
        img[row] = right[idx] != 0
    return img


def load_ink(path):
    gray = np.asarray(Image.open(path).convert("L"))
    return gray < 128


def crop(img):
    rows, cols = np.where(img)
    if not len(rows):
        raise CrossRenderError("empty image")
    return img[rows.min():rows.max() + 1, cols.min():cols.max() + 1]


def iou(a, b, search=4):
    """Best IoU of two binary images drawn at the same scale, over small shifts after
    aligning the top-left corners of their ink boxes (no rescaling: both are SIZE px/em)."""
    a, b = crop(a), crop(b)
    pad = search + 1
    h = max(a.shape[0], b.shape[0]) + 2 * pad
    w = max(a.shape[1], b.shape[1]) + 2 * pad
    pa = np.zeros((h, w), bool)
    pa[pad:pad + a.shape[0], pad:pad + a.shape[1]] = a
    best = 0.0
    for dy in range(-search, search + 1):
        for dx in range(-search, search + 1):
            pb = np.zeros((h, w), bool)
            pb[pad + dy:pad + dy + b.shape[0], pad + dx:pad + dx + b.shape[1]] = b
            union = (pa | pb).sum()
            if union:
                best = max(best, float((pa & pb).sum()) / union)
    return best


def chromium(jobs, workdir):
    """jobs: [(font path, [text])] -> {(font path, text): png path}."""
    spec, where, n = [], {}, 0
    for font_path, texts in jobs:
        items = []
        for text in texts:
            out = os.path.join(workdir, "c%04d.png" % n)
            n += 1
            items.append({"text": text, "out": out})
            where[(font_path, text)] = out
        spec.append({"font": os.path.abspath(font_path), "size": SIZE, "items": items})
    path = os.path.join(workdir, "jobs.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(spec, handle, ensure_ascii=False)
    run = subprocess.run(["node", SCRIPT, path], capture_output=True, text=True, timeout=600)
    if run.returncode:
        raise CrossRenderError("chromium render failed: " + run.stderr[-500:])
    return where


def compare(fonts_and_texts, mirror=False):
    """[(HebFont, [text])] -> [{font, text, iou, mirror_iou?}]."""
    workdir = tempfile.mkdtemp(prefix="hebx-")
    try:
        where = chromium([(f.path, texts) for f, texts in fonts_and_texts], workdir)
        rows = []
        for font, texts in fonts_and_texts:
            for text in texts:
                theirs = load_ink(where[(font.path, text)])
                mine = ours(font, text)
                row = {"font": font.label, "text": text, "iou": round(iou(mine, theirs), 4)}
                if mirror:
                    row["mirror_iou"] = round(iou(mine, theirs[:, ::-1]), 4)
                rows.append(row)
        return rows
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
