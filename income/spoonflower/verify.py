#!/usr/bin/env python3
"""Check a finished Spoonflower output folder against the acceptance checks.

    python3 verify.py --out OUT [--adobe-manifest M] [--skip-determinism] [--workers 3]

Writes OUT/verify-report.txt with one line per check (PASS, FAIL, or INFO for what needs an
eye) and exits with status 1 if any line fails. The Adobe manifest comes from --adobe-manifest
or SPOONFLOWER_ADOBE_MANIFEST; the seed is read from OUT/seed.txt."""

import argparse
import filecmp
import json
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import sfpatterns  # noqa: E402
from sfpatterns import collections as K  # noqa: E402
import zipfile  # noqa: E402

from sfpatterns import colourways, handoff, listings, plan, recolour, tiles  # noqa: E402

# imported now, before design-catalog (which has its own build.py) goes on sys.path
import build as sfbuild  # noqa: E402

MAX_BYTES = 40 * 1000 * 1000


class Report:
    def __init__(self):
        self.lines = []

    def add(self, cid, ok, text):
        status = "INFO" if ok is None else ("PASS" if ok else "FAIL")
        self.lines.append("%s %s %s" % (status, cid, text))
        print(self.lines[-1], flush=True)

    @property
    def failed(self):
        return any(line.startswith("FAIL") for line in self.lines)


def short(items, n=6):
    items = list(items)
    return ", ".join(items[:n]) + (" ... (%d)" % len(items) if len(items) > n else "")


def load(out):
    with open(os.path.join(out, "listings.json"), encoding="utf-8") as fh:
        rows = json.load(fh)
    with open(os.path.join(out, "listings.csv"), encoding="utf-8") as fh:
        csv_rows = listings.read_csv(fh.read())
    with open(os.path.join(out, "manifest.json"), encoding="utf-8") as fh:
        manifest = json.load(fh)
    with open(os.path.join(out, "upload-plan.csv"), encoding="utf-8") as fh:
        plan_rows = plan.read_plan(fh.read())
    return rows, csv_rows, manifest, plan_rows


def check_structure(rep, rows):
    app = [r for r in rows if r["application"] == "yes"]
    gens = sorted(r["generator"] for r in app)
    ok = (
        len(app) == 5
        and gens == sorted(K.APPLICATION_FIDS)
        and len({r["cid"] for r in app}) == 5
        and len({g[:2] for g in gens}) == 4
        and len({g for g in gens if g.startswith("PG")}) == 2
    )
    rep.add(
        "F1",
        ok,
        "application set: %d designs, generators %s, %d collections"
        % (len(app), " ".join(gens), len({r["cid"] for r in app})),
    )
    cids = sorted({r["cid"] for r in rows})
    bad = []
    for cid in cids:
        mine = [r for r in rows if r["cid"] == cid]
        if len({(r["generator"], r["attempt"]) for r in mine}) != 1:
            bad.append(cid + " mixed geometry")
        if not 2 <= len(mine) <= 3:
            bad.append("%s has %d colourways" % (cid, len(mine)))
    ok = 20 <= len(rows) <= 30 and 6 <= len(cids) <= 8 and len(rows) == 24 and len(cids) == 8 and not bad
    rep.add(
        "F2",
        ok,
        "%d designs in %d collections, colourways share geometry" % (len(rows), len(cids))
        + (": " + short(bad) if bad else ""),
    )


