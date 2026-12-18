"""The acceptance checks, run on the real output after every build.

Each check returns a list of faults (empty = pass). build.py stores every result in
build-info.json and fails the build when any check fails.
"""
import json
import os
import re
import subprocess
from collections import deque

import numpy as np
from PIL import Image

from . import dots as dotsmod
from . import hebrew, hidden, library, maze, plan, reuse, words
from . import book as bookmod
from .layout import BOTTOM, INSIDE, OUTSIDE, PAGE_H, PAGE_W, SAFE_H, SAFE_W, TOP

MONTHS = ("January February March April May June July August September October November "
          "December").split()
WEEKDAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
DIVINE = ["יהוה", "אלהים",
          "אלוהים", "אדני",
          "שדי"]
BLOCKED_WORDS = ["god", "easter", "bunny", "pyramid", "pyramids"]
FORBIDDEN_SUBJECTS = {"person", "people", "face", "man", "woman", "boy", "girl", "child", "baby",
                      "haman", "pharaoh", "moses", "esther", "mordechai", "vashti", "ahasuerus",
                      "king", "queen", "angel", "pyramid", "gallows"}
MIN_REGION_SQIN = 0.15


def run(args):
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout


def pdf_text(path, first=None, last=None):
    args = ["pdftotext", "-layout"]
    if first:
        args += ["-f", str(first), "-l", str(last or first)]
    return run(args + [path, "-"])


def page_texts(path, n):
    """Text of every page (pdftotext marks page ends with a form feed)."""
    return run(["pdftotext", "-layout", path, "-"]).split("\f")[:n]


# ------------------------------------------------------------------ the PDF files


def interior_file(path, pages):
    faults = []
    info = run(["pdfinfo", path])
    if not re.search(r"^Pages:\s+%d$" % pages, info, re.M):
        faults.append("pdfinfo: page count is not %d" % pages)
    if pages % 2 or not 110 <= pages <= 120:
        faults.append("page count %d is not even and 110-120" % pages)
    sizes = run(["pdfinfo", "-f", "1", "-l", str(pages), path])
    for m in re.finditer(r"Page\s+\d+ size:\s+([\d.]+) x ([\d.]+)", sizes):
        if abs(float(m.group(1)) - PAGE_W) > 0.5 or abs(float(m.group(2)) - PAGE_H) > 0.5:
            faults.append("a page is not 612 x 792 pt")
            break
    faults += font_faults(path)
    images = run(["pdfimages", "-list", path]).strip().splitlines()[2:]
    if images:
        faults.append("the interior holds %d raster images" % len(images))
    faults += ["pdfcheck: " + f for f in reuse.pdfcheck().problems(path, pages, (PAGE_W, PAGE_H))]
    return faults


def font_faults(path):
    faults = []
    rows = run(["pdffonts", path]).strip().splitlines()[2:]
    if not rows:
        faults.append("no fonts found")
    for row in rows:
        name = row.split()[0]
        if "Type 3" in row:
            faults.append("Type 3 font: %s" % name)
        if not re.search(r"\byes\s+(yes|no)\s+(yes|no)\s+\d+\s+\d+\s*$", row):
            faults.append("font not embedded: %s" % name)
        if "+Andika" not in name:
            faults.append("font other than Andika: %s" % name)
    return faults


def cover_file(path, g):
    faults = []
    info = run(["pdfinfo", path])
    m = re.search(r"Page size:\s+([\d.]+) x ([\d.]+)", info)
    if not m or abs(float(m.group(1)) - g["width"]) > 0.5 or abs(float(m.group(2)) - g["height"]) > 0.5:
        faults.append("cover size differs from KDP's formula")
    faults += font_faults(path)
    faults += ["pdfcheck: " + f for f in reuse.pdfcheck().problems(
        path, 1, (g["width"], g["height"]), allow_rgb=True)]
    images = run(["pdfimages", "-list", path]).strip().splitlines()[2:]
    if images:
        faults.append("the cover holds raster images")
    return faults


def raster(path, dpi, first=None, last=None, folder=None):
    """Grey PNG pages of a PDF, as numpy arrays."""
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        args = ["pdftoppm", "-r", str(dpi), "-gray", "-png"]
        if first:
            args += ["-f", str(first), "-l", str(last or first)]
        subprocess.run(args + [path, os.path.join(tmp, "p")], check=True)
        files = sorted(os.listdir(tmp))
        return [np.asarray(Image.open(os.path.join(tmp, f)).convert("L")) for f in files]


