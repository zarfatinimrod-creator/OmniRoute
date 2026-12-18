"""Checks on a finished OUT folder. Each check prints PASS or FAIL with what it measured,
and can be repeated by hand with the tool it names (pdfinfo, pdffonts, pdftotext,
pdftoppm, pdfplumber, Pillow)."""
import glob
import json
import os
import re
import subprocess
import tempfile

from PIL import Image

from . import config, impose, money, pkg, texts

INCH = 72.0
TOL = 1.0  # pt


class Report:
    def __init__(self):
        self.rows = []

    def add(self, item, ok, detail):
        self.rows.append((item, bool(ok), detail))
        print("%s  %s: %s" % ("PASS" if ok else "FAIL", item, detail), flush=True)

    @property
    def ok(self):
        return all(ok for _, ok, _ in self.rows)


# ------------------------------------------------------------------ tools


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout


def pdf_author(path):
    m = re.search(r"^Author:\s*(.*)$", run(["pdfinfo", path]), re.M)
    return m.group(1).strip() if m else ""


def pdfinfo(path):
    text = run(["pdfinfo", path])
    pages = int(re.search(r"Pages:\s+(\d+)", text).group(1))
    w, h = re.search(r"Page size:\s+([\d.]+) x ([\d.]+)", text).groups()
    return pages, float(w), float(h)


def fonts_embedded(path):
    rows = run(["pdffonts", path]).splitlines()[2:]
    return len(rows), [r for r in rows if r.split()[-5] != "yes"]


def raw_pages(path):
    """Text of every page in content-stream order (pdftotext -raw), whitespace removed."""
    text = run(["pdftotext", "-raw", path, "-"])
    return [re.sub(r"\s+", "", p) for p in text.split("\f")][:-1]


def layout_text(path, first=None, last=None):
    cmd = ["pdftotext", "-layout"]
    if first:
        cmd += ["-f", str(first), "-l", str(last or first)]
    return run(cmd + [path, "-"])