def check_png(rep, out, rows):
    bad, biggest = [], 0
    for r in rows:
        p = os.path.join(out, "tiles", r["file"])
        size = os.path.getsize(p)
        biggest = max(biggest, size)
        with Image.open(p) as im:
            icc = im.info.get("icc_profile")
            dpi = tuple(round(v) for v in im.info.get("dpi", (0, 0)))
            if (
                im.mode != "RGB"
                or not icc
                or "sRGB" not in tiles.icc_description(icc)
                or dpi != (150, 150)
                or size >= MAX_BYTES
            ):
                bad.append(r["file"])
    rep.add(
        "F3",
        not bad,
        "%d PNG files 8-bit RGB, sRGB profile, 150 DPI, largest %.1f MB (limit 40 MB)"
        % (len(rows), biggest / 1e6)
        + (": " + short(bad) if bad else ""),
    )
    bad = []
    for r in rows:
        col = K.by_cid(r["cid"])
        with Image.open(os.path.join(out, "tiles", r["file"])) as im:
            size = im.size
        if size != col.size or (int(r["width_px"]), int(r["height_px"])) != size or K.ROLL_PX % size[0]:
            bad.append(r["file"])
    rep.add(
        "F4",
        not bad,
        "tile sizes 1800 x 1800 (CF 1800 x 1200), each divides the 3600 px roll"
        + (": " + short(bad) if bad else ""),
    )


def check_seams(rep, out, rows):
    bad, worst = [], 0.0
    for r in rows:
        stem = r["file"][:-4]
        rgb = tiles.load_rgb(os.path.join(out, "tiles", r["file"]))
        stats = tiles.seam_stats(rgb)
        worst = max(worst, max(e / p for e, p in stats.values() if p))
        if not tiles.seam_ok(rgb):
            bad.append(r["file"] + " seam")
        tile = Image.fromarray(rgb)
        for n, f in ((2, 2), (3, 3)):
            p = os.path.join(out, "previews", "%s-%dx%d.png" % (stem, n, n))
            if not os.path.exists(p):
                bad.append(os.path.basename(p) + " missing")
                continue
            if not np.array_equal(tiles.load_rgb(p), np.array(tiles.repeat_preview(tile, n, f))):
                bad.append(os.path.basename(p) + " is not the tile repeated")
    rep.add(
        "F5",
        not bad,
        "every tile repeats without a seam (worst edge / 95th-percentile interior step = %.2f, limit 1.00); 2x2 and 3x3 previews are exact repeats"
        % worst
        + (": " + short(bad) if bad else ""),
    )


def render_checks(rep, out, rows, adobe_bits, tmp, workers):
    from designcat import maskhash

    jobs = []
    for r in rows:
        stem = r["file"][:-4]
        svg = os.path.join(out, "svg", stem + ".svg")
        col = K.by_cid(r["cid"])
        jobs.append(
            dict(
                svg=svg,
                out=os.path.join(tmp, stem + "-clear.png"),
                width=col.size[0],
                height=col.size[1],
                background="transparent",
            )
        )
        jobs.append(tiles.hash_job(svg, os.path.join(tmp, stem + "-hash.png")))
    tiles.render(jobs, workers=workers)
    bad, worst = [], 0
    for r in rows:
        stem = r["file"][:-4]
        with Image.open(os.path.join(tmp, stem + "-clear.png")) as im:
            rgba = np.array(im.convert("RGBA"))
        if (rgba[:, :, 3] != 255).any():
            bad.append(r["file"] + " transparent pixels")
        diff = int(
            np.abs(
                rgba[:, :, :3].astype(int) - tiles.load_rgb(os.path.join(out, "tiles", r["file"])).astype(int)
            ).max()
        )
        worst = max(worst, diff)
        if diff > 2:
            bad.append("%s differs from its SVG by %d" % (r["file"], diff))
    rep.add(
        "F6",
        not bad,
        "every SVG paints an opaque ground (no transparent pixel) and the PNG matches its render (largest channel difference %d, limit 2, all pixels)"
        % worst
        + (": " + short(bad) if bad else ""),
    )

    need = maskhash.min_bits()
    bits, bad = {}, []
    for r in rows:
        stem = r["file"][:-4]
        bits[r["file"]] = tiles.hash_bits(os.path.join(tmp, stem + "-hash.png"))
        if maskhash.to_hex(bits[r["file"]]) != r["mask_hash"]:
            bad.append(r["file"] + " mask hash differs from the listing")
    near = (10**9, None, None)
    for f, b in bits.items():
        for fid, ab in adobe_bits.items():
            d = maskhash.distance(b, ab, shifts=True)
            if d < near[0]:
                near = (d, f, fid)
            if d < need:
                bad.append("%s ~ %s = %d" % (f, fid, d))
    rep.add(
        "F7",
        not bad,
        "mask-hash distance to all %d Adobe files >= %d bits; closest %s ~ %s at %d"
        % (len(adobe_bits), need, near[1], near[2], near[0])
        + (": " + short(bad) if bad else ""),
    )
    bad, near = [], (10**9, None, None)
    cid = {r["file"]: r["cid"] for r in rows}
    files = sorted(bits)
    for i, a in enumerate(files):
        for b in files[i + 1 :]:
            if cid[a] == cid[b]:
                continue
            d = maskhash.distance(bits[a], bits[b], shifts=True)
            if d < near[0]:
                near = (d, a, b)
            if d < need:
                bad.append("%s ~ %s = %d" % (a, b, d))
    rep.add(
        "F8",
        not bad,
        "mask-hash distance between collections >= %d bits; closest %s ~ %s at %d"
        % (need, near[1], near[2], near[0])
        + (": " + short(bad) if bad else ""),
    )


