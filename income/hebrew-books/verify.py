#!/usr/bin/env python3
"""Acceptance checks (spec section 6) on a built output folder.

  python3 verify.py OUT_DIR [--data-dir DATA_DIR] [--registry PATH ...] [--no-chromium]

Prints one PASS or FAIL line per check and book, exits 1 on any FAIL. The data folder
(or HEBBOOKS_DATA) holds the pinned downloads; the word-search registries of the
puzzle-books runs are looked up as OUT_DIR/../*/registry.json unless given.
"""
import argparse
import collections
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from hebbooks import (book1, book2, crossrender, data, hebrew, hebtext, meta,  # noqa: E402
                      pictures, strokes, vocab)
from hebbooks.pb import kdp, pdfcheck  # noqa: E402

PT = 72.0
INK = 245            # a raster pixel darker than this is ink
# outcome claims; "master" only as a claim (master Hebrew, mastery), since Strong's gives
# "lord, master" as the meaning of a listed word
OUTCOME = re.compile(r"\bfluen(t|cy)\b|\bmastery\b|\bmaster(s|ing)? (the |biblical |modern )?"
                     r"(hebrew|alef|aleph|language|letters|alphabet)\b|\bin \d+ (days|weeks)\b|"
                     r"\bguarantee", re.I)
DIRS = {"L": (0, -1), "R": (0, 1), "D": (1, 0), "U": (-1, 0), "DL": (1, -1), "DR": (1, 1),
        "UL": (-1, -1), "UR": (-1, 1)}
DIVINE_IDS = {3068, 430, 433, 136, 7706}


class Report:
    def __init__(self):
        self.failed = 0

    def line(self, number, label, faults, note=""):
        if faults:
            self.failed += 1
            shown = "; ".join(str(f) for f in faults[:6])
            more = " (+%d more)" % (len(faults) - 6) if len(faults) > 6 else ""
            print("FAIL %2s %s: %s%s" % (number, label, shown, more))
        else:
            print("PASS %2s %s%s" % (number, label, (" (%s)" % note) if note else ""))


def load(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def pdftext(path, first=None, last=None):
    cmd = ["pdftotext", "-layout"]
    if first:
        cmd += ["-f", str(first), "-l", str(last or first)]
    return subprocess.run(cmd + [path, "-"], capture_output=True, text=True,
                          check=True).stdout


# ------------------------------------------------------------------ word search (own code)


def occurrences(grid, word, dirs=DIRS):
    """Distinct cell sets where `word` reads in the grid, in any of `dirs`, with the dir."""
    n_r, n_c = len(grid), len(grid[0])
    found = {}
    for r in range(n_r):
        for c in range(n_c):
            for name, (dr, dc) in dirs.items():
                cells = [(r + dr * i, c + dc * i) for i in range(len(word))]
                if all(0 <= a < n_r and 0 <= b < n_c for a, b in cells) and \
                        "".join(grid[a][b] for a, b in cells) == word:
                    found.setdefault(frozenset(cells), set()).add(name)   # palindromes: 2
    return found


def search_faults(grid, words, placements, allowed, banned):
    faults, inside = [], 0
    owned = [frozenset((p["row"] + DIRS[p["dir"]][0] * i, p["col"] + DIRS[p["dir"]][1] * i)
                       for i in range(len(p["word"]))) for p in placements]
    for w in words:
        hits = occurrences(grid, w)
        if len(hits) != 1:
            faults.append("%s found %d times" % (w, len(hits)))
        elif not list(hits.values())[0] & allowed:
            faults.append("%s runs %s, not allowed" % (w, "/".join(list(hits.values())[0])))
    for w in banned - set(words):
        for cells in occurrences(grid, w):
            if any(cells <= own for own in owned):
                inside += 1      # part of a listed word's own letters
            else:
                faults.append("%s appears by accident" % w)
    return faults, inside


# ------------------------------------------------------------------ both books


def check_trim_pages(pdf, trim, meta_text, cover_json):
    from pypdf import PdfReader
    reader = PdfReader(pdf)
    n = len(reader.pages)
    faults = []
    want = (trim[0] * PT, trim[1] * PT)
    for i, page in enumerate(reader.pages, 1):
        w, h = float(page.mediabox.width), float(page.mediabox.height)
        if abs(w - want[0]) > 0.01 or abs(h - want[1]) > 0.01:
            faults.append("page %d is %.2f x %.2f pt" % (i, w, h))
    limit = kdp.MAX_PAGES[tuple(trim)]
    if n % 2 or not 110 <= n <= limit:
        faults.append("%d pages (need even, 110..%d)" % (n, limit))
    m = re.search(r"^- Pages: (\d+)$", meta_text, re.M)
    if not m or int(m.group(1)) != n:
        faults.append("metadata pages %s != %d" % (m.group(1) if m else None, n))
    if cover_json["pages"] != n:
        faults.append("cover built for %d pages" % cover_json["pages"])
    return faults, n


def check_pdf(pdf, pages, trim, cover):
    faults = ["interior: " + f for f in pdfcheck.problems(pdf, pages, (trim[0] * PT,
                                                                        trim[1] * PT))]
    faults += ["cover: " + f for f in pdfcheck.problems(cover, 1, allow_rgb=True)
               if f != "raster images present"]
    return faults


def check_margins(pdf, pages, margins, dpi=150):
    inside, outside, top, bottom = [int(m * dpi) for m in margins]
    faults = []
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["pdftoppm", "-r", str(dpi), "-gray", pdf, os.path.join(tmp, "p")],
                       check=True)
        files = sorted(glob.glob(os.path.join(tmp, "p-*.pgm")))
        if len(files) != pages:
            return ["rastered %d pages" % len(files)]
        for i, f in enumerate(files, 1):
            a = np.asarray(Image.open(f)) < INK
            left, right = (inside, outside) if i % 2 else (outside, inside)
            bands = {"top": a[:top], "bottom": a[a.shape[0] - bottom:], "left": a[:, :left],
                     "right": a[:, a.shape[1] - right:]}
            for name, band in bands.items():
                if band.any():
                    faults.append("page %d: ink in the %s margin" % (i, name))
    return faults