def safe_area(path, pages, proof):
    """No ink outside the mirrored safe area, except the page number (and the proof line)."""
    faults = []
    dpi = 50
    k = dpi / 72.0
    for i, a in enumerate(raster(path, dpi)):
        number = i + 1
        dark = a < 128
        x0 = INSIDE if number % 2 == 1 else OUTSIDE
        keep = np.zeros_like(dark)
        h, w = dark.shape
        sx0, sx1 = int(x0 * k) - 1, int((x0 + SAFE_W) * k) + 2
        sy0, sy1 = int(TOP * k) - 1, int((TOP + SAFE_H) * k) + 2
        keep[max(sy0, 0):sy1, max(sx0, 0):sx1] = True
        cx = (x0 + SAFE_W / 2) * k                         # the page number
        keep[int((PAGE_H - BOTTOM) * k):, int(cx - 20 * k):int(cx + 20 * k)] = True
        if proof:
            keep[:int(TOP * k), :] = True
        stray = np.logical_and(dark, ~keep).sum()
        if stray:
            faults.append("page %d: %d dark pixels outside the safe area" % (number, stray))
        if not dark[sy0:sy1, sx0:sx1].any():
            faults.append("page %d looks blank" % number)
    return faults


EDGE = 0.25 * 72          # every glyph and path at least this far from every trim edge
GUTTER = 0.375 * 72       # and this far from the binding edge


def edge_ink(path):
    """pdfminer bounding boxes of every character and every path (stroked paths grown by
    half their line width) keep EDGE from the trim and GUTTER from the binding side
    (the left edge of odd pages, the right edge of even pages)."""
    from pdfminer.high_level import extract_pages
    from pdfminer.layout import LTChar, LTContainer, LTCurve

    def leaves(box):
        for o in box:
            if isinstance(o, LTContainer):
                yield from leaves(o)
            else:
                yield o

    faults = []
    for i, page in enumerate(extract_pages(path)):
        number = i + 1
        left = GUTTER if number % 2 == 1 else EDGE
        right = EDGE if number % 2 == 1 else GUTTER
        worst = None
        for o in leaves(page):
            if not isinstance(o, (LTChar, LTCurve)):
                continue
            pad = (o.linewidth or 0) / 2 if isinstance(o, LTCurve) and o.stroke else 0
            room = min(o.x0 - pad - left, page.width - o.x1 - pad - right,
                       o.y0 - pad - EDGE, page.height - o.y1 - pad - EDGE)
            if room < 0 and (worst is None or room < worst[0]):
                worst = (room, type(o).__name__)
        if worst:
            faults.append("page %d: a %s is %.1f pt too close to the trim" % (
                number, worst[1], -worst[0]))
    return faults


def barcode_empty(path, g):
    a = raster(path, 72)[0]
    x0, y0, x1, y1 = g["barcode"]
    h = a.shape[0]
    box = a[int(h - y1) + 2:int(h - y0) - 2, int(x0) + 2:int(x1) - 2]
    return [] if box.min() > 245 else ["the barcode box is not empty"]


# ------------------------------------------------------------------ words on the pages


def no_dates(texts):
    faults = []
    for where, t in texts.items():
        for m in re.finditer(r"\b\d{4}\b", t):
            faults.append("%s: four-digit number %s" % (where, m.group(0)))
        for name in MONTHS + WEEKDAYS:
            if re.search(r"\b%s\b" % name, t):
                faults.append("%s: names %s" % (where, name))
    return faults


def respect(texts, hebrew_strings, book):
    faults = []
    for where, t in texts.items():
        for w in BLOCKED_WORDS:
            if re.search(r"\b%s\b" % w, t, re.I):
                faults.append("%s: blocked word %r" % (where, w))
    for s in hebrew_strings:
        bare = "".join(ch for ch in s if ch in hebrew.LETTERS or ch == " ")
        for name in DIVINE:
            if name in bare.split():
                faults.append("Hebrew divine name in %r" % s)
    for name in library.NAMES:
        tokens = set(name.lower().split("_"))
        bad = tokens & FORBIDDEN_SUBJECTS
        if bad:
            faults.append("drawing %r names a forbidden subject %s" % (name, sorted(bad)))
    if book["slug"] == "passover":
        tenth = book["hebrew"]["ten_plagues_in_order"][9]["english"]
        if tenth in book["plague_art"]:
            faults.append("the tenth plague has a drawing")
    return faults


