"""hebrew-proof.png: every Hebrew string drawn by abooks/hebrew.py beside the same string
drawn by headless Chromium (dir=rtl, same font, same size), with the English and the
transliteration, and the overlap (IoU) of the two drawings. The owner reads this sheet
before the build may run with --hebrew-approved.
"""
import json
import os
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfgen import canvas as rl_canvas

from . import hebrew

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(HERE, "tools", "hebrew_proof.cjs")
SIZE = 48           # pt for ours (rendered at 144 dpi) = px for Chromium (scale factor 2)
MIN_IOU = 0.85


def ours(strings, font_path, folder):
    """One PNG per string, drawn by our shaper (through a PDF and pdftoppm)."""
    shaper = hebrew.Shaper(font_path, 400)
    pdf = os.path.join(folder, "ours.pdf")
    c = rl_canvas.Canvas(pdf, invariant=1)
    for s in strings:
        w = shaper.width(s, SIZE) + 2 * SIZE
        h = SIZE * 2.4
        c.setPageSize((w, h))
        hebrew.draw_ops(c, shaper.outline(s, SIZE, w - SIZE, SIZE * 0.9, "right"))
        c.showPage()
    c.save()
    subprocess.run(["pdftoppm", "-r", "144", "-gray", "-png", pdf, os.path.join(folder, "o")],
                   check=True)
    files = sorted(f for f in os.listdir(folder) if f.startswith("o-"))
    return [os.path.join(folder, f) for f in files]


def chromium(strings, font_path, folder):
    items = [{"id": "s%03d" % i, "hebrew": s, "size": SIZE} for i, s in enumerate(strings)]
    spec = os.path.join(folder, "strings.json")
    with open(spec, "w", encoding="utf-8") as h:
        json.dump(items, h, ensure_ascii=False)
    out = os.path.join(folder, "chromium")
    subprocess.run(["node", TOOL, spec, font_path, out], check=True, cwd=HERE)
    return [os.path.join(out, it["id"] + ".png") for it in items]


def ink(path):
    a = np.asarray(Image.open(path).convert("L")) < 128
    ys, xs = np.nonzero(a)
    if not len(xs):
        return a[:1, :1]
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def iou(a, b, reach=2):
    """Overlap of two ink masks (intersection over union), the best over small shifts of
    up to `reach` pixels, since the two renderers may place a string a pixel apart."""
    h = max(a.shape[0], b.shape[0]) + 2 * reach
    w = max(a.shape[1], b.shape[1]) + 2 * reach
    pa = np.zeros((h, w), bool)
    pa[reach:reach + a.shape[0], reach:reach + a.shape[1]] = a
    best = 0.0
    for dy in range(2 * reach + 1):
        for dx in range(2 * reach + 1):
            pb = np.zeros((h, w), bool)
            hh, ww = min(b.shape[0], h - dy), min(b.shape[1], w - dx)
            pb[dy:dy + hh, dx:dx + ww] = b[:hh, :ww]
            union = np.logical_or(pa, pb).sum()
            if union:
                best = max(best, float(np.logical_and(pa, pb).sum()) / float(union))
    return best


def build(entries, font_path, andika_path, out_png):
    """entries: [{"hebrew", "english", "translit"}]. Writes the sheet; returns the rows
    [{"hebrew", "english", "translit", "iou"}]."""
    strings = [e["hebrew"] for e in entries]
    with tempfile.TemporaryDirectory() as folder:
        mine = ours(strings, font_path, folder)
        theirs = chromium(strings, font_path, folder)
        masks = [(ink(a), ink(b)) for a, b in zip(mine, theirs)]
    rows = []
    for e, (a, b) in zip(entries, masks):
        rows.append(dict(e, iou=round(iou(a, b), 3),
                         spelling=hebrew.spelling_problems(e["hebrew"])))
    font = ImageFont.truetype(andika_path, 26)
    small = ImageFont.truetype(andika_path, 20)
    col = [40, 520, 1000, 1330, 1650]
    row_h = 96
    sheet = Image.new("L", (1800, 90 + row_h * len(rows)), 255)
    d = ImageDraw.Draw(sheet)
    for x, label in zip(col, ["ours (abooks/hebrew.py)", "Chromium, dir=rtl", "English",
                              "say it", "overlap"]):
        d.text((x, 30), label, font=small, fill=0)
    for i, (r, (a, b)) in enumerate(zip(rows, masks)):
        y = 80 + i * row_h
        d.line([(20, y), (1780, y)], fill=160, width=1)
        for k, m in enumerate((a, b)):
            img = Image.fromarray(((~m) * 255).astype("uint8"))
            img.thumbnail((440, row_h - 16))
            sheet.paste(img, (col[k] + 440 - img.width, y + 8))
        for k, s in ((2, r["english"]), (3, r["translit"])):
            size = 26
            while size > 12 and d.textlength(s, font=ImageFont.truetype(andika_path, size)) > \
                    col[k + 1] - col[k] - 16:
                size -= 1
            d.text((col[k], y + 30), s, font=ImageFont.truetype(andika_path, size), fill=0)
        flag = "" if r["iou"] >= MIN_IOU and not r["spelling"] else "  CHECK"
        d.text((col[4], y + 30), "%.2f%s" % (r["iou"], flag), font=font, fill=0)
    sheet.save(out_png, optimize=True)
    return rows
