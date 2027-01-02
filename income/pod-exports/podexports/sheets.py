"""Contact sheets for the owner's approval, labelled with the catalogue's stroke alphabet
(lowercase letters, digits, hyphen, dot, space; no font file)."""
import re

from PIL import Image, ImageDraw


def clean_label(text):
    return re.sub(r"[^a-z0-9 .-]", "", text.lower()).strip()


def label(draw, text, cx, top, size=24, fill=(40, 40, 40), width=3):
    from designcat.glyphs import text_lines, text_width

    text = clean_label(text)
    w = text_width(text, size)
    lines, _ = text_lines(text, cx - w / 2, top, size)
    for line in lines:
        draw.line([(round(x, 1), round(y, 1)) for x, y in line], fill=fill, width=width, joint="curve")


def _fit(im, box):
    t = im.copy()
    t.thumbnail((box, box), Image.LANCZOS)
    return t


def dashed_rect(draw, x0, y0, x1, y1, fill, dash=10, gap=7, width=2):
    for (ax, ay, bx, by) in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
        length = max(abs(bx - ax), abs(by - ay))
        steps = int(length // (dash + gap)) + 1
        for k in range(steps):
            s = k * (dash + gap) / length
            e = min(1.0, (k * (dash + gap) + dash) / length)
            if s >= 1:
                break
            draw.line([(ax + (bx - ax) * s, ay + (by - ay) * s), (ax + (bx - ax) * e, ay + (by - ay) * e)], fill=fill, width=width)


def print_sheet(items, out_path, title, cols=5, box=560, tile_bg=(246, 243, 236), backdrop=(255, 255, 255), note=None):
    """items: [(RGBA image, label)]: transparent print files shown on a light tile."""
    pad, lab = 40, 70
    rows = (len(items) + cols - 1) // cols
    head = 110 + (40 if note else 0)
    W = cols * box + (cols + 1) * pad
    H = head + rows * (box + lab) + (rows + 1) * pad
    img = Image.new("RGB", (W, H), backdrop)
    d = ImageDraw.Draw(img)
    label(d, title, W / 2, 34, size=36, width=4)
    if note:
        label(d, note, W / 2, 96, size=22, fill=(110, 110, 110), width=2)
    for i, (im, name) in enumerate(items):
        r, c = divmod(i, cols)
        x = pad + c * (box + pad)
        y = head + pad + r * (box + lab + pad)
        d.rectangle([x, y, x + box - 1, y + box - 1], fill=tile_bg)
        t = _fit(im.convert("RGBA"), box - 40)
        img.paste(t, (x + (box - t.width) // 2, y + (box - t.height) // 2), t)
        d.rectangle([x - 1, y - 1, x + box, y + box], outline=(205, 205, 205), width=1)
        label(d, name, x + box / 2, y + box + 20)
    img.save(out_path, optimize=False, compress_level=6)
    return out_path


def wall_sheet(items, out_path, title, margin_px, cols=4, box=620, small=300):
    """items: [(RGB image, label, (width, height))]. Top: the pieces as they will print.
    Bottom: the 1.4:1 crop preview, each piece drawn at the print shape with a red frame on
    the print edge and a dashed line `margin_px` inside it (Displate's safe distance)."""
    pad, lab = 44, 72
    rows = (len(items) + cols - 1) // cols
    head = 120
    W = cols * box + (cols + 1) * pad
    top_h = head + rows * (box + lab) + (rows + 1) * pad
    scols = 2 * cols
    srows = (len(items) + scols - 1) // scols
    sbox = (W - (scols + 1) * 24) // scols
    sub_head = 110
    bottom_h = sub_head + srows * (sbox + 56) + (srows + 1) * 24
    img = Image.new("RGB", (W, top_h + bottom_h), (236, 236, 236))
    d = ImageDraw.Draw(img)
    label(d, title, W / 2, 40, size=38, width=4)
    for i, (im, name, _size) in enumerate(items):
        r, c = divmod(i, cols)
        x = pad + c * (box + pad)
        y = head + pad + r * (box + lab + pad)
        t = _fit(im, box)
        ox, oy = x + (box - t.width) // 2, y + (box - t.height) // 2
        d.rectangle([ox + 6, oy + 8, ox + t.width + 6, oy + t.height + 8], fill=(200, 200, 200))
        img.paste(t, (ox, oy))
        label(d, name, x + box / 2, y + box + 22)
    y0 = top_h
    d.line([(pad, y0), (W - pad, y0)], fill=(180, 180, 180), width=2)
    label(d, "crop preview 1.4 to 1 - red line print edge - dashed line %d px safe distance" % margin_px, W / 2, y0 + 44, size=26, width=3)
    for i, (im, name, (w, h)) in enumerate(items):
        r, c = divmod(i, scols)
        x = 24 + c * (sbox + 24)
        y = y0 + sub_head + 24 + r * (sbox + 56 + 24)
        t = _fit(im, sbox)
        ox, oy = x + (sbox - t.width) // 2, y + (sbox - t.height) // 2
        img.paste(t, (ox, oy))
        k = t.width / w
        d.rectangle([ox, oy, ox + t.width - 1, oy + t.height - 1], outline=(214, 40, 40), width=2)
        m = margin_px * k
        dashed_rect(d, ox + m, oy + m, ox + t.width - 1 - m, oy + t.height - 1 - m, (214, 40, 40))
        label(d, name.split(" ")[0], x + sbox / 2, y + sbox + 14, size=20, width=2)
    img.save(out_path, optimize=False, compress_level=6)
    return out_path