def english_share(interior_text, drawn, book):
    """Share of English words among all words printed. Every Hebrew string is drawn
    beside its transliteration, so each drawn string counts its Hebrew words and its
    transliteration's words as non-English, and the transliteration words are taken
    out of the Latin words pdftotext finds."""
    translit = {e["hebrew"]: e["translit"] for e in bookmod.every_hebrew_string(book)}
    latin = len(re.findall(r"[A-Za-z']+", interior_text))
    heb_words = sum(len(s.split()) for s in drawn)
    tr_words = sum(len(re.findall(r"[A-Za-z']+", translit.get(s, ""))) for s in drawn)
    english = latin - tr_words
    share = english / float(english + tr_words + heb_words)
    return share, ([] if share >= 0.90 else ["English is only %.1f%% of the words" % (100 * share)])


def hebrew_strings_ok(drawn, book):
    faults = []
    known = {e["hebrew"] for e in bookmod.every_hebrew_string(book)}
    for s in sorted(set(drawn)):
        if s not in known:
            faults.append("Hebrew string not in the word list: %r" % s)
        faults += ["Hebrew: " + f for f in hebrew.spelling_problems(s)]
    return faults


# ------------------------------------------------------------------ the puzzles


def puzzles(book, content, pages, answer_text):
    faults = []
    for m in content["mazes"]:
        tag = "maze %d" % m["number"]
        faults += ["%s: %s" % (tag, f) for f in maze.problems(m)]
        if len(m["passages"]) != len(m["cells"]) - 1:
            faults.append("%s: passages are not cells - 1" % tag)
        if m["geom"]["cell"] < plan.MIN_CORRIDOR[m["level"]] - 0.01:
            faults.append("%s: corridor narrower than its level allows" % tag)
        if "%s %d" % (book["text"]["maze_title"], m["number"]) not in answer_text:
            faults.append("%s is missing from the answers" % tag)
    every = bookmod.all_words(book)
    labels = [ws["label"] for ws in content["wordsearches"]]
    if len(set(labels)) != len(labels):
        faults.append("two word searches share a title")
    themes = [ws for ws in content["wordsearches"] if ws["kind"] == "theme"]
    if len({tuple(sorted(ws["words"])) for ws in themes}) != len(themes):
        faults.append("two themed word searches share their words")
    for i, ws in enumerate(content["wordsearches"]):
        tag = ws["label"]
        faults += ["%s: %s" % (tag, f) for f in words.problems(ws, every)]
        if tag not in answer_text:
            faults.append("%s is missing from the answers" % tag)
    instruction = book["dots_text"]["instruction"]
    for dp in content["dots"]:
        tag = "%s %d" % (book["dots_text"]["title"], dp["number"])
        drawing = library.get(dp["art"])
        outline = plan.page_outline(drawing, dp["transform"], dp.get("close", 0.0))
        kept = plan.dot_detail_parts(drawing, dp["transform"], outline)
        faults += ["%s: %s" % (tag, f) for f in dotsmod.problems(
            dp, plan.dot_detail_geometry(kept, outline), dp["frame"], dp["level"],
            plan.drawn_details(kept), outline,
            plan.outline_edges(drawing, dp["transform"], outline))]
        if tag not in answer_text:
            faults.append("%s is missing from the answers" % tag)
    faults += dot_strips(content, pages)
    for hp in content["hidden"]:
        tag = "%s %d" % (book["hidden"]["title"], hp["number"])
        faults += ["%s: %s" % (tag, f) for f in hidden.problems(library.get, hp, hp["scene_box"],
                                                                       library.kinds)]
        if len(hidden.key_circles(library.get, hp)) != sum(hp["counts"].values()):
            faults.append("%s: key circles differ from the targets" % tag)
        if tag not in answer_text:
            faults.append("%s is missing from the answers" % tag)
    sp = content["specials"]
    for key in ("match_names", "match_hebrew", "match_baskets", "match_mitzvot"):
        if key in sp and plan.fixed_points(sp[key]["left"], sp[key]["right"]):
            faults.append("%s: a pair already lies straight across" % key)
    h = book["hebrew"]
    if book["slug"] == "passover":
        if sp["seder_order"]["answer"] != h["seder_order_page_cards"]:
            faults.append("seder order answer differs from the word list")
        steps = [s["translit"] for s in h["seder_steps_in_order"]]
        cards = h["seder_order_page_cards"]
        if [c for c in steps if c in cards] != cards:
            faults.append("seder order cards are not in seder order")
        if len(steps) != 15:
            faults.append("the seder chart does not have 15 steps")
        if len(sp["count_hail"]["stones"]) != sp["count_hail"]["count"]:
            faults.append("hailstones drawn differ from the answer")
        if len(sp["count_frogs"]["items"]) != sp["count_frogs"]["count"]:
            faults.append("frogs drawn differ from the answer")
    else:
        if sp["story_order"]["answer"] != list(range(6)) or len(h["purim_story_cards_in_order"]) != 6:
            faults.append("story order differs from the word list")
        for key in ("count_hamantaschen", "count_groggers"):
            if len(sp[key]["items"]) != sp[key]["count"]:
                faults.append("%s: drawn differs from the answer" % key)
    faults += count_frames(sp)
    return faults


