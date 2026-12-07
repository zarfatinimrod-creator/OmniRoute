#!/usr/bin/env python3
"""Check a built catalogue against the acceptance list.

    python3 verify.py --out OUT [--skip-determinism]

Prints one PASS/FAIL line per check, writes the same lines to OUT/verify-report.txt and
exits 1 on any FAIL. Renders are made fresh here; nothing is trusted from the build except
the data files it is meant to check."""
import argparse
import csv
import glob
import hashlib
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from designcat import curves, drawncheck, handover, listings, maskhash, metadata, puzzles as Z, registry, render  # noqa: E402

SVG_NS = "{http://www.w3.org/2000/svg}"
FORBIDDEN = {"image", "text", "tspan", "foreignObject", "filter", "mask", "clipPath", "pattern", "use", "script", "style", "linearGradient", "radialGradient"}
HEX = re.compile(r"^#[0-9a-f]{6}$")
# a stock file stays light enough to open and edit: about 40 000 path anchors at most
MAX_ANCHORS = 40000


class Report:
    def __init__(self):
        self.lines = []
        self.failed = False

    def add(self, code, ok, detail):
        line = "%s %s %s" % ("PASS" if ok else "FAIL", code, detail)
        self.lines.append(line)
        print(line, flush=True)
        if not ok:
            self.failed = True


def tag(el):
    return el.tag.replace(SVG_NS, "")


# ------------------------------------------------------------------ stock files


def check_stock(out, rep, stock):
    sdir = os.path.join(out, "adobe-stock")
    files = sorted(os.path.basename(p) for p in glob.glob(os.path.join(sdir, "*.svg")))
    want = sorted(s.filename for s in stock)
    sets = {}
    for s in stock:
        sets[s.set] = sets.get(s.set, 0) + 1
    rep.add("S1", files == want and len(files) == 60 and all(v == 10 for v in sets.values()) and len(sets) == 6, "%d svg files, sets %s" % (len(files), sets))

    s2, s3, s4, s5, s6, s7, s15 = [], [], [], [], [], [], []
    anchors = {}
    warn = []
    for spec in stock:
        path = os.path.join(sdir, spec.filename)
        if not os.path.exists(path):
            continue
        size = os.path.getsize(path)
        if size > 45e6:
            s3.append(spec.filename)
        elif size > 10e6:
            warn.append(spec.filename)
        head = open(path, "rb").read(4096)
        if b"<!DOCTYPE" in head or b"<!ENTITY" in head:
            s2.append(spec.filename + " has a DOCTYPE or ENTITY")
            continue
        try:
            # our own generated files; DOCTYPE and entities are refused above
            root = ET.parse(path).getroot()
        except ET.ParseError as err:
            s2.append("%s: %s" % (spec.filename, err))
            continue
        w, h = root.get("width"), root.get("height")
        vb = root.get("viewBox")
        try:
            W, H = int(float(w.replace("px", ""))), int(float(h.replace("px", "")))
        except (AttributeError, ValueError):
            s2.append(spec.filename + " size")
            continue
        if tag(root) != "svg" or vb != "0 0 %d %d" % (W, H) or not 15e6 <= W * H <= 65e6 or max(W, H) > 4800:
            s2.append(spec.filename)
        colours = set()
        for el in root.iter():
            t = tag(el)
            if t in FORBIDDEN:
                s4.append("%s <%s>" % (spec.filename, t))
            for k, v in el.attrib.items():
                kl = k.lower()
                if kl.endswith("href"):
                    s4.append(spec.filename + " href")
                if kl in ("opacity", "fill-opacity", "stroke-opacity") and float(v) < 1:
                    s4.append(spec.filename + " " + kl)
                if kl == "style" and re.search(r"display\s*:\s*none|visibility\s*:\s*hidden|opacity", v):
                    s4.append(spec.filename + " style")
                if kl in ("display", "visibility") and v in ("none", "hidden"):
                    s4.append(spec.filename + " hidden")
                if kl in ("fill", "stroke"):
                    if v != "none" and not HEX.match(v):
                        s5.append("%s %s=%s" % (spec.filename, kl, v))
                    elif v != "none":
                        colours.add(v)
            if t == "path" and el.get("fill", "#000000") != "none":
                d = el.get("d", "")
                for sub in re.split(r"(?=M)", d):
                    if sub.strip() and not sub.strip().endswith("Z"):
                        s6.append(spec.filename)
                        break
        if not 2 <= len(colours) <= 8:
            s5.append("%s has %d colours" % (spec.filename, len(colours)))
        n = sum(curves.anchors(el.get("d", "")) for el in root.iter(SVG_NS + "path"))
        anchors[spec.filename] = n
        if n > MAX_ANCHORS:
            s15.append("%s %d" % (spec.filename, n))
        tops = [el for el in root if tag(el) == "g"]
        if len([g for g in tops if g.get("id")]) < 2:
            s7.append(spec.filename + " groups")
        for g in root.iter(SVG_NS + "g"):
            if len(list(g)) == 0:
                s7.append(spec.filename + " empty group")
    rep.add("S2", not s2, "XML, viewBox and size" + (": " + ", ".join(s2[:5]) if s2 else " ok for all files"))
    rep.add("S3", not s3, "file sizes <= 45 MB" + (" (over 10 MB: %s)" % ", ".join(warn) if warn else ""))
    rep.add("S4", not s4, "no forbidden elements or attributes" + (": " + ", ".join(sorted(set(s4))[:5]) if s4 else ""))
    rep.add("S5", not s5, "flat #rrggbb colours, 2-8 per file" + (": " + ", ".join(s5[:5]) if s5 else ""))
    rep.add("S6", not s6, "every filled subpath closed with Z" + (": " + ", ".join(sorted(set(s6))[:5]) if s6 else ""))
    rep.add("S7", not s7, ">= 2 top-level groups with ids, no empty group" + (": " + ", ".join(s7[:5]) if s7 else ""))
    top = max(anchors.items(), key=lambda kv: kv[1]) if anchors else ("none", 0)
    rep.add("S15", not s15 and bool(anchors), "path anchors <= %d per file; %d in all, most %d (%s)" % (MAX_ANCHORS, sum(anchors.values()), top[1], top[0]) + (": " + ", ".join(s15[:5]) if s15 else ""))


