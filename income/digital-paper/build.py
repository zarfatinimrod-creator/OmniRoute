#!/usr/bin/env python3
"""Build the eight Creative Fabrica digital-paper packs into an output folder outside the
repository.

    python3 build.py --out OUT --seed SEED --adobe ADOBE_OUT [--spoonflower SPOONFLOWER_OUT]
                     [--store-name NAME] [--workers 4] [--only p1,p2]

OUT must lie outside the repository. SEED is any new text (never stored in this folder; it is
written to OUT/seed.txt). ADOBE_OUT is design-catalog's output folder (its manifest.json holds
the mask hashes of the Adobe Stock files); SPOONFLOWER_OUT is the Spoonflower output folder.
Each option can also come from the environment: DIGITALPAPER_SEED, DIGITALPAPER_ADOBE_DIR,
DIGITALPAPER_SPOONFLOWER_DIR, DIGITALPAPER_STORE_NAME."""

import argparse
import hashlib
import json
import os
import random
import re
import shutil
import sys
import zipfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import dpaper  # noqa: E402
from dpaper import colour, kit, listings, previews, tiles  # noqa: E402
from dpaper.packs import PACKS  # noqa: E402

MAX_ATTEMPTS = 20
ZIP_TIME = (2026, 1, 1, 0, 0, 0)
MIN_DELTA_E = 3.5  # every role colour differs from the ground of its colourway by at least this
# each colour of a colourway lies on average at least this far (CIE76) from the nearest colour of
# the Adobe file drawn by the same generator, so no paper reads as a recolour of that file
TWIN_MIN_DELTA_E = 14.0
PREVIEW_KINDS = ("Grid", "Repeat", "Mockup", "Swatch")
SWATCH_INDEX = 3  # the colourway shown large on preview 4 (preview 2 shows colourway 1)
PACKS_PER_DAY = 2
GENERIC_STORE_NAME = "Your Store Name"


def die(msg):
    raise SystemExit("build.py: " + msg)


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", default=os.environ.get("DIGITALPAPER_SEED"))
    ap.add_argument("--adobe", default=os.environ.get("DIGITALPAPER_ADOBE_DIR"))
    ap.add_argument("--spoonflower", default=os.environ.get("DIGITALPAPER_SPOONFLOWER_DIR"))
    ap.add_argument("--store-name", default=os.environ.get("DIGITALPAPER_STORE_NAME") or GENERIC_STORE_NAME)
    ap.add_argument("--design-catalog", default=None, help="design-catalog folder (default ../design-catalog)")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--only", default="", help="comma separated pack ids, for a partial build")
    ap.add_argument("--keep-work", action="store_true")
    a = ap.parse_args(argv)
    if not a.seed:
        die("give a new seed with --seed or DIGITALPAPER_SEED")
    if not a.adobe:
        die("give design-catalog's output folder with --adobe or DIGITALPAPER_ADOBE_DIR")
    return a


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def file_sha(path):
    return tiles.sha256(path)


# ---------------------------------------------------------------- references


class Refs:
    """What the new packs are compared with: the Adobe Stock files of design-catalog and the
    Spoonflower designs (their mask hashes, colours and seeds)."""

    def __init__(self, adobe_dir, sf_dir, maskhash, palettes_file):
        self.bits = []  # [(label, bits)]
        self.colours = set()
        self.twins = {}  # design-catalog file id -> (svg path, width, height, colours)
        path = os.path.join(adobe_dir, "manifest.json")
        if not os.path.isfile(path):
            die("no manifest.json in the Adobe output folder")
        with open(path, encoding="utf-8") as fh:
            raw = fh.read()
        man = json.loads(raw)
        self.adobe_sha = sha256_text(raw)
        self.adobe_seed = str(man.get("seed", ""))
        for fid, f in sorted(man["files"].items()):
            self.bits.append(("adobe:" + fid, maskhash.from_hex(f["mask_hash"])))
            self.colours.update(c.lower() for c in f.get("colours", []))
            self.twins[fid] = (os.path.join(adobe_dir, f["file"]), f["width"], f["height"], f.get("colours", []))
        self.n_adobe = len(man["files"])
        with open(palettes_file, encoding="utf-8") as fh:
            self.colours.update(m.lower() for m in colour.HEX.findall(fh.read()))
        self.n_spoonflower = 0
        self.sf_seed = ""
        self.sf_sha = None
        if sf_dir:
            path = os.path.join(sf_dir, "manifest.json")
            if not os.path.isfile(path):
                die("no manifest.json in the Spoonflower output folder")
            with open(path, encoding="utf-8") as fh:
                raw = fh.read()
            man = json.loads(raw)
            self.sf_sha = sha256_text(raw)
            for name, d in sorted(man["designs"].items()):
                self.bits.append(("spoonflower:" + name, maskhash.from_hex(d["mask_hash"])))
                self.colours.update(c.lower() for c in d.get("colour_map", {}).values())
            self.n_spoonflower = len(man["designs"])
            seed_file = os.path.join(sf_dir, man.get("seed_file", "seed.txt"))
            if os.path.isfile(seed_file):
                with open(seed_file, encoding="utf-8") as fh:
                    self.sf_seed = fh.read().strip()