# The only word strip a dot-to-dot may show: the glossary word that names its drawing. Fixed
# here by hand, not read from the book file, so a wrong word there fails (the scepter's page
# said "king" and the party hat's "costume" while the check compared the page with its own
# copy). A drawing not listed shows no strip.
DOT_WORDS = {
    "seder_plate": "seder plate", "matzah": "matzah", "book_closed": "Haggadah",
    "kiddush_cup": "cup", "door_open": "Elijah", "frog": "frog",
    "hamantasch": "hamantaschen", "tzedakah_box": "gifts to people in need",
    "scroll_rolled": "Megillah (scroll)", "mask_plain": "mask", "grogger": "grogger",
    "tower": "Shushan", "crown": "crown", "gift_basket": "gifts of food to friends",
    "cookie_plate": "festive meal",
}


def dot_strips(content, pages):
    """Each dot-to-dot shows the word DOT_WORDS gives its drawing, or no strip."""
    faults = []
    for p in pages:
        if p["kind"] == "dots":
            art = content["dots"][p["ref"]]["art"]
            if p.get("strip") not in (None, DOT_WORDS.get(art)):
                faults.append("page %d: the word strip %r does not name the %s" % (
                    p["number"], p.get("strip"), art))
    return faults


def count_frames(sp):
    """On a counting page every thing to count lies inside the framed box, apart from the
    others and the frame (hidden.spacing_problems), and the "Count these:" picture lies
    below the frame, so it is not counted as one more."""
    from . import interior
    faults = []
    x0, y0, x1, y1 = plan.COUNT_BOX
    for key, val in sp.items():
        items = (val.get("items") or []) if isinstance(val, dict) else []
        faults += ["%s: %s" % (key, f) for f in hidden.spacing_problems(library.get, items,
                                                                        plan.COUNT_BOX)]
    for x, y in sp.get("count_hail", {}).get("stones", []):
        r = sp["count_hail"]["r"]
        if not (x0 <= x - r and x + r <= x1 and y0 <= y - r and y + r <= y1):
            faults.append("count_hail: a hailstone leaves the counting frame")
    if interior.COUNT_ROW_Y + 56 >= y0 - interior.COUNT_FRAME_PAD:
        faults.append("the counting legend reaches into the frame")
    return faults


def _erode(mask, times):
    """Binary erosion by a 3 x 3 cross, `times` times (numpy only)."""
    m = mask.copy()
    for _ in range(times):
        e = m.copy()
        e[1:, :] &= m[:-1, :]
        e[:-1, :] &= m[1:, :]
        e[:, 1:] &= m[:, :-1]
        e[:, :-1] &= m[:, 1:]
        e[0, :] = e[-1, :] = e[:, 0] = e[:, -1] = False
        m = e
    return m


def _blobs(mask):
    """Sizes of the 8-connected True components of a sparse mask."""
    left = set(zip(*np.nonzero(mask)))
    sizes = []
    while left:
        stack = [left.pop()]
        n = 0
        while stack:
            y, x = stack.pop()
            n += 1
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    q = (y + dy, x + dx)
                    if q in left:
                        left.remove(q)
                        stack.append(q)
        sizes.append(n)
    return sizes