def check_bytes(rep, out, rows, adobe):
    seen, bad = {}, []
    for r in rows:
        stem = r["file"][:-4]
        for p in (os.path.join(out, "tiles", r["file"]), os.path.join(out, "svg", stem + ".svg")):
            h = tiles.sha256(p)
            if h in adobe["sha256"]:
                bad.append(os.path.basename(p) + " equals an Adobe file")
            if h in seen:
                bad.append(os.path.basename(p) + " equals " + seen[h])
            seen[h] = os.path.basename(p)
        if tiles.sha256(os.path.join(out, "tiles", r["file"])) != r["sha256"]:
            bad.append(r["file"] + " sha256 differs from the listing")
    rep.add(
        "F9",
        not bad,
        "%d PNG and SVG files: every sha256 unique and none equals an Adobe file" % len(seen)
        + (": " + short(bad) if bad else ""),
    )


def check_colours(rep, out, rows, manifest, adobe, forbidden):
    bad, notes = [], []
    for r in rows:
        stem = r["file"][:-4]
        with open(os.path.join(out, "svg", stem + ".svg"), encoding="utf-8") as fh:
            used = sorted(recolour.colours_in(fh.read()))
        cmap = manifest["designs"][r["file"]]["colour_map"]
        if len(set(cmap.values())) != len(cmap):
            bad.append(r["file"] + " colour map not one to one")
        cover = tiles.coverage(tiles.load_rgb(os.path.join(out, "tiles", r["file"])), used)
        ground = tiles.most_common(cover)
        tg = sfbuild.twin_ground(adobe, r["generator"])
        p = colourways.colour_problems(r["family"], used, ground, tg, forbidden)
        if p:
            bad.append("%s: %s" % (r["file"], "; ".join(p)))
        notes.append(colourways.delta_e(ground, tg))
    rep.add(
        "F10",
        not bad,
        "colours in family, maps one to one, no design-catalog colour reused, ground differs from the Adobe twin's (smallest dE %.1f, limit %.0f), colours pairwise dE >= %.0f, ground-to-ink contrast >= %.1f"
        % (min(notes), colourways.MIN_GROUND_DELTA_E, colourways.MIN_PAIR_DELTA_E, colourways.MIN_CONTRAST)
        + (": " + short(bad, 3) if bad else ""),
    )


