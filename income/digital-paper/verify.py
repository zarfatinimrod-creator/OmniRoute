#!/usr/bin/env python3
"""Check a finished build folder against the Creative Fabrica acceptance rules and write
verify-report.txt into it. Exit 1 when any check fails.

    python3 verify.py --out OUT --adobe ADOBE_OUT [--spoonflower SPOONFLOWER_OUT] [--workers 4]

V1 sheets: 6 JPG per pack, 3600 x 3600 px, 300 DPI in the file, sRGB profile, bytes as in the manifest
V2 seams: every sheet tiles (wrap joins and inner joins) and a real 2 x 2 of it shows no join
V3 tiles: the PNG tiles have the manifest size, 300 DPI, tile seamlessly, and match their sheet
V4 near-duplicates: the mask hashes, re-rendered from the source SVGs, are far from every Adobe file,
   every Spoonflower design and every paper of another pack
V5 ZIP: one flat ZIP per pack, 12 files with descriptive names, the same bytes as the product files
V6 previews: 4 per pack, 1200 x 800 px; the art holds only paths (no text, no embedded images)
V7 listings: names without category words, tags, category, description rules, honest AI line
V8 store kit: logo JPG at least 500 x 500, banner 1220 x 250, application, ownership line, owner steps
V9 code folder: no output file, e-mail address, local path, store name or seed in the repository folder
"""

import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import zipfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import dpaper  # noqa: E402
from build import PREVIEW_KINDS, TWIN_MIN_DELTA_E, Refs, colour_problems, nearest, twin_distances  # noqa: E402
from dpaper import listings, tiles  # noqa: E402
from dpaper.packs import PACKS, by_id  # noqa: E402

FILE_NAME = re.compile(r"^[A-Z][A-Za-z]*(_[A-Z][A-Za-z]*)*(_Seamless_Tile)?\.(jpg|png)$")
EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿️]")
HEBREW = re.compile("[֐-׿]")