def nearest(bits, refs, maskhash, prefix=None):
    best = (10 ** 9, None)
    for label, b in refs:
        if prefix and not label.startswith(prefix):
            continue
        d = maskhash.distance(bits, b, shifts=True)
        if d < best[0]:
            best = (d, label)
    return best


# ---------------------------------------------------------------- colour checks


def colour_problems(pack, ref_colours):
    bad = []
    ground_role = pack.roles["background"]
    names = [c[0] for c in pack.colourways]
    if len(pack.colourways) != 6 or len(set(names)) != 6:
        bad.append("a pack needs six colourways with different names")
    for name, word, rc in pack.colourways:
        if set(rc) != set(pack.roles.values()):
            bad.append("%s: roles do not match the groups" % name)
            continue
        for role, hexcode in rc.items():
            if not re.fullmatch(r"#[0-9a-f]{6}", hexcode):
                bad.append("%s %s: not lowercase #rrggbb" % (name, role))
            if hexcode in ref_colours:
                bad.append("%s %s: %s is a design-catalog or Spoonflower colour" % (name, role, hexcode))
        g = rc[ground_role]
        for role, hexcode in rc.items():
            if role != ground_role and colour.delta_e(g, hexcode) < MIN_DELTA_E:
                bad.append("%s %s: too close to the ground" % (name, role))
    return bad


def twin_distances(pack, twin_colours):
    """Per colourway: the mean, over its colours, of the distance to the nearest colour of the
    Adobe file drawn by the same generator."""
    out = []
    for name, _, rc in pack.colourways:
        ds = [min(colour.delta_e(c, t) for t in twin_colours) for c in set(rc.values())]
        out.append(round(sum(ds) / len(ds), 1))
    return out


def twin_problems(pack, twin_colours):
    return ["%s: palette %.1f from the Adobe file's colours (at least %.0f)" % (c[0], d, TWIN_MIN_DELTA_E)
            for c, d in zip(pack.colourways, twin_distances(pack, twin_colours)) if d < TWIN_MIN_DELTA_E]


def min_ground_delta(pack):
    ground_role = pack.roles["background"]
    out = []
    for name, _, rc in pack.colourways:
        g = rc[ground_role]
        out.append(round(min(colour.delta_e(g, c) for r, c in rc.items() if r != ground_role), 1))
    return out


def mock_colours(pack):
    """The button colour (the most colourful role of colourway 1) and the ruling ink (its
    darkest role)."""
    _, _, rc = pack.colourways[0]
    cols = list(dict.fromkeys(rc.values()))

    def chroma(h):
        _, a, b = colour.lab(h)
        return (a * a + b * b) ** 0.5

    accent = max(cols, key=chroma)
    ink = min(cols, key=colour.luminance)
    return colour.rgb(accent), colour.rgb(ink)


# ---------------------------------------------------------------- choosing a drawing