def check_determinism(rep, out, seed, adobe_manifest, workers):
    tmp = tempfile.mkdtemp(prefix="sf-verify-rebuild-")
    try:
        env = dict(os.environ, SPOONFLOWER_SEED=seed, SPOONFLOWER_ADOBE_MANIFEST=adobe_manifest)
        res = subprocess.run(
            [sys.executable, os.path.join(HERE, "build.py"), "--out", tmp, "--workers", str(workers)],
            env=env,
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            rep.add(
                "F11",
                False,
                "rebuild failed: " + res.stderr.strip().splitlines()[-1]
                if res.stderr.strip()
                else "rebuild failed",
            )
            return
        diff, n = [], 0
        for dp, _, fn in os.walk(tmp):
            for f in fn:
                a = os.path.join(dp, f)
                rel = os.path.relpath(a, tmp)
                n += 1
                b = os.path.join(out, rel)
                if not os.path.exists(b) or not filecmp.cmp(a, b, shallow=False):
                    diff.append(rel)
        rep.add(
            "F11",
            not diff,
            "a rebuild with the same seed gives identical bytes in all %d files (SVG, PNG, CSV, JSON, text)"
            % n
            + (": " + short(diff) if diff else ""),
        )
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def check_listings(rep, out, rows, csv_rows, private):
    bad = []
    if len(rows) != len(csv_rows):
        bad.append("csv and json row counts differ")
    for a, b in zip(rows, csv_rows):
        for c in listings.CSV_COLUMNS:
            if str(a[c] if c != "tags" else listings.join_tags(a[c])) != str(
                b[c] if c != "tags" else listings.join_tags(b[c])
            ):
                bad.append("%s column %s differs" % (a["file"], c))
        if a["repeat_type"] != "Basic" or not a["scale"].startswith("100 %"):
            bad.append(a["file"] + " repeat or scale")
    files = {r["file"] for r in rows}
    on_disk = set(os.listdir(os.path.join(out, "tiles")))
    if files != on_disk:
        bad.append("tiles/ and the listings differ: " + short(sorted(files ^ on_disk)))
    for f in files:
        if not K.FILE_RE.match(f):
            bad.append(f + " bad name")
    rep.add(
        "L1",
        not bad,
        "listings.csv and listings.json hold the same %d rows; every file is in tiles/ and nothing else is"
        % len(rows)
        + (": " + short(bad) if bad else ""),
    )
    titles = [r["title"] for r in rows]
    bad = [t for t in titles if listings.title_problems(t)]
    if len(set(titles)) != len(titles):
        bad.append("titles repeat")
    rep.add(
        "L2",
        not bad,
        "titles at most 75 characters (longest %d), allowed characters only, unique"
        % max(len(t) for t in titles)
        + (": " + short(bad) if bad else ""),
    )
    bad = [
        "%s: %s" % (r["file"], "; ".join(listings.tag_problems(r["tags"])))
        for r in rows
        if listings.tag_problems(r["tags"])
    ]
    rep.add(
        "L3",
        not bad,
        "1-13 tags per design (%d-%d), each 1-20 lowercase letters, digits, spaces or hyphens, no repeats, no product names"
        % (min(len(r["tags"]) for r in rows), max(len(r["tags"]) for r in rows))
        + (": " + short(bad) if bad else ""),
    )
    bad = [r["file"] for r in rows if listings.description_problems(r["description"])]
    rep.add(
        "L4",
        not bad,
        "descriptions at most 150 characters (longest %d) and end with the honest line"
        % max(len(r["description"]) for r in rows)
        + (": " + short(bad) if bad else ""),
    )
    bad = []
    for r in rows:
        p = listings.banned_problems([r["title"], r["description"]] + r["tags"], private)
        if p:
            bad.append("%s: %s" % (r["file"], "; ".join(p)))
    rep.add(
        "L5",
        not bad,
        "no banned word in any title, tag or description (%d private words checked)" % len(private)
        + (": " + short(bad) if bad else ""),
    )
    bad = []
    for r in rows:
        stem = r["file"][:-4]
        with open(os.path.join(out, "svg", stem + ".svg"), encoding="utf-8") as fh:
            used = sorted(recolour.colours_in(fh.read()))
        cover = tiles.coverage(tiles.load_rgb(os.path.join(out, "tiles", r["file"])), used)
        p = listings.colour_word_problems(r["family"], cover, r["title"], r["tags"])
        if p:
            bad.append("%s: %s" % (r["file"], "; ".join(p)))
    rep.add(
        "L6",
        not bad,
        "every colour word in titles and tags names a colour on at least 5 % of that print"
        + (": " + short(bad, 3) if bad else ""),
    )


def check_plan(rep, rows, plan_rows):
    app = [r["file"] for r in rows if r["application"] == "yes"]
    p = plan.plan_problems(plan_rows, [r["file"] for r in rows], app)
    weeks = {}
    for w, _, a, files in plan_rows:
        if a != plan.UPLOAD_APPLICATION:
            weeks[w] = weeks.get(w, 0) + len(files)
    rep.add(
        "U1",
        not p,
        "upload plan: batch 0 = the 5 application files, uploads of at most 10, at most 45 set for sale a week (%s), every design uploaded once and set for sale once"
        % (", ".join("week %d: %d" % kv for kv in sorted(weeks.items())))
        + (": " + short(p) if p else ""),
    )


def check_handoff(rep, out, rows, plan_rows):
    """The owner's hand-off: paste cards match the listings in upload order; the zips of
    plan.zip_parts, each under the Drive connector's limit, holding exactly their tiles (same
    bytes), their 3 x 3 previews and the text files; the hand-off page names every file."""
    bad = []
    with open(os.path.join(out, "paste-cards.md"), encoding="utf-8") as fh:
        if fh.read() != handoff.paste_cards_md(rows, plan_rows):
            bad.append("paste-cards.md differs from the listings")
    sizes = []
    for name, _, files in plan.zip_parts(plan_rows):
        p = os.path.join(out, "handoff", name)
        if not os.path.exists(p):
            bad.append(name + " missing")
            continue
        sizes.append(os.path.getsize(p))
        if sizes[-1] > handoff.PART_MAX:
            bad.append("%s over %d bytes" % (name, handoff.PART_MAX))
        want = sorted(
            ["tiles/" + f for f in files]
            + ["previews/%s-3x3.png" % f[:-4] for f in files]
            + list(handoff.DOCS)
        )
        with zipfile.ZipFile(p) as zf:
            if sorted(zf.namelist()) != want:
                bad.append(name + " holds the wrong files")
                continue
            for arc in want:
                with open(os.path.join(out, arc), "rb") as fh:
                    if zf.read(arc) != fh.read():
                        bad.append("%s: %s differs from %s" % (name, arc, arc))
    with open(os.path.join(out, "handoff", "index.html"), encoding="utf-8") as fh:
        page = fh.read()
    missing = [r["file"] for r in rows if r["file"] not in page]
    if missing:
        bad.append("hand-off page lacks " + short(missing))
    rep.add(
        "U2",
        not bad,
        "hand-off: paste-cards.md in upload order, %d zips (%s MB, limit %.0f) each holding its tiles (at most %d), previews and text files, page names all %d files"
        % (
            len(sizes),
            "/".join("%.1f" % (b / 1e6) for b in sizes),
            handoff.PART_MAX / 1e6,
            plan.PER_ZIP,
            len(rows),
        )
        + (": " + short(bad) if bad else ""),
    )


def check_hygiene(rep, out, seed, adobe_seed, private):
    bad = sfpatterns.scan_code_folder(sfpatterns.HERE, [seed] + list(private))
    if sfpatterns.inside(out, sfpatterns.REPO_ROOT):
        bad.append("the output folder is inside the repository")
    rep.add(
        "H1",
        not bad,
        "code folder holds no output file, local path, e-mail address, seed or private word; output lies outside the repository"
        + (": " + short(bad) if bad else ""),
    )
    ok = bool(seed) and (adobe_seed is None or str(adobe_seed) != seed) and not any("seed" in b for b in bad)
    rep.add(
        "F12",
        ok,
        "seed.txt present, differs from the Adobe build's seed, and appears in no file of the code folder",
    )
    res = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
        cwd=sfpatterns.HERE,
        capture_output=True,
        text=True,
    )
    last = [line for line in res.stderr.strip().splitlines() if line.startswith("Ran ")]
    rep.add(
        "H2",
        res.returncode == 0,
        "unit tests: %s, %s" % (last[-1] if last else "?", "OK" if res.returncode == 0 else "FAILED"),
    )
    try:
        res = subprocess.run(
            ["git", "status", "--porcelain", "income/design-catalog"],
            cwd=sfpatterns.REPO_ROOT,
            capture_output=True,
            text=True,
        )
        changed = [line for line in res.stdout.splitlines() if line.strip()]
        rep.add(
            "H3",
            res.returncode == 0 and not changed,
            "git status --porcelain income/design-catalog is empty"
            + (": " + short(changed) if changed else ""),
        )
    except FileNotFoundError:
        rep.add("H3", False, "git not available")