SOLID_DPI = 144
SOLID_ERODE = 5        # steps: strokes up to 5 pt go (two lines run together are 4 pt)
SOLID_MIN_PX = 2       # a filled shape from about 6 pt (a dot is 6.5 pt) leaves this much


def dot_pages_solid(path, pages, content):
    """Inside the frame of a dot-to-dot the only solid black is the dots and the star:
    once the lines are eroded away (SOLID_ERODE steps at 144 dpi), no patch of black may
    remain away from the dots and numbers. On the first build (before this fix) it found
    the matzah's holes, the lamb's hooves and nose, the hamantasch filling and the mask's
    jewels; lines that touch (tangent circles) leave nothing."""
    faults = []
    k = SOLID_DPI / 72.0
    for p in pages:
        if p["kind"] != "dots":
            continue
        dp = content["dots"][p["ref"]]
        a = raster(path, SOLID_DPI, p["number"])[0]
        h = a.shape[0]
        x0 = INSIDE if p["number"] % 2 == 1 else OUTSIDE

        def px(x, y):
            return int((x0 + x) * k), int(h - (BOTTOM + y) * k)

        solid = _erode(a < 128, SOLID_ERODE)
        keep = np.zeros_like(solid)
        (fx0, fy1), (fx1, fy0) = px(*dp["frame"][:2]), px(*dp["frame"][2:])
        keep[fy0:fy1, fx0:fx1] = True
        for i, (x, y) in enumerate(dp["dots"]):
            r = int((dotsmod.dot_r(i) + 2) * k)
            cx, cy = px(x, y)
            keep[max(cy - r, 0):cy + r + 1, max(cx - r, 0):cx + r + 1] = False
        for bx0, by0, bx1, by1 in dp["labels"]:
            (lx0, ly1), (lx1, ly0) = px(bx0 - 2, by0 - 4), px(bx1 + 2, by1 + 4)
            keep[ly0:ly1, lx0:lx1] = False
        big = [n for n in _blobs(solid & keep) if n >= SOLID_MIN_PX]
        if big:
            faults.append("page %d: %d patches of solid black besides the dots" % (
                p["number"], len(big)))
    return faults


BADGE_DPI = 150
BADGE_WHITE = 0.90


def badges(path, found):
    """Each answer badge (interior.badge) reads clearly: inside its ring, the pixels away
    from the number are at least 90% white at 150 dpi (no art shows through), and the
    number itself is drawn. On the build before this fix the order numbers sat in clear
    boxes over the pictures, so several could not be read."""
    faults = []
    k = BADGE_DPI / 72.0
    pages = {}
    for b in found:
        if b["page"] not in pages:
            pages[b["page"]] = raster(path, BADGE_DPI, b["page"])[0]
        a = pages[b["page"]]
        h = a.shape[0]
        yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
        x = xx / k
        y = (h - yy) / k
        inner = (x - b["cx"]) ** 2 + (y - b["cy"]) ** 2 <= (b["r"] - 2.0) ** 2
        digit = ((abs(x - b["cx"]) <= b["w"] / 2 + 1.5) & (y >= b["base"] - 1.5)
                 & (y <= b["base"] + 0.75 * b["size"] + 1.5))
        rest = inner & ~digit
        white = (a[rest] > 200).mean() if rest.any() else 0.0
        if white < BADGE_WHITE:
            faults.append("page %d: badge %s is %.0f%% white around the number" % (
                b["page"], b["text"], 100 * white))
        if not (a[inner & digit] < 128).any():
            faults.append("page %d: badge %s has no number" % (b["page"], b["text"]))
    return faults


# ------------------------------------------------------------------ coloring pages