def check_hebrew_runs(logs, fonts):
    faults, seen = [], set()
    for log in logs:
        for e in log:
            if e.get("kind") != "he" or (e["font"], e["text"]) in seen:
                continue
            seen.add((e["font"], e["text"]))
            try:
                fonts[e["font"]].shape(e["text"])
            except Exception as error:      # ShapeError or HebrewError
                faults.append(str(error))
    return faults, len(seen)


def char_overlaps(pdf, limit=1.0):
    """Pages where two English characters overlap by more than `limit` pt both across and
    up (text printed over text). Hebrew is drawn as paths, so pdfplumber sees English only."""
    import pdfplumber
    faults = []
    with pdfplumber.open(pdf) as doc:
        for number, page in enumerate(doc.pages, 1):
            chars = sorted((c for c in page.chars if c["text"].strip()), key=lambda c: c["x0"])
            for i, a in enumerate(chars):
                for b in chars[i + 1:]:
                    if b["x0"] >= a["x1"] - limit:
                        break
                    across = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])
                    up = min(a["bottom"], b["bottom"]) - max(a["top"], b["top"])
                    if across > limit and up > limit:
                        faults.append("page %d: %r over %r" % (number, a["text"], b["text"]))
                        break
                else:
                    continue
                break
    return faults


def spine_wrap_faults(img, g, wrap_in, dpi):
    """The spine colour must run wrap_in past each fold, so drift never shows the panel
    colour on the spine; img is the cover raster at dpi."""
    s = dpi / PT
    h = img.shape[0]
    rows = slice(int(h * 0.02), int(h * 0.98))
    spine = img[2, int((g["spine_x"] + g["spine"] / 2) * s)]
    faults = []
    for name, x in (("back", g["spine_x"] - wrap_in * PT * 0.5),
                    ("front", g["spine_x"] + g["spine"] + wrap_in * PT * 0.5)):
        column = img[rows, int(round(x * s))]
        if np.abs(column - spine).max() > 12:
            faults.append("spine colour does not wrap %.4f in onto the %s" % (wrap_in, name))
    return faults


def check_cover(cover_pdf, cover_json, trim, pages):
    import pdfplumber
    faults = []
    g = cover_json["geometry"]
    want_w = 2 * kdp.BLEED_IN + 2 * trim[0] + pages * kdp.SPINE_IN_PER_PAGE
    want_h = trim[1] + 2 * kdp.BLEED_IN
    if abs(g["width"] / PT - want_w) > 0.01 or abs(g["height"] / PT - want_h) > 0.01:
        faults.append("cover %.4f x %.4f in, want %.4f x %.4f" % (g["width"] / PT,
                                                                 g["height"] / PT, want_w, want_h))
    with pdfplumber.open(cover_pdf) as pdf:
        page = pdf.pages[0]
        if abs(page.width / PT - want_w) > 0.01 or abs(page.height / PT - want_h) > 0.01:
            faults.append("cover page %.4f x %.4f in" % (page.width / PT, page.height / PT))
        inset = kdp.COVER_TEXT_INSET_IN * PT
        clear = kdp.SPINE_TEXT_CLEARANCE_IN * PT
        y_lo, y_hi = g["y"] + inset, g["y"] + g["trim_h"] - inset
        panels = [(g["back_x"] + inset, g["back_x"] + g["trim_w"] - inset),
                  (g["front_x"] + inset, g["front_x"] + g["trim_w"] - inset)]
        spine = (g["spine_x"] + clear, g["spine_x"] + g["spine"] - clear)
        spine_chars = 0
        for ch in page.chars:
            x0, x1 = ch["x0"], ch["x1"]
            y0, y1 = page.height - ch["bottom"], page.height - ch["top"]
            if spine[0] - clear <= x0 and x1 <= spine[1] + clear:
                spine_chars += 1
                if x0 < spine[0] - 0.5 or x1 > spine[1] + 0.5:
                    faults.append("spine text %r within 0.0625 in of a spine edge" % ch["text"])
                continue
            if not any(a <= x0 and x1 <= b for a, b in panels) or y0 < y_lo or y1 > y_hi:
                faults.append("cover text %r closer than 0.125 in to the trim" % ch["text"])
        if spine_chars and not kdp.spine_text_allowed(pages):
            faults.append("spine text on a %d-page book" % pages)
    with tempfile.TemporaryDirectory() as tmp:
        dpi = 100
        subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-singlefile", cover_pdf,
                        os.path.join(tmp, "c")], check=True)
        img = np.asarray(Image.open(os.path.join(tmp, "c.png")).convert("RGB")).astype(int)
        x0, y0, x1, y1 = g["barcode"]
        s = dpi / PT
        h = img.shape[0]
        box = img[int(h - y1 * s) + 1:int(h - y0 * s) - 1, int(x0 * s) + 1:int(x1 * s) - 1]
        if box.size == 0 or box.std(axis=(0, 1)).max() > 1.0:
            faults.append("barcode box is not blank")
        faults += spine_wrap_faults(img, g, cover_json.get("spine_wrap_in", 0.0625), dpi)
    return faults