def render_checks(out, rep, stock, pod, tmp):
    sdir = os.path.join(out, "adobe-stock")
    jobs = []
    for spec in stock:
        svg = os.path.join(sdir, spec.filename)
        mx, my = spec.width // 10, spec.height // 10
        jobs.append(dict(svg=svg, out=os.path.join(tmp, spec.fid + "-s8.png"), width=600 if spec.width == spec.height else 720, height=600 if spec.width == spec.height else 480, viewBox="%d %d %d %d" % (-mx, -my, spec.width + 2 * mx, spec.height + 2 * my), background="transparent"))
        if spec.tiled:
            # about 1024 px wide at exactly the file's aspect, so a 4800 x 3200 tile is not
            # letterboxed and no edge pixel is half covered
            w9, h9 = render.exact_size(spec.width, spec.height, 1024)
            jobs.append(dict(svg=svg, out=os.path.join(tmp, spec.fid + "-s9.png"), width=w9, height=h9, background="#ffffff"))
        jobs.append(dict(svg=svg, out=os.path.join(tmp, spec.fid + "-hash.png"), width=256, height=256, stretch=True, background="#ffffff"))
    for spec in pod:
        svg = os.path.join(out, "teepublic", "src", spec.stem + ".svg")
        jobs.append(dict(svg=svg, out=os.path.join(tmp, spec.fid + "-hash.png"), width=256, height=256, stretch=True, background="#ffffff"))
    # S16: the puzzle scenes without their paper, to see where the objects end
    scenes = [s for s in stock if s.set == "PP"]
    for spec in scenes:
        text = open(os.path.join(sdir, spec.filename), encoding="utf-8").read()
        text = re.sub(r'(?s)<g id="(paper|graph-paper)">.*?</g>', "", text)
        src = os.path.join(tmp, spec.fid + "-s16.svg")
        open(src, "w", encoding="utf-8").write(text)
        jobs.append(dict(svg=src, out=os.path.join(tmp, spec.fid + "-s16.png"), width=1000, height=1000, background="transparent"))
    render.render(jobs, workers=3)

    bad = []
    for spec in scenes:
        a = np.array(Image.open(os.path.join(tmp, spec.fid + "-s16.png")).convert("RGBA"))[:, :, 3]
        m = int(round(0.03 * a.shape[0])) - 1  # one pixel of slack for antialiasing
        inner = np.zeros_like(a, dtype=bool)
        inner[m:a.shape[0] - m, m:a.shape[1] - m] = True
        if (a[~inner] > 8).any():
            bad.append(spec.filename)
    rep.add("S16", not bad, "%d puzzle scenes keep every object 3 %% of the artboard from the edge" % len(scenes) + (": " + ", ".join(bad) if bad else ""))

    # S8
    bad = []
    for spec in stock:
        a = np.array(Image.open(os.path.join(tmp, spec.fid + "-s8.png")).convert("RGBA"))[:, :, 3]
        h, w = a.shape
        bx, by = round(w / 12), round(h / 12)
        inner = np.zeros_like(a, dtype=bool)
        inner[by:h - by, bx:w - bx] = True
        if (a[~inner] > 0).any():
            bad.append(spec.filename)
    rep.add("S8", not bad, "nothing drawn outside the artboard" + (": " + ", ".join(bad) if bad else ""))

    # S9
    bad = []
    tiled = [s for s in stock if s.tiled]
    for spec in tiled:
        im = np.array(Image.open(os.path.join(tmp, spec.fid + "-s9.png")).convert("RGB")).astype(np.float64)
        ok = True
        for axis in (1, 0):
            arr = im if axis == 1 else im.transpose(1, 0, 2)
            diffs = np.abs(arr[:, 1:] - arr[:, :-1]).mean(axis=(0, 2))
            edge = np.abs(arr[:, -1] - arr[:, 0]).mean()
            if edge > np.percentile(diffs, 95):
                ok = False
        tile = os.path.join(sdir, "previews", spec.stem + "-tile2x2.png")
        if not ok or not os.path.exists(tile):
            bad.append(spec.filename)
    seam_failed = set(bad)
    rep.add("S9", not bad, "%d patterns tile seamlessly (%s), 2x2 previews present" % (len(tiled), ", ".join("%s %d" % (s, n) for s, n in sorted(_count(sp.set for sp in tiled).items()))) + (": " + ", ".join(bad) if bad else ""))

    # S10
    bits = {}
    for spec in stock + pod:
        rgb = np.array(Image.open(os.path.join(tmp, spec.fid + "-hash.png")).convert("RGB"))
        bits[spec.fid] = maskhash.mask_bits(rgb)
    need = maskhash.min_bits()
    worst = (10 ** 9, None, None)
    close = []
    ids = sorted(bits)
    for a, b in itertools.combinations(ids, 2):
        sa, sb = registry.REGISTRY[a], registry.REGISTRY[b]
        d = maskhash.distance(bits[a], bits[b], shifts=sa.tiled or sb.tiled)
        if d < worst[0]:
            worst = (d, a, b)
        if d < need:
            close.append("%s~%s=%d" % (a, b, d))
    rep.add("S10", not close, "mask-hash distance >= %d over %d files; closest pair %s-%s at %d" % (need, len(ids), worst[1], worst[2], worst[0]) + (": " + ", ".join(close) if close else ""))
    return seam_failed