def choose(pack, reg, refs, maskhash, earlier, seed, work, workers, log):
    """The first attempt whose six recoloured papers are all far (mask hash) from every Adobe
    file, every Spoonflower design and every paper of the packs chosen before."""
    passed = []
    min_bits = maskhash.min_bits()
    for attempt in range(MAX_ATTEMPTS):
        rng = random.Random("dp:%s:%s:%d" % (seed, pack.pid, attempt))
        svg = reg[pack.generator].fn(rng).doc.to_string()
        groups = colour.svg_groups(svg)
        if set(groups) != set(pack.roles):
            passed.append({"attempt": attempt, "why": "groups differ: " + ",".join(sorted(set(groups) ^ set(pack.roles)))})
            continue
        tile_svgs = [colour.recolour_groups(svg, pack.group_colours(i)) for i in range(6)]
        jobs, keys = [], []
        for i, t in enumerate(tile_svgs):
            base = os.path.join(work, "%s-a%02d-c%d" % (pack.pid, attempt, i))
            with open(base + ".svg", "w", encoding="utf-8") as fh:
                fh.write(t)
            jobs.append(tiles.hash_job(base + ".svg", base + "-h.png"))
            keys.append((i, "tile", base + "-h.png"))
            if pack.repeats != (1, 1):
                with open(base + "-sheet.svg", "w", encoding="utf-8") as fh:
                    fh.write(tiles.repeat_svg(t, *pack.repeats))
                jobs.append(tiles.hash_job(base + "-sheet.svg", base + "-sheet-h.png"))
                keys.append((i, "sheet", base + "-sheet-h.png"))
        tiles.render(jobs, workers=workers)
        bits = {}
        for i, kind, png in keys:
            bits.setdefault(i, []).append(tiles.hash_bits(png))
        worst = (10 ** 9, None, None)
        for i, bl in bits.items():
            for b in bl:
                d, label = nearest(b, refs.bits + earlier, maskhash)
                if d < worst[0]:
                    worst = (d, label, i)
        if worst[0] < min_bits:
            passed.append({"attempt": attempt, "why": "%d bits from %s (colourway %d)" % worst})
            log("  %s attempt %d passed over: %d bits from %s" % (pack.pid, attempt, worst[0], worst[1]))
            continue
        near = {}
        for prefix in ("adobe:", "spoonflower:", "pack:"):
            pool = refs.bits + earlier
            best = (10 ** 9, None)
            for bl in bits.values():
                for b in bl:
                    best = min(best, nearest(b, pool, maskhash, prefix), key=lambda t: t[0])
            near[prefix[:-1]] = list(best) if best[1] else None
        own = [("pack:%s:%d" % (pack.pid, i), b) for i, bl in bits.items() for b in bl]
        return attempt, svg, tile_svgs, own, near, passed, {i: [maskhash.to_hex(b) for b in bl] for i, bl in bits.items()}
    die("%s: no attempt in %d passed the mask-hash check" % (pack.pid, MAX_ATTEMPTS))


# ---------------------------------------------------------------- files


