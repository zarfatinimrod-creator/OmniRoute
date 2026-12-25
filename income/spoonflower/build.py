#!/usr/bin/env python3
"""Build the Spoonflower designs from the design-catalog generators.

    python3 build.py --out OUT [--seed S] [--adobe-manifest M] [--workers 3]

The seed comes from --seed or the environment variable SPOONFLOWER_SEED; the design-catalog
manifest of the Adobe Stock build from --adobe-manifest or SPOONFLOWER_ADOBE_MANIFEST. Neither
is ever stored in this folder. OUT must lie outside the repository. The same seed and manifest
give the same bytes in every file."""

import argparse
import json
import os
import random
import shutil
import sys
import tempfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import sfpatterns  # noqa: E402
from sfpatterns import collections as K  # noqa: E402
from sfpatterns import colourways, generators, handoff, listings, plan, recolour, tiles  # noqa: E402

ATTEMPTS = 20
OWNED_DIRS = ("tiles", "svg", "previews", "sheets", "handoff")


def write_text(path, text):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def parse(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", default=os.environ.get("SPOONFLOWER_SEED"))
    ap.add_argument("--adobe-manifest", default=os.environ.get("SPOONFLOWER_ADOBE_MANIFEST"))
    ap.add_argument(
        "--design-catalog", default=None, help="path to design-catalog (default: ../design-catalog)"
    )
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument(
        "--handoff-url",
        default=os.environ.get("SPOONFLOWER_HANDOFF_URL"),
        help="where the owner downloads the zips (env SPOONFLOWER_HANDOFF_URL); written only to OUT",
    )
    ap.add_argument(
        "--kit-url",
        default=os.environ.get("SPOONFLOWER_KIT_URL"),
        help="the hand-off page with copy buttons (env SPOONFLOWER_KIT_URL); written only to OUT",
    )
    args = ap.parse_args(argv)
    if not args.seed:
        sys.exit("no seed: pass --seed or set SPOONFLOWER_SEED")
    if not args.adobe_manifest:
        sys.exit("no Adobe manifest: pass --adobe-manifest or set SPOONFLOWER_ADOBE_MANIFEST")
    return args


def load_adobe(path):
    """The design-catalog manifest: its seed, file hashes and mask hashes."""
    from designcat import maskhash

    path = os.path.abspath(path)
    with open(path, encoding="utf-8") as fh:
        m = json.load(fh)
    files = m["files"]
    return {
        "seed": m.get("seed"),
        "dir": os.path.dirname(path),
        "files": files,
        "bits": {
            fid: maskhash.from_hex(e["mask_hash"]) for fid, e in sorted(files.items()) if e.get("mask_hash")
        },
        "sha256": {e["sha256"] for e in files.values() if e.get("sha256")},
        "manifest_sha256": tiles.sha256(path),
    }


def twin_preview(adobe, fid):
    """The Adobe preview PNG of the file drawn by the same generator."""
    stem = os.path.splitext(os.path.basename(adobe["files"][fid]["file"]))[0]
    return os.path.join(adobe["dir"], "adobe-stock", "previews", stem + ".png")


def twin_ground(adobe, fid):
    entry = adobe["files"][fid]
    cover = tiles.coverage(tiles.load_rgb(twin_preview(adobe, fid)), sorted(entry["colours"]))
    return tiles.most_common(cover)


def nearest(bits, others, shifts=True):
    """(name, distance) of the closest hash in others ({name: bits})."""
    from designcat import maskhash

    best = (None, 10**9)
    for name, b in others.items():
        d = maskhash.distance(bits, b, shifts=shifts)
        if d < best[1]:
            best = (name, d)
    return best


def pick_colourway(fam, mood, src_cover, ground_src, palette, twin_ground_hex, forbidden):
    """The first (invert, shift) variant for this mood that passes the colour checks (F10).
    Coverage does not depend on the colours (a recolour is one to one), so the source render's
    coverage decides the ground of every variant without rendering each one."""
    order = colourways.by_luminance(set(palette.values()))
    ground_is_light = order.index(ground_src) >= len(order) / 2
    preferred = colourways.candidates(mood, ground_is_light)[:3]
    tried = []
    for inv, shift in colourways.candidates(mood, ground_is_light):
        try:
            cmap = colourways.shift_ground(colourways.colour_map(palette, fam, inv), fam, ground_src, shift)
        except ValueError as err:
            tried.append("invert=%s shift=%d: %s" % (inv, shift, err))
            continue
        used = sorted({cmap[h] for h in src_cover})
        problems = colourways.colour_problems(fam, used, cmap[ground_src], twin_ground_hex, forbidden)
        if not problems:
            return dict(
                family=fam,
                mood=mood,
                invert=inv,
                shift=shift,
                colour_map=cmap,
                ground=cmap[ground_src],
                used=used,
                mood_met=(inv, shift) in preferred,
                passed_over=tried,
            )
        tried.append("invert=%s shift=%d: %s" % (inv, shift, "; ".join(problems)))
    return None


def choose(col, seed, adobe, accepted, ctx, tmp, workers):
    """The first attempt whose geometry gives three colourways that pass the colour, seam and
    distance checks. Returns (attempt, [design dicts], [reasons for rejected attempts], the
    generator's notes)."""
    from designcat import maskhash

    spec = ctx["registry"].REGISTRY[col.fid]
    palette = ctx["palettes"][col.set]
    tg = twin_ground(adobe, col.fid)
    w, h = col.size
    need = maskhash.min_bits()
    others = {d["file"]: d["bits"] for d in accepted if d["cid"] != col.cid}
    rejected = []
    draw = generators.VARIANTS[col.variant] if col.variant else spec.fn
    for attempt in range(ATTEMPTS):
        rng = random.Random("sf:%s:%s:%d" % (seed, col.cid, attempt))
        art = draw(rng)
        if art.notes.get("touching"):  # fern_fronds_apart: no two fronds may touch
            rejected.append("attempt %d: %d touching motif pairs" % (attempt, art.notes["touching"]))
            continue
        src = art.doc.to_string()
        if col.close_joins:
            src = recolour.close_joins(src)
        key = "%s-a%02d" % (col.cid, attempt)
        src_path = os.path.join(tmp, key + "-src.svg")
        write_text(src_path, src)
        src_png = os.path.join(tmp, key + "-src.png")
        tiles.render(
            [dict(svg=src_path, out=src_png, width=w, height=h, background=recolour.background_colour(src))],
            workers=1,
        )
        src_cover = tiles.coverage(tiles.load_rgb(src_png), sorted(recolour.colours_in(src)))
        ground_src = tiles.most_common(src_cover)
        picked, jobs = [], []
        for fam, mood in zip(col.families, col.moods):
            c = pick_colourway(fam, mood, src_cover, ground_src, palette, tg, ctx["forbidden"])
            if c is None:
                raise SystemExit("%s %s: no colour variant passes the colour checks" % (col.cid, fam))
            c["svg"] = recolour.recolour(src, c["colour_map"])
            ck = "%s-%s" % (key, colourways.slug(fam))
            c["svg_path"] = os.path.join(tmp, ck + ".svg")
            write_text(c["svg_path"], c["svg"])
            c["capture"] = os.path.join(tmp, ck + "-tile.png")
            c["hash_png"] = os.path.join(tmp, ck + "-hash.png")
            jobs.append(dict(svg=c["svg_path"], out=c["capture"], width=w, height=h, background=c["ground"]))
            jobs.append(tiles.hash_job(c["svg_path"], c["hash_png"]))
            picked.append(c)
        tiles.render(jobs, workers=workers)
        why = []
        for c in picked:
            rgb = tiles.load_rgb(c["capture"])
            c["cover"] = tiles.coverage(rgb, c["used"])
            c["seam"] = tiles.seam_stats(rgb)
            if not tiles.seam_ok(rgb):
                why.append("%s seam %s" % (c["family"], c["seam"]))
            if tiles.most_common(c["cover"]) != c["ground"]:
                why.append("%s ground differs from the source render" % c["family"])
            c["bits"] = tiles.hash_bits(c["hash_png"])
            name, d = nearest(c["bits"], adobe["bits"])
            c["nearest_adobe"] = {"id": name, "bits": d}
            if d < need:
                why.append("%s ~ Adobe %s = %d bits" % (c["family"], name, d))
            if others:
                name, d = nearest(c["bits"], others)
                if d < need:
                    why.append("%s ~ %s = %d bits" % (c["family"], name, d))
        if why:
            rejected.append("attempt %d: %s" % (attempt, "; ".join(why)))
            continue
        for c in picked:
            c.update(cid=col.cid, file=col.filename(c["family"]), stem=col.stem(c["family"]), attempt=attempt)
        return attempt, picked, rejected, dict(art.notes)
    raise SystemExit("%s: no attempt out of %d passed:\n%s" % (col.cid, ATTEMPTS, "\n".join(rejected)))


def fit_thumb(labels, sheets_mod, least=520):
    """A thumbnail box wide enough for the longest label drawn under it."""
    from designcat import glyphs

    return max(least, int(max(glyphs.text_width(t, sheets_mod.LABEL) for t in labels)) + 40)


def make_sheets(out, designs, adobe, sheets_mod):
    sheet_dir = os.path.join(out, "sheets")

    def tile(d):
        return Image.open(os.path.join(out, "tiles", d["file"])).convert("RGB")

    for col in K.COLLECTIONS:
        mine = [d for d in designs if d["cid"] == col.cid]
        own = [(tile(d), d["file"]) for d in mine]
        thumb = fit_thumb([n for _, n in own], sheets_mod)
        title = "%s %s %s" % (col.cid, col.motif.lower(), col.style.lower())
        sheets_mod.sheet(
            own, os.path.join(sheet_dir, "%s-sheet.png" % col.cid), cols=3, thumb=thumb, title=title
        )
        twin = Image.open(twin_preview(adobe, col.fid)).convert("RGB")
        stem = os.path.splitext(os.path.basename(adobe["files"][col.fid]["file"]))[0]
        items = []
        for im, name in own:
            items.append((im, name))
            items.append((twin, "adobe " + stem))
        sheets_mod.sheet(
            items,
            os.path.join(sheet_dir, "%s-twin.png" % col.cid),
            cols=2,
            thumb=thumb,
            title="%s beside the adobe file %s" % (col.cid, col.fid.lower()),
        )
    order = [c.filename(f) for c, f in K.application_designs()]
    app = [
        (tile(d), d["file"])
        for d in sorted((d for d in designs if d["application"]), key=lambda d: order.index(d["file"]))
    ]
    sheets_mod.sheet(
        app,
        os.path.join(sheet_dir, "application-sheet.png"),
        cols=5,
        thumb=fit_thumb([n for _, n in app], sheets_mod),
        title="artist application set",
    )
    # one sheet per colour family: the prints a buyer can pair (coordinates)
    for fam in colourways.FAMILIES:
        mine = [(tile(d), d["file"]) for d in designs if d["family"] == fam]
        if mine:
            sheets_mod.sheet(
                mine,
                os.path.join(sheet_dir, "family-%s.png" % colourways.slug(fam)),
                cols=min(4, len(mine)),
                thumb=fit_thumb([n for _, n in mine], sheets_mod),
                title="%s coordinates" % fam,
            )


def main(argv=None):
    args = parse(argv)
    out = os.path.abspath(args.out)
    if sfpatterns.inside(out, sfpatterns.REPO_ROOT):
        sys.exit("refusing to write inside the repository: choose an --out outside it")
    sfpatterns.use_design_catalog(args.design_catalog)
    from designcat import maskhash, palettes, registry, sheets  # noqa: F401

    registry.load_all()
    adobe = load_adobe(args.adobe_manifest)
    if adobe["seed"] is not None and str(adobe["seed"]) == str(args.seed):
        sys.exit("the seed must differ from the seed of the Adobe Stock build")
    ctx = {
        "registry": registry,
        "palettes": {"QG": palettes.QG, "PG": palettes.PG, "CF": palettes.CF, "SS": palettes.SS},
        "forbidden": colourways.catalog_colours(palettes),
    }
    os.makedirs(out, exist_ok=True)
    for sub in OWNED_DIRS:
        shutil.rmtree(os.path.join(out, sub), ignore_errors=True)
        os.makedirs(os.path.join(out, sub))

    tmp = tempfile.mkdtemp(prefix="sf-build-")
    try:
        designs, coll_meta = [], {}
        for col in K.COLLECTIONS:
            attempt, ds, rejected, notes = choose(col, args.seed, adobe, designs, ctx, tmp, args.workers)
            for d in ds:
                d["application"] = col.application and d["family"] == col.families[0]
            designs.extend(ds)
            coll_meta[col.cid] = {
                "generator": col.fid,
                "variant": col.variant or None,
                "notes": notes,
                "attempt": attempt,
                "rejected_attempts": rejected,
            }
            print("%s %s: attempt %d (%d rejected)" % (col.cid, col.fid, attempt, len(rejected)), flush=True)

        # files
        for d in designs:
            col = K.by_cid(d["cid"])
            write_text(os.path.join(out, "svg", d["stem"] + ".svg"), d["svg"])
            dst = os.path.join(out, "tiles", d["file"])
            tiles.finish_png(d["capture"], dst)
            with Image.open(dst) as im:
                tile = im.convert("RGB")
            tiles.save_preview(
                tiles.repeat_preview(tile, 2, 2), os.path.join(out, "previews", d["stem"] + "-2x2.png")
            )
            tiles.save_preview(
                tiles.repeat_preview(tile, 3, 3), os.path.join(out, "previews", d["stem"] + "-3x3.png")
            )
            rgb = tiles.load_rgb(dst)
            cover = tiles.coverage(rgb, d["used"])
            if tiles.most_common(cover) != d["ground"]:
                raise SystemExit(
                    "%s: the delivered file's ground differs from the checked render" % d["file"]
                )
            d["cover"] = cover
            d["sha256"] = tiles.sha256(dst)
            d["svg_sha256"] = tiles.sha256(os.path.join(out, "svg", d["stem"] + ".svg"))
            if d["sha256"] in adobe["sha256"] or d["svg_sha256"] in adobe["sha256"]:
                raise SystemExit("%s: same bytes as an Adobe file" % d["file"])
        for d in designs:
            others = {o["file"]: o["bits"] for o in designs if o["cid"] != d["cid"]}
            name, dist = nearest(d["bits"], others)
            d["nearest_other"] = {"file": name, "bits": dist}

        # listings
        app_files = [col.filename(fam) for col, fam in K.application_designs()]  # geometric first
        other_files = [d["file"] for d in designs if not d["application"]]
        rows_plan = plan.upload_plan(app_files, other_files)
        problems = plan.plan_problems(rows_plan, [d["file"] for d in designs], app_files)
        if problems:
            raise SystemExit("upload plan: " + "; ".join(problems))
        batch_of, week_of = {}, {}
        for week, batch, action, files in rows_plan:
            for f in files:
                if action != plan.SET_FOR_SALE:
                    batch_of[f] = batch
                if action != plan.UPLOAD_APPLICATION:
                    week_of[f] = week
        rows, bad_rows, extra = [], [], listings.private_words()
        for d in designs:
            col = K.by_cid(d["cid"])
            title = listings.make_title(col.motif, col.style, d["family"], d["cover"])
            row = {
                "file": d["file"],
                "cid": col.cid,
                "collection": col.motif,
                "family": d["family"],
                "application": "yes" if d["application"] else "no",
                "generator": col.fid,
                "width_px": col.size[0],
                "height_px": col.size[1],
                "repeat_in": col.repeat_in,
                "repeat_type": "Basic",
                "scale": "100 % (150 DPI)",
                "title": title,
                "tags": listings.make_tags(col.tags_for(d["family"]), d["family"], d["cover"], title),
                "description": listings.make_description(col.motif, col.repeat_in),
                "week": week_of[d["file"]],
                "batch": batch_of[d["file"]],
            }
            p = listings.row_problems(row, d["family"], d["cover"], extra)
            if p:
                bad_rows.append("%s: %s" % (d["file"], "; ".join(p)))
            rows.append(row)
        if bad_rows:
            raise SystemExit("listing problems:\n" + "\n".join(bad_rows))
        titles = [r["title"] for r in rows]
        if len(set(titles)) != len(titles):
            raise SystemExit("titles are not unique")
        write_text(os.path.join(out, "listings.csv"), listings.to_csv(rows))
        by_file = {d["file"]: d for d in designs}
        json_rows = []
        for r in rows:
            d = by_file[r["file"]]
            jr = dict(r)
            jr.update(
                sha256=d["sha256"],
                mask_hash=maskhash.to_hex(d["bits"]),
                nearest_adobe=d["nearest_adobe"],
                nearest_other=d["nearest_other"],
                attempt=d["attempt"],
                invert=d["invert"],
                shift=d["shift"],
                mood=d["mood"],
            )
            json_rows.append(jr)
        write_text(os.path.join(out, "listings.json"), json.dumps(json_rows, indent=1, sort_keys=True) + "\n")
        write_text(os.path.join(out, "upload-plan.csv"), plan.plan_csv(rows_plan))
        write_text(
            os.path.join(out, "owner-steps-he.md"),
            plan.owner_steps_he(rows_plan, args.handoff_url, args.kit_url),
        )
        write_text(os.path.join(out, "paste-cards.md"), handoff.paste_cards_md(rows, rows_plan))
        made = handoff.write_zips(out, rows_plan)
        write_text(
            os.path.join(out, "handoff", "index.html"),
            handoff.page_html(rows, rows_plan, made, args.handoff_url),
        )

        make_sheets(out, designs, adobe, sheets)

        manifest = {
            "seed_file": "seed.txt",
            "adobe_manifest_sha256": adobe["manifest_sha256"],
            "min_bits": maskhash.min_bits(),
            "collections": coll_meta,
            "designs": {
                d["file"]: {
                    "cid": d["cid"],
                    "family": d["family"],
                    "generator": K.by_cid(d["cid"]).fid,
                    "attempt": d["attempt"],
                    "invert": d["invert"],
                    "shift": d["shift"],
                    "mood": d["mood"],
                    "mood_met": d["mood_met"],
                    "passed_over": d["passed_over"],
                    "application": d["application"],
                    "svg": "svg/%s.svg" % d["stem"],
                    "sha256": d["sha256"],
                    "svg_sha256": d["svg_sha256"],
                    "mask_hash": maskhash.to_hex(d["bits"]),
                    "nearest_adobe": d["nearest_adobe"],
                    "nearest_other": d["nearest_other"],
                    "ground": d["ground"],
                    "coverage": {h: round(v, 5) for h, v in sorted(d["cover"].items())},
                    "colour_map": dict(sorted(d["colour_map"].items())),
                    "seam": {k: [round(a, 4), round(b, 4)] for k, (a, b) in sorted(d["seam"].items())},
                }
                for d in designs
            },
        }
        write_text(os.path.join(out, "manifest.json"), json.dumps(manifest, indent=1, sort_keys=True) + "\n")
        write_text(os.path.join(out, "seed.txt"), str(args.seed) + "\n")
        print("done: %d designs in %d collections" % (len(designs), len(K.COLLECTIONS)), flush=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