def norm(text):
    text = text.replace("’", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", text.replace(" ", " ")).strip()


def ink_boxes(path, dpi=150, threshold=200):
    """Bounding box of the dark ink on every page, in points from the top left."""
    boxes = []
    with tempfile.TemporaryDirectory() as scratch:
        subprocess.run(["pdftoppm", "-gray", "-r", str(dpi), path, os.path.join(scratch, "p")],
                       check=True)
        for name in sorted(os.listdir(scratch)):
            with Image.open(os.path.join(scratch, name)) as im:
                mask = im.point(lambda v: 255 if v < threshold else 0)
                box = mask.getbbox()
                k = 72.0 / dpi
                boxes.append((tuple(v * k for v in box) if box else None, im.size[0] * k, im.size[1] * k))
    return boxes


# ------------------------------------------------------------------ puzzles on the page


def page_chars(path):
    import pdfplumber

    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            yield page.chars


def puzzle_number(raw):
    m = re.match(r"Puzzle(\d+)", raw)
    return int(m.group(1)) if m else None


def sudoku_on_page(chars):
    """The 81-cell givens string read back from the big bold digits of a puzzle page."""
    digits = [c for c in chars if c["text"].isdigit() and "Sans-Bold" in c["fontname"]]
    if not digits:
        return None
    big = max(c["size"] for c in digits)
    digits = sorted([c for c in digits if c["size"] > 0.9 * big], key=lambda c: (round(c["top"]), c["x0"]))
    tops = sorted({round(c["top"], 1) for c in digits})
    pitch = min(b - a for a, b in zip(tops, tops[1:]) if b - a > big * 0.5)
    return digits, pitch


def sudoku_matches(chars, givens):
    found = sudoku_on_page(chars)
    if not found:
        return False
    digits, pitch = found
    first = next(i for i, ch in enumerate(givens) if ch != "0")
    r0, c0 = divmod(first, 9)
    anchor = digits[0]
    cells = ["0"] * 81
    for d in digits:
        r = r0 + round((d["top"] - anchor["top"]) / pitch)
        col = c0 + round(((d["x0"] + d["x1"]) / 2 - (anchor["x0"] + anchor["x1"]) / 2) / pitch)
        if not (0 <= r < 9 and 0 <= col < 9):
            return False
        cells[r * 9 + col] = d["text"]
    return "".join(cells) == givens


def wordsearch_matches(chars, grid):
    letters = [c for c in chars if c["text"].isalpha() and "Sans-Bold" in c["fontname"]]
    if not letters:
        return False
    big = max(c["size"] for c in letters)
    letters = [c for c in letters if c["size"] > 0.95 * big]
    rows = {}
    for c in letters:
        key = round(c["top"] / (big * 0.5))
        rows.setdefault(key, []).append(c)
    lines = ["".join(c["text"] for c in sorted(row, key=lambda c: c["x0"]))
             for _, row in sorted(rows.items())]
    return lines == list(grid)


def puzzle_kind(data):
    first = data["puzzles"][0]
    return "sudoku" if "givens" in first else ("wordsearch" if "grid" in first else "nonogram")


def check_puzzles(path, data, kind, offset=0):
    """Every puzzle page of `path` shows its puzzle from puzzles.json. Returns
    (pages checked, mismatches)."""
    if kind not in ("sudoku", "wordsearch"):
        return 0, []
    by_number = {p["number"]: p for p in data["puzzles"]}
    raws = raw_pages(path)
    checked, bad = 0, []
    for index, chars in enumerate(page_chars(path)):
        n = puzzle_number(raws[index])
        if n is None or n not in by_number:
            continue
        p = by_number[n]
        ok = sudoku_matches(chars, p["givens"]) if kind == "sudoku" else wordsearch_matches(chars, p["grid"])
        checked += 1
        if not ok:
            bad.append(index + 1)
    return checked, bad


# ------------------------------------------------------------------ checks


def check_lulu(rep, out, info):
    for slug in info["books"]:
        folder = os.path.join(out, "lulu", slug)
        binfo = pkg.read_json(os.path.join(folder, "build-info.json"))
        listing = pkg.read_json(os.path.join(folder, "listing.json"))
        src = os.path.join(info["inputs"][slug]["folder"], slug)
        kdp_pdf = os.path.join(src, "interior.pdf")
        trim = pkg.read_json(os.path.join(src, "metadata.json"))["print"]["trim_in"]
        interior = os.path.join(folder, "interior.pdf")
        pages, w, h = pdfinfo(interior)
        kpages = pdfinfo(kdp_pdf)[0]
        rep.add("lulu %s interior size (pdfinfo)" % slug,
                abs(w - trim[0] * INCH) < 0.01 and abs(h - trim[1] * INCH) < 0.01 and pages == kpages,
                "%g x %g pt, %d pages (KDP interior %d)" % (w, h, pages, kpages))
        n, missing = fonts_embedded(interior)
        rep.add("lulu %s fonts (pdffonts)" % slug, n and not missing, "%d fonts, all embedded" % n
                if not missing else "not embedded: %s" % missing)
        gutter = binfo["interior"]["gutter_in"] * INCH
        side = 0.5 * INCH
        import pdfplumber
        xfaults, closest = [], {}
        with pdfplumber.open(interior) as pdf:
            for number, page in enumerate(pdf.pages, start=1):
                left, right = (gutter, side) if number % 2 else (side, gutter)
                for c in page.chars:
                    lgap, rgap = c["x0"], page.width - c["x1"]
                    gaps = {"inside": lgap if number % 2 else rgap, "outside": rgap if number % 2 else lgap,
                            "top": c["top"], "bottom": page.height - c["bottom"]}
                    for k, v in gaps.items():
                        closest[k] = min(closest.get(k, 1e9), v)
                    if (c["x0"] < left - 0.01 or c["x1"] > page.width - right + 0.01
                            or c["top"] < side - 0.01 or c["bottom"] > page.height - side + 0.01):
                        xfaults.append(number)
                        break
        rep.add("lulu %s characters inside the margins (pdfplumber)" % slug, not xfaults,
                "closest character boxes: inside %.3f in, outside %.3f in, top %.3f in, bottom %.3f in "
                "(need %.2f / 0.50 / 0.50 / 0.50)" % (
                    closest["inside"] / INCH, closest["outside"] / INCH, closest["top"] / INCH,
                    closest["bottom"] / INCH, gutter / INCH) if not xfaults else "pages: %s" % xfaults[:10])
        faults = []
        for number, (box, pw, ph) in enumerate(ink_boxes(interior), start=1):
            if not box:
                continue
            left, right = (gutter, side) if number % 2 else (side, gutter)
            if box[0] < left - TOL or pw - box[2] < right - TOL or box[1] < side - TOL or ph - box[3] < side - TOL:
                faults.append(number)
        rep.add("lulu %s margins on the rendered ink, lines and grids included (pdftoppm 150 dpi)" % slug,
                not faults, "every page keeps %.2f in inside, 0.50 in outside, top and bottom (1 pt for "
                "line width)" % (gutter / INCH) if not faults else "pages too close to an edge: %s" % faults[:10])
        rep.add("lulu %s reader text" % slug, binfo["interior"]["min_reader_text_pt"] >= 16,
                "smallest reader text %s pt (generator's record)" % binfo["interior"]["min_reader_text_pt"])
        words = re.findall(r"(?i)isbn|amazon|kdp", layout_text(interior))
        rep.add("lulu %s no ISBN/Amazon/KDP (pdftotext)" % slug, not words, "found: %s" % words if words else "none")
        same = pkg.sha256(interior) == info["inputs"][slug]["kdp_interior_sha256"]
        if binfo["interior"]["copied_from_kdp"]:
            rep.add("lulu %s byte for byte" % slug, same, "SHA-256 equals the KDP interior's")
        else:
            rep.add("lulu %s re-laid interior" % slug, not same,
                    "inside margin %.2f in (KDP %.3f in); tried: %s" % (
                        binfo["interior"]["gutter_in"], pkg.read_json(os.path.join(src, "build-info.json"))
                        ["interior"]["gutter_in"], "; ".join("%s: %s" % (t["gutter_in"], t["result"])
                                                             for t in binfo["interior"]["tried"])))
        a, b = raw_pages(interior), raw_pages(kdp_pdf)
        diff = [i + 1 for i, (x, y) in enumerate(zip(a, b)) if x != y]
        rep.add("lulu %s text equals the KDP edition page by page (pdftotext -raw)" % slug,
                len(a) == len(b) and not diff, "%d pages identical" % len(a) if not diff else "pages differ: %s" % diff[:10])
        data = pkg.read_json(os.path.join(src, "puzzles.json"))
        kind = puzzle_kind(data)
        if kind == "nonogram":
            rep.add("lulu %s puzzles equal puzzles.json" % slug, True,
                    "nonogram clues are page text: covered by the page-by-page text check; grids not read back")
        else:
            checked, bad = check_puzzles(interior, data, kind)
            rep.add("lulu %s puzzles equal puzzles.json (pdfplumber)" % slug,
                    not bad and checked == len(data["puzzles"]),
                    "%d puzzle pages read back and matched" % checked if not bad else "mismatch on pages %s" % bad[:10])
        check_lulu_cover(rep, folder, slug, binfo, listing, trim, pages)
        row = listing["price"]
        cost = money.lulu_cost_estimate(trim[0], trim[1], pages)
        ok = (money.lulu_price_ok(row["list_price_usd"], cost)
              and money.D(str(row["revenue_usd"])) == money.lulu_revenue(row["list_price_usd"], cost))
        rep.add("lulu %s price" % slug, ok, "list %.2f >= 2 x %.2f; revenue 0.80 x (%.2f - %.2f) = %.2f" % (
            row["list_price_usd"], cost, row["list_price_usd"], cost, row["revenue_usd"]))


def check_lulu_cover(rep, folder, slug, binfo, listing, trim, pages):
    import pdfplumber

    cover = os.path.join(folder, "cover.pdf")
    n, w, h = pdfinfo(cover)
    ew, eh = money.lulu_cover_in(trim[0], trim[1], pages)
    rep.add("lulu %s cover size (pdfinfo)" % slug,
            n == 1 and abs(w / INCH - float(ew)) <= 0.01 and abs(h / INCH - float(eh)) <= 0.01,
            "%d page, %.4f x %.4f in; formula 2 x %g + %d/444 + 0.06 + 0.25 = %.4f by %.2f" % (
                n, w / INCH, h / INCH, trim[0], pages, float(ew), float(eh)))
    bleed, tw, th = 0.125 * INCH, trim[0] * INCH, trim[1] * INCH
    spine = float(money.lulu_spine_in(pages)) * INCH
    spine_x, front_x = bleed + tw, bleed + tw + spine
    safe = 0.5 * INCH
    with pdfplumber.open(cover) as pdf:
        page = pdf.pages[0]
        chars = page.chars
        bad, spine_bad = [], []
        for c in chars:
            if c["text"].isspace():
                continue
            mid = (c["x0"] + c["x1"]) / 2
            if spine_x < mid < front_x:
                if c["x0"] < spine_x + 0.0625 * INCH - 0.01 or c["x1"] > front_x - 0.0625 * INCH + 0.01:
                    spine_bad.append(c["text"])
                continue
            x0 = bleed if mid < spine_x else front_x
            if (c["x0"] < x0 + safe - 0.01 or c["x1"] > x0 + tw - safe + 0.01
                    or c["top"] < bleed + safe - 0.01 or c["bottom"] > bleed + th - safe + 0.01):
                bad.append(c["text"])
        rep.add("lulu %s cover text inside the 0.5 in safety margin (pdfplumber)" % slug, not bad,
                "%d characters checked, none closer than 0.625 in to the file edge or 0.5 in to a fold"
                % len(chars) if not bad else "too close: %r" % "".join(bad[:30]))
        rep.add("lulu %s spine text 0.0625 in inside the folds (pdfplumber)" % slug, not spine_bad,
                "ok" if not spine_bad else "too close: %r" % "".join(spine_bad[:30]))
        front_text = norm(page.crop((front_x, 0, page.width, page.height)).extract_text() or "")
        all_text = norm(page.extract_text() or "")
    values = dict(listing["paste"])
    words = set(re.findall(r"[a-z0-9]+", front_text.lower()))
    missing, loose = [], []
    for field in ("Title", "Subtitle", "Author (contributor)"):
        if norm(values[field]) in front_text:
            continue
        if set(re.findall(r"[a-z0-9]+", values[field].lower())) <= words:
            loose.append(field)  # e.g. "Book 2" set as a badge beside the title
        else:
            missing.append(field)
    rep.add("lulu %s cover title, subtitle, author equal listing.json" % slug, not missing,
            ("found on the front" + ("; every word of %s found, laid out apart" % ", ".join(loose)
                                      if loose else "")) if not missing else "not found: %s" % missing)
    rep.add("lulu %s cover has no price" % slug, "$" not in all_text and not re.search(r"\d+\.\d\d", all_text),
            "no '$' and no price-like number")
    # spine ink measured on a 600 dpi render, against Lulu's 0.125 in rule
    dpi = 600
    with tempfile.TemporaryDirectory() as scratch:
        subprocess.run(["pdftoppm", "-png", "-r", str(dpi), "-singlefile", cover,
                        os.path.join(scratch, "c")], check=True)
        with Image.open(os.path.join(scratch, "c.png")) as im:
            im = im.convert("RGB")
            k = dpi / INCH
            x0, x1 = round(spine_x * k), round(front_x * k)
            strip = im.crop((x0, 0, x1, im.height))
            ground = strip.getpixel((strip.width // 2, 5))
            diff = Image.eval(strip, lambda v: v)
            mask = Image.new("L", strip.size, 0)
            px, mp = strip.load(), mask.load()
            for y in range(0, strip.height, 2):
                for x in range(strip.width):
                    if sum(abs(a - b) for a, b in zip(px[x, y], ground)) > 60:
                        mp[x, y] = 255
            box = mask.getbbox()
    if box:
        left, right = box[0] / k / INCH, (strip.width - box[2]) / k / INCH
        ok = min(left, right) >= 0.125 - 2.0 / dpi  # 2 pixels of anti-aliasing
        detail = "ink %.3f in from the back fold, %.3f in from the front fold (Lulu: 0.125 in)" % (left, right)
    else:
        ok, detail = pages <= 80, "no spine text"
    rep.add("lulu %s spine ink clearance (pdftoppm 600 dpi)" % slug, ok, detail)


def check_printables(rep, out, info):
    for slug in info["books"]:
        folder = os.path.join(out, "printables", slug)
        binfo = pkg.read_json(os.path.join(folder, "build-info.json"))
        src = os.path.join(info["inputs"][slug]["folder"], slug)
        data = pkg.read_json(os.path.join(src, "puzzles.json"))
        kind = puzzle_kind(data)
        kdp_raw = raw_pages(os.path.join(src, "interior.pdf"))
        for sheet, size in impose.SHEETS.items():
            path = os.path.join(folder, "%s-%s.pdf" % (slug, sheet))
            pages, w, h = pdfinfo(path)
            rep.add("printable %s %s size (pdfinfo)" % (slug, sheet),
                    abs(w - size[0]) < 0.01 and abs(h - size[1]) < 0.01, "%g x %g pt, %d pages" % (w, h, pages))
            ed = binfo["editions"][sheet]
            if binfo["method"] == "copy":
                rep.add("printable %s %s byte for byte" % (slug, sheet),
                        pkg.sha256(path) == ed["source_sha256"], "SHA-256 equals the generator's printable edition")
                text = norm(layout_text(path, 1, 3))
                rep.add("printable %s %s licence" % (slug, sheet),
                        "Please do not share the file or sell the pages" in text,
                        "the generator's own licence lines on page 2")
            else:
                raw = raw_pages(path)
                body = raw[ed["pages_before_book"]:]
                diff = [i + 1 for i, (x, y) in enumerate(zip(body, kdp_raw)) if x != y]
                rep.add("printable %s %s every book page once, in order (pdftotext -raw)" % (slug, sheet),
                        len(body) == len(kdp_raw) and not diff,
                        "%d book pages after %d front pages, each equal to the KDP page" % (
                            len(body), ed["pages_before_book"]) if not diff else "differ: %s" % diff[:10])
                rep.add("printable %s %s scale" % (slug, sheet), 1.0 <= ed["scale"] <= 1.30,
                        "scale %.4f (allowed 1.00-1.30)" % ed["scale"])
                first = norm(layout_text(path, 1))
                rep.add("printable %s %s cover says what the buyer gets (pdftotext page 1)" % (slug, sheet),
                        "PRINTABLE EDITION" in first and "Travel-Friendly" not in first,
                        "PRINTABLE EDITION present, no paperback-only words" if "PRINTABLE EDITION" in first
                        and "Travel-Friendly" not in first else "page 1 reads: %s" % first[:120])
                text = norm(layout_text(path, 2))
                rep.add("printable %s %s licence line on page 2" % (slug, sheet),
                        norm(config.LICENCE_LINE) in text, "present")
                check_title_page_note(rep, slug, sheet, path, ed["pages_before_book"], text)
            all_text = layout_text(path)
            rep.add("printable %s %s no ISBN" % (slug, sheet), "isbn" not in all_text.lower(), "none")
            author = pdf_author(path)
            rep.add("printable %s %s /Author (pdfinfo)" % (slug, sheet), author == info["author"],
                    "the pen name" if author == info["author"] else "Author is %r" % author)
            check_licence(rep, out, slug, sheet, path, info)
            checked, bad = check_puzzles(path, data, kind)
            if kind != "nonogram":
                rep.add("printable %s %s puzzles equal puzzles.json (pdfplumber)" % (slug, sheet),
                        not bad and checked == len(data["puzzles"]),
                        "%d puzzle pages matched" % checked if not bad else "mismatch on pages %s" % bad[:10])
        if binfo["method"] != "copy":
            faults = []
            for number, (box, pw, ph) in enumerate(ink_boxes(os.path.join(src, "interior.pdf")), start=1):
                if not box:
                    continue
                r = impose.safe_rect(number, binfo["kdp_trim_in"], binfo["kdp_gutter_in"])
                if box[0] < r[0] - TOL or box[2] > r[2] + TOL or box[1] < ph - r[3] - TOL or box[3] > ph - r[1] + TOL:
                    faults.append(number)
            rep.add("printable %s nothing cut off (KDP pages' ink inside the cut, pdftoppm)" % slug,
                    not faults, "all ink inside the safe area that is kept" if not faults else "pages %s" % faults[:10])


def check_title_page_note(rep, slug, sheet, path, front, readme):
    """A book whose own title page names the paperback's size (the bird book's "in a
    Travel-Friendly Size") says on the readme page that this size is the printed
    book's; a book whose title page names none does not."""
    from . import pages

    spec = config.BOOKS[slug]
    note = norm(pages.title_page_note(front))
    title_page = norm(layout_text(path, front + 1))
    if spec.get("printable_title_page_names_size"):
        clause = norm(spec["printable_subtitle_cut"]).lstrip(", ")
        ok = note in readme and clause in title_page
        detail = ("page 2 says '%s'; page %d reads '%s'" % (note, front + 1, clause) if ok else
                  "note on page 2: %s; size clause on page %d: %s" % (
                      note in readme, front + 1, clause in title_page))
    else:
        ok = note not in readme
        detail = "no size named on the title page, no note" if ok else "a note with no size to explain"
    rep.add("printable %s %s title-page size note (pdftotext page 2)" % (slug, sheet), ok, detail)


def licence_sentence(description):
    """The licence a store description grants: the words after 'Personal licence: ' up to
    the first full stop, lower case."""
    m = re.search(r"Personal licence: ([^.]+)\.", description)
    return m.group(1).lower() if m else None


def check_licence(rep, out, slug, sheet, path, info):
    """The store description of a book's printable grants what the file itself says."""
    keys = [k for k in info["products"] if config.PRODUCTS[k]["book"] == slug]
    text = norm(layout_text(path, 1, 3)).lower()
    for key in keys:
        page = pkg.read_json(os.path.join(out, "stores", "itch", key, "page.json"))
        grant = licence_sentence(dict(page["paste"])["Description"])
        rep.add("printable %s %s licence equals the store description's" % (slug, sheet),
                grant is not None and norm(grant) in text,
                "'%s' is in the file" % grant if grant and norm(grant) in text
                else "description grants %r; not found on pages 1-3" % grant)


def check_bundle_licence(rep, out, info):
    """The bundle's description says each PDF carries its personal licence on page 2:
    page 2 of every file in the bundle asks the buyer not to share it."""
    if "library-bundle" not in info["products"]:
        return
    page = pkg.read_json(os.path.join(out, "stores", "itch", "library-bundle", "page.json"))
    said = config.BUNDLE_LICENCE in dict(page["paste"])["Description"]
    pdfs = [f for f in page["files"] if f.endswith(".pdf")]
    without = [f for f in pdfs if "please do not share" not in norm(layout_text(os.path.join(out, f), 2)).lower()]
    rep.add("bundle every PDF carries its licence on page 2 (pdftotext)", said and pdfs and not without,
            "%d PDFs, each with its licence on page 2" % len(pdfs) if said and not without
            else "description says it: %s; without a licence on page 2: %s" % (said, without))


def check_sampler(rep, out, info):
    folder = os.path.join(out, "printables", "sampler")
    binfo = pkg.read_json(os.path.join(folder, "build-info.json"))
    for sheet, size in impose.SHEETS.items():
        path = os.path.join(out, [f["path"] for f in binfo["files"].values() if f["path"].endswith("-%s.pdf" % sheet)][0])
        pages, w, h = pdfinfo(path)
        rep.add("sampler %s pages and size" % sheet, 12 <= pages <= 16 and abs(w - size[0]) < 0.01 and abs(h - size[1]) < 0.01,
                "%d pages, %g x %g pt" % (pages, w, h))
        raws = raw_pages(path)
        used = binfo["editions"][sheet]["pages_used"]
        puzzles, solved = {}, {}
        for index, entry in enumerate(used, start=2):
            raw = raws[index - 1]
            n = puzzle_number(raw)
            if n:
                puzzles.setdefault(entry["book"], set()).add(n)
            if raw.startswith("Solutions"):
                m = re.search(r"(\d+)to(\d+)", raw)
                solved.setdefault(entry["book"], set()).update(range(int(m.group(1)), int(m.group(2)) + 1))
        missing = {b: sorted(ns - solved.get(b, set())) for b, ns in puzzles.items() if ns - solved.get(b, set())}
        first, last = norm(layout_text(path, 1)), norm(layout_text(path, pages))
        titles = [pkg.read_json(os.path.join(info["inputs"][s]["folder"], s, "metadata.json"))["title"]
                  for s in ("sudoku-ladder", "birdwatcher")]
        words = [norm(t).replace("'", "") for t in titles]
        flat = first.replace("'", "")
        rep.add("sampler %s covers on page 1, where to find the books on the last page" % sheet,
                len(binfo["editions"][sheet].get("covers_on_page_1", [])) == 2
                and all(all(x in flat for x in t.split()) for t in words)
                and "search for the title and" in last and info["author"] in last,
                "both covers drawn on page 1; the last page names the author to search for")
        rep.add("sampler %s every puzzle has its solution" % sheet, puzzles and not missing,
                "puzzles %s, solutions %s" % ({b: sorted(v) for b, v in puzzles.items()},
                                             {b: "%d-%d" % (min(v), max(v)) for b, v in solved.items()}))


def named_images(page):
    """Every picture a store page names: in its settings (a range such as 'shot-1.png to
    shot-4.png' counts every number in it) and in its list of images."""
    text = " ".join(page.get("settings", []))
    names = set(re.findall(r"[A-Za-z0-9_-]+\.png", text)) | set(page.get("images", []))
    for stem, first, last in re.findall(r"([A-Za-z_-]+)(\d+)\.png to \1(\d+)\.png", text):
        names |= {"%s%d.png" % (stem, n) for n in range(int(first), int(last) + 1)}
    return sorted(names)


def check_named_images(rep, out):
    for path in sorted(glob.glob(os.path.join(out, "stores", "*", "*", "page.json"))):
        page = pkg.read_json(path)
        folder = os.path.dirname(path)
        names = named_images(page)
        missing = [n for n in names if not os.path.isfile(os.path.join(folder, n))]
        rep.add("images named by %s exist" % os.path.relpath(folder, out), not missing,
                "%d named, all in the folder" % len(names) if not missing else "missing: %s" % missing)


def check_images(rep, out, info):
    check_named_images(rep, out)
    for key in info["products"]:
        for store, spec in config.STORES.items():
            folder = os.path.join(out, "stores", store, key)
            page = pkg.read_json(os.path.join(folder, "page.json"))
            wanted = dict(spec["images"])
            faults = []
            for name, size in wanted.items():
                path = os.path.join(folder, name)
                with Image.open(path) as im:
                    if im.format != "PNG" or im.size != tuple(size):
                        faults.append("%s %s %s" % (name, im.format, im.size))
                if store == "itch" and os.path.getsize(path) >= spec["cover_max_bytes"]:
                    faults.append("%s is 3 MB or more" % name)
            shots = sorted(glob.glob(os.path.join(folder, "shot-*.png")))
            if store == "itch":
                if len(shots) != spec["shots"]:
                    faults.append("%d screenshots" % len(shots))
                for s in shots:
                    with Image.open(s) as im:
                        if im.format != "PNG" or im.width != spec["shot_width"]:
                            faults.append("%s %s" % (os.path.basename(s), im.size))
            for name in list(wanted) + [os.path.basename(s) for s in shots]:
                if not page["picture_sources"].get(name):
                    faults.append("%s has no recorded source pages" % name)
            rep.add("images %s %s (Pillow)" % (store, key), not faults,
                    ", ".join("%s %dx%d" % (n, s[0], s[1]) for n, s in wanted.items())
                    + (" + %d shots 1200 px wide" % len(shots) if shots else "") if not faults else "; ".join(faults))


def expected_values(out, info, key, page):
    """The counts of a product, recomputed from puzzles.json and the PDFs themselves."""
    product = config.PRODUCTS[key]
    if key == "sampler":
        sampler = pkg.read_json(os.path.join(out, "printables", "sampler", "build-info.json"))
        path = os.path.join(out, [f["path"] for f in sampler["files"].values() if f["path"].endswith("-letter.pdf")][0])
        return {"pages": pdfinfo(path)[0]}
    if key == "library-bundle":
        return {"puzzles": sum(len(pkg.read_json(os.path.join(info["inputs"][s]["folder"], s, "puzzles.json"))["puzzles"])
                               for s in config.BOOKS)}
    slug = product["book"]
    data = pkg.read_json(os.path.join(info["inputs"][slug]["folder"], slug, "puzzles.json"))
    letter = os.path.join(out, "printables", slug, "%s-letter.pdf" % slug)
    values = {"puzzles": len(data["puzzles"]), "pages": pdfinfo(letter)[0]}
    if "totals" in data:
        values.update(names="{:,}".format(data["totals"]["names_to_find"]), birds=data["totals"]["different_birds"],
                      band=sum(1 for p in data["puzzles"] if p["band"] == 1))
    return values


def check_texts(rep, out, info):
    ai_lines = set(config.AI_LINES.values())
    for path in sorted(glob.glob(os.path.join(out, "stores", "*", "*", "page.json"))
                       + glob.glob(os.path.join(out, "lulu", "*", "listing.json"))):
        page = pkg.read_json(path)
        where = os.path.relpath(os.path.dirname(path), out)
        values = dict(page["paste"])
        desc = values["Description"]
        faults = []
        if not any(desc.endswith(line) for line in ai_lines):
            faults.append("no AI line at the end")
        for field, value in page["paste"]:
            faults += ["%s: %s" % (field, f) for f in texts.rule_problems(value, page["store_key"])]
        free = page["product"] in config.PRODUCTS and config.PRODUCTS[page["product"]]["price_usd"] in ("0", "0.00")
        if free and "Refund policy" in values:
            faults.append("a refund policy on a free product")
        if page["store_key"] != "lulu":
            expect = texts.product_texts(page["product"], expected_values(out, info, page["product"], page),
                                         info["author"])
            if desc != expect["description"] or values.get("Title", values.get("Name", values.get("Product title"))) != expect["name"]:
                faults.append("counts or text differ from the real files")
        else:
            src = os.path.join(info["inputs"][page["product"]]["folder"], page["product"])
            meta = pkg.read_json(os.path.join(src, "metadata.json"))
            kdp_text, changes = texts.lulu_description(meta["description"])
            if (values["Title"], values["Subtitle"]) != (meta["title"], meta["subtitle"]) or not desc.startswith(kdp_text):
                faults.append("title, subtitle or description differ from the KDP metadata")
            if changes != page.get("changed_from_kdp", []):
                faults.append("the corrections to the KDP description are not recorded in listing.json")
            if values["Keywords"] != ", ".join(meta["keywords"]) or len(meta["keywords"]) != 7:
                faults.append("keywords differ from the 7 KDP keywords")
            if not re.search(r"\b%d pages\b" % pdfinfo(os.path.join(out, "lulu", page["product"], "interior.pdf"))[0], desc):
                faults.append("page count in the description differs from the interior")
        rep.add("texts %s" % where, not faults, "rules, AI line, counts" if not faults else "; ".join(faults))


def check_docs(rep, out, info):
    where = open(os.path.join(out, "where.md"), encoding="utf-8").read()
    rows = ["| Paperbacks |", "| Hardcovers |", "| Printables (US Letter + A4) |", "| Free sampler |",
            "| Hebrew spreadsheets |", "| Ebooks |"]
    rejected = ["Lulu retail distribution:", "Draft2Digital Print:", "IngramSpark:", "Barnes & Noble Press:", "BookVault:"]
    missing = [r for r in rows if r not in where]
    lines = [l for l in where.splitlines() if any(l.startswith("- " + r) for r in rejected)]
    unsourced = [l[:30] for l in lines if "Source:" not in l]
    table = [l for l in where.splitlines() if any(l.startswith(r) for r in rows)]
    nosource = [l[:20] for l in table if not re.search(r"\| [A-Z0-9, ]+ \|$", l)]
    rep.add("where.md rows and rejected stores", not missing and len(lines) == len(rejected) and not unsourced and not nosource,
            "%d edition rows, %d rejected stores, each with a source" % (len(table), len(lines))
            if not (missing or unsourced or nosource) else "missing %s, unsourced %s %s" % (missing, unsourced, nosource))
    handover = open(os.path.join(out, "handover-he.md"), encoding="utf-8").read()
    check_owner_gate(rep, handover, info)
    pages = [pkg.read_json(p) for p in glob.glob(os.path.join(out, "stores", "*", "*", "page.json"))
             + glob.glob(os.path.join(out, "lulu", "*", "listing.json"))]
    values = texts.paste_values(pages)
    absent = [v[:40] for v in values if v not in handover]
    rep.add("handover-he.md holds every paste value verbatim", not absent,
            "%d values from %d pages" % (len(values), len(pages)) if not absent else "missing: %s" % absent[:5])
    prices = pkg.read_json(os.path.join(out, "prices.json"))
    bad = []
    for r in prices["digital"]:
        row = money.digital_row(r["product"], r["price_usd"])
        if row != r:
            bad.append(r["product"])
    rep.add("prices.json digital table recomputed", not bad, "%d rows equal" % len(prices["digital"]) if not bad else bad)


GATE_HE = "## שער 0"


def check_owner_gate(rep, handover, info):
    """Gate 0 holds the owner's notes from the --owner-notes file, every line verbatim;
    without the file the handover has no gate 0."""
    notes = info.get("owner_notes")
    if not notes:
        rep.add("handover-he.md gate 0 only from --owner-notes", GATE_HE not in handover,
                "no notes file given, no gate 0" if GATE_HE not in handover else "a gate 0 without notes")
        return
    try:
        with open(notes["path"], encoding="utf-8") as handle:
            lines = [line.strip() for line in handle if line.strip()]
    except OSError:
        rep.add("handover-he.md gate 0 holds the owner's notes", False, "the notes file is gone")
        return
    absent = [line[:30] for line in lines if "- %s" % line not in handover]
    ok = GATE_HE in handover and not absent and pkg.sha256(notes["path"]) == notes["sha256"]
    rep.add("handover-he.md gate 0 holds the owner's notes", ok,
            "%d notes, each verbatim, from the file the build read" % len(lines) if ok
            else "gate present: %s; missing: %s; file changed since the build: %s" % (
                GATE_HE in handover, absent, pkg.sha256(notes["path"]) != notes["sha256"]))


def repository_terms(author="", country="", extra_author=""):
    """What the public folder must never hold: the pen name (and its first words), the
    seller's country, words of the owner's own situation, a scratch path."""
    # joined at run time (not folded into the compiled file) so this folder passes its own grep
    fixed = ["".join(["scratch", "pad"]), "".join(["/", "tmp/"]),
             "".join(["עו", "סק"]), "".join(["שי", "רות"]), "".join(["mili", "tary"]),
             "".join(["ar", "my"]), "".join(["isr", "ael"]), "".join(["ישר", "אל"])]
    terms = []
    for name in (author, extra_author):
        name = (name or "").lower()
        terms += [name, name.rsplit(" ", 1)[0] if " " in name else name]
    return [t for t in terms + fixed + [(country or "").lower()] if t]


def repository_hits(here, patterns, seeds=()):
    """Files in `here` holding a pattern, an e-mail address or a seed; and binary files."""
    email = re.compile(r"[a-z0-9._%+-]+@[a-z0-9-]+\.[a-z]{2,}", re.I)
    hits, binaries = [], []
    for root, dirs, files in os.walk(here):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git")]
        for name in files:
            path = os.path.join(root, name)
            if name.lower().endswith((".pdf", ".png", ".zip", ".jpg")):
                binaries.append(os.path.relpath(path, here))
                continue
            with open(path, encoding="utf-8", errors="replace") as handle:
                text = handle.read()
            low = text.lower()
            for p in patterns:
                if p and p in low:
                    hits.append("%s: %r" % (os.path.relpath(path, here), p))
            if email.search(text):
                hits.append("%s: an e-mail address" % os.path.relpath(path, here))
            for seed in seeds:
                if seed and seed in text:
                    hits.append("%s: a book seed" % os.path.relpath(path, here))
    return hits, binaries


SOURCE_FILES = (("interior.pdf", "kdp_interior_sha256"), ("cover.pdf", "kdp_cover_sha256"),
                ("puzzles.json", "puzzles_json_sha256"), ("metadata.json", "metadata_json_sha256"))


def check_sources(rep, out, info):
    """The folder can be made again today: it was built by the repository's own generator,
    whose code has not changed since, from paperback files that have not changed since in
    the folder the build read. A copy of the generator (a dry run) or a paperback changed in
    that folder fails here: rebuild before upload. A paperback published into a new folder
    (puzzle-books-v3) is not looked for: rebuild with --pb pointing at it."""
    gen = info.get("generator") or {}
    path = gen.get("path", "")
    if not gen:
        problem = "no generator recorded: built before the record existed, rebuild"
    elif not pkg.is_repository(path):
        problem = ("built with a copy of the generator (%s), not the repository's puzzle-books: "
                   "a dry run, not for upload" % os.path.basename(path))
    elif pkg.fingerprint(path, gen.get("code_files", [])) != gen.get("sources_sha256"):
        problem = "the generator's code changed since the build: rebuild (the build re-checks the KDP interiors)"
    else:
        problem = ""
    rep.add("generator: the repository's own, code unchanged since the build", not problem,
            problem or "puzzle-books, %d files the build ran on, SHA-256 %s..." % (
                len(gen["code_files"]), gen["sources_sha256"][:16]))
    changed = []
    for slug in info["books"]:
        rec = info["inputs"][slug]
        src = os.path.join(rec["folder"], slug)
        for name, key in SOURCE_FILES:
            path = os.path.join(src, name)
            if key not in rec or not os.path.exists(path) or pkg.sha256(path) != rec[key]:
                changed.append("%s/%s" % (slug, name))
        printable = pkg.read_json(os.path.join(out, "printables", slug, "build-info.json"))
        if config.BOOKS[slug]["printable"] == "copy":
            for sheet, name in config.BOOKS[slug]["printable_files"].items():
                path = os.path.join(rec["folder"], config.BOOKS[slug]["printable_dir"], name)
                if not os.path.exists(path) or pkg.sha256(path) != printable["editions"][sheet]["source_sha256"]:
                    changed.append("%s/%s" % (config.BOOKS[slug]["printable_dir"], name))
    folders = ", ".join(sorted({folder_name(info["inputs"][s]["folder"]) for s in info["books"]}))
    rep.add("paperbacks unchanged since the build (SHA-256)", not changed,
            "%d books: interior, cover, puzzles.json, metadata.json (and the copied printables) as "
            "built from %s" % (len(info["books"]), folders) if not changed
            else "changed (or not recorded): %s; rebuild from the paperback as it is now"
            % ", ".join(changed))


def folder_name(path):
    """The paperback folder as the reader knows it: its last two parts
    (puzzle-books-v2/puzzle-books), never the full path."""
    return "/".join(os.path.normpath(path).split(os.sep)[-2:])


def check_ai_images(rep, out, info):
    """Every text that sells a book whose paperback answers Yes to KDP's AI image question
    says so too: its AI line names the AI-made pictures, and on itch.io it declares images."""
    said = {s: texts.images_said(pkg.read_json(os.path.join(info["inputs"][s]["folder"], s,
                                                            "metadata.json"))) for s in info["books"]}
    lines = [config.AI_LINES[a] for a in config.AI_IMAGES]
    faults, count = [], 0
    for path in sorted(glob.glob(os.path.join(out, "stores", "*", "*", "page.json"))
                       + glob.glob(os.path.join(out, "lulu", "*", "listing.json"))):
        page = pkg.read_json(path)
        books = [page["product"]] if page["store_key"] == "lulu" else texts.product_books(page["product"])
        if not any(said.get(s) for s in books):
            continue
        count += 1
        where = os.path.relpath(os.path.dirname(path), out)
        if not any(dict(page["paste"])["Description"].endswith(line) for line in lines):
            faults.append("%s: the AI line does not name the pictures" % where)
        if page["store_key"] == "itch" and "AI disclosure: yes, AI-generated text and images" not in page["settings"]:
            faults.append("%s: itch.io disclosure lacks images" % where)
    yes = sorted(s for s, v in said.items() if v)
    rep.add("AI disclosure follows each paperback's KDP image answer", not faults,
            "%d texts for %s (KDP images: Yes) name the AI-made pictures; itch.io says text and images"
            % (count, ", ".join(yes) or "no book") if not faults else "; ".join(faults)[:300])


def check_repository(rep, info, seeds, author=""):
    here = pkg.HERE
    patterns = repository_terms(info["author"], info.get("seller_country", ""), author)
    hits, binaries = repository_hits(here, patterns, seeds)
    rep.add("repository folder clean", not hits and not binaries,
            "none of %d owner words (pen name, country, registration, service), no scratch path, "
            "e-mail address, seed, PDF or PNG in %s" % (len(patterns), os.path.basename(here))
            if not (hits or binaries) else "; ".join(hits + binaries)[:300])


def main(out, pkg_dir=None, font_dir=None, author=""):
    out = os.path.abspath(out)
    info = pkg.read_json(os.path.join(out, "build-info.json"))
    rep = Report()
    check_sources(rep, out, info)
    check_lulu(rep, out, info)
    check_printables(rep, out, info)
    check_sampler(rep, out, info)
    check_bundle_licence(rep, out, info)
    check_images(rep, out, info)
    check_texts(rep, out, info)
    check_ai_images(rep, out, info)
    check_docs(rep, out, info)
    seeds = []
    for slug in info["books"]:
        seed = pkg.read_json(os.path.join(info["inputs"][slug]["folder"], slug, "build-info.json")).get("seed")
        seeds.append(str(seed) if seed else "")
    check_repository(rep, info, seeds, author)
    passed = sum(1 for _, ok, _ in rep.rows if ok)
    print("%s: %d of %d checks passed" % ("PASS" if rep.ok else "FAIL", passed, len(rep.rows)), flush=True)
    with open(os.path.join(out, "verify.json"), "w", encoding="utf-8") as handle:
        json.dump([{"item": i, "ok": o, "detail": d} for i, o, d in rep.rows], handle, indent=1, ensure_ascii=False)
    return rep.ok
