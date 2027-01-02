"""Store pictures, made from renders of our own PDF pages (poppler's pdftoppm) and
composed with Pillow. Text on them is Liberation Sans; no price, no claims."""
import os
import subprocess
import tempfile

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

CREAM = (246, 240, 216)


def render(pdf, page, width=None, height=None, dpi=None):
    """Page `page` (1-based) of `pdf` as an RGB Pillow image."""
    with tempfile.TemporaryDirectory() as scratch:
        out = os.path.join(scratch, "p")
        cmd = ["pdftoppm", "-png", "-singlefile", "-f", str(page), "-l", str(page)]
        if width:
            cmd += ["-scale-to-x", str(width), "-scale-to-y", "-1"]
        elif height:
            cmd += ["-scale-to-y", str(height), "-scale-to-x", "-1"]
        else:
            cmd += ["-r", str(dpi or 100)]
        subprocess.run(cmd + [pdf, out], check=True)
        with Image.open(out + ".png") as im:
            return im.convert("RGB")


def trim_white(im, threshold=245):
    """Crop away a white border (the cover page of a home-print file has one)."""
    grey = im.convert("L").point(lambda v: 255 if v < threshold else 0)
    box = grey.getbbox()
    return im.crop(box) if box else im


def ground_colour(cover):
    """The cover's background colour, read from a pixel near its top left corner."""
    return cover.getpixel((max(2, cover.width // 40), max(2, cover.height // 60)))


def fit(im, box_w, box_h):
    scale = min(box_w / im.width, box_h / im.height)
    return im.resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))),
                     Image.LANCZOS)


