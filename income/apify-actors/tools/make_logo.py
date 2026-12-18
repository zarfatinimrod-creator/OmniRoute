"""Draw the two 512 x 512 Store logos in code (Pillow), no text and no outside images.

    python3 tools/make_logo.py --out DIR        (or set APIFY_SAMPLES_OUT)

Writes DIR/kdp-cover-template/logo.png and DIR/puzzle-book-interior/logo.png. Each is
drawn at 4x and scaled down for clean edges.
"""
import argparse
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from tools import outside_repo  # noqa: E402

SIZE = 512
SCALE = 4
INK = (24, 33, 52)          # background
PAPER = (246, 242, 232)
SPINE = (64, 132, 220)
GUIDE = (236, 92, 82)       # bleed red, as on the templates
SAFE = (60, 170, 110)
GOLD = (250, 196, 60)       # barcode zone yellow, as on the templates
GREY = (150, 156, 168)


def canvas():
    image = Image.new("RGB", (SIZE * SCALE, SIZE * SCALE), INK)
    return image, ImageDraw.Draw(image)


def finish(image, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    image.resize((SIZE, SIZE), Image.LANCZOS).save(path, optimize=True)
    return path


def s(*values):
    """Logo units (0-512) to canvas pixels."""
    return [round(v * SCALE) for v in values]


def cover_logo(path):
    """An open full-wrap cover: back, spine, front, the bleed line round it, the
    barcode zone, and a width arrow above."""
    image, draw = canvas()
    left, right, top, bottom = 60, 452, 150, 420
    spine_l, spine_r = 236, 276
    draw.rectangle(s(left - 18, top - 18, right + 18, bottom + 18), outline=GUIDE,
                   width=3 * SCALE)
    draw.rectangle(s(left, top, right, bottom), fill=PAPER)
    draw.rectangle(s(spine_l, top, spine_r, bottom), fill=SPINE)
    for x0, x1 in ((left, spine_l), (spine_r, right)):  # text safe areas, dashed
        box = (x0 + 16, top + 16, x1 - 16, bottom - 16)
        for k in range(box[0], box[2], 16):
            draw.line(s(k, box[1], min(k + 8, box[2]), box[1]), fill=SAFE, width=3 * SCALE)
            draw.line(s(k, box[3], min(k + 8, box[2]), box[3]), fill=SAFE, width=3 * SCALE)
        for k in range(box[1], box[3], 16):
            draw.line(s(box[0], k, box[0], min(k + 8, box[3])), fill=SAFE, width=3 * SCALE)
            draw.line(s(box[2], k, box[2], min(k + 8, box[3])), fill=SAFE, width=3 * SCALE)
    draw.rectangle(s(spine_l - 92, bottom - 72, spine_l - 22, bottom - 30), fill=GOLD)
    for k in range(spine_l - 86, spine_l - 28, 7):  # barcode bars
        draw.rectangle(s(k, bottom - 64, k + 3, bottom - 38), fill=INK)
    arrow_y = 96
    draw.line(s(left, arrow_y, right, arrow_y), fill=PAPER, width=5 * SCALE)
    for x, d in ((left, 1), (right, -1)):
        draw.polygon(s(x, arrow_y, x + 22 * d, arrow_y - 13, x + 22 * d, arrow_y + 13), fill=PAPER)
        draw.line(s(x, arrow_y - 24, x, arrow_y + 24), fill=PAPER, width=4 * SCALE)
    draw.line(s(spine_l, top - 30, spine_l, top - 6), fill=SPINE, width=4 * SCALE)
    draw.line(s(spine_r, top - 30, spine_r, top - 6), fill=SPINE, width=4 * SCALE)
    return finish(image, path)


def puzzle_logo(path):
    """A page with a sudoku corner, a shaded nonogram row and a ringed word."""
    image, draw = canvas()
    page = (86, 56, 426, 456)
    draw.rounded_rectangle(s(*page), radius=10 * SCALE, fill=PAPER)
    x0, y0, cell = 126, 96, 29
    for k in range(10):  # 9 x 9 grid, thick every third line
        width = (5 if k % 3 == 0 else 2) * SCALE
        draw.line(s(x0, y0 + k * cell, x0 + 9 * cell, y0 + k * cell), fill=INK, width=width)
        draw.line(s(x0 + k * cell, y0, x0 + k * cell, y0 + 9 * cell), fill=INK, width=width)
    shaded = {(0, 0), (0, 4), (1, 2), (1, 7), (2, 5), (3, 1), (3, 8), (4, 3), (4, 4), (4, 5),
              (5, 0), (5, 7), (6, 3), (7, 1), (7, 6), (8, 4), (8, 8)}
    for r, c in shaded:  # given squares, drawn as solid dots instead of digits
        cx, cy = x0 + c * cell + cell / 2, y0 + r * cell + cell / 2
        draw.ellipse(s(cx - 6, cy - 6, cx + 6, cy + 6), fill=INK)
    ring = (x0 + 3 * cell + 4, y0 + 4 * cell + 4, x0 + 6 * cell - 4, y0 + 5 * cell - 4)
    draw.rounded_rectangle(s(*ring), radius=11 * SCALE, outline=GUIDE, width=4 * SCALE)
    row_y = y0 + 9 * cell + 30
    pattern = "##.###.#.#"
    for k, ch in enumerate(pattern):
        box = (x0 + k * 26, row_y, x0 + k * 26 + 22, row_y + 22)
        draw.rectangle(s(*box), fill=INK if ch == "#" else None, outline=GREY,
                       width=2 * SCALE)
    check = (x0 + 9 * cell + 4, row_y + 44)
    draw.line(s(check[0] - 40, check[1], check[0] - 22, check[1] + 18, check[0] + 10,
                check[1] - 22), fill=SAFE, width=8 * SCALE, joint="curve")
    return finish(image, path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=os.environ.get("APIFY_SAMPLES_OUT"),
                        help="output folder, outside the repository")
    args = parser.parse_args(argv)
    if not args.out:
        parser.error("give --out DIR or set APIFY_SAMPLES_OUT")
    try:
        out = outside_repo(args.out)
    except ValueError as error:
        parser.error(str(error))
    for path in (cover_logo(os.path.join(out, "kdp-cover-template", "logo.png")),
                 puzzle_logo(os.path.join(out, "puzzle-book-interior", "logo.png"))):
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