def metadata_parts(text):
    title = re.search(r"^- Title: (.*)$", text, re.M).group(1)
    subtitle = re.search(r"^- Subtitle: (.*)$", text, re.M).group(1)
    desc = text.split("## Description\n", 1)[1].split("\n## Keywords", 1)[0].strip()
    kw_block = text.split("## Keywords", 1)[1].split("\n## ", 1)[0]
    keywords = re.findall(r"^\d+\. (.*)$", kw_block, re.M)
    price = float(re.search(r"List price: ([\d.]+) USD", text).group(1))
    return title, subtitle, desc, keywords, price


def check_metadata(text, book, allowed_numbers):
    title, subtitle, desc, keywords, price = metadata_parts(text)
    faults = []
    if (title, subtitle) != (book.TITLE, book.SUBTITLE):
        faults.append("title or subtitle differs from the book")

    def numbers(s):
        bad = []
        for n in re.findall(r"\d+(?:\.\d+)?", title + " " + subtitle + " " + s):
            if float(n) not in allowed_numbers:
                bad.append("number %s is not a number of the book" % n)
        return bad

    faults += meta.problems(title, subtitle, desc, keywords, numbers)
    if abs(price - book.PRICE_USD) > 0.001:
        faults.append("price %.2f" % price)
    return faults


def check_copyright(pdf, author, credit=None):
    text = " ".join(pdftext(pdf, 2).split())
    faults = []
    if ("Copyright © %s" % author) not in text:
        faults.append("copyright line does not name the author")
    if credit and " ".join(credit.split()) not in text:
        faults.append("CC BY 4.0 credit missing")
    from pypdf import PdfReader
    if (PdfReader(pdf).metadata or {}).get("/Author") != author:
        faults.append("PDF author field is not the pen name")
    return faults


def check_claims(texts, share=None):
    faults = []
    for name, text in texts.items():
        for m in OUTCOME.finditer(text):
            faults.append("%s: claim %r" % (name, m.group(0)))
        for m in re.finditer(r"(\d+(?:\.\d+)?)\s?%", text):
            if share is None or abs(float(m.group(1)) - share) > 0.05:
                faults.append("%s: statistic %s%% not computed by the build" % (name,
                                                                              m.group(1)))
    return faults


# ------------------------------------------------------------------ Book 1


def recount(paths):
    """Independent count: regex over the pinned morphhb files (not data.py's parser)."""
    counts = collections.Counter()
    word = re.compile(r"<w\b([^>]*)>")
    attr = re.compile(r'(\w+)="([^"]*)"')
    for book in data.BOOKS:
        with open(paths["wlc/%s.xml" % book], encoding="utf-8") as handle:
            text = handle.read()
        for m in word.finditer(text):
            a = dict(attr.findall(m.group(1)))
            if not a.get("morph", "").startswith("H"):
                continue
            last = a.get("lemma", "").split("/")[-1].strip()
            digits = re.match(r"\d+", last)
            if digits:
                counts[int(digits.group(0))] += 1
    return counts


def recount_parts(paths):
    """Independent counts for the themed notes, by regex: Genesis, Genesis 1:1-2:3 and the
    Psalms (Hebrew words only, last lemma part, as recount)."""
    parts = {"genesis": collections.Counter(), "genesis-1": collections.Counter(),
             "psalms": collections.Counter()}
    item = re.compile(r'<verse osisID="[^".]+\.(\d+)\.(\d+)"|<w\b([^>]*)>')
    attr = re.compile(r'(\w+)="([^"]*)"')
    for book in ("Gen", "Ps"):
        with open(paths["wlc/%s.xml" % book], encoding="utf-8") as handle:
            text = handle.read()
        where = (0, 0)
        for m in item.finditer(text):
            if m.group(1):
                where = (int(m.group(1)), int(m.group(2)))
                continue
            a = dict(attr.findall(m.group(3)))
            digits = re.match(r"\d+", a.get("lemma", "").split("/")[-1].strip())
            if not a.get("morph", "").startswith("H") or not digits:
                continue
            sid = int(digits.group(0))
            if book == "Ps":
                parts["psalms"][sid] += 1
                continue
            parts["genesis"][sid] += 1
            if (1, 1) <= where <= (2, 3):
                parts["genesis-1"][sid] += 1
    return parts