def shadowed(canvas, im, x, y, radius=8, offset=6, alpha=110):
    """Paste `im` with a soft drop shadow; an RGBA image casts the shadow of its opaque part."""
    shape = im.getchannel("A") if im.mode == "RGBA" else Image.new("L", im.size, 255)
    mask = Image.new("L", (im.width + 4 * radius, im.height + 4 * radius), 0)
    mask.paste(shape.point(lambda v: v * alpha // 255), (2 * radius, 2 * radius))
    shadow = Image.new("RGBA", mask.size, (0, 0, 0, 0))
    shadow.putalpha(mask.filter(ImageFilter.GaussianBlur(radius)))
    canvas.paste(shadow, (x - 2 * radius + offset, y - 2 * radius + offset), shadow)
    if im.mode == "RGBA":
        canvas.paste(im, (x, y), im)
    else:
        canvas.paste(im, (x, y))


def pair(back, front):
    """Two covers on a transparent ground (RGBA): `back` whole at the top left, `front`
    smaller at the bottom right, its top below the back cover's title."""
    h = back.height
    front = fit(front, front.width * 0.74 * h / front.height, 0.74 * h)
    w = max(back.width, round(back.width * 0.42) + front.width)
    im = Image.new("RGBA", (w, round(h * 1.06)), (0, 0, 0, 0))
    im.paste(back.convert("RGBA"), (0, 0))
    x, y = w - front.width, im.height - front.height
    edge = Image.new("RGBA", (front.width + 8, front.height + 8), (0, 0, 0, 70))
    im.alpha_composite(edge.filter(ImageFilter.GaussianBlur(4)), (x - 6, y - 2))
    im.paste(front.convert("RGBA"), (x, y))
    return im


def font(fonts, name, size):
    return ImageFont.truetype(fonts[name], size)


def label(canvas, text, fonts, size, centre_x, y, colour=CREAM, max_w=None):
    draw = ImageDraw.Draw(canvas)
    f = font(fonts, "Sans-Bold", size)
    while max_w and draw.textlength(text, font=f) > max_w and size > 10:
        size -= 1
        f = font(fonts, "Sans-Bold", size)
    w = draw.textlength(text, font=f)
    draw.text((centre_x - w / 2.0, y), text, font=f, fill=colour)
    return size


def compose(size, ground, front, pages, caption, fonts):
    """A store picture: the front cover and one or two printed pages on the cover's
    ground colour, with a one-line caption under them."""
    w, h = size
    canvas = Image.new("RGB", size, ground)
    pad = max(12, round(min(w, h) * 0.05))
    caption_h = round(h * 0.11) if caption else 0
    area_h = h - 2 * pad - caption_h
    square = w / h < 1.2
    if square:  # cover above, pages beside it: two columns of equal height
        cover = fit(front, (w - 3 * pad) * 0.5, area_h)
        x = pad + round(((w - 3 * pad) * 0.5 - cover.width) / 2)
        y = pad + round((area_h - cover.height) / 2)
        shadowed(canvas, cover, x, y)
        right_x, right_w = 2 * pad + round((w - 3 * pad) * 0.5), round((w - 3 * pad) * 0.5)
    else:
        cover = fit(front, w * (0.36 if front.width < front.height else 0.5), area_h)
        x, y = pad, pad + round((area_h - cover.height) / 2)
        shadowed(canvas, cover, x, y)
        right_x, right_w = x + cover.width + pad, w - (x + cover.width + 2 * pad)
    if pages:
        n = len(pages)
        step = round(right_w * 0.18) if n > 1 else 0
        page_w = right_w - step * (n - 1)
        for index, page in enumerate(pages):
            p = fit(page, page_w, area_h - step * (n - 1))
            px = right_x + index * step + round((page_w - p.width) / 2)
            py = pad + index * step + round((area_h - step * (n - 1) - p.height) / 2)
            shadowed(canvas, p, px, py)
    if caption:
        label(canvas, caption, fonts, max(14, round(caption_h * 0.45)), w / 2.0,
              h - pad - caption_h + round(caption_h * 0.2), max_w=w - 2 * pad)
    return canvas


CHARCOAL = (36, 35, 38)  # a neutral ground for several covers of different colours


def covers_grid(size, covers, caption, fonts, ground=CHARCOAL):
    """A store picture of several covers: one row on a wide picture, two rows (2 x 2 for
    four) otherwise, each cover whole, with a one-line caption under them."""
    w, h = size
    canvas = Image.new("RGB", size, ground)
    pad = max(12, round(min(w, h) * 0.05))
    caption_h = round(h * 0.11) if caption else 0
    area_w, area_h = w - 2 * pad, h - 2 * pad - caption_h
    n = len(covers)
    cols = n if w / h >= 1.5 else (n + 1) // 2
    rows = (n + cols - 1) // cols
    cell_w, cell_h = (area_w - pad * (cols - 1)) / cols, (area_h - pad * (rows - 1)) / rows
    fitted = [fit(c, cell_w, cell_h) for c in covers]
    used_w = cols * max(c.width for c in fitted) + pad * (cols - 1)
    used_h = rows * max(c.height for c in fitted) + pad * (rows - 1)
    # the covers and the caption under them are centred together
    x0, y0 = pad + (area_w - used_w) / 2.0, (h - used_h - caption_h) / 2.0
    step_x, step_y = max(c.width for c in fitted) + pad, max(c.height for c in fitted) + pad
    for index, cover in enumerate(fitted):
        r, col = divmod(index, cols)
        shadowed(canvas, cover, round(x0 + col * step_x), round(y0 + r * step_y), radius=6, offset=4)
    if caption:
        label(canvas, caption, fonts, max(14, round(caption_h * 0.45)), w / 2.0,
              round(y0 + used_h + caption_h * 0.2), max_w=w - 2 * pad)
    return canvas


def compose_square_cover(size, ground, front):
    w, h = size
    canvas = Image.new("RGB", size, ground)
    pad = round(min(w, h) * 0.05)
    cover = fit(front, w - 2 * pad, h - 2 * pad)
    shadowed(canvas, cover, (w - cover.width) // 2, (h - cover.height) // 2, radius=6, offset=4)
    return canvas


def save_png(im, path, size):
    if im.size != tuple(size):
        raise ValueError("%s is %s, not %s" % (path, im.size, size))
    im.save(path, "PNG", optimize=True)
    return path


def differs(a, b):
    return ImageChops.difference(a.convert("RGB"), b.convert("RGB")).getbbox() is not None