def _regions(white):
    """Sizes of the 4-connected white regions that do not touch the border."""
    h, w = white.shape
    seen = np.zeros_like(white)
    sizes = []
    flat_white = white
    for y in range(h):
        row = flat_white[y]
        for x in np.nonzero(row & ~seen[y])[0]:
            if seen[y, x]:
                continue
            q = deque([(y, x)])
            seen[y, x] = True
            n, border = 0, False
            while q:
                cy, cx = q.popleft()
                n += 1
                if cy in (0, h - 1) or cx in (0, w - 1):
                    border = True
                for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                    if 0 <= ny < h and 0 <= nx < w and white[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        q.append((ny, nx))
            if not border:
                sizes.append(n)
    return sizes


SPECK_PX = 4           # a white speck of up to 4 px at 72 dpi (2 x 2 pt, no wider than the
                       # 2 pt line) where two lines nearly meet is part of the line, not a space
MAX_INK = 0.08         # at most 8% of the picture's frame is black
SOLID_DOT_PX = 320     # after SOLID_ERODE steps at 144 dpi a black dot 15 pt across (an eye)
                       # leaves about 314 px; more solid black than that is a filled space


def coloring(path, pages, book):
    """Every enclosed white region of a coloring picture is at least 0.15 sq in (72 dpi),
    apart from specks no wider than the line; the picture is at most 8% ink; no space is
    filled in black (the only solid black allowed is a dot up to 15 pt across, such as an
    eye); the back of every coloring page carries its note. On the first build, whose
    pictures had their small spaces filled in black, the solid rule failed every page."""
    faults = []
    small = {}
    texts = page_texts(path, len(pages))
    min_px = MIN_REGION_SQIN * 72 * 72
    k = SOLID_DPI / 72.0
    for p in pages:
        if p["kind"] == "coloring_back":
            note = " ".join(book["text"]["coloring_back"].split()[:4])
            if note not in " ".join(texts[p["number"] - 1].split()):
                faults.append("page %d: the empty back lacks its note" % p["number"])
        if p["kind"] != "coloring":
            continue
        x0 = INSIDE if p["number"] % 2 == 1 else OUTSIDE
        # the picture's frame (interior.COLORING_BOX), page coordinates, y down
        left, right = x0 + 6, x0 + SAFE_W - 6
        top, bottom = PAGE_H - (BOTTOM + SAFE_H - 50), PAGE_H - (BOTTOM + 10)
        a = raster(path, 72, p["number"])[0]
        crop = a[int(top):int(bottom), int(left):int(right)]
        tiny = [n for n in _regions(crop > 160) if SPECK_PX < n < min_px]
        if tiny:
            small[p["number"]] = len(tiny)
        ink = float((crop < 128).mean())
        if ink > MAX_INK:
            faults.append("page %d: the picture is %.1f%% ink, over %d%%" % (
                p["number"], 100 * ink, 100 * MAX_INK))
        b = raster(path, SOLID_DPI, p["number"])[0]
        solid = _erode(b[int(top * k):int(bottom * k), int(left * k):int(right * k)] < 128,
                       SOLID_ERODE)
        filled = [n for n in _blobs(solid) if n > SOLID_DOT_PX]
        if filled:
            faults.append("page %d: %d spaces filled in black" % (p["number"], len(filled)))
    for number, n in sorted(small.items()):
        faults.append("page %d: %d white regions under 0.15 sq in" % (number, n))
    return faults, small


# ------------------------------------------------------------------ the rest


def repository(repo, needles):
    """No file in the repository folder holds any of the needles (author, out path)."""
    faults = []
    for root, dirs, files in os.walk(repo):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git")]
        for f in files:
            path = os.path.join(root, f)
            if f.lower().endswith((".pdf", ".png")):
                faults.append("binary product in the repository: %s" % os.path.relpath(path, repo))
                continue
            try:
                with open(path, encoding="utf-8") as h:
                    data = h.read()
            except (UnicodeDecodeError, OSError):
                continue
            for n in needles:
                if n and n.lower() in data.lower():
                    faults.append("%s mentions %r" % (os.path.relpath(path, repo), n))
    return faults


def counts_match(meta, counts, cover_text):
    faults = []
    if meta["counts"] != counts:
        faults.append("listing counts differ from the built book")
    for key in ("mazes", "hidden", "wordsearch", "dots", "coloring"):
        if str(counts[key]) not in cover_text:
            faults.append("cover does not show the %s count %d" % (key, counts[key]))
    for key in ("pages", "mazes", "hidden", "wordsearch", "dots", "coloring"):
        if str(counts[key]) not in meta["description"]:
            faults.append("description lacks the %s count" % key)
    return faults


def save(path, data):
    with open(path, "w", encoding="utf-8") as h:
        json.dump(data, h, indent=1, ensure_ascii=False, sort_keys=True)
        h.write("\n")