def write_zip(path, members):
    """A flat ZIP (no folders, no nested ZIPs) with fixed dates, so two builds give the same
    bytes."""
    with zipfile.ZipFile(path, "w") as z:
        for arcname, src in members:
            info = zipfile.ZipInfo(arcname, date_time=ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            with open(src, "rb") as fh:
                z.writestr(info, fh.read(), compresslevel=6)
    return path


def save_preview(img, path):
    img.convert("RGB").save(path, format="JPEG", quality=92, subsampling=0, icc_profile=tiles.srgb_icc(),
                            optimize=True)


def label_text(text):
    """Contact-sheet labels use design-catalog's stroke alphabet: lowercase a-z, digits, '-',
    '.' and spaces."""
    return re.sub(r"[^a-z0-9 .\-]", "", text.lower().replace("_", " "))


def main(argv=None):
    a = parse_args(argv)
    out = os.path.abspath(a.out)
    if dpaper.inside(out, dpaper.REPO_ROOT):
        die("the output folder must be outside the repository")
    dc = dpaper.use_design_catalog(a.design_catalog)
    from designcat import maskhash, registry, sheets
    from designcat import palettes as dc_palettes
    from designcat import render as dc_render

    refs = Refs(os.path.abspath(a.adobe), os.path.abspath(a.spoonflower) if a.spoonflower else None, maskhash,
                dc_palettes.__file__)
    if a.seed in (refs.adobe_seed, refs.sf_seed):
        die("the seed must differ from the Adobe and Spoonflower seeds")
    only = [p for p in a.only.split(",") if p]
    packs = [p for p in PACKS if not only or p.pid in only]
    if not packs:
        die("--only names no pack")

    for d in ("products", "zips", "previews", "checks", "application", "source-svg", "work"):
        os.makedirs(os.path.join(out, d), exist_ok=True)
    work = os.path.join(out, "work")
    log_lines = []

    def log(msg):
        print(msg, flush=True)
        log_lines.append(msg)

    log("references: %d Adobe files, %d Spoonflower designs, %d reference colours"
        % (refs.n_adobe, refs.n_spoonflower, len(refs.colours)))
    for p in packs:
        bad = colour_problems(p, refs.colours) + twin_problems(p, refs.twins[p.generator][3])
        if bad:
            die("%s colours: %s" % (p.pid, "; ".join(bad)))

    reg = registry.load_all()
    chosen = {}
    earlier = []
    for p in packs:
        if p.generator not in reg:
            die("%s: generator %s not in design-catalog" % (p.pid, p.generator))
        attempt, svg, tile_svgs, own, near, passed, hexes = choose(p, reg, refs, maskhash, earlier, a.seed, work,
                                                                  a.workers, log)
        earlier += own
        chosen[p.pid] = dict(attempt=attempt, svg=svg, tile_svgs=tile_svgs, near=near, passed=passed, hashes=hexes)
        log("%s %s: attempt %d; nearest Adobe %s, Spoonflower %s, other pack %s"
            % (p.pid, p.generator, attempt, near["adobe"], near["spoonflower"], near["pack"]))

    # full renders: the 3600 px sheet and the seamless tile of every colourway
    jobs = []
    for p in packs:
        c = chosen[p.pid]
        p.notes["tile_px"] = tiles.tile_px(c["svg"])
        src_dir = os.path.join(out, "source-svg", p.stem)
        os.makedirs(src_dir, exist_ok=True)
        for i, t in enumerate(c["tile_svgs"]):
            stem = p.file_stem(i)
            tile_svg = os.path.join(src_dir, stem + "_Tile.svg")
            with open(tile_svg, "w", encoding="utf-8") as fh:
                fh.write(t)
            sheet_svg = os.path.join(work, stem + "_Sheet.svg")
            with open(sheet_svg, "w", encoding="utf-8") as fh:
                fh.write(tiles.repeat_svg(t, *p.repeats))
            jobs.append(dict(svg=sheet_svg, out=os.path.join(work, stem + "_Sheet.png"), width=tiles.SHEET_PX,
                             height=tiles.SHEET_PX, background="#ffffff"))
            tw, th = p.notes["tile_px"]
            jobs.append(dict(svg=tile_svg, out=os.path.join(work, stem + "_Tile.png"), width=tw, height=th,
                             background="#ffffff"))
    log("rendering %d files" % len(jobs))
    tiles.render(jobs, workers=a.workers)

    manifest = {
        "seed_file": "seed.txt",
        "design_catalog_generators": sorted({p.generator for p in packs}),
        "references": {
            "adobe_files": refs.n_adobe,
            "adobe_manifest_sha256": refs.adobe_sha,
            "spoonflower_designs": refs.n_spoonflower,
            "spoonflower_manifest_sha256": refs.sf_sha,
            "reference_colours": len(refs.colours),
            "compared": "mask hash of every recoloured tile (and of the 2 x 3 sheet for repeats) against the "
                        "Adobe Stock manifest, the Spoonflower manifest and the papers of the other packs",
        },
        "min_bits": maskhash.min_bits(),
        "packs": {},
    }
    zips, preview_files, zip_members = {}, {}, {}
    sheet_imgs_all = {}
    for p in packs:
        c = chosen[p.pid]
        prod = os.path.join(out, "products", p.stem)
        os.makedirs(prod, exist_ok=True)
        nx, ny = p.repeats
        files, members, sheet_imgs = {}, [], []
        for i in range(6):
            stem = p.file_stem(i)
            jpg = os.path.join(prod, stem + ".jpg")
            png = os.path.join(prod, stem + "_Seamless_Tile.png")
            tiles.save_jpg(os.path.join(work, stem + "_Sheet.png"), jpg)
            tiles.save_png(os.path.join(work, stem + "_Tile.png"), png)
            rgb = tiles.load_rgb(jpg)
            js = tiles.seam_stats(rgb, tiles.joins(tiles.SHEET_PX, nx), tiles.joins(tiles.SHEET_PX, ny))
            ts = tiles.seam_stats(tiles.load_rgb(png))
            files[os.path.basename(jpg)] = dict(bytes=os.path.getsize(jpg), sha256=file_sha(jpg),
                                                px=[tiles.SHEET_PX, tiles.SHEET_PX],
                                                seam=dict((k, [round(v[0], 3), round(v[1], 3)]) for k, v in js.items()),
                                                seam_ratio=round(tiles.seam_ratio(js), 3))
            files[os.path.basename(png)] = dict(bytes=os.path.getsize(png), sha256=file_sha(png),
                                                px=list(p.notes["tile_px"]),
                                                seam=dict((k, [round(v[0], 3), round(v[1], 3)]) for k, v in ts.items()),
                                                seam_ratio=round(tiles.seam_ratio(ts), 3))
            members += [(os.path.basename(jpg), jpg), (os.path.basename(png), png)]
            im = Image.fromarray(rgb)
            sheet_imgs.append(im)
            # the 2 x 2 proof: four copies of the sheet edge to edge (at quarter size, to look at)
            q = im.resize((900, 900), Image.LANCZOS)
            save_preview(tiles.tiled(q, 2, 2), os.path.join(out, "checks", stem + "_2x2.jpg"))
            if tiles.seam_ratio(js) > 1 or tiles.seam_ratio(ts) > 1:
                log("  SEAM FAIL %s" % stem)
        zname = p.name.replace(" ", "_") + ".zip"
        write_zip(os.path.join(out, "zips", zname), members)
        zips[p.pid] = zname
        zip_members[p.pid] = [m[0] for m in members]

        names = []
        accent, ink = mock_colours(p)
        imgs = [previews.grid(sheet_imgs), previews.repeat_2x2(sheet_imgs[0]),
                previews.mockup(sheet_imgs, accent, ink, seed=int(p.pid[1:])), previews.swatch(sheet_imgs[SWATCH_INDEX])]
        for n, (kind, img) in enumerate(zip(PREVIEW_KINDS, imgs), 1):
            f = "%s_%d_%s.jpg" % (p.stem, n, kind)
            save_preview(img, os.path.join(out, "previews", f))
            names.append(f)
        preview_files[p.pid] = names
        sheet_imgs_all[p.pid] = [im.resize((600, 600), Image.LANCZOS) for im in sheet_imgs]
        del sheet_imgs

        zpath = os.path.join(out, "zips", zname)
        manifest["packs"][p.pid] = dict(
            generator=p.generator, name=p.name, attempt=c["attempt"], passed_over=c["passed"],
            nearest=c["near"], mask_hashes=c["hashes"], repeats=list(p.repeats), tile_px=list(p.notes["tile_px"]),
            colourways=[dict(name=n, ground_word=w, colours=rc) for n, w, rc in p.colourways],
            min_ground_delta_e=min_ground_delta(p), adobe_twin_palette_delta_e=twin_distances(p, refs.twins[p.generator][3]),
            zip=zname, zip_bytes=os.path.getsize(zpath),
            zip_sha256=file_sha(zpath), previews=names, files=files,
        )
        log("%s finished: %s (%.1f MB)" % (p.pid, zname, os.path.getsize(zpath) / 1e6))

    # listings
    with open(os.path.join(out, "listings.csv"), "w", encoding="utf-8", newline="") as fh:
        fh.write(listings.to_csv(packs, zips, preview_files, zip_members))
    rows = [dict(zip(listings.CSV_HEADER, r)) for r in listings.rows(packs, zips, preview_files, zip_members)]
    for r, p in zip(rows, packs):
        r["tags"] = listings.tags_for(p)
        r["problems"] = listings.listing_problems(p)
    with open(os.path.join(out, "listings.json"), "w", encoding="utf-8") as fh:
        json.dump(rows, fh, indent=1, ensure_ascii=False)
    schedule = []
    for k in range(0, len(packs), PACKS_PER_DAY):
        schedule.append((k // PACKS_PER_DAY + 1, [p.name for p in packs[k : k + PACKS_PER_DAY]]))
    upload_days = {p.pid: "day %d" % (k // PACKS_PER_DAY + 1) for k, p in enumerate(packs)}
    with open(os.path.join(out, "paste-sheet.md"), "w", encoding="utf-8") as fh:
        fh.write(listings.paste_sheet(packs, zips, preview_files, upload_days))

    # contact sheets: the papers (for the owner's approval), the previews, the twin check
    tmp = os.path.join(work, "contact.png")
    rows_img = []
    for p in packs:
        items = [(im, label_text(p.colourways[i][0])) for i, im in enumerate(sheet_imgs_all[p.pid])]
        sheets.sheet(items, tmp, cols=6, thumb=300, pad=30, title=label_text(p.name), backdrop=(246, 244, 240))
        with Image.open(tmp) as im:
            rows_img.append(im.convert("RGB"))
    contact = Image.new("RGB", (rows_img[0].width, sum(r.height for r in rows_img)), (246, 244, 240))
    y = 0
    for r in rows_img:
        contact.paste(r, (0, y))
        y += r.height
    save_preview(contact, os.path.join(out, "contact-sheet.jpg"))
    items = []
    for p in packs:
        for f in preview_files[p.pid]:
            with Image.open(os.path.join(out, "previews", f)) as im:
                items.append((im.copy(), label_text("%s %s" % (p.pid, f[len(p.stem) + 1 : -4]))))
    sheets.sheet(items, tmp, cols=4, thumb=420, pad=30, title="preview images", backdrop=(246, 244, 240))
    with Image.open(tmp) as im:
        save_preview(im, os.path.join(out, "checks", "previews-sheet.jpg"))
    twin_jobs, twin_items = [], []
    for p in packs:
        svg_path, w, h, _ = refs.twins[p.generator]
        tw, th = dc_render.exact_size(w, h, 600)
        twin_jobs.append(dict(svg=svg_path, out=os.path.join(work, "twin-%s.png" % p.generator), width=tw, height=th,
                              background="#ffffff"))
    dc_render.render(twin_jobs, workers=a.workers)
    for p in packs:
        with Image.open(os.path.join(work, "twin-%s.png" % p.generator)) as im:
            twin_items.append((im.convert("RGB"), label_text("adobe %s" % p.generator)))
        d = manifest["packs"][p.pid]["nearest"]["adobe"]
        twin_items.append((sheet_imgs_all[p.pid][0], label_text("%s new %d bits" % (p.pid, d[0]))))
    sheets.sheet(twin_items, tmp, cols=4, thumb=360, pad=30, title="adobe file and new paper", backdrop=(246, 244, 240))
    with Image.open(tmp) as im:
        save_preview(im, os.path.join(out, "checks", "twins.jpg"))

    # the store kit
    app = os.path.join(out, "application")
    lg = kit.logo()
    lg.save(os.path.join(app, "logo.jpg"), format="JPEG", quality=95, subsampling=0, icc_profile=tiles.srgb_icc())
    papers = []
    for p in packs[:6]:
        im = sheet_imgs_all[p.pid][0]
        papers.append(im.crop((100, 100, 500, 500)))
    kit.banner(papers, lg).save(os.path.join(app, "banner.jpg"), format="JPEG", quality=95, subsampling=0,
                                icc_profile=tiles.srgb_icc())
    with open(os.path.join(app, "application.md"), "w", encoding="utf-8") as fh:
        fh.write(kit.application_md(a.store_name, len(packs), 6))
    with open(os.path.join(app, "ownership-line.txt"), "w", encoding="utf-8") as fh:
        fh.write(kit.ownership_line())
    with open(os.path.join(app, "ai-question-email.txt"), "w", encoding="utf-8") as fh:
        fh.write(kit.ai_question_email())
    with open(os.path.join(out, "owner-steps-he.md"), "w", encoding="utf-8") as fh:
        big = max(packs, key=lambda q: manifest["packs"][q.pid]["zip_bytes"])
        fh.write(kit.owner_steps_he(a.store_name, schedule, {p.name: zips[p.pid] for p in packs},
                                    (big.name, manifest["packs"][big.pid]["zip_bytes"] / 1e6)))
    with open(os.path.join(out, "seed.txt"), "w", encoding="utf-8") as fh:
        fh.write(a.seed + "\n")
    manifest["schedule"] = schedule
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=1, ensure_ascii=False)
    with open(os.path.join(out, "build-log.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(log_lines) + "\n")
    if not a.keep_work:
        shutil.rmtree(work, ignore_errors=True)
    log("done: %d packs in %s" % (len(packs), out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
