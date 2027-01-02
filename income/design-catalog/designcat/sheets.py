"""Contact sheets: thumbnails in a grid, each with its file name written underneath in the
code's own stroke alphabet (no fonts)."""
from PIL import Image, ImageDraw

from .glyphs import text_lines, text_width

LABEL = 26  # glyph height in pixels: readable at 100 %


def label(draw, text, cx, top, size=LABEL, fill=(40, 40, 40)):
    w = text_width(text, size)
    lines, _ = text_lines(text, cx - w / 2, top, size)
    for line in lines:
        draw.line([(round(x, 1), round(y, 1)) for x, y in line], fill=fill, width=3, joint="curve")


def sheet(items, out_path, cols=5, thumb=520, pad=36, title=None, backdrop=(255, 255, 255), tile_bg=None):
    """items: [(PIL image, file name)]. Images are fitted into thumb x thumb boxes."""
    rows = (len(items) + cols - 1) // cols
    cell_h = thumb + LABEL + 40
    head = 90 if title else 0
    W = cols * thumb + (cols + 1) * pad
    H = head + rows * cell_h + (rows + 1) * pad
    img = Image.new("RGB", (W, H), backdrop)
    draw = ImageDraw.Draw(img)
    if title:
        label(draw, title, W / 2, 34, size=34)
    for i, (im, name) in enumerate(items):
        r, c = divmod(i, cols)
        x = pad + c * (thumb + pad)
        y = head + pad + r * (cell_h + pad)
        t = im.copy()
        t.thumbnail((thumb, thumb), Image.LANCZOS)
        if tile_bg is not None:
            draw.rectangle([x, y, x + thumb - 1, y + thumb - 1], fill=tile_bg)
        ox = x + (thumb - t.width) // 2
        oy = y + (thumb - t.height) // 2
        if t.mode == "RGBA":
            img.paste(t, (ox, oy), t)
        else:
            img.paste(t.convert("RGB"), (ox, oy))
        draw.rectangle([x - 1, y - 1, x + thumb, y + thumb], outline=(200, 200, 200), width=1)
        label(draw, name, x + thumb / 2, y + thumb + 18)
    img.save(out_path, optimize=False, compress_level=6)
    return out_path