def _count(items):
    out = {}
    for x in items:
        out[x] = out.get(x, 0) + 1
    return out


def check_types(out, rep, stock, manifest, seam_failed, rows):
    """S17: Adobe Stock takes generative-AI vectors of three types only (spec 2.1, source A1b):
    seamless patterns, simple icons on transparent backgrounds, and editable scenes and
    subjects. Every stock file carries its type in manifest.json, and the type is checked
    against the file: a pattern passed the seam check (S9) and has its 2x2 preview and a
    title that says seamless; a scene or subject is not titled seamless, abstract or background
    and has no keyword with the word background or backdrop in it; an icon has no background
    group."""
    sdir = os.path.join(out, "adobe-stock")
    meta = {r[0]: (r[1], r[2].split(", ")) for r in rows}
    bad = []
    counts = {}
    for spec in stock:
        t = manifest["files"].get(spec.fid, {}).get("stock_type")
        counts[t] = counts.get(t, 0) + 1
        if t not in registry.STOCK_TYPES or t != spec.stock_type:
            bad.append("%s type %r" % (spec.fid, t))
            continue
        title, kws = meta.get(spec.filename, ("", []))
        low = title.lower()
        if t == "seamless pattern":
            if not spec.tiled or spec.filename in seam_failed:
                bad.append(spec.fid + " not seamless")
            if not os.path.exists(os.path.join(sdir, "previews", spec.stem + "-tile2x2.png")):
                bad.append(spec.fid + " no 2x2 preview")
            if "seamless" not in low:
                bad.append(spec.fid + " title does not say seamless")
        elif t == "scene or subject":
            if "seamless" in low or "abstract" in low or metadata.BACKGROUND_RE.search(low):
                bad.append(spec.fid + " titled as a pattern or a background")
            if metadata.background_words(kws):
                bad.append(spec.fid + " keyworded as a background: " + ", ".join(metadata.background_words(kws)))
        elif t == "icon":
            if '<g id="background">' in open(os.path.join(sdir, spec.filename), encoding="utf-8").read():
                bad.append(spec.fid + " icon with a background")
    detail = ", ".join("%s %d" % (k, counts[k]) for k in sorted(counts, key=str))
    rep.add("S17", not bad, "every stock file is an accepted generative-AI vector type (seamless pattern, icon, scene or subject) recorded in manifest.json: %s" % detail + (": " + ", ".join(bad[:6]) if bad else ""))