class Report:
    def __init__(self):
        self.lines = []
        self.fails = 0

    def check(self, code, ok, text):
        self.lines.append("%s %s %s" % ("PASS" if ok else "FAIL", code, text))
        if not ok:
            self.fails += 1
        return ok

    def info(self, code, text):
        self.lines.append("INFO %s %s" % (code, text))


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def store_name_of(app_md):
    m = re.search(r"## The name of your store\s+```\n(.+?)\n```", app_md)
    return m.group(1).strip() if m else ""


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--adobe", default=os.environ.get("DIGITALPAPER_ADOBE_DIR"))
    ap.add_argument("--spoonflower", default=os.environ.get("DIGITALPAPER_SPOONFLOWER_DIR"))
    ap.add_argument("--design-catalog", default=None)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(argv)
    out = os.path.abspath(a.out)
    if not a.adobe:
        raise SystemExit("verify.py: give design-catalog's output folder with --adobe")
    dpaper.use_design_catalog(a.design_catalog)
    from designcat import maskhash
    from designcat import palettes as dc_palettes

    r = Report()
    man = json.loads(read(os.path.join(out, "manifest.json")))
    refs = Refs(os.path.abspath(a.adobe), os.path.abspath(a.spoonflower) if a.spoonflower else None, maskhash,
                dc_palettes.__file__)
    packs = [by_id(pid) for pid in man["packs"]]
    for p in packs:
        p.notes["tile_px"] = tuple(man["packs"][p.pid]["tile_px"])
    r.check("V0", len(packs) == 8, "%d packs in the manifest (8 expected)" % len(packs))
    r.check("V0", man["references"]["adobe_manifest_sha256"] == refs.adobe_sha,
            "the Adobe manifest is the one the build compared against")
    r.check("V0", refs.n_spoonflower > 0 and man["references"]["spoonflower_manifest_sha256"] == refs.sf_sha,
            "the Spoonflower manifest is the one the build compared against (%d designs)" % refs.n_spoonflower)
    seed = read(os.path.join(out, "seed.txt")).strip()
    r.check("V0", seed not in (refs.adobe_seed, refs.sf_seed), "the seed differs from the Adobe and Spoonflower seeds")

    # V1-V3 ---------------------------------------------------------------
    for p in packs:
        pm = man["packs"][p.pid]
        prod = os.path.join(out, "products", p.stem)
        nx, ny = p.repeats
        tw, th = pm["tile_px"]
        sheet_fails, seam_ratios, two_by_two, tile_fails, match = [], [], [], [], []
        for i in range(6):
            stem = p.file_stem(i)
            jpg, png = os.path.join(prod, stem + ".jpg"), os.path.join(prod, stem + "_Seamless_Tile.png")
            if not (os.path.isfile(jpg) and os.path.isfile(png)):
                sheet_fails.append(stem + " missing")
                continue
            with Image.open(jpg) as im:
                ok = (im.format == "JPEG" and im.mode == "RGB" and im.size == (tiles.SHEET_PX, tiles.SHEET_PX)
                      and tuple(round(v) for v in im.info.get("dpi", (0, 0))) == (tiles.DPI, tiles.DPI)
                      and "sRGB" in tiles.icc_description(im.info.get("icc_profile", b"")))
                rgb = np.array(im.convert("RGB"))
            if not ok:
                sheet_fails.append(stem + " size, DPI or profile")
            if tiles.sha256(jpg) != pm["files"][stem + ".jpg"]["sha256"]:
                sheet_fails.append(stem + " bytes differ from the manifest")
            st = tiles.seam_stats(rgb, tiles.joins(tiles.SHEET_PX, nx), tiles.joins(tiles.SHEET_PX, ny))
            seam_ratios.append(tiles.seam_ratio(st))
            # a real 2 x 2 of the sheet (at half size, 3600 px square): the joins at 1800 px
            half = Image.fromarray(rgb).resize((tiles.SHEET_PX // 2, tiles.SHEET_PX // 2), Image.LANCZOS)
            big = np.array(tiles.tiled(half, 2, 2))
            jx = sorted(set(tiles.joins(tiles.SHEET_PX, 2 * nx)))
            jy = sorted(set(tiles.joins(tiles.SHEET_PX, 2 * ny)))
            two_by_two.append(tiles.seam_ratio(tiles.seam_stats(big, jx, jy)))
            with Image.open(png) as im:
                ok = (im.format == "PNG" and im.size == (tw, th)
                      and tuple(round(v) for v in im.info.get("dpi", (0, 0))) == (tiles.DPI, tiles.DPI))
                trgb = np.array(im.convert("RGB"))
            if not ok:
                tile_fails.append(stem + " size or DPI")
            if tiles.seam_ratio(tiles.seam_stats(trgb)) > 1:
                tile_fails.append(stem + " tile seam")
            sheet_img = Image.fromarray(rgb)
            ref = sheet_img.resize((tw, th), Image.LANCZOS) if (nx, ny) == (1, 1) else sheet_img.crop((0, 0, tw, th))
            match.append(float(np.abs(np.asarray(ref, dtype=np.int16) - trgb.astype(np.int16)).mean()))
        r.check("V1", not sheet_fails, "%s: 6 sheets 3600 x 3600 JPEG, 300 DPI, sRGB %s" % (p.pid, "; ".join(sheet_fails)))
        r.check("V2", seam_ratios and max(seam_ratios) <= 1.0,
                "%s: worst join / p95 of neighbouring lines %.2f (at most 1.00)" % (p.pid, max(seam_ratios or [9])))
        r.check("V2", two_by_two and max(two_by_two) <= 1.0,
                "%s: 2 x 2 of each sheet, worst join %.2f" % (p.pid, max(two_by_two or [9])))
        r.check("V3", not tile_fails, "%s: 6 PNG tiles %d x %d px, 300 DPI, seamless %s" % (p.pid, tw, th, "; ".join(tile_fails)))
        r.check("V3", match and max(match) < 4.0,
                "%s: each tile matches its sheet (mean difference %.2f of 255)" % (p.pid, max(match or [99])))

    # V4 ------------------------------------------------------------------
    jobs, keys = [], []
    work = tempfile.mkdtemp(prefix="dpaper-verify-")
    for p in packs:
        not_paths = []
        for i in range(6):
            svg = os.path.join(out, "source-svg", p.stem, p.file_stem(i) + "_Tile.svg")
            text = read(svg)
            if set(re.findall(r"<([a-z]+)\b", text)) - {"svg", "g", "path"}:
                not_paths.append(os.path.basename(svg))
            jobs.append(tiles.hash_job(svg, os.path.join(work, "%s-%d.png" % (p.pid, i))))
            keys.append((p.pid, i, "tile"))
            if p.repeats != (1, 1):
                sheet_svg = os.path.join(work, "%s-%d-sheet.svg" % (p.pid, i))
                with open(sheet_svg, "w", encoding="utf-8") as fh:
                    fh.write(tiles.repeat_svg(text, *p.repeats))
                jobs.append(tiles.hash_job(sheet_svg, os.path.join(work, "%s-%d-sheet.png" % (p.pid, i))))
                keys.append((p.pid, i, "sheet"))
        r.check("V6", not not_paths, "%s: the art holds only svg, g and path elements (no text, no images) %s"
                % (p.pid, " ".join(not_paths)))
    tiles.render(jobs, workers=a.workers)
    bits = {}
    for (pid, i, kind), job in zip(keys, jobs):
        bits.setdefault(pid, []).append((i, kind, tiles.hash_bits(job["out"])))
    min_bits = maskhash.min_bits()
    for p in packs:
        stored = man["packs"][p.pid]["mask_hashes"]
        same = all(maskhash.to_hex(b) in stored[str(i)] for i, _, b in bits[p.pid])
        r.check("V4", same, "%s: mask hashes re-rendered from the source SVGs equal the manifest" % p.pid)
        others = [("pack:%s:%d" % (q, i), b) for q, bl in bits.items() if q != p.pid for i, _, b in bl]
        worst = {}
        for prefix, pool in (("adobe", refs.bits), ("spoonflower", refs.bits), ("pack", others)):
            best = (10 ** 9, None)
            for _, _, b in bits[p.pid]:
                best = min(best, nearest(b, pool, maskhash, prefix + ":"), key=lambda t: t[0])
            worst[prefix] = best
        for prefix in ("adobe", "spoonflower", "pack"):
            d, label = worst[prefix]
            r.check("V4", label is not None and d >= min_bits,
                    "%s: nearest %s %s at %d bits (at least %d)" % (p.pid, prefix, label, d, min_bits))
    r.info("V4", "compared: %d Adobe Stock files (design-catalog manifest), %d Spoonflower designs (their manifest), "
                 "and the papers of the other packs (%d hashes in all); the mask hash shows a paper is not a copy "
                 "of a file, not that the drawing method differs"
           % (refs.n_adobe, refs.n_spoonflower, sum(len(v) for v in bits.values())))
    for p in packs:
        bad = colour_problems(p, refs.colours)
        r.check("V4", not bad, "%s: no colour taken from design-catalog or Spoonflower; roles stand off the ground %s"
                % (p.pid, "; ".join(bad)))
        td = twin_distances(p, refs.twins[p.generator][3])
        r.check("V4", min(td) >= TWIN_MIN_DELTA_E, "%s: every colourway's palette at least %.0f (CIE76) from Adobe %s's "
                "colours (lowest %.1f)" % (p.pid, TWIN_MIN_DELTA_E, p.generator, min(td)))

    # V5 ------------------------------------------------------------------
    for p in packs:
        pm = man["packs"][p.pid]
        zpath = os.path.join(out, "zips", pm["zip"])
        expected = sorted([p.file_stem(i) + ".jpg" for i in range(6)] + [p.file_stem(i) + "_Seamless_Tile.png" for i in range(6)])
        problems = []
        if not os.path.isfile(zpath):
            problems.append("missing")
        else:
            with zipfile.ZipFile(zpath) as z:
                if z.testzip() is not None:
                    problems.append("corrupt member")
                names = z.namelist()
                if sorted(names) != expected:
                    problems.append("members differ")
                if any("/" in n or n.lower().endswith(".zip") for n in names):
                    problems.append("folders or nested ZIPs")
                if any(not FILE_NAME.fullmatch(n) for n in names):
                    problems.append("file name pattern")
                for n in names:
                    if n in pm["files"] and hashlib.sha256(z.read(n)).hexdigest() != pm["files"][n]["sha256"]:
                        problems.append(n + " bytes")
        zip_ok = re.fullmatch(r"[A-Z][A-Za-z]*(_[A-Za-z]+)*\.zip", pm["zip"]) is not None
        r.check("V5", not problems and zip_ok, "%s: %s flat, 12 files (%s ... ), %.1f MB %s"
                % (p.pid, pm["zip"], expected[0], os.path.getsize(zpath) / 1e6 if os.path.isfile(zpath) else 0,
                   "; ".join(problems)))
    zips_dir = sorted(os.listdir(os.path.join(out, "zips")))
    r.check("V5", len(zips_dir) == len(packs), "one ZIP per pack (%d in zips/)" % len(zips_dir))

    # V6 ------------------------------------------------------------------
    for p in packs:
        names = man["packs"][p.pid]["previews"]
        bad = []
        for n, (kind, f) in enumerate(zip(PREVIEW_KINDS, names), 1):
            path = os.path.join(out, "previews", f)
            if f != "%s_%d_%s.jpg" % (p.stem, n, kind) or not os.path.isfile(path):
                bad.append(f + " name or missing")
                continue
            with Image.open(path) as im:
                if im.size != (1200, 800) or im.format != "JPEG":
                    bad.append(f + " size")
                if float(np.asarray(im.convert("L")).std()) < 4:
                    bad.append(f + " blank")
        r.check("V6", len(names) == 4 and not bad, "%s: 4 previews 1200 x 800 (3:2) %s" % (p.pid, "; ".join(bad)))

    # V7 ------------------------------------------------------------------
    rows = list(csv.DictReader(io.StringIO(read(os.path.join(out, "listings.csv")))))
    r.check("V7", len(rows) == len(packs), "listings.csv has %d rows" % len(rows))
    paste = read(os.path.join(out, "paste-sheet.md"))
    for p, row in zip(packs, rows):
        tags = [t.strip() for t in row["tags"].split(",")]
        bad = listings.listing_problems(p, tags, row["description"])
        if row["name"] != p.name or row["category"] != listings.CATEGORY:
            bad.append("name or category")
        if tags != listings.tags_for(p):
            bad.append("tags differ from the pack")
        words = set(" ".join(tags).split())
        motif_words = set(re.findall(r"[a-z]+", (p.name + " " + p.motif).lower()))
        if not words & motif_words:
            bad.append("no tag names the motif")
        if row["description"] not in paste or p.name not in paste:
            bad.append("paste sheet differs")
        r.check("V7", not bad, "%s: \"%s\", %s, %d tags, honest line %s" % (p.pid, p.name, row["category"], len(tags), "; ".join(bad)))
    r.check("V7", paste.count(dpaper.HONEST_LINE) == len(packs), "the honest AI line is in every description of the paste sheet")

    # V8 ------------------------------------------------------------------
    app = os.path.join(out, "application")
    with Image.open(os.path.join(app, "logo.jpg")) as im:
        r.check("V8", im.format == "JPEG" and min(im.size) >= 500, "logo.jpg %d x %d JPEG (at least 500 x 500)" % im.size)
    with Image.open(os.path.join(app, "banner.jpg")) as im:
        r.check("V8", im.format == "JPEG" and im.size == (1220, 250), "banner.jpg %d x %d (1220 x 250)" % im.size)
    app_md = read(os.path.join(app, "application.md"))
    store = store_name_of(app_md)
    r.check("V8", bool(store) and all(s in app_md for s in ("Payhip", "Gumroad", "itch.io", "Adobe Stock", "TeePublic",
                                                             "no image-generation model")),
            "application.md: store name, five portfolio sites, reason text with the AI line")
    own = read(os.path.join(app, "ownership-line.txt"))
    r.check("V8", own.startswith("Creative Fabrica account ID ends in NN"), "ownership line ready for the two digits")
    steps = read(os.path.join(out, "owner-steps-he.md"))
    first = re.search(r"^1\. (.*)$", steps, re.M)
    r.check("V8", bool(first) and "Designers Terms" in first.group(1) and "V1.5" in first.group(1),
            "owner steps: step 1 is reading Designers Terms V1.5")
    r.check("V8", "עוצרים" in steps.split("\n4.")[0], "owner steps: stop when AI-assisted work is not allowed")
    text_files = [steps, app_md, own, paste, read(os.path.join(app, "ai-question-email.txt"))]
    r.check("V8", HEBREW.search(steps) is not None and "!" not in steps, "owner steps in Hebrew, no exclamation marks")
    r.check("V8", not any(re.search(r"https?://|www\.", t) for t in text_files), "no clickable addresses in the texts")
    r.check("V8", not any(EMOJI.search(t) for t in text_files), "no emoji in the texts")
    nums = [int(n) for n in re.findall(r"^(\d+)\. ", steps, re.M)]
    r.check("V8", nums == list(range(1, len(nums) + 1)), "owner steps numbered 1 to %d without gaps" % len(nums))

    # V9 ------------------------------------------------------------------
    words = dpaper.private_words([store, seed])
    bad = dpaper.scan_code_folder(HERE, words)
    r.check("V9", not bad, "code folder clean of output files, addresses, local paths, store name and seed %s"
            % "; ".join(bad))
    r.check("V9", not dpaper.inside(out, dpaper.REPO_ROOT), "the output folder is outside the repository")

    r.lines.append("")
    r.lines.append("%s: %d checks, %d failed" % ("FAIL" if r.fails else "PASS",
                                                 sum(1 for x in r.lines if x[:4] in ("PASS", "FAIL")), r.fails))
    text = "\n".join(r.lines) + "\n"
    with open(os.path.join(out, "verify-report.txt"), "w", encoding="utf-8") as fh:
        fh.write(text)
    print(text)
    return 1 if r.fails else 0


if __name__ == "__main__":
    sys.exit(main())