def recount_written(paths):
    """Independent tally of how each lemma is written, by regex (not data.py's parser):
    {Strong's number: {class: Counter of written stems}}, classes as vocab.written_class."""
    out = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    word = re.compile(r"<w\b([^>]*)>(.*?)</w>", re.S)
    attr = re.compile(r'(\w+)="([^"]*)"')
    for book in data.BOOKS:
        with open(paths["wlc/%s.xml" % book], encoding="utf-8") as handle:
            text = handle.read()
        for m in word.finditer(text):
            a = dict(attr.findall(m.group(1)))
            digits = re.match(r"\d+", a.get("lemma", "").split("/")[-1].strip())
            if not a.get("morph", "").startswith("H") or not digits:
                continue
            key, stem = vocab.written_class(a["morph"], re.sub(r"<[^>]*>", "", m.group(2)))
            sid = int(digits.group(0))
            out[sid]["any"][stem] += 1
            if key:
                out[sid][key][stem] += 1
    return out


def book1_checks(rep, out, data_dir, fonts, registries, chromium_ok):
    folder = os.path.join(out, book1.SLUG)
    pdf, cover = os.path.join(folder, "interior.pdf"), os.path.join(folder, "cover.pdf")
    rec = load(os.path.join(folder, "puzzles.json"))
    log = load(os.path.join(folder, "drawlog.json"))
    cover_json = load(os.path.join(folder, "cover.json"))
    with open(os.path.join(folder, "metadata.md"), encoding="utf-8") as handle:
        meta_text = handle.read()
    author = re.search(r"^- Author: (.*)$", meta_text, re.M).group(1)
    tag = "Book 1"
    faults, pages = check_trim_pages(pdf, book1.TRIM, meta_text, cover_json)
    rep.line(1, tag + " trim, page count, metadata and cover agree", faults, "%d pages" % pages)
    rep.line(2, tag + " fonts embedded, no Type 3, no annotations", check_pdf(pdf, pages,
                                                                               book1.TRIM, cover))
    rep.line(3, tag + " margins clear at 150 dpi", check_margins(pdf, pages, book1.MARGINS))
    owner = load(os.path.join(folder, "owner-check-log.json"))
    faults, n_runs = check_hebrew_runs([log["log"], owner["log"]], fonts)
    note = "%d distinct runs reshaped" % n_runs
    if chromium_ok:
        words = sorted({e["text"] for e in owner["log"] if e.get("kind") == "he"})
        rows = crossrender.compare([(fonts["serif-400"], words)])
        low = [r for r in rows if r["iou"] < 0.90]
        faults += ["%s IoU %.3f" % (r["text"], r["iou"]) for r in low]
        note += "; Chromium IoU min %.3f over %d owner-sheet words" % (
            min(r["iou"] for r in rows), len(rows))
    else:
        faults.append("Chromium cross-render not run")
    rep.line(4, tag + " Hebrew runs shape cleanly and match Chromium", faults, note)
    rep.line(5, tag + " cover size, spine text, text inset, blank barcode box",
             check_cover(cover, cover_json, book1.TRIM, pages))
    puzzles = rec["puzzles"]
    themed = sum(1 for p in puzzles if p["part"] == 2)
    allowed = {float(x) for x in (len(puzzles), len(puzzles) - themed, themed, len(rec["core"]),
                                  6, 9, 4.0)}
    rep.line(6, tag + " metadata limits, words and numbers", check_metadata(meta_text, book1,
                                                                            allowed))
    rep.line(7, tag + " copyright page credit and author", check_copyright(pdf, author,
                                                                          book1.CREDIT))
    share = 100.0 * sum(w["count"] for w in rec["core"]) / rec["token_total"]
    texts = {"interior": pdftext(pdf), "metadata": meta_text, "cover": pdftext(cover)}
    rep.line(8, tag + " no outcome claims or uncomputed statistics", check_claims(texts, share),
             "core share %.1f%%" % share)
    # 9 grids re-searched
    forms = {w["form"] for w in rec["core"] + rec["short"]} | {
        w["form"] for p in puzzles for w in p["words"]}
    banned = {f for f in forms if len(f) >= 3} | set(rec["divine_forms"])
    faults, inside = [], 0
    for p in puzzles:
        words = [w["form"] for w in p["words"]]
        f, k = search_faults(p["grid"], words, p["placements"], set(rec["bands"][p["band"]]),
                             banned)
        faults += ["puzzle %d: %s" % (p["number"], x) for x in f]
        inside += k
    rep.line(9, tag + " every word exactly once, nothing by accident", faults,
             "%d puzzles; %d other-word or divine-form readings lie inside a listed word's own "
             "letters" % (len(puzzles), inside))
    # 10 drawn grid
    drawn = collections.defaultdict(dict)
    for e in log["log"]:
        if e.get("role") == "grid":
            drawn[e["grid"]][(e["row"], e["col"])] = e["text"]
    faults = []
    for p in puzzles:
        for r, row in enumerate(p["grid"]):
            for c, ch in enumerate(row):
                if drawn[p["number"]].get((r, c)) != ch:
                    faults.append("puzzle %d cell %d,%d" % (p["number"], r, c))
        if len(drawn[p["number"]]) != len(p["grid"]) ** 2:
            faults.append("puzzle %d: %d cells drawn" % (p["number"], len(drawn[p["number"]])))
    rep.line(10, tag + " drawn grids equal puzzles.json", faults)
    # 11 words
    excluded = {int(r[0]) for r in vocab.read_tsv("exclude.tsv")} | DIVINE_IDS
    every = {w["id"]: w for w in rec["core"] + rec["short"]}
    every.update({w["id"]: w for p in puzzles for w in p["words"]})
    faults = []
    for sid, w in every.items():
        try:
            hebrew.check_run(w["pointed"])
        except hebrew.HebrewError as error:
            faults.append(str(error))
        if any(0x0591 <= ord(ch) <= 0x05AF for ch in w["pointed"]):
            faults.append("H%d has cantillation" % sid)
        if hebrew.consonants(w["pointed"]) != w["form"]:
            faults.append("H%d grid form %s != %s" % (sid, w["form"], w["pointed"]))
        if sid in excluded:
            faults.append("H%d is excluded" % sid)
    for p in puzzles:
        for w in p["words"]:
            if not 3 <= len(w["form"]) <= 7:
                faults.append("H%d length %d in a grid" % (w["id"], len(w["form"])))
    rep.line(11, tag + " word forms, code points, exclusions, lengths", faults,
             "%d words" % len(every))
    # 12 counts
    paths = data.ensure(data_dir, fetch=False)
    counts = recount(paths)
    faults = ["H%d printed %d, recount %d" % (sid, w["count"], counts[sid])
              for sid, w in every.items() if counts[sid] != w["count"]]
    printed = collections.defaultdict(set)
    for e in log["log"]:
        if e.get("kind") == "en" and e.get("role") in ("list", "reference"):
            printed[e["page"]].add(e["text"])
    for p in puzzles:
        for w in p["words"]:
            if book1._count(w["count"]) not in printed[p["list_page"]]:
                faults.append("H%d count not printed on page %d" % (w["id"], p["list_page"]))
    entries = data.strongs(paths["HebrewStrong.xml"])
    lex = vocab.Lexicon(entries, counts)
    top, _ = vocab.core_words(lex)
    if list(top) != [w["id"] for w in rec["core"]]:
        faults.append("Part 1 is not the 300 most frequent eligible lemmas in order")
    rep.line(12, tag + " counts equal an independent recount; Part 1 order", faults,
             "%d lemmas recounted" % len(counts))
    # 13 glosses and transliterations
    overrides = vocab.load_translit_overrides()
    faults = []
    for sid, w in every.items():
        faults += ["H%d: %s" % (sid, f) for f in vocab.gloss_problems(sid, w["gloss"],
                                                                     entries[sid])]
        faults += vocab.translit_problems(sid, lex, overrides)
    rep.line(13, tag + " gloss rule and transliteration skeletons", faults)
    # 14 spreads
    roles = {int(k): v for k, v in log["roles"].items()}
    faults = []
    if len(puzzles) != 44:
        faults.append("%d puzzles" % len(puzzles))
    for p in puzzles:
        if p["list_page"] % 2 or roles.get(p["list_page"]) != "list" or \
                roles.get(p["list_page"] + 1) != "grid" or p["grid_page"] != p["list_page"] + 1:
            faults.append("puzzle %d spread on pages %d-%d" % (p["number"], p["list_page"],
                                                              p["grid_page"]))
    per_page = collections.defaultdict(set)
    for e in log["log"]:
        if e.get("role") == "solution-grid":
            per_page[e["page"]].add(e["grid"])
    if sorted(len(v) for v in per_page.values()) != [2] * (len(puzzles) // 2):
        faults.append("solutions per page: %s" % sorted(len(v) for v in per_page.values()))
    rep.line(14, tag + " spreads, 44 puzzles, 2 solutions per page", faults)
    # 15 sizes
    faults = []
    for e in log["log"]:
        if roles.get(e["page"]) != "copyright":
            floor = 20 if e.get("role") == "grid" else book1.MIN_TEXT
            if e["size"] < floor:
                faults.append("page %d %s %r at %s pt" % (e["page"], e["role"], e["text"],
                                                         e["size"]))
    rep.line(15, tag + " text >= 16 pt on every page but the copyright page, grid letters "
             ">= 20 pt", faults)
    # 16 uniqueness
    faults = []
    sets = [frozenset(w["form"] for w in p["words"]) for p in puzzles]
    if len(set(sets)) != len(sets):
        faults.append("two puzzles share a word set")
    known, n_known = set(), 0
    for path in registries:
        for hashes in load(path)["books"].values():
            known |= set(hashes)
            n_known += len(hashes)
    mine = [p["fingerprint"] for p in puzzles]
    if len(set(mine)) != len(mine) or known & set(mine):
        faults.append("a grid fingerprint repeats")
    if not registries:
        faults.append("no registry.json found to compare with")
    rep.line(16, tag + " word sets and grid fingerprints unique", faults,
             "%d fingerprints in %d registries" % (n_known, len(registries)))
    rep.line(22, tag + " no text printed over other text", char_overlaps(pdf))
    # 23 reference list: the page number beside a core word is the page of its list row
    list_page = {w["id"]: p["list_page"] for p in puzzles if p["part"] == 1 for w in p["words"]}
    shown = {e["page_of"]: e["text"] for e in log["log"] if "page_of" in e}
    faults = ["H%d: reference says p. %s, its list is on page %d" % (sid, shown.get(sid),
                                                                     list_page[sid])
              for sid in list_page if shown.get(sid) != str(list_page[sid])]
    rep.line(23, tag + " reference list page numbers point to each word's list page", faults,
             "%d core words" % len(shown))
    # 24 themed notes and Part 1 headings, against the regex recount
    parts = recount_parts(paths)
    ranked = [s for s in lex.eligible_by_frequency() if 3 <= lex.length(s) <= 7]
    rank = {sid: i + 1 for i, sid in enumerate(ranked)}
    faults = []
    for p in puzzles:
        ids = [w["id"] for w in p["words"]]
        if p["part"] == 2:
            want = vocab.theme_note(p["theme"], ids, parts, rank)
            faults += ["puzzle %d: %s" % (p["number"], f) for f in
                       vocab.note_problems(p["note"], ids, lex, parts, rank)]
            if p["note"] != want:
                faults.append("puzzle %d note %r, recount gives %r" % (p["number"], p["note"],
                                                                      want))
        else:
            ranks = [rank[s] for s in ids]
            if p["title"] != "Core words %d-%d" % (min(ranks), max(ranks)):
                faults.append("puzzle %d heading %r" % (p["number"], p["title"]))
            if ranks != sorted(ranks):
                faults.append("puzzle %d list is not in count order" % p["number"])
    rep.line(24, tag + " themed notes and Part 1 headings true of the recount", faults)
    # 25 every printed spelling is the text's own spelling; headwords.tsv rows justified
    written = recount_written(paths)
    faults, verbs, lowest = [], 0, (1.0, "")
    for sid, w in every.items():
        faults += vocab.written_problems(sid, w["form"], entries[sid], written.get(sid))
        if vocab.is_verb(entries[sid]):
            verbs += 1
            continue
        share = vocab.written_share(w["form"], written.get(sid, {}))[0]
        lowest = min(lowest, (share, "%s H%d" % (w["form"], sid)))
    for sid, printed in vocab.Lexicon(entries, counts).overrides.items():
        faults += vocab.headword_problems(sid, printed, entries[sid], written.get(sid))
    rep.line(25, tag + " printed spellings are written so in >= %d%% of their lemma's tokens"
             % round(100 * vocab.WRITTEN_SHARE), faults,
             "%d words; lowest %.0f%% (%s); %d verbs printed in dictionary form, not compared"
             % (len(every), 100 * lowest[0], lowest[1], verbs))
    return {"pages": pages}


# ------------------------------------------------------------------ Book 2


def book2_checks(rep, out, fonts, chromium_ok):
    folder = os.path.join(out, book2.SLUG)
    pdf, cover = os.path.join(folder, "interior.pdf"), os.path.join(folder, "cover.pdf")
    log = load(os.path.join(folder, "drawlog.json"))
    acts = load(os.path.join(folder, "activities.json"))
    sheet = load(os.path.join(folder, "contact-sheet-log.json"))
    cover_json = load(os.path.join(folder, "cover.json"))
    with open(os.path.join(folder, "metadata.md"), encoding="utf-8") as handle:
        meta_text = handle.read()
    author = re.search(r"^- Author: (.*)$", meta_text, re.M).group(1)
    tag = "Book 2"
    faults, pages = check_trim_pages(pdf, book2.TRIM, meta_text, cover_json)
    rep.line(1, tag + " trim, page count, metadata and cover agree", faults, "%d pages" % pages)
    rep.line(2, tag + " fonts embedded, no Type 3, no annotations", check_pdf(pdf, pages,
                                                                               book2.TRIM, cover))
    rep.line(3, tag + " margins clear at 150 dpi", check_margins(pdf, pages, book2.MARGINS))
    faults, n_runs = check_hebrew_runs([log["log"], sheet["log"]], fonts)
    note = "%d distinct runs reshaped" % n_runs
    letters = book2.load_letters()
    letter_rows = []
    if chromium_ok:
        words = [x["word"] for x in letters]
        rows = crossrender.compare([(fonts["serif-600"], words)])
        faults += ["%s IoU %.3f" % (r["text"], r["iou"]) for r in rows if r["iou"] < 0.90]
        note += "; Chromium IoU min %.3f over the %d picture words" % (
            min(r["iou"] for r in rows), len(rows))
        letter_rows = crossrender.compare([(fonts["sans-700"], [x["letter"] for x in letters])],
                                          mirror=True)
    else:
        faults.append("Chromium cross-render not run")
    rep.line(4, tag + " Hebrew runs shape cleanly and match Chromium", faults, note)
    rep.line(5, tag + " cover size, spine text, text inset, blank barcode box",
             check_cover(cover, cover_json, book2.TRIM, pages))
    allowed = {float(x) for x in (22, 5, pages, 8.5, 11, 4, 7)}
    rep.line(6, tag + " metadata limits, words and numbers", check_metadata(meta_text, book2,
                                                                            allowed))
    rep.line(7, tag + " copyright page author", check_copyright(pdf, author))
    texts = {"interior": pdftext(pdf), "metadata": meta_text, "cover": pdftext(cover)}
    rep.line(8, tag + " no outcome claims or uncomputed statistics", check_claims(texts))
    # 17 sections
    roles = {int(k): v for k, v in log["roles"].items()}
    metas = {int(k): v for k, v in log["meta"].items()}
    order, per = [], collections.Counter()
    for page in range(1, pages + 1):
        m = metas.get(page, {})
        if "letter" in m:
            if not order or order[-1] != m["letter"]:
                order.append(m["letter"])
            per[m["letter"]] += 1
    faults = []
    if "".join(order) != hebrew.LETTERS + hebrew.FINALS:
        faults.append("sections in order %s" % "".join(order))
    for ch in hebrew.LETTERS:
        if per[ch] != 3:
            faults.append("%s has %d pages" % (ch, per[ch]))
    for ch in hebrew.FINALS:
        if per[ch] != 2:
            faults.append("%s has %d pages" % (ch, per[ch]))
    if pages != 120:
        faults.append("%d pages" % pages)
    rep.line(17, tag + " 27 letter sections in order, 3/2 pages each, 120 in all", faults)
    # 18 strokes, mirror, picture words, arrows at starts
    table = strokes.load()
    faults, stats = strokes.check_all(fonts["sans-700"], table)
    faults = list(faults) + book2.letter_problems(letters)
    for r in letter_rows:
        if r["iou"] < 0.97 or r["mirror_iou"] >= r["iou"]:
            faults.append("%s IoU %.3f, mirror %.3f" % (r["text"], r["iou"], r["mirror_iou"]))
    if chromium_ok and len(letter_rows) != 27:
        faults.append("%d letters cross-rendered" % len(letter_rows))
    arrows = {e["page"]: e for e in log["log"] if e.get("kind") == "strokes"}
    for page, m in metas.items():
        if roles.get(page) == "letter-meet":
            e = arrows.get(page)
            n = len(table["letters"][m["letter"]]["strokes"])
            if not e or e["letter"] != m["letter"] or len(e["starts"]) != n:
                faults.append("page %d: arrows missing for %s" % (page, m["letter"]))
                continue
            for (sx, sy), (lx, ly) in zip(e["starts"], e["labels"]):
                if ((sx - lx) ** 2 + (sy - ly) ** 2) ** 0.5 > 40:
                    faults.append("page %d: a stroke number is far from its start" % page)
    note = "inside >= %.3f, coverage >= %.3f" % (min(s["inside_min"] for s in stats.values()),
                                                 min(s["covered"] for s in stats.values()))
    if letter_rows:
        note += "; letter IoU >= %.3f, mirror <= %.3f" % (
            min(r["iou"] for r in letter_rows), max(r["mirror_iou"] for r in letter_rows))
    rep.line(18, tag + " strokes, mirror check, picture words, arrows at starts", faults, note)
    # 19 connect the dots
    faults = []
    labels = collections.defaultdict(list)
    for e in log["log"]:
        if e.get("role") == "dot-label":
            labels[e["page"]].append(e)
    dot_pages = sorted(p for p, r in roles.items() if r == "dots")
    if len(dot_pages) != 6:
        faults.append("%d dot pages" % len(dot_pages))
    for page in dot_pages:
        items = sorted(labels[page], key=lambda e: e["order"])
        if "".join(e["text"] for e in items) != hebrew.LETTERS:
            faults.append("page %d labels %s" % (page, "".join(e["text"] for e in items)))
            continue
        idx = metas[page]["picture"]
        _, poly, _, _ = pictures.DOT_PICTURES[idx]
        dots = [tuple(e["dot"]) for e in items]
        bx, by, size = metas[page]["box"]
        outline = [(bx + x * size / 100.0, by + y * size / 100.0) for x, y in poly]
        outline.append(outline[0])
        cum = [0.0]
        for a, b in zip(outline, outline[1:]):
            cum.append(cum[-1] + ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5)
        where = []
        for d in dots:
            best = None
            for i, (a, b) in enumerate(zip(outline, outline[1:])):
                seg = cum[i + 1] - cum[i]
                t = 0.0 if not seg else max(0.0, min(1.0, ((d[0] - a[0]) * (b[0] - a[0]) + (
                    d[1] - a[1]) * (b[1] - a[1])) / seg ** 2))
                px, py = a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])
                gap = ((d[0] - px) ** 2 + (d[1] - py) ** 2) ** 0.5
                if best is None or gap < best[0]:
                    best = (gap, cum[i] + t * seg)
            dist, at = best
            if dist > 0.5:
                faults.append("page %d: a dot is off the outline by %.1f pt" % (page, dist))
            where.append(at)
        steps = sum(1 for a, b in zip(where, where[1:] + where[:1]) if b < a)
        if steps != 1 or not pictures.simple_polygon(dots):
            faults.append("page %d: joining the dots in order does not trace the outline" % page)
    rep.line(19, tag + " connect-the-dots in Alef-Bet order trace their outlines", faults)
    # 20 searches and find counts
    faults = []
    forms = {hebrew.consonants(x["word"]) for x in letters}
    banned = {f for f in forms if len(f) >= 3} | set(hebrew.DIVINE_FORMS)
    for s in acts["answers"]["search"]:
        f, _ = search_faults(s["grid"], s["words"], s["placements"], {"L", "D"}, banned)
        faults += ["search page %d: %s" % (s["page"], x) for x in f]
        drawn = {(e["row"], e["col"]): e["text"] for e in log["log"]
                 if e.get("role") == "search-grid" and e["page"] == s["page"]}
        if any(drawn.get((r, c)) != ch for r, row in enumerate(s["grid"])
               for c, ch in enumerate(row)):
            faults.append("search page %d: drawn grid differs" % s["page"])
    games = collections.defaultdict(list)
    for e in log["log"]:
        if e.get("role") == "find":
            games[(e["page"], e["game"])].append(e)
    claimed = {(f["page"], kind): f["count"] for kind in ("find", "final")
               for f in acts["answers"][kind]}
    for (page, game), items in games.items():
        if game in ("find", "final"):
            real = sum(1 for e in items if e["text"] == e["target"])
            if claimed.get((page, game)) != real:
                faults.append("page %d: answer %s, real %d" % (page, claimed.get((page, game)),
                                                               real))
    for r in acts["answers"]["review_find"]:
        for i, (ch, n) in enumerate(r["counts"]):
            items = games.get((r["page"], "review-%d-%d" % (r["review"], i)), [])
            if sum(1 for e in items if e["text"] == ch) != n:
                faults.append("review %d row %d count" % (r["review"], i))
    answer_page = min(p for p, r in roles.items() if r == "answers")
    printed = [e["text"] for e in log["log"] if e["page"] == answer_page and
               e.get("role") == "answer"]
    want = [str(f["count"]) for f in acts["answers"]["find"] + acts["answers"]["final"]]
    if printed != want:
        faults.append("printed answers differ from the counts")
    rep.line(20, tag + " word searches fair; every find answer equals the page", faults,
             "%d find games, %d searches" % (len(games), len(acts["answers"]["search"])))
    # 21 English instructions; words with transliteration and English
    faults = []
    heb_chars = re.compile("[֐-׿]")
    for e in log["log"]:
        if e.get("kind") == "en" and heb_chars.search(e["text"]):
            faults.append("page %d: Hebrew inside English text %r" % (e["page"], e["text"]))
    en_by_page = collections.defaultdict(set)
    for e in log["log"]:
        if e.get("kind") == "en":
            en_by_page[e["page"]].add(e["text"])
    for e in log["log"]:
        if e.get("kind") == "he" and e.get("role") == "word":
            if e.get("translit") not in en_by_page[e["page"]] or \
                    e.get("english") not in en_by_page[e["page"]]:
                faults.append("page %d: %s lacks its transliteration or English" % (
                    e["page"], e["text"]))
        elif e.get("kind") == "he" and len(hebrew.consonants(e["text"])) > 1 and \
                e.get("role") not in ("word", "search-grid", "answer-grid"):
            faults.append("page %d: Hebrew word %s outside a picture-word slot" % (
                e["page"], e["text"]))
    rep.line(21, tag + " English instructions; every Hebrew word glossed", faults)
    rep.line(22, tag + " no text printed over other text", char_overlaps(pdf))
    return {"pages": pages}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out")
    parser.add_argument("--data-dir", default=os.environ.get("HEBBOOKS_DATA"))
    parser.add_argument("--registry", action="append", default=[])
    parser.add_argument("--no-chromium", action="store_true")
    args = parser.parse_args(argv)
    if not args.data_dir:
        parser.error("pass --data-dir or set HEBBOOKS_DATA")
    out = os.path.abspath(args.out)
    registries = args.registry or sorted(glob.glob(os.path.join(os.path.dirname(out), "*",
                                                                "registry.json")))
    fonts = hebtext.Fonts(args.data_dir)
    chromium_ok = crossrender.available() and not args.no_chromium
    rep = Report()
    if os.path.isdir(os.path.join(out, book1.SLUG)):
        book1_checks(rep, out, args.data_dir, fonts, registries, chromium_ok)
    else:
        rep.line(0, "Book 1 output folder", ["missing"])
    if os.path.isdir(os.path.join(out, book2.SLUG)):
        book2_checks(rep, out, fonts, chromium_ok)
    else:
        rep.line(0, "Book 2 output folder", ["missing"])
    print("%s: %d failed" % ("FAIL" if rep.failed else "PASS", rep.failed))
    return 1 if rep.failed else 0


if __name__ == "__main__":
    sys.exit(main())