def check_generators(rep, specs):
    use = {}
    for s in specs:
        use[s.generator] = use.get(s.generator, 0) + 1
    bad = [g for g, n in use.items() if n > 2] + [g for g in use if re.search(r"checker|plaid|monogram|tartan|gingham", g)]
    rep.add("S11", not bad, "%d generator ids, none used more than twice" % len(use) + (": " + ", ".join(bad) if bad else ""))


def check_csv(out, rep, stock):
    sdir = os.path.join(out, "adobe-stock")
    problems = []
    all_rows = None
    batch_rows = []
    for name in ("adobe-stock-batch1.csv", "adobe-stock-batch2.csv", "adobe-stock-batch3.csv", "adobe-stock-all.csv"):
        path = os.path.join(sdir, name)
        if not os.path.exists(path):
            problems.append("missing " + name)
            continue
        raw = open(path, "rb").read()
        if raw.startswith(b"\xef\xbb\xbf"):
            problems.append(name + " has a BOM")
        if len(raw) > 1_000_000:
            problems.append(name + " over 1 MB")
        text = raw.decode("utf-8")
        reader = list(csv.reader(text.splitlines()))
        if reader[0] != ["Filename", "Title", "Keywords", "Category", "Releases"]:
            problems.append(name + " header")
        rows = reader[1:]
        if len(rows) > 5000:
            problems.append(name + " rows")
        if name == "adobe-stock-all.csv":
            all_rows = rows
        else:
            batch_rows += rows
    titles = set()
    keywords = {}
    by_file = {s.filename: s for s in stock}
    if all_rows is not None:
        if sorted(map(tuple, batch_rows)) != sorted(map(tuple, all_rows)):
            problems.append("batches differ from the all file")
        files = [r[0] for r in all_rows]
        if sorted(files) != sorted(by_file):
            problems.append("rows do not match the svg files")
        for r in all_rows:
            fn, title, kw, cat, rel = r
            spec = by_file.get(fn)
            kws = kw.split(", ")
            p = metadata.row_problems(fn, title, kws, int(cat), spec.stock_type if spec else None)
            if rel != "":
                p.append("releases not empty")
            if not os.path.exists(os.path.join(sdir, fn)):
                p.append("no such file")
            if title in titles:
                p.append("duplicate title")
            titles.add(title)
            keywords[fn] = set(kws)
            problems += ["%s: %s" % (fn, x) for x in p]
    rep.add("S12", not problems, "CSV files follow the upload rules" + (": " + "; ".join(problems[:6]) if problems else ""))
    return all_rows or [], keywords


def check_banned(rep, rows):
    hits = []
    for r in rows:
        h = metadata.banned_hits(r[1] + " , " + r[2])
        if h:
            hits.append("%s: %s" % (r[0], ", ".join(h)))
    for fid, (title, main, tags, desc, _c, _p) in listings.LISTINGS.items():
        h = metadata.banned_hits(" , ".join([title, main, desc] + tags))
        if h:
            hits.append("%s: %s" % (fid, ", ".join(h)))
    rep.add("S13", not hits, "banned-term scan over %d stock rows and %d listings (%d terms)" % (len(rows), len(listings.LISTINGS), len(metadata.blocklist())) + (": " + "; ".join(hits) if hits else ""))


def check_overlap(rep, keywords):
    worst = (0, None, None)
    bad = []
    for a, b in itertools.combinations(sorted(keywords), 2):
        n = len(keywords[a] & keywords[b])
        if n > worst[0]:
            worst = (n, a, b)
        if n > 30:
            bad.append("%s/%s=%d" % (a, b, n))
    rep.add("S14", not bad, "keyword overlap <= 30; largest %d (%s, %s)" % worst + (": " + ", ".join(bad) if bad else ""))


# ------------------------------------------------------------------ print files


