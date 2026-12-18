#!/usr/bin/env python3
"""Build the design catalogue.

    python3 build.py --out OUT --seed SEED [--only stock|pod] [--batch 1|2|3]

OUT and SEED come from the command line only. The same seed gives byte-identical SVG, CSV
and JSON files and pixel-identical PNG files. Nothing is written inside this folder."""
import argparse
import csv
import hashlib
import io
import json
import os
import random
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from designcat import handover, listings, maskhash, metadata, registry, render, sheets  # noqa: E402
from designcat.registry import SET_NAMES, STOCK_SETS  # noqa: E402

HEADER = ["Filename", "Title", "Keywords", "Category", "Releases"]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def batch_order(specs):
    """Round robin over the sets (file 1 of every set, then file 2, ...), so each weekly
    batch of 20 mixes all six sets."""
    by_set = {s: [sp for sp in specs if sp.set == s] for s in STOCK_SETS}
    out = []
    for k in range(10):
        for s in STOCK_SETS:
            if k < len(by_set[s]):
                out.append(by_set[s][k])
    return out


def to_jsonable(obj):
    if isinstance(obj, dict):
        return {str(k): to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(v) for v in obj]
    if isinstance(obj, set):
        return sorted(to_jsonable(v) for v in obj)
    return obj


def write_text(path, text):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def csv_text(rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(HEADER)
    for r in rows:
        w.writerow(r)
    return buf.getvalue()


def generate(spec, seed):
    rng = random.Random("%s:%s" % (seed, spec.fid))
    art = spec.fn(rng)
    return art


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", required=True)
    ap.add_argument("--only", choices=("stock", "pod"))
    ap.add_argument("--batch", type=int, choices=(1, 2, 3))
    ap.add_argument("--svg-only", action="store_true", help="write SVG, CSV and JSON only (no rendering)")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--owner-notes", default=os.environ.get("DESIGNCAT_OWNER_NOTES"),
                    help="JSON file outside the repository with the owner's personal lines for handover-he.md (default: $DESIGNCAT_OWNER_NOTES)")
    args = ap.parse_args(argv)
    notes = handover.load_notes(args.owner_notes)

    out = os.path.abspath(args.out)
    if os.path.commonpath([out, HERE]) == HERE:
        sys.exit("refusing to write inside the code folder: choose an --out outside it")
    os.makedirs(out, exist_ok=True)
    stock_dir = os.path.join(out, "adobe-stock")
    prev_dir = os.path.join(stock_dir, "previews")
    tee_dir = os.path.join(out, "teepublic")
    src_dir = os.path.join(tee_dir, "src")
    sheet_dir = os.path.join(out, "contact-sheets")
    for d in (stock_dir, prev_dir, tee_dir, src_dir, sheet_dir):
        os.makedirs(d, exist_ok=True)

    registry.load_all()
    stock = registry.stock_specs()
    pod = registry.pod_specs()
    ordered = batch_order(stock)
    batches = [ordered[0:20], ordered[20:40], ordered[40:60]]
    do_stock = args.only in (None, "stock")
    do_pod = args.only in (None, "pod") and not args.batch
    chosen = batches[args.batch - 1] if args.batch else stock

    manifest = {"seed": args.seed, "files": {}}
    puzzles = {}
    arts = {}
    tmp = tempfile.mkdtemp(prefix="designcat-build-")
    try:
        # 1. vector files
        if do_stock:
            for spec in chosen:
                art = generate(spec, args.seed)
                arts[spec.fid] = art
                write_text(os.path.join(stock_dir, spec.filename), art.doc.to_string())
                print("svg", spec.filename, flush=True)
        if do_pod:
            for spec in pod:
                art = generate(spec, args.seed)
                arts[spec.fid] = art
                write_text(os.path.join(src_dir, spec.stem + ".svg"), art.doc.to_string())
                print("svg", spec.stem + ".svg", flush=True)

        for fid, art in arts.items():
            if art.puzzle:
                puzzles[fid] = to_jsonable(art.puzzle)

        # 2. CSV files
        if do_stock:
            rows = {}
            for spec in chosen:
                colours = arts[spec.fid].doc.colours
                kws = metadata.keywords_for(spec, colours)
                title = metadata.title_for(spec)
                problems = metadata.row_problems(spec.filename, title, kws, spec.category, spec.stock_type)
                if problems:
                    raise SystemExit("%s: %s" % (spec.fid, "; ".join(problems)))
                rows[spec.fid] = [spec.filename, title, ", ".join(kws), str(spec.category), ""]
            if args.batch:
                names = ["adobe-stock-batch%d.csv" % args.batch]
                groups = [chosen]
            else:
                names = ["adobe-stock-batch1.csv", "adobe-stock-batch2.csv", "adobe-stock-batch3.csv"]
                groups = batches
            for name, group in zip(names, groups):
                write_text(os.path.join(stock_dir, name), csv_text([rows[s.fid] for s in group]))
            if not args.batch:
                write_text(os.path.join(stock_dir, "adobe-stock-all.csv"), csv_text([rows[s.fid] for s in ordered]))

        if do_pod:
            names = {s.fid: s.filename for s in pod}
            for s in pod:
                p = listings.listing_problems(s.fid)
                if p:
                    raise SystemExit("%s listing: %s" % (s.fid, "; ".join(p)))
            strokes = {s.fid: arts[s.fid].doc.min_stroke for s in pod}
            write_text(os.path.join(tee_dir, "teepublic-listings.csv"), listings.to_csv(names, strokes))
            write_text(os.path.join(tee_dir, "teepublic-listings.md"), listings.to_markdown(names, strokes))

        # 3. renders: previews, tiles, mask-hash renders, print PNGs
        hashes = {}
        if not args.svg_only:
            jobs = []
            for fid, art in arts.items():
                spec = registry.REGISTRY[fid]
                if spec.set == "TP":
                    svg = os.path.join(src_dir, spec.stem + ".svg")
                    jobs.append(dict(svg=svg, out=os.path.join(tmp, fid + "-print.png"), width=spec.width, height=spec.height, background="transparent"))
                else:
                    svg = os.path.join(stock_dir, spec.filename)
                    w, h = render.exact_size(spec.width, spec.height, 1000)
                    jobs.append(dict(svg=svg, out=os.path.join(tmp, fid + "-preview.png"), width=w, height=h, background="#ffffff"))
                jobs.append(dict(svg=svg, out=os.path.join(tmp, fid + "-hash.png"), width=maskhash.SIZE, height=maskhash.SIZE, stretch=True, background="#ffffff"))
            print("rendering %d images" % len(jobs), flush=True)
            render.render(jobs, workers=args.workers)
            from PIL import Image
            import numpy as np

            for fid, art in arts.items():
                spec = registry.REGISTRY[fid]
                rgb = np.array(Image.open(os.path.join(tmp, fid + "-hash.png")).convert("RGB"))
                hashes[fid] = maskhash.to_hex(maskhash.mask_bits(rgb))
                if spec.set == "TP":
                    render.finish_print_png(os.path.join(tmp, fid + "-print.png"), os.path.join(tee_dir, spec.filename))
                else:
                    im = Image.open(os.path.join(tmp, fid + "-preview.png")).convert("RGB")
                    im.save(os.path.join(prev_dir, spec.stem + ".png"), optimize=False, compress_level=6)
                    if spec.tiled:
                        w, h = im.size
                        tile = Image.new("RGB", (2 * w, 2 * h))
                        for dx in (0, w):
                            for dy in (0, h):
                                tile.paste(im, (dx, dy))
                        tile.resize((w, h), Image.LANCZOS).save(os.path.join(prev_dir, spec.stem + "-tile2x2.png"), optimize=False, compress_level=6)

            # 4. contact sheets
            if do_stock and not args.batch:
                tiled_sets = registry.tiled_sets()
                for s in STOCK_SETS:
                    specs = [sp for sp in stock if sp.set == s]
                    items = [(Image.open(os.path.join(prev_dir, sp.stem + ".png")), sp.filename) for sp in specs]
                    title = "%s %s" % (s.lower(), SET_NAMES[s].lower())
                    bg = (232, 232, 232) if s == "GR" else (255, 255, 255)
                    sheets.sheet(items, os.path.join(sheet_dir, "%s-sheet.png" % s.lower()), title=title, backdrop=bg)
                    if s in tiled_sets:
                        items = [(Image.open(os.path.join(prev_dir, sp.stem + "-tile2x2.png")), sp.stem + " 2x2") for sp in specs if sp.tiled]
                        # a set with one tile (GR) gets a narrow sheet, still wide enough for its title
                        sheets.sheet(items, os.path.join(sheet_dir, "%s-tiled-sheet.png" % s.lower()), cols=max(2, min(5, len(items))), title=title + " tiled 2x2")
            if do_pod:
                items = []
                for sp in pod:
                    im = Image.open(os.path.join(tee_dir, sp.filename)).convert("RGBA")
                    im.thumbnail((700, 700), Image.LANCZOS)
                    items.append((im, sp.filename))
                sheets.sheet(items, os.path.join(sheet_dir, "teepublic-sheet.png"), title="teepublic designs", tile_bg=(244, 241, 234))

        # 5. manifest, puzzles, handover
        for fid, art in sorted(arts.items()):
            spec = registry.REGISTRY[fid]
            path = os.path.join(tee_dir, spec.filename) if spec.set == "TP" else os.path.join(stock_dir, spec.filename)
            if spec.set == "TP" and args.svg_only:
                path = os.path.join(src_dir, spec.stem + ".svg")
            entry = {
                "file": os.path.relpath(path, out).replace(os.sep, "/"),
                "sha256": sha256(path),
                "bytes": os.path.getsize(path),
                "generator": spec.generator,
                "set": spec.set,
                "kind": spec.kind,
                "stock_type": spec.stock_type,
                "width": spec.width,
                "height": spec.height,
                "category": spec.category,
                "colours": sorted(art.doc.colours),
                "min_stroke": art.doc.min_stroke,
                "mask_hash": hashes.get(fid),
            }
            if spec.set == "TP":
                entry["svg_source"] = "teepublic/src/%s.svg" % spec.stem
                entry["accent"] = art.notes.get("accent")
            manifest["files"][fid] = entry
        write_text(os.path.join(out, "manifest.json"), json.dumps(manifest, indent=1, sort_keys=True) + "\n")
        write_text(os.path.join(out, "puzzles.json"), json.dumps(puzzles, indent=1, sort_keys=True) + "\n")
        if do_stock and do_pod and not args.batch:
            text = handover.handover_text(
                [("adobe-stock-batch%d.csv" % (i + 1), b) for i, b in enumerate(batches)],
                pod,
                notes,
                {s.fid: arts[s.fid].doc.min_stroke for s in pod},
            )
            write_text(os.path.join(out, "handover-he.md"), text)
        print("done: %d files" % len(arts), flush=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
