"""A+ Content for one book: five modules for KDP's A+ Content Manager, the images at
the exact pixel sizes KDP asks for, the texts within our caps, and a rule check.

Images are made in code only: crops of the real paperback pages (rendered by
poppler's pdftoppm at 300 dpi) and drawings made with the cover's own drawing code
(art.py) on a reportlab page that pdftoppm rasterises. Pillow crops, resizes
(LANCZOS) and saves them as RGB PNG with a 300 dpi tag.

Sizes and rules, read on 2026-12-06:
- module sizes: kdp.amazon.com/en_US/help/topic/GCKLH8V7ULLD5EXY
  (Image & Text Overlay 1940 x 600, Three Images & Text 600 x 600, Single Left
  Image 600 x 600, Comparison Chart 150 x 300 at least; up to five modules)
- guidelines: kdp.amazon.com/en_US/help/topic/G4WB7VPPEAREHAAD (no prices,
  promotions, reviews, quotes, time-bound words, contact details or links; numbers
  under ten spelled out; RGB images under 2 MB; no small text unreadable on a phone)
- alt text up to 100 characters: Amazon's A+ Content API model (ImageComponent.altText)
The per-module character limits are shown only inside the A+ manager; CAPS below
are our own and sit under every limit reported for it.
"""
import os
import re
import shutil
import subprocess
import tempfile

from PIL import Image
from reportlab.lib.colors import CMYKColor

from . import art, kdp, layout, pdf_cover
from . import wordsearch as ws

SIZES = {"overlay": (1940, 600), "three": (600, 600), "single": (600, 600),
         "compare": (300, 600), "compare_small": (150, 300)}
CAPS = {"headline": 60, "block_body": 200, "single_body": 600, "text_body": 1000, "alt": 100,
        "compare_title": 80, "compare_metric": 80, "compare_value": 250}
MAX_MODULES = 5
# module names exactly as KDP's module help page (GCKLH8V7ULLD5EXY) labels them, so the
# owner finds them in the A+ manager's menu; the manager may word them slightly differently
OVERLAY = "Standard Image & Text Overlay"
THREE = "Standard Three Images and Text"
SINGLE = "Standard Single Left Image"
COMPARE = "Comparison Chart"
TEXT = "Standard Text Module"
MAX_BYTES = 2_000_000
MIN_TEXT_PX = 28
# the spare module-1 picture, with no text in it, for a resubmission if a moderator
# rejects the first for text in an overlay background
OVERLAY_SPARE = "m1-overlay-alt-1940x600.png"
RENDER_DPI = 300
# pdftotext's word box is about 0.89-0.94 of the font size for these fonts
BOX_TO_FONT = 0.91
WHITE = (255, 255, 255)
CARD_GREEN = CMYKColor(0.80, 0.25, 0.90, 0.22)  # a step lighter than the cover's green
FONT_DIR = [None]  # set by build_images when the fonts are not in a system folder

BANNED = ("new", "now", "latest", "yet", "sale", "free", "bonus", "cheap", "affordable", "buy",
          "discount", "best", "bestseller", "top-rated", "guarantee", "review", "christmas",
          "holiday", "price", "deal", "gift")
BANNED_STRINGS = ("http", "www", "@", ".com", "#1", "$", "€", "£", "¥")
WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight",
         9: "nine"}


class AplusError(Exception):
    pass


# ------------------------------------------------------------------ texts


def number_word(n, capital=False):
    """Numbers under ten are spelled out in A+ text (Amazon's style rule)."""
    word = WORDS.get(n, str(n))
    return word.capitalize() if capital else word


def fill(text, values):
    for key, value in values.items():
        text = text.replace("{%s}" % key, str(value))
    if re.search(r"\{[A-Za-z_]+\}", text):
        raise AplusError("unfilled placeholder in: %s" % text[:60])
    return text


def text_problems(text, cap, where):
    """Reasons one A+ text breaks a rule; empty when it is clean."""
    faults = []
    if len(text) > cap:
        faults.append("%s: %d characters, the cap is %d" % (where, len(text), cap))
    low = text.lower()
    for word in BANNED:
        if re.search(r"(?<![a-z])%s(?:s|es|ed|ing|d)?(?![a-z])" % re.escape(word), low):
            faults.append("%s: the word %r is not allowed in A+ Content" % (where, word))
    for bit in BANNED_STRINGS:
        if bit in low:
            faults.append("%s: %r looks like a link, contact, price or ranking" % (where, bit))
    if re.search(r"(?<![\d.,])[1-9](?![\d.,])", text):
        faults.append("%s: a number under ten is written as a digit" % where)
    if re.search(r"\b[A-Z]{4,}\b", text):
        faults.append("%s: a word in capitals" % where)
    return faults


def problems(project):
    """Every rule the A+ project breaks: module count, caps, words, links, digits."""
    modules = project["modules"]
    faults = []
    if len(modules) > MAX_MODULES:
        faults.append("%d modules; KDP allows %d" % (len(modules), MAX_MODULES))
    for index, module in enumerate(modules, start=1):
        where = "module %d (%s)" % (index, module["type"])
        if module.get("headline"):
            faults += text_problems(module["headline"], CAPS["headline"], where + " headline")
        if "body" in module:
            cap = {OVERLAY: CAPS["block_body"], SINGLE: CAPS["single_body"],
                   TEXT: CAPS["text_body"]}[module["type"]]
            faults += text_problems(module["body"], cap, where + " body")
        if "alt" in module:
            faults += text_problems(module["alt"], CAPS["alt"], where + " alt text")
        if "alt_spare" in module:
            faults += text_problems(module["alt_spare"], CAPS["alt"], where + " spare alt text")
        for k, block in enumerate(module.get("blocks", []), start=1):
            faults += text_problems(block["headline"], CAPS["headline"], "%s block %d headline" % (where, k))
            faults += text_problems(block["body"], CAPS["block_body"], "%s block %d body" % (where, k))
            faults += text_problems(block["alt"], CAPS["alt"], "%s block %d alt text" % (where, k))
        for column in module.get("columns", []):
            faults += text_problems(column["title"], CAPS["compare_title"], where + " column title")
            faults += text_problems(column["alt"], CAPS["alt"], where + " column alt text")
        for row in module.get("rows", []):
            faults += text_problems(row["metric"], CAPS["compare_metric"], where + " row name")
            for value in row["values"]:
                faults += text_problems(value, CAPS["compare_value"], where + " row value")
    return faults