def check_twins(rep, out, rows, adobe):
    bad = []
    for r in rows:
        with open(os.path.join(out, "svg", r["file"][:-4] + ".svg"), encoding="utf-8") as fh:
            used = recolour.colours_in(fh.read())
        shared = used & set(adobe["files"][r["generator"]]["colours"])
        if shared:
            bad.append("%s shares %s" % (r["file"], ", ".join(sorted(shared))))
    rep.add(
        "T1",
        not bad,
        "no colourway uses a colour of its Adobe twin (measured); look at sheets/c*-twin.png by eye"
        + (": " + short(bad) if bad else ""),
    )
    rep.add(
        "T1",
        None,
        "mask-hash cannot see a re-seeded twin (same construction, new phase and colours), so F7 proves 'not a copy of the file', not 'a different construction'; no listing claims the pattern is sold only on Spoonflower",
    )


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--adobe-manifest", default=os.environ.get("SPOONFLOWER_ADOBE_MANIFEST"))
    ap.add_argument("--design-catalog", default=None)
    ap.add_argument("--skip-determinism", action="store_true")
    ap.add_argument("--workers", type=int, default=3)
    args = ap.parse_args(argv)
    if not args.adobe_manifest:
        sys.exit("no Adobe manifest: pass --adobe-manifest or set SPOONFLOWER_ADOBE_MANIFEST")
    out = os.path.abspath(args.out)
    sfpatterns.use_design_catalog(args.design_catalog)
    from designcat import palettes

    with open(os.path.join(out, "seed.txt"), encoding="utf-8") as fh:
        seed = fh.read().strip()
    adobe = sfbuild.load_adobe(args.adobe_manifest)
    private = listings.private_words()
    rows, csv_rows, manifest, plan_rows = load(out)
    rep = Report()
    check_structure(rep, rows)
    check_png(rep, out, rows)
    check_seams(rep, out, rows)
    tmp = tempfile.mkdtemp(prefix="sf-verify-")
    try:
        render_checks(rep, out, rows, adobe["bits"], tmp, args.workers)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    check_bytes(rep, out, rows, adobe)
    check_colours(rep, out, rows, manifest, adobe, colourways.catalog_colours(palettes))
    if args.skip_determinism:
        rep.add("F11", None, "determinism check skipped (--skip-determinism)")
    else:
        check_determinism(rep, out, seed, os.path.abspath(args.adobe_manifest), args.workers)
    check_listings(rep, out, rows, csv_rows, private)
    check_plan(rep, rows, plan_rows)
    check_handoff(rep, out, rows, plan_rows)
    check_hygiene(rep, out, seed, adobe["seed"], private)
    check_twins(rep, out, rows, adobe)
    with open(os.path.join(out, "verify-report.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(rep.lines) + "\n")
    sys.exit(1 if rep.failed else 0)


if __name__ == "__main__":
    main()