def check_pod(out, rep, pod, manifest):
    tdir = os.path.join(out, "teepublic")
    files = sorted(os.path.basename(p) for p in glob.glob(os.path.join(tdir, "*.png")))
    p1, p2, p3, p4 = [], [], [], []
    for spec in pod:
        path = os.path.join(tdir, spec.filename)
        if not os.path.exists(path):
            p1.append(spec.filename + " missing")
            continue
        im = Image.open(path)
        dpi = im.info.get("dpi", (0, 0))
        if im.mode != "RGBA" or im.size != (5000, 5500) or round(dpi[0]) != 150 or round(dpi[1]) != 150:
            p1.append("%s %s %s %s" % (spec.filename, im.mode, im.size, dpi))
        a = np.array(im.convert("RGBA"))[:, :, 3]
        if a[0, 0] or a[0, -1] or a[-1, 0] or a[-1, -1]:
            p2.append(spec.filename + " corners")
        ys, xs = np.nonzero(a)
        if len(xs) == 0:
            p2.append(spec.filename + " empty")
        else:
            x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
            bw, bh = x1 - x0 + 1, y1 - y0 + 1
            if max(bw, bh) < 3500 or bw < 1500 or bh < 1995 or x0 < 100 or y0 < 100 or x1 > 4899 or y1 > 5399:
                p2.append("%s bbox %dx%d at %d,%d" % (spec.filename, bw, bh, x0, y0))
        clean = np.isin(a, (0, 255)).mean()
        if clean < 0.99:
            p3.append("%s %.4f" % (spec.filename, clean))
        if os.path.getsize(path) > 25e6:
            p4.append(spec.filename)
    rep.add("P1", len(files) == 20 and not p1, "%d PNG, RGBA 5000x5500 at 150 DPI" % len(files) + (": " + ", ".join(p1) if p1 else ""))
    rep.add("P2", not p2, "transparent corners, ink box size and margins" + (": " + ", ".join(p2) if p2 else ""))
    rep.add("P3", not p3, ">= 99% of pixels fully transparent or fully opaque" + (": " + ", ".join(p3) if p3 else ""))
    rep.add("P4", not p4, "PNG sizes <= 25 MB" + (": " + ", ".join(p4) if p4 else ""))

    # P5 listings + no words in the art
    p5 = []
    path = os.path.join(tdir, "teepublic-listings.csv")
    rows = list(csv.reader(open(path, encoding="utf-8").read().splitlines()))[1:] if os.path.exists(path) else []
    if len(rows) != 20:
        p5.append("%d listing rows" % len(rows))
    if not os.path.exists(os.path.join(tdir, "teepublic-listings.md")):
        p5.append("markdown listing missing")
    seen = set()
    for r in rows:
        if r[1] in seen:
            p5.append("duplicate title " + r[1])
        seen.add(r[1])
    for spec in pod:
        p5 += ["%s %s" % (spec.fid, x) for x in listings.listing_problems(spec.fid)]
        src = os.path.join(tdir, "src", spec.stem + ".svg")
        text = open(src, encoding="utf-8").read()
        if re.search(r"<(text|tspan|font|foreignObject)\b", text):
            p5.append(spec.fid + " has text elements")
        for pid in re.findall(r'id="(given|entry|n|clue-row|clue-col)-([^"]+)"', text):
            if not re.match(r"^[a-z0-9-]+$", pid[1]):
                p5.append(spec.fid + " odd id")
    rep.add("P5", not p5, "20 listings follow the rules; art sources hold no text elements" + (": " + "; ".join(p5[:6]) if p5 else ""))

    p6 = []
    by_file = {r[0]: r for r in rows}
    for spec in pod:
        ms = manifest["files"].get(spec.fid, {}).get("min_stroke")
        if ms is None or ms < 12:
            p6.append("%s %s" % (spec.fid, ms))
        row = by_file.get(spec.filename)
        if row is None or len(row) < 8:
            p6.append("%s no products column" % spec.fid)
            continue
        bad = listings.small_product_problems(row[7], ms)
        if bad:
            p6.append("%s offers %s with a %s px line" % (spec.fid, "/".join(bad), ms))
        if row[6] != listings.DARK_GARMENTS:
            p6.append("%s dark garments not turned off" % spec.fid)
    rep.add("P6", not p6, "minimum stroke >= 12 px in every design; stickers only at >= %d px, no pins; dark garments turned off (manifest + listings)" % listings.STICKER_MIN_STROKE + (": " + ", ".join(p6) if p6 else ""))


# ------------------------------------------------------------------ puzzles


def svg_ids(path):
    return re.findall(r'id="([^"]+)"', open(path, encoding="utf-8").read())


def svg_path_of(out, fid):
    spec = registry.REGISTRY[fid]
    if spec.set == "TP":
        return os.path.join(out, "teepublic", "src", spec.stem + ".svg")
    return os.path.join(out, "adobe-stock", spec.filename)