def counts(book, data, interior):
    """The numbers the A+ texts are filled with, from the real book."""
    values = {"puzzles": len(data["puzzles"]),
              "lesson_pages_word_cap": number_word(interior.get("lesson_pages", 0), True)}
    if book["kind"] == "wordsearch":
        totals = data["totals"]
        values.update({"names": "{:,}".format(totals["names_to_find"]),
                       "birds": totals["different_birds"], "grid": book["grid_size"],
                       "band": book["bands"][0][1] - book["bands"][0][0] + 1,
                       "habitats_word_cap": number_word(len(data["habitats"]), True)})
    return values


def series_module(book, series, series_description, headline=None):
    """Module 5, a Standard Text module (no picture). A book that stands alone (its A+
    texts hold "text") tells about itself; a book of an ordered series names the series
    and its number in it ("Book One of ..."); otherwise the old unordered form."""
    texts = book["aplus"]
    if "text" in texts:
        return {"type": TEXT, "headline": texts["text"]["headline"], "body": texts["text"]["body"]}
    if "series" in book:
        number = book["series"]["number"]
        head = (headline or "Book {number_word_cap} of {series}").replace(
            "{number_word_cap}", number_word(number, True)).replace("{series}", book["series"]["name"])
        return {"type": TEXT, "headline": head, "body": series_description}
    return {"type": TEXT, "headline": "Part of the %s" % series, "body": series_description}


def project(book, data, interior, series, series_description, compare, series_headline=None):
    """The five modules of the book's A+ Content, texts filled from the real book.
    `compare` is the comparison chart shared by the books (columns and rows)."""
    texts = book["aplus"]
    values = counts(book, data, interior)
    slug = book["slug"]
    three = texts["three"]
    return {
        "book": slug,
        "title": book["title"],
        "language": "English",
        "modules": [
            {"type": OVERLAY, "image": "m1-overlay-1940x600.png",
             "size": list(SIZES["overlay"]),
             "headline": fill(texts["overlay"]["headline"], values),
             "body": fill(texts["overlay"]["body"], values),
             "alt": fill(texts["overlay"]["alt"], values),
             "image_spare": OVERLAY_SPARE,
             "alt_spare": fill(texts["overlay"]["alt_plain"], values)},
            {"type": THREE, "headline": fill(three["headline"], values),
             "blocks": [dict(image="m2-three-%d-600x600.png" % k, size=list(SIZES["three"]),
                             headline=fill(block["headline"], values),
                             body=fill(block["body"], values), alt=fill(block["alt"], values))
                        for k, block in enumerate(three["blocks"], start=1)]},
            {"type": SINGLE, "image": "m3-left-600x600.png",
             "size": list(SIZES["single"]),
             "headline": fill(texts["single"]["headline"], values),
             "body": fill(texts["single"]["body"], values),
             "alt": fill(texts["single"]["alt"], values)},
            dict(compare, type=COMPARE),
            series_module(book, series, series_description, series_headline),
        ],
    }


# ------------------------------------------------------------------ pages and crops


def render(pdf, page, dpi=RENDER_DPI):
    """One page of a PDF as an RGB image (poppler's pdftoppm)."""
    folder = tempfile.mkdtemp()
    try:
        base = os.path.join(folder, "page")
        subprocess.run(["pdftoppm", "-png", "-r", str(dpi), "-f", str(page), "-l", str(page),
                        "-singlefile", pdf, base], check=True)
        with Image.open(base + ".png") as image:
            return image.convert("RGB")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def page_words(pdf, page):
    """Every word poppler finds on a page: (x0, y0, x1, y1, text) in points from the
    top-left corner."""
    xml = subprocess.run(["pdftotext", "-bbox", "-f", str(page), "-l", str(page), pdf, "-"],
                         capture_output=True, text=True, check=True).stdout
    found = re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">'
                       r'([^<]*)</word>', xml)
    return [(float(a), float(b), float(c), float(d), t) for a, b, c, d, t in found]


def cut_words(words, box):
    """Words that the edge of `box` would cut in two (partly inside, partly outside)."""
    x0, y0, x1, y1 = box
    cut = []
    for w in words:
        inside = w[0] >= x0 and w[2] <= x1 and w[1] >= y0 and w[3] <= y1
        outside = w[2] <= x0 or w[0] >= x1 or w[3] <= y0 or w[1] >= y1
        if not inside and not outside:
            cut.append(w)
    return cut


def words_in(words, box):
    x0, y0, x1, y1 = box
    return [w for w in words if w[0] >= x0 and w[2] <= x1 and w[1] >= y0 and w[3] <= y1]


def fit(region, size, background=WHITE):
    """`region` scaled to fit inside `size` and centred on a plain background.
    Returns the image and the scale (output pixels per input pixel)."""
    scale = min(size[0] / region.width, size[1] / region.height)
    new = (max(1, round(region.width * scale)), max(1, round(region.height * scale)))
    out = Image.new("RGB", size, background)
    out.paste(region.resize(new, Image.LANCZOS), ((size[0] - new[0]) // 2, (size[1] - new[1]) // 2))
    return out, scale


def fade_right(region, width):
    """The last `width` pixels of `region` fade into page white, so a crop that ends
    inside a grid reads as a page that goes on, not as a slip of the scissors."""
    width = max(1, min(width, region.width))
    ramp = [0] * (region.width - width) + [round(255 * (k + 1) / width) for k in range(width)]
    mask = Image.new("L", (region.width, 1))
    mask.putdata(ramp)
    mask = mask.resize(region.size, Image.NEAREST)
    return Image.composite(Image.new("RGB", region.size, WHITE), region, mask)


def crop_page(pdf, page, box, size, words=None, dpi=RENDER_DPI, background=WHITE, cuts_ok=False,
              pad_top=0, fade=0):
    """The region `box` (points from the top-left) of a page, fitted into `size`.
    Refuses a box whose edge cuts a word, unless `cuts_ok` (a box laid on the cell
    lines of a grid, where poppler joins neighbouring letters into one "word" but
    no glyph is cut). `pad_top` keeps that many pixels of page white above the
    crop; `fade` fades its last pixels on the right into white. Returns (image, facts)."""
    words = page_words(pdf, page) if words is None else words
    cut = cut_words(words, box)
    if cut and not cuts_ok:
        raise AplusError("page %d: the crop cuts %r" % (page, [w[4] for w in cut]))
    full = render(pdf, page, dpi)
    k = dpi / 72.0
    region = full.crop(tuple(int(round(v * k)) for v in box))
    inner = (size[0], size[1] - pad_top)
    if fade:
        scale = min(inner[0] / region.width, inner[1] / region.height)
        region = fade_right(region, round(fade / scale))
    image, scale = fit(region, inner, background)
    if pad_top:
        padded = Image.new("RGB", size, background)
        padded.paste(image, (0, pad_top))
        image = padded
    px_per_pt = scale * k
    inside = words_in(words, box)
    smallest = min((w[3] - w[1]) / BOX_TO_FONT for w in inside) if inside else None
    return image, {"source_page": page, "box_pt": [round(v, 1) for v in box],
                   "px_per_pt": round(px_per_pt, 3), "words": len(inside),
                   "min_text_px": round(smallest * px_per_pt, 1) if smallest else None}


def lattice_step(values):
    """The step of a lattice from a few of its coordinates: the smallest gap."""
    points = sorted({round(v, 1) for v in values})
    gaps = [b - a for a, b in zip(points, points[1:]) if b - a > 1.0]
    if not gaps:
        raise AplusError("cannot find the cell size")
    return min(gaps)


def sudoku_digit_grid(words, givens, region=None):
    """Where a printed sudoku grid lies, from its digits and the puzzle that was
    printed: (left, top, cell) in points from the top-left. Checks every digit."""
    digits = [w for w in words if len(w[4]) == 1 and w[4].isdigit() and (region is None or (
        region[0] <= w[0] and w[2] <= region[2] and region[1] <= w[1] and w[3] <= region[3]))]
    big = max(w[3] - w[1] for w in digits)
    digits = [w for w in digits if w[3] - w[1] > 0.8 * big]
    centres = [((w[0] + w[2]) / 2, (w[1] + w[3]) / 2, w[4]) for w in digits]
    cell = min(lattice_step([c[0] for c in centres]), lattice_step([c[1] for c in centres]))
    cols = [i % 9 for i, ch in enumerate(givens) if ch != "0"]
    rows = [i // 9 for i, ch in enumerate(givens) if ch != "0"]
    left = min(c[0] for c in centres) - (min(cols) + 0.5) * cell
    top = min(c[1] for c in centres) - (min(rows) + 0.5) * cell
    for cx, cy, ch in centres:
        r, c = int((cy - top) // cell), int((cx - left) // cell)
        if not (0 <= r < 9 and 0 <= c < 9) or givens[r * 9 + c] != ch:
            raise AplusError("printed digit %s at (%.0f, %.0f) is not the puzzle's" % (ch, cx, cy))
    return left, top, cell


# ------------------------------------------------------------------ drawn images


def draw_image(size, draw, scale=2):
    """An RGB image of `size` pixels drawn by `draw(canvas, width, height)` on a
    reportlab page of the same size in points, rasterised at `scale` times by
    pdftoppm and reduced with LANCZOS."""
    layout.register_fonts(FONT_DIR[0])
    folder = tempfile.mkdtemp()
    try:
        pdf = os.path.join(folder, "art.pdf")
        c = layout.new_canvas(pdf, size[0], size[1])
        info = draw(c, float(size[0]), float(size[1])) or {}
        c.showPage()
        c.save()
        base = os.path.join(folder, "art")
        subprocess.run(["pdftoppm", "-png", "-r", str(72 * scale), "-singlefile", pdf, base],
                       check=True)
        with Image.open(base + ".png") as big:
            image = big.convert("RGB").resize(size, Image.LANCZOS)
        return image, info
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def wrap_lines(text, font, size, width):
    return layout.wrap(text, font, size, width)


def overlay_ladder(book, data, plain=False):
    """Module 1 of the sudoku book: the cover's lattice and ladder, and puzzle 1 of the
    book on a cream tile, on the right 55%; the left 45% stays plain for the text box.
    The lattice starts on one of its own heavy lines, so its edge looks drawn.
    `plain`: the spare picture with no digits at all (KDP's module page asks for no
    text in an overlay background): the ladder's cells empty and no puzzle tile."""
    pal = pdf_cover.PALETTES["ladder"]

    def draw(c, w, h):
        c.setFillColor(pal["ground"])
        c.rect(0, 0, w, h, stroke=0, fill=1)
        start = round(w * 0.45)
        step, heavy = 66.0, 2.2
        pdf_cover.lattice(c, start - heavy / 2, 0, w, h, start, -step / 2, step, pal["ground2"])
        cell = 80.0
        box = art.ladder_box(0, 0, cell, 5, tilt=-6.0)
        if plain:  # no tile: the ladder stands in the middle of the right part
            foot_x = (start + w) / 2 - (box[0] + box[2]) / 2
        else:
            foot_x = start + 150 - box[0]
        foot_y = (h - (box[3] - box[1])) / 2 - box[1]
        art.ladder(c, foot_x, foot_y, cell, 5, pal["paper"], pal["accent"], pal["ground"],
                   pal["paper"], pdf_cover.SANSB, tilt=-6.0, numbers=not plain, digits=not plain)
        if plain:
            return {"min_text_px": None, "text": "none", "art_from_x_px": start}
        size = 450.0
        x, top = w - 60 - size, (h + size) / 2
        pdf_cover.sample_grid(c, x, top, size, data["puzzles"][0]["givens"], pal)
        return {"min_text_px": round(min(cell * 0.62, size / 9 * 0.60), 1),
                "art_from_x_px": start}

    return draw_image(SIZES["overlay"], draw)


def overlay_birds(book, data, plain=False):
    """Module 1 of the bird book: the cover's sample grid with its circled names and the
    swallows placed by the cover's own rule, on the right 55%. `plain`: the spare
    picture with no letters (KDP's module page asks for no text in an overlay
    background): a dot in every cell instead of its letter, the loops kept."""
    pal = pdf_cover.PALETTES["birds"]
    demo = data["demo"]

    def draw(c, w, h):
        c.setFillColor(pal["ground"])
        c.rect(0, 0, w, h, stroke=0, fill=1)
        start = round(w * 0.45)
        count = demo["size"]
        cell = 50.0
        size = cell * count
        gx, gtop = w - 70 - size, (h + size) / 2
        found = set()
        for p in demo["placements"]:
            cells = ws.word_cells(p)
            found |= set(cells)
            (r0, c0), (r1, c1) = cells[0], cells[-1]
            art.capsule(c, gx + (c0 + 0.5) * cell, gtop - (r0 + 0.5) * cell, gx + (c1 + 0.5) * cell,
                        gtop - (r1 + 0.5) * cell, cell * pdf_cover.LOOP_RADIUS, pal["accent"], 2.2)
        limits = (start + 20, 20, w - 20, h - 20)
        grow = cell / (0.4 * 72.0)  # the cover's flock was drawn for cells of about 0.4 in
        wishes = [(gx + fx * size, gtop - size + fy * size, inches * 72.0 * grow, heading)
                  for fx, fy, inches, heading in pdf_cover.FLOCK]
        flock = art.place_flock(wishes, limits,
                                pdf_cover.word_boxes(demo["placements"], gx, gtop, cell),
                                margin=pdf_cover.BIRD_HALO + 1.0,
                                reach=pdf_cover.BIRD_REACH * cell, step=cell / 10.0)
        # three more birds fly in the open sky between the text box and the grid
        sky = [(start + 120, 380, 46.0, 28), (start + 250, 210, 34.0, 20), (start + 330, 450, 26.0, 33)]
        boxes = [art.bird_box(bx, by, half, heading, pdf_cover.BIRD_HALO)
                 for bx, by, half, heading in flock]

        def hidden(r, k):
            cx, cy = gx + (k + 0.5) * cell, gtop - (r + 0.5) * cell
            letter = (cx - 0.28 * cell, cy - 0.24 * cell, cx + 0.28 * cell, cy + 0.24 * cell)
            return any(art.boxes_touch(letter, box) for box in boxes)

        if plain:
            for r in range(count):
                for k in range(count):
                    if (r, k) in found or not hidden(r, k):
                        c.setFillColor(pal["paper"] if (r, k) in found else pal["ground2"])
                        c.circle(gx + (k + 0.5) * cell, gtop - (r + 0.5) * cell, cell * 0.1,
                                 stroke=0, fill=1)
        else:
            art.letter_grid(c, gx, gtop, cell, demo["grid"], pdf_cover.SANSB, cell * 0.6,
                            pal["ground2"], only=lambda r, k: (r, k) not in found and not hidden(r, k))
            art.letter_grid(c, gx, gtop, cell, demo["grid"], pdf_cover.SANSB, cell * 0.6,
                            pal["paper"], only=lambda r, k: (r, k) in found)
        for bx, by, half, heading in flock + sky:
            art.bird(c, bx, by, half, heading, pal["paper"], halo=pal["ground"],
                     halo_width=pdf_cover.BIRD_HALO)
        return {"min_text_px": None if plain else round(cell * 0.6, 1),
                "birds": len(flock) + len(sky), "art_from_x_px": start,
                **({"text": "none"} if plain else {})}

    return draw_image(SIZES["overlay"], draw)


def rung_chart(book, data):
    """Module 3 of the sudoku book: the five rungs as steps, each with its name and its
    number of puzzles, from the book definition and the real puzzles."""
    pal = pdf_cover.PALETTES["ladder"]
    rungs = []
    for rung in book["rungs"]:
        n = sum(1 for p in data["puzzles"] if p["rung"] == rung["level"])
        rungs.append((rung["level"], rung["name"], n))
    sans, bold = pdf_cover.SANS, pdf_cover.SANSB

    def draw(c, w, h):
        c.setFillColor(pal["ground"])
        c.rect(0, 0, w, h, stroke=0, fill=1)
        margin, square, gap = 28.0, 74.0, 30.0
        row = (h - 2 * margin) / len(rungs)
        smallest = 99.0
        for k, (level, name, n) in enumerate(rungs):
            y = margin + k * row + (row - square) / 2
            x = margin + k * 14.0
            c.setFillColor(pal["accent"])
            c.roundRect(x, y, square, square, 8, stroke=0, fill=1)
            c.setFillColor(pal["ground"])
            c.setFont(bold, 48)
            c.drawCentredString(x + square / 2, y + square / 2 - 17, str(level))
            tx = x + square + 22
            room = w - margin - tx
            size = 30.0
            lines = wrap_lines(name, bold, size, room)
            while len(lines) > 2:
                size -= 1
                lines = wrap_lines(name, bold, size, room)
            detail = "%d puzzles" % n
            block = len(lines) * size * 1.05 + 30
            ty = y + square / 2 + block / 2 - size * 0.8
            c.setFillColor(pal["paper"])
            c.setFont(bold, size)
            for line in lines:
                c.drawString(tx, ty, layout.typeset(line))
                ty -= size * 1.05
            c.setFillColor(pal["accent"])
            c.setFont(sans, 28)
            c.drawString(tx, ty - 2, detail)
            smallest = min(smallest, size, 28)
            if layout.text_width(lines[0], bold, size) > room + 0.5:
                raise AplusError("rung name too wide for the chart: %s" % name)
        return {"min_text_px": smallest, "rungs": len(rungs)}

    return draw_image(SIZES["single"], draw)


def habitat_chart(book, data):
    """Module 3 of the bird book: the eight habitat sections as cards, each with its
    number of puzzles and of different birds, counted from the real puzzles."""
    pal = pdf_cover.PALETTES["birds"]
    cards = []
    for habitat in data["habitats"]:
        mine = [p for p in data["puzzles"] if p["habitat"] == habitat["id"]]
        birds = {name for p in mine for name in p["names"]}
        cards.append((habitat["title"], len(mine), len(birds)))
    sans, bold = pdf_cover.SANS, pdf_cover.SANSB

    def draw(c, w, h):
        c.setFillColor(pal["ground"])
        c.rect(0, 0, w, h, stroke=0, fill=1)
        margin, gap = 14.0, 10.0
        cols, rows = 2, (len(cards) + 1) // 2
        cw = (w - 2 * margin - gap) / cols
        ch = (h - 2 * margin - (rows - 1) * gap) / rows
        smallest = 99.0
        for k, (title, puzzles, birds) in enumerate(cards):
            col, row = k % cols, k // cols
            x = margin + col * (cw + gap)
            y = h - margin - (row + 1) * ch - row * gap
            c.setFillColor(CARD_GREEN)
            c.roundRect(x, y, cw, ch, 10, stroke=0, fill=1)
            pad = 12.0
            size = 28.0
            lines = wrap_lines(title, bold, size, cw - 2 * pad)
            if len(lines) > 2:
                raise AplusError("habitat title needs three lines: %s" % title)
            ty = y + ch - pad - size * 0.8
            c.setFillColor(pal["paper"])
            c.setFont(bold, size)
            for line in lines:
                c.drawString(x + pad, ty, layout.typeset(line))
                ty -= size * 1.08
            detail = "%d puzzles, %d birds" % (puzzles, birds)
            if layout.text_width(detail, sans, 28) > cw - 2 * pad or any(
                    layout.text_width(line, bold, size) > cw - 2 * pad for line in lines):
                raise AplusError("habitat card text too wide: %s" % title)
            c.setFillColor(pal["paper"])  # gold on the card green read at only about 3.2:1
            c.setFont(sans, 28)
            c.drawString(x + pad, y + pad + 2, detail)
            smallest = min(smallest, size)
        return {"min_text_px": smallest, "cards": len(cards),
                "birds_per_section": [b for _, _, b in cards]}

    return draw_image(SIZES["single"], draw)


def cover_thumbnail(cover_pdf, book, pages, size, background=(236, 233, 226)):
    """The front of the paperback cover on a plain panel, for the comparison chart."""
    full = render(cover_pdf, 1, 200)
    k = 200 / 72.0
    tw, th = book["trim_in"]
    spine = kdp.spine_width(pages)
    x0 = (kdp.BLEED_IN + tw + spine) * 72 * k
    y0 = kdp.BLEED_IN * 72 * k
    front = full.crop((int(round(x0)), int(round(y0)), int(round(x0 + tw * 72 * k)),
                       int(round(y0 + th * 72 * k))))
    inner = (size[0] - 2 * max(4, size[0] // 25), size[1] - 2 * max(4, size[0] // 25))
    framed, scale = fit(front, inner, background)
    out = Image.new("RGB", size, background)
    out.paste(framed, ((size[0] - inner[0]) // 2, (size[1] - inner[1]) // 2))
    return out, {"px_per_pt": round(scale * k, 3)}


# ------------------------------------------------------------------ saving and checking


def save(image, folder, name):
    """Save as RGB PNG with a 300 dpi tag; JPEG (quality 90) only if the PNG is 2 MB or
    more. Returns the file name used."""
    image = image.convert("RGB")
    path = os.path.join(folder, name)
    image.save(path, "PNG", dpi=(300, 300), optimize=True)
    if os.path.getsize(path) >= MAX_BYTES:
        os.remove(path)
        name = name[:-4] + ".jpg"
        path = os.path.join(folder, name)
        image.save(path, "JPEG", quality=90, dpi=(300, 300))
    return name


def image_problems(path, size):
    """Reasons an image file would be refused; empty when it is fine."""
    faults = []
    with Image.open(path) as image:
        if image.size != tuple(size):
            faults.append("%s is %d x %d, not %d x %d" % (os.path.basename(path), image.size[0],
                                                          image.size[1], size[0], size[1]))
        if image.mode != "RGB":
            faults.append("%s is %s, not RGB" % (os.path.basename(path), image.mode))
        if getattr(image, "n_frames", 1) != 1:
            faults.append("%s is animated" % os.path.basename(path))
        if image.format not in ("PNG", "JPEG"):
            faults.append("%s is %s" % (os.path.basename(path), image.format))
    if os.path.getsize(path) >= MAX_BYTES:
        faults.append("%s is %d bytes" % (os.path.basename(path), os.path.getsize(path)))
    return faults


# ------------------------------------------------------------------ the crops of each book


def sudoku_puzzle_page(interior, number):
    """The page of puzzle `number` in a sudoku ladder interior: puzzles follow each
    other, and each lesson page after the first puzzle pushes them one page on."""
    page = interior["first_puzzle_page"] + number - 1
    for lesson in sorted(interior["lesson_page_numbers"]):
        if interior["first_puzzle_page"] < lesson <= page:
            page += 1
    return page


def sudoku_crops(paper_dir, book, data, info):
    """The three pictures of module 2 for the sudoku book, cut from its real pages."""
    pdf = os.path.join(paper_dir, "interior.pdf")
    interior = info["interior"]
    shots = []
    # (a) the hidden-single lesson diagram, grid only (the tiny row and column
    # numbers beside it stay out)
    page = interior["lesson_page_numbers"][1]
    words = page_words(pdf, page)
    labels = [w for w in words if len(w[4]) == 1 and w[4].isdigit() and w[3] - w[1] < 11]
    top_row = min(w[1] for w in labels)
    cols = sorted(((w[0] + w[2]) / 2 for w in labels if abs(w[1] - top_row) < 1))
    left_col = min(w[0] for w in labels)
    rows = sorted(((w[1] + w[3]) / 2 for w in labels if abs(w[0] - left_col) < 1))
    if len(cols) != 9 or len(rows) != 9:
        raise AplusError("lesson page %d: cannot find the diagram" % page)
    s = (cols[-1] - cols[0]) / 8.0
    box = (cols[0] - s / 2 - 3, rows[0] - s / 2 - 3, cols[-1] + s / 2 + 3, rows[-1] + s / 2 + 3)
    shots.append(crop_page(pdf, page, box, SIZES["three"], words))
    # (b) the top of a rung-3 puzzle page: number, the moves that solve it, the grid's
    # upper left; the shortest technique line of the rung, so the crop can be large
    rung3 = [p for p in data["puzzles"] if p["rung"] == 3]
    shortest = min(len(p["solves_with"]) for p in rung3)

    def corner(p):  # givens in the four rows and four columns the crop shows
        return sum(1 for i, ch in enumerate(p["givens"]) if ch != "0" and i // 9 < 4 and i % 9 < 4)

    puzzle = max((p for p in rung3 if len(p["solves_with"]) == shortest),
                 key=lambda p: (corner(p), -p["number"]))
    page = sudoku_puzzle_page(interior, puzzle["number"])
    words = page_words(pdf, page)
    reading = sorted(words, key=lambda w: (round(w[1]), w[0]))
    head = reading[0]
    if [w[4] for w in reading[:2]] != ["Puzzle", str(puzzle["number"])]:
        raise AplusError("page %d is not puzzle %d" % (page, puzzle["number"]))
    line = [w for w in words if head[3] < w[1] < head[3] + 30]
    gx, gtop, cell = sudoku_digit_grid(words, puzzle["givens"])
    right = gx + cell * next(k for k in range(1, 10) if gx + cell * k >= max(w[2] for w in line) + 3) + 2
    bottom = gtop + 4 * cell + 2
    box = (head[0] - 8, head[1] - 10, right, bottom)
    shots.append(crop_page(pdf, page, box, SIZES["three"], words))
    # (c) one solution grid with its label, padded to a square with page white
    page = interior["solutions_page"]
    words = page_words(pdf, page)
    first = data["puzzles"][0]
    label = next(w for k, w in enumerate(words[:-1]) if w[4] == "Puzzle"
                 and words[k + 1][4] == str(first["number"]))
    region = (label[0] - 5, label[3], label[0] + 260, label[3] + 262)
    gx, gtop, cell = sudoku_digit_grid(words, first["solution"], region)
    box = (label[0] - 4, label[1] - 4, gx + 9 * cell + 4, gtop + 9 * cell + 4)
    shots.append(crop_page(pdf, page, box, SIZES["three"], words))
    for (image, facts), what in zip(shots, ("lesson diagram", "puzzle page", "solution grid")):
        facts["what"] = what
    return shots


def bird_letters(words, region):
    """Single letters of a word-search grid inside `region`: their centres."""
    return [((w[0] + w[2]) / 2, (w[1] + w[3]) / 2) for w in words
            if len(w[4]) == 1 and w[4].isupper() and region[0] <= w[0] and w[2] <= region[2]
            and region[1] <= w[1] and w[3] <= region[3]]


def solution_window(puzzles, count, span=9):
    """The puzzle and the span x span window of its solution that holds whole as many
    names as possible, up to three, and cuts the fewest others: (puzzle, row, column, span)."""
    best = None
    for p in puzzles:
        names = [set(ws.word_cells(q)) for q in p["placements"]]
        for r0 in range(count - span + 1):
            for c0 in range(count - span + 1):
                window = {(r, c) for r in range(r0, r0 + span) for c in range(c0, c0 + span)}
                whole = sum(1 for cells in names if cells <= window)
                cut = sum(1 for cells in names if cells & window and not cells <= window)
                score = (min(whole, 3), -cut)
                if best is None or score > best[0]:
                    best = (score, p, r0, c0)
    if best is None or best[0][0] < 2:
        raise AplusError("no solution window holds two whole names")
    return best[1], best[2], best[3], span


def solution_grid(words, grid, left, cell, region):
    """Where a printed word-search solution lies: (left, top, cell) in points from the
    top-left. `left` is its known left edge; the top comes from the single letters,
    and every single letter is checked against the puzzle's grid."""
    letters = [((w[0] + w[2]) / 2, (w[1] + w[3]) / 2, w[4]) for w in words
               if len(w[4]) == 1 and w[4].isupper() and region[0] <= w[0] and w[2] <= region[2]
               and region[1] <= w[1] and w[3] <= region[3]]
    if not letters:
        raise AplusError("no letters under the solution label")
    top = min(cy for _, cy, _ in letters) - cell / 2
    for cx, cy, ch in letters:
        r, c = int((cy - top) // cell), int((cx - left) // cell)
        if not (0 <= r < len(grid) and 0 <= c < len(grid)) or grid[r][c] != ch:
            raise AplusError("printed letter %s at (%.0f, %.0f) is not the solution's" % (ch, cx, cy))
    return left, top, cell


def bird_crops(paper_dir, book, data, info):
    """The three pictures of module 2 for the bird book, cut from its real pages."""
    pdf = os.path.join(paper_dir, "interior.pdf")
    interior = info["interior"]
    cell = interior["cell_in"] * 72.0
    count = book["grid_size"]
    page_w, page_h = interior["page_size_pt"]
    # the solution grids: two to a row across the text block (pdf_interior's rule)
    text_w = page_w - (interior["gutter_in"] + 0.5) * 72.0
    solution_size = min(2.34 * 72.0, (text_w - 14) / 2.0)
    first_page = interior["first_puzzle_page"]
    shots = []

    def grid_of(words):
        heading = next(w for w in words if w[4] == "Puzzle")
        letters = bird_letters(words, (0, heading[3] + 20, 999, heading[3] + 20 + count * cell + 30))
        return min(x for x, _ in letters) - cell / 2, min(y for _, y in letters) - cell / 2

    # (a) the foot of a puzzle from the first section: the last rows of letters and the
    # first column of names; the page is chosen so no name is cut
    best = None
    for p in [p for p in data["puzzles"] if p["band"] == 1]:
        page = first_page + p["number"] - 1
        words = page_words(pdf, page)
        gx, gtop = grid_of(words)
        names = [w for w in words if w[1] > gtop + count * cell and w[3] < page_h - 40]
        middle = gx + count * cell / 2
        col1 = [w for w in names if w[0] < middle - 20]
        col2 = [w for w in names if w[0] >= middle - 20]
        if not col1 or not col2:
            continue
        lo = max(w[2] for w in col1) + 3
        hi = min(w[0] for w in col2) - 9 - 7 - 3  # the tick box stands 16 pt before a name
        edges = [gx + k * cell for k in range(1, count) if lo <= gx + k * cell <= hi]
        if not edges:
            continue
        right = edges[-1]
        bottom = max(w[3] for w in col1) + 6
        box = (gx - 9, gtop + (count - 4) * cell, right, bottom)
        if not cut_words(words, box) and (best is None or right - gx > best[0]):
            best = (right - gx, page, box, words)
    if best is None:
        raise AplusError("no first-section page gives a clean crop of letters and names")
    # page white above the top row, and the right edge (inside the grid, so the frame
    # runs on) fading out, so the picture reads as part of a page, not a slip
    shots.append(crop_page(pdf, best[1], best[2], SIZES["three"], best[3], pad_top=30, fade=48))
    # (b) the top right of a puzzle from the last section: the arrows for all eight
    # directions over the first rows of letters; the page with the shortest section
    # name leaves the widest crop
    best = None
    last = [p for p in data["puzzles"] if p["band"] == max(q["band"] for q in data["puzzles"])]
    for p in last:
        page = first_page + p["number"] - 1
        words = page_words(pdf, page)
        gx, gtop = grid_of(words)
        heading = [w for w in words if w[3] <= gtop + 1]
        lo = max(w[2] for w in heading) + 3
        edges = [gx + k * cell for k in range(1, count) if gx + k * cell >= lo]
        left = edges[0]
        box = (left, heading[0][1] - 10, gx + count * cell + 9, gtop + 7 * cell)
        if not cut_words(words, box) and (best is None or box[2] - box[0] > best[0]):
            best = (box[2] - box[0], page, box, words)
    shots.append(crop_page(pdf, best[1], best[2], SIZES["three"], best[3]))
    # (c) part of one solution from the last section, enlarged: nine by nine cells round
    # two or three whole outlined names (a whole 15 x 15 solution prints its letters too
    # small for a phone column)
    p, r0, c0, span = solution_window(last, count)
    page = interior["solutions_page"] + (p["number"] - 1) // 4
    words = page_words(pdf, page)
    label = next(w for k, w in enumerate(words[:-1]) if w[4] == "Puzzle"
                 and words[k + 1][4] == str(p["number"]))
    # the grid stands under its label, with the label's left edge
    below = (label[0] - 3, label[3], label[0] + solution_size + 3, label[3] + solution_size + 12)
    gx, gtop, sc = solution_grid(words, p["grid"], label[0], solution_size / count, below)
    edge = 2.0  # take the grid's frame along when the window reaches it
    box = (gx + c0 * sc - (edge if c0 == 0 else 0), gtop + r0 * sc - (edge if r0 == 0 else 0),
           gx + (c0 + span) * sc + (edge if c0 + span == count else 0),
           gtop + (r0 + span) * sc + (edge if r0 + span == count else 0))
    # the box lies on cell lines, so it cuts no glyph; poppler's joined letters ("WW")
    # may still straddle it, hence cuts_ok
    shots.append(crop_page(pdf, page, box, SIZES["three"], words, dpi=2 * RENDER_DPI, cuts_ok=True))
    shots[-1][1].update(puzzle=p["number"], window=[r0, c0, span])
    for (image, facts), what in zip(shots, ("puzzle page, first section", "puzzle page, last section",
                                            "part of a solution grid")):
        facts["what"] = what
    return shots


# ------------------------------------------------------------------ build


def build_images(book, data, paper_dir, info, folder, font_dir=None):
    """Write the module images of one book into `folder`. Returns their facts."""
    FONT_DIR[0] = font_dir
    os.makedirs(folder, exist_ok=True)
    if book["kind"] == "sudoku":
        overlay, crops, chart = overlay_ladder, sudoku_crops, rung_chart
    else:
        overlay, crops, chart = overlay_birds, bird_crops, habitat_chart
    facts = {}
    image, about = overlay(book, data)
    name = save(image, folder, "m1-overlay-1940x600.png")
    facts[name] = dict(about, size=list(SIZES["overlay"]), kind="drawn")
    image, about = overlay(book, data, plain=True)
    spare = save(image, folder, OVERLAY_SPARE)
    facts[spare] = dict(about, size=list(SIZES["overlay"]), kind="drawn, no text",
                        spare_for=name)
    for k, (image, about) in enumerate(crops(paper_dir, book, data, info), start=1):
        name = save(image, folder, "m2-three-%d-600x600.png" % k)
        facts[name] = dict(about, size=list(SIZES["three"]), kind="crop of a paperback page")
    image, about = chart(book, data)
    name = save(image, folder, "m3-left-600x600.png")
    facts[name] = dict(about, size=list(SIZES["single"]), kind="drawn")
    for name, about in facts.items():
        path = os.path.join(folder, name)
        about["bytes"] = os.path.getsize(path)
        about["problems"] = image_problems(path, about["size"])
        if about.get("min_text_px") is not None and about["min_text_px"] < MIN_TEXT_PX:
            about["problems"].append("%s: smallest text %.1f px, below %d" % (
                name, about["min_text_px"], MIN_TEXT_PX))
    return facts


def build_compare(books_and_covers, folder):
    """Comparison-chart pictures: each book's front cover on a plain panel, 300 x 600 and
    the 150 x 300 fallback."""
    os.makedirs(folder, exist_ok=True)
    facts = {}
    for book, cover_pdf, pages in books_and_covers:
        for key in ("compare", "compare_small"):
            size = SIZES[key]
            image, about = cover_thumbnail(cover_pdf, book, pages, size)
            name = save(image, folder, "%s-%dx%d.png" % (book["slug"], size[0], size[1]))
            path = os.path.join(folder, name)
            facts[name] = dict(about, size=list(size), bytes=os.path.getsize(path),
                               problems=image_problems(path, size), kind="paperback front cover")
    return facts


def to_markdown(project, image_facts, folder_note):
    """The paste sheet for one book's A+ project: module by module, every field."""
    lines = [
        "# A+ Content: %s" % project["title"],
        "",
        "One project for this book, applied to its paperback and its hardcover. Language: %s."
        % project["language"],
        "Pictures are in %s. Character counts are ours; the A+ manager shows its own." % folder_note,
        "Module names are the ones on KDP's module help page; the A+ manager may word them",
        "slightly differently.",
        "",
    ]
    for index, module in enumerate(project["modules"], start=1):
        lines += ["## Module %d: %s" % (index, module["type"]), ""]
        if module.get("image"):
            about = image_facts.get(module["image"], {})
            lines.append("- Picture: `%s` (%d x %d px%s)" % (
                module["image"], module["size"][0], module["size"][1],
                ", smallest text %.0f px" % about["min_text_px"] if about.get("min_text_px") else ""))
        if module.get("headline"):
            lines.append("- Headline (%d characters): %s" % (len(module["headline"]), module["headline"]))
        if module.get("body"):
            lines.append("- Body (%d characters):" % len(module["body"]))
            lines += ["", "```text", module["body"], "```", ""]
        if module.get("alt"):
            lines.append("- Alt text (%d characters): %s" % (len(module["alt"]), module["alt"]))
        if module.get("image_spare"):
            lines += ["- If Amazon rejects this module for text in the background picture: upload "
                      "`%s` instead (the same picture with no digits or letters), alt text (%d "
                      "characters): %s" % (module["image_spare"], len(module["alt_spare"]),
                                           module["alt_spare"])]
        for k, block in enumerate(module.get("blocks", []), start=1):
            about = image_facts.get(block["image"], {})
            lines += ["", "### Picture %d" % k, "",
                      "- Picture: `%s` (%d x %d px, smallest text %.0f px)" % (
                          block["image"], block["size"][0], block["size"][1],
                          about.get("min_text_px") or 0),
                      "- Headline (%d characters): %s" % (len(block["headline"]), block["headline"]),
                      "- Body (%d characters): %s" % (len(block["body"]), block["body"]),
                      "- Alt text (%d characters): %s" % (len(block["alt"]), block["alt"])]
        if module.get("columns"):
            lines += ["", "| | %s |" % " | ".join(c["title"] for c in module["columns"]),
                      "|---|" + "---|" * len(module["columns"])]
            lines.append("| Picture | %s |" % " | ".join("`%s`" % c["image"] for c in module["columns"]))
            lines.append("| Book | %s |" % " | ".join(c["asin"] for c in module["columns"]))
            for row in module["rows"]:
                lines.append("| %s | %s |" % (row["metric"], " | ".join(row["values"])))
            lines += ["", "Alt texts: %s" % "; ".join(
                "%s (%d characters)" % (c["alt"], len(c["alt"])) for c in module["columns"])]
        for title in module.get("add_after_live", []):
            lines += ["", "When %s is live on Amazon: send Claude its paperback ASIN. Claude adds "
                      "it to this chart as a column (picture and values); then update this module "
                      "in the project and submit it again." % title]
        lines.append("")
    return "\n".join(lines)