def check_puzzles(out, rep):
    from puzzlebooks import sudoku

    data = json.load(open(os.path.join(out, "puzzles.json"), encoding="utf-8"))
    q = {k: [] for k in ("Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8")}
    counts = {k: 0 for k in q}
    mazes = []
    for fid, p in sorted(data.items()):
        ids = svg_ids(svg_path_of(out, fid))
        n_digits, bad = drawncheck.digit_problems(open(svg_path_of(out, fid), encoding="utf-8").read())
        counts["Q8"] += n_digits
        q["Q8"] += ["%s %s" % (fid, x) for x in bad]
        t = p["type"]
        if t.startswith("sudoku"):
            counts["Q1"] += 1
            sol = [int(c) for c in p["solution"]]
            giv = [int(c) for c in p["givens"]]
            if not sudoku.is_valid_solution(sol):
                q["Q1"].append(fid + " solution invalid")
            if sudoku.count_solutions(giv, 2) != 1:
                q["Q1"].append(fid + " not unique")
            if any(g and g != s for g, s in zip(giv, sol)):
                q["Q1"].append(fid + " givens differ from solution")
            drawn = {}
            for i in ids:
                m = re.match(r"^(given|entry)-r(\d)c(\d)-(\d)$", i)
                if m:
                    drawn[(int(m.group(2)) - 1) * 9 + int(m.group(3)) - 1] = (m.group(1), int(m.group(4)))
            for i, g in enumerate(giv):
                if g and drawn.get(i) != ("given", g):
                    q["Q1"].append("%s given %d not drawn" % (fid, i))
                    break
            entries = {int(k): v for k, v in p.get("entries", {}).items()}
            if t == "sudoku-solved":
                entries = {i: sol[i] for i in range(81) if not giv[i]}
            for i, v in entries.items():
                if drawn.get(i) != ("entry", v) or v != sol[i]:
                    q["Q1"].append("%s entry %d wrong" % (fid, i))
                    break
            if len(drawn) != len([g for g in giv if g]) + len(entries):
                q["Q1"].append(fid + " extra digits drawn")
            if "marks" in p:
                state = list(p["givens"])
                for i, v in entries.items():
                    state[i] = str(v)
                legal = Z.sudoku_candidates("".join(state))
                for k, ds in p["marks"].items():
                    i = int(k)
                    if not set(ds) <= set(legal.get(i, [])) or sol[i] not in ds:
                        q["Q1"].append("%s marks at %d" % (fid, i))
                    r, c = divmod(i, 9)
                    if "marks-r%dc%d-%s" % (r + 1, c + 1, "".join(map(str, ds))) not in ids:
                        q["Q1"].append("%s marks at %d not drawn" % (fid, i))
        elif t == "maze":
            counts["Q2"] += 1
            q["Q2"] += ["%s %s" % (fid, x) for x in Z.check_maze_record(p)]
            # the drawn path is the tree path between the openings
            cells = [tuple(c) for c in p["cells"]]
            adj = {c: [] for c in cells}
            for a, b in p["passages"]:
                adj[tuple(a)].append(tuple(b))
                adj[tuple(b)].append(tuple(a))
            start, goal = tuple(p["entrance"]), tuple(p["exit"])
            prev = {start: None}
            stack = [start]
            while stack:
                cur = stack.pop()
                for n in adj[cur]:
                    if n not in prev:
                        prev[n] = cur
                        stack.append(n)
            path = [goal]
            while path[-1] != start:
                path.append(prev[path[-1]])
            if path[::-1] != [tuple(c) for c in p["path"]]:
                q["Q2"].append(fid + " recorded path is not the unique path")
            openings = sum(1 for c in (start, goal) if Z._on_boundary(p, c))
            mazes.append((fid, openings))
        elif t == "nonogram":
            counts["Q3"] += 1
            q["Q3"] += ["%s %s" % (fid, x) for x in Z.nonogram_problems(p["picture"], p["rows"], p["cols"])]
            want = set()
            for r, clue in enumerate(p["rows"]):
                for i, v in enumerate(clue):
                    want.add("clue-row-%d-%d-%d" % (r + 1, i + 1, v))
            for c, clue in enumerate(p["cols"]):
                for i, v in enumerate(clue):
                    want.add("clue-col-%d-%d-%d" % (c + 1, i + 1, v))
            drawn = {i for i in ids if i.startswith("clue-")}
            if drawn != want:
                q["Q3"].append(fid + " drawn clues differ from the picture's clues")
            for r, row in enumerate(p["shown"]):
                for c, v in enumerate(row):
                    filled = p["picture"][r][c] == "#"
                    if (v == 1 and not filled) or (v == 0 and filled):
                        q["Q3"].append(fid + " shown cell contradicts the picture")
                        break
        elif t == "magic-square":
            counts["Q4"] += 1
            sq = p["square"]
            q["Q4"] += ["%s %s" % (fid, x) for x in Z.magic_problems(sq)]
            n = int(round(len(sq) ** 0.5))
            want = {"n-r%dc%d-%d" % (i // n + 1, i % n + 1, v) for i, v in enumerate(sq)}
            if want != {i for i in ids if i.startswith("n-r")}:
                q["Q4"].append(fid + " drawn numbers differ")
        elif t == "tangram":
            counts["Q5"] += 1
            pieces = {k: [tuple(x) for x in v] for k, v in p["pieces"].items()}
            q["Q5"] += ["%s %s" % (fid, x) for x in Z.tangram_problems(pieces)]
        elif t == "crossword-grid":
            counts["Q6"] += 1
            q["Q6"] += ["%s %s" % (fid, x) for x in Z.crossword_problems(p["rows"])]
            nums = {"%d,%d" % rc: k for rc, k in Z.crossword_numbers(p["rows"]).items()}
            if nums != p["numbers"]:
                q["Q6"].append(fid + " numbering")
            drawn = {i for i in ids if i.startswith("num-")}
            want = {"num-r%dc%d-%d" % (int(k.split(",")[0]) + 1, int(k.split(",")[1]) + 1, v) for k, v in nums.items()}
            if drawn != want:
                q["Q6"].append(fid + " drawn numbers differ")
        elif t == "dots-and-boxes":
            counts["Q7"] += 1
            q["Q7"] += ["%s %s" % (fid, x) for x in Z.dots_problems(p)]
    q["Q2"] += maze_render_problems(out, mazes)
    names = {
        "Q1": "sudoku grids valid, givens unique, digit ids equal the data",
        "Q2": "mazes perfect, openings where they belong; on a render of the walls the open space is one region, the walls one piece per opening, and the solution line touches no wall",
        "Q3": "nonogram clues match the picture, line solver finishes it",
        "Q4": "magic squares: equal sums, distinct numbers, drawn numbers match",
        "Q5": "tangrams: seven pieces, areas 4:4:2:1:1:2:2, no overlaps",
        "Q6": "crossword grid symmetric, connected, words >= 3, numbering",
        "Q7": "dots and boxes: a box is owned exactly when its four sides are drawn",
        "Q8": "every path whose id names a number draws that number (stroke shape compared with the alphabet)",
    }
    for k in sorted(q):
        rep.add(k, not q[k] and counts[k] > 0, "%s (%d checked)" % (names[k], counts[k]) + (": " + "; ".join(q[k][:5]) if q[k] else ""))


def maze_render_problems(out, mazes):
    """Render each maze's walls alone (and its solution line alone) and read the images."""
    tmp = tempfile.mkdtemp(prefix="designcat-maze-")
    try:
        jobs, plan = [], []
        for fid, openings in mazes:
            spec = registry.REGISTRY[fid]
            text = open(svg_path_of(out, fid), encoding="utf-8").read()
            scale = 1500.0 / spec.width
            size = (1500, int(round(spec.height * scale)))
            files = {}
            for gid in ("maze-walls", "solution-line"):
                if '<g id="%s">' % gid not in text:
                    continue
                src = os.path.join(tmp, "%s-%s.svg" % (fid, gid))
                open(src, "w", encoding="utf-8").write(drawncheck.group_only_svg(text, gid))
                files[gid] = os.path.join(tmp, "%s-%s.png" % (fid, gid))
                jobs.append(dict(svg=src, out=files[gid], width=size[0], height=size[1]))
            plan.append((fid, openings, files))
        render.render(jobs, workers=3)
        problems = []
        for fid, openings, files in plan:
            if "maze-walls" not in files:
                problems.append(fid + " has no maze-walls group")
                continue
            walls = render.load_rgba(files["maze-walls"])
            line = render.load_rgba(files["solution-line"]) if "solution-line" in files else None
            problems += ["%s %s" % (fid, x) for x in drawncheck.maze_image_problems(walls, line, openings)]
        return problems
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------------------------------ whole build


def files_under(root):
    out = {}
    for dp, _dn, fn in os.walk(root):
        for f in fn:
            if f == "verify-report.txt":
                continue
            p = os.path.join(dp, f)
            out[os.path.relpath(p, root)] = p
    return out


def same_file(a, b):
    if open(a, "rb").read() == open(b, "rb").read():
        return True
    if a.endswith(".png"):
        x, y = np.array(Image.open(a).convert("RGBA")), np.array(Image.open(b).convert("RGBA"))
        return x.shape == y.shape and (x == y).all()
    return False


def check_determinism(out, rep, seed, owner_notes=None):
    tmp = tempfile.mkdtemp(prefix="designcat-b1-")
    try:
        same = os.path.join(tmp, "same")
        other = os.path.join(tmp, "other")
        extra_args = ["--owner-notes", owner_notes] if owner_notes else []
        for args in (["--out", same, "--seed", seed] + extra_args, ["--out", other, "--seed", seed + "-other", "--svg-only"] + extra_args):
            run = subprocess.run([sys.executable, os.path.join(HERE, "build.py")] + args, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            if run.returncode != 0:
                last = (run.stderr.strip().splitlines() or ["no message"])[-1]
                rep.add("B1", False, "build with seed %r failed: %s" % (args[3], last))
                return
        a, b = files_under(out), files_under(same)
        diff = [k for k in sorted(b) if k not in a or not same_file(a[k], b[k])]
        extra = sorted(k for k in a if k not in b)
        rep.add("B1a", not diff, "rebuild with seed %r: %d of %d build files identical" % (seed, len(b) - len(diff), len(b))
                + (": " + ", ".join(diff[:6]) if diff else "")
                + (" (files not written by the build, ignored: %s)" % ", ".join(extra) if extra else ""))
        o = files_under(other)
        svgs = [k for k in a if k.endswith(".svg")]
        changed = [k for k in svgs if k in o and open(a[k], "rb").read() != open(o[k], "rb").read()]
        rep.add("B1b", len(changed) * 2 >= len(svgs), "another seed changes %d of %d SVG files" % (len(changed), len(svgs)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def check_sheets(out, rep, stock, pod):
    sdir = os.path.join(out, "contact-sheets")
    bad = []
    tiled_sets = registry.tiled_sets()
    for s in registry.STOCK_SETS:
        p = os.path.join(sdir, "%s-sheet.png" % s.lower())
        if not os.path.exists(p):
            bad.append(p)
        if s in tiled_sets and not os.path.exists(os.path.join(sdir, "%s-tiled-sheet.png" % s.lower())):
            bad.append(s + " tiled")
    if not os.path.exists(os.path.join(sdir, "teepublic-sheet.png")):
        bad.append("teepublic")
    rep.add("B2", not bad, "contact sheet for each of %d sets (+%d tiled: %s) and TeePublic, file names written under each image" % (len(registry.STOCK_SETS), len(tiled_sets), ", ".join(tiled_sets)) + (": " + ", ".join(bad) if bad else ""))


def check_hygiene(out, rep, owner_notes=None):
    bad = []
    # DESIGNCAT_PRIVATE_WORDS plus the "private_words" list of the owner-notes file
    private = handover.private_words(owner_notes)
    email = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
    token = re.compile(r"\b(?:ghp_|github_pat_|sk-|xox[bap]-|AKIA)[A-Za-z0-9_-]{10,}|\b[A-Za-z0-9+/]{40,}={0,2}")
    # pieces joined so this line does not match itself
    scratch = re.compile("/tmp/" + "claude|" + "scratch" + "pad")
    for dp, dn, fn in os.walk(HERE):
        dn[:] = [d for d in dn if d not in ("__pycache__", ".git")]
        for f in fn:
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, HERE)
            if f.endswith((".png", ".svg", ".csv", ".json", ".pdf")):
                bad.append(rel + " (output file in the code folder)")
                continue
            try:
                text = open(p, encoding="utf-8").read()
            except UnicodeDecodeError:
                bad.append(rel + " (binary)")
                continue
            if email.search(text):
                bad.append(rel + " email")
            if token.search(text):
                bad.append(rel + " token-like string")
            if scratch.search(text):
                bad.append(rel + " absolute path")
            low = text.lower()
            for w in private:
                if w in low:
                    bad.append(rel + " private word")
    note = " (private-word list from DESIGNCAT_PRIVATE_WORDS and the owner notes: %d words)" % len(private)
    rep.add("B3", not bad, "code folder holds no email, token, scratch path or output file" + note + (": " + ", ".join(bad[:6]) if bad else ""))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--skip-determinism", action="store_true")
    ap.add_argument("--owner-notes", default=os.environ.get("DESIGNCAT_OWNER_NOTES"),
                    help="the owner-notes file the build used, passed on to the rebuild (default: $DESIGNCAT_OWNER_NOTES)")
    args = ap.parse_args(argv)
    out = os.path.abspath(args.out)
    registry.load_all()
    stock, pod = registry.stock_specs(), registry.pod_specs()
    manifest = json.load(open(os.path.join(out, "manifest.json"), encoding="utf-8"))
    rep = Report()
    check_stock(out, rep, stock)
    tmp = tempfile.mkdtemp(prefix="designcat-verify-")
    try:
        seam_failed = render_checks(out, rep, stock, pod, tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    check_generators(rep, stock + pod)
    rows, keywords = check_csv(out, rep, stock)
    check_types(out, rep, stock, manifest, seam_failed, rows)
    check_banned(rep, rows)
    check_overlap(rep, keywords)
    check_pod(out, rep, pod, manifest)
    check_puzzles(out, rep)
    if args.skip_determinism:
        rep.add("B1", True, "skipped on request (--skip-determinism)")
    else:
        check_determinism(out, rep, manifest["seed"], args.owner_notes)
    check_sheets(out, rep, stock, pod)
    check_hygiene(out, rep, args.owner_notes)
    with open(os.path.join(out, "verify-report.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(rep.lines) + "\n")
    print("RESULT %s" % ("FAIL" if rep.failed else "PASS"))
    sys.exit(1 if rep.failed else 0)


if __name__ == "__main__":
    main()
