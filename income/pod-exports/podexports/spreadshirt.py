"""Spreadshirt Marketplace: 10 of the catalogue's 20 t-shirt designs as print PNGs.

Spreadshirt's help page "Optimizing pixel graphics" (updated 2026-11-25, read 2026-12-06):
PNG, JPG, BMP or GIF, at most 10 MB, at least 1000 px on the shorter side and at most
4000 px on the longer side, no transparency gradients or semi-transparent areas, no
background. The catalogue art is 5000 x 5500, so it is drawn again at 3636 x 4000 (the same
shape, longest side 4000) from the same SVG the TeePublic files came from, and every alpha
value is snapped to 0 or 255 by the catalogue's own print finisher.

Starter accounts may publish 10 designs (help page "Publishing Limit"). The 10 below mix
five puzzle drawings with five botanical and geometric ones."""
import csv
import io
import json
import os
import shutil
import tempfile

from . import HONEST_LINE, generate

SIZE = (3636, 4000)
MAX_BYTES = 10 * 1000 * 1000
TITLE_MAX = 35  # Spreadshirt: "One to three words and under 35 characters are perfect"
DESCRIPTION_MAX = 200  # Spreadshirt: "You've got 200 characters"
# A garment colour is switched off when the drawing's line ink (its darkest ink) falls under
# LINE_CONTRAST against it (WCAG's ratio for small text: the lines are thin), or when any other
# ink covering at least FILL_SHARE of the drawing falls under FILL_CONTRAST (the shape would
# melt into the shirt; fills are outlined in the line ink, so a lower ratio is enough).
LINE_CONTRAST = 4.5
FILL_CONTRAST = 1.5
FILL_SHARE = 0.02

# fid: (title, short description, 10 tags; every tag names something the design shows)
DESIGNS = {
    "TP01": ("Pencil Sudoku Grid",
             "A solved sudoku grid in graphite lines with a pencil below. Each row, column and box holds the numbers 1 to 9.",
             ["sudoku", "puzzle", "number puzzle", "logic puzzle", "pencil", "grid", "numbers", "brain teaser", "line art", "minimalist"]),
    "TP02": ("Heart Shaped Maze",
             "A heart-shaped maze in bold graphite lines, with arrows at the entrance and exit and one path between them.",
             ["maze", "heart", "labyrinth", "puzzle", "love", "valentine", "path", "brain teaser", "line art", "minimalist"]),
    "TP03": ("Logic Grid Cat",
             "A solved picture logic grid whose terracotta squares show a sitting cat, with number clues that match.",
             ["cat", "nonogram", "picture puzzle", "logic puzzle", "pixel art", "grid", "number clues", "puzzle", "kitten", "brain teaser"]),
    "TP04": ("Tangram Swan on Water",
             "A swan built from the seven tangram pieces on wavy water lines, with the same pieces as a small square.",
             ["tangram", "swan", "bird", "puzzle", "geometric", "triangles", "shapes", "water", "geometry", "line art"]),
    "TP06": ("Magic Square Ring",
             "A 3 by 3 magic square in a double ring. Every row, column and diagonal adds up to 15, as written round it.",
             ["magic square", "math", "numbers", "puzzle", "number puzzle", "arithmetic", "circle", "ring", "brain teaser", "minimalist"]),
    "TP09": ("Spiral Seed Sunflower",
             "A sunflower with two rows of mustard petals and a seed head of dots in spirals, on a stem with two leaves.",
             ["sunflower", "flower", "botanical", "seeds", "spiral", "petals", "summer", "garden", "floral", "line art"]),
    "TP11": ("Dandelion Seeds Drifting",
             "A dandelion seed head of fine radiating lines on a long stem, with five seeds drifting away.",
             ["dandelion", "seeds", "flower", "wildflower", "botanical", "wish", "wind", "nature", "line art", "minimalist"]),
    "TP13": ("Spotted Mushroom Cluster",
             "Four spotted mushrooms of different sizes in short grass under a crescent moon, with lined gills.",
             ["mushroom", "mushrooms", "toadstool", "fungi", "forest", "woodland", "moon", "grass", "cottagecore", "line art"]),
    "TP16": ("Isometric Cube Stack",
             "Six cubes stacked in a stepped pyramid, drawn in isometric view with blue tops and hatched sides.",
             ["isometric", "cubes", "blocks", "geometric", "3d shapes", "geometry", "pyramid", "stack", "line art", "minimalist"]),
    "TP19": ("Mountain and Sun Arcs",
             "A line art mountain range with snow lines, a rising sun of five arcs and five lines below it.",
             ["mountains", "mountain", "sun", "sunrise", "landscape", "hiking", "outdoors", "nature", "line art", "minimalist"]),
}
PUZZLES = {"TP01", "TP02", "TP03", "TP04", "TP06"}

# Garment colours to test against. Names and shades are generic; Spreadshirt's own colour
# names differ by product (UNVERIFIED), so the owner matches them by eye.
GARMENTS = [
    ("White", "#ffffff"), ("Natural", "#f2ebdc"), ("Heather Grey", "#c8c8c8"), ("Light Blue", "#a8c6e6"),
    ("Light Pink", "#f3bfcb"), ("Yellow", "#f3d04a"), ("Mint", "#bfe3d3"), ("Orange", "#e8742a"),
    ("Kelly Green", "#2e8b3e"), ("Turquoise", "#2aa6b8"), ("Red", "#c0262d"), ("Royal Blue", "#2c4fa3"),
    ("Purple", "#4b2e6b"), ("Brown", "#4a3426"), ("Burgundy", "#6b1f2e"), ("Forest Green", "#234d32"),
    ("Dark Heather Grey", "#555555"), ("Charcoal", "#3a3a3a"), ("Navy", "#1f2a44"), ("Black", "#111111"),
]


def file_name(spec):
    return "spreadshirt-%s.png" % spec.stem


def description(fid):
    return "%s %s" % (DESIGNS[fid][1], HONEST_LINE)


def listing_problems(fid):
    title, _desc, tags = DESIGNS[fid]
    p = []
    if len(title) >= TITLE_MAX or len(title) >= 50:
        p.append("title %d chars" % len(title))
    if len(description(fid)) > DESCRIPTION_MAX:
        p.append("description %d chars" % len(description(fid)))
    if len(tags) != 10 or len(set(tags)) != len(tags):
        p.append("tags")
    if "hand" in (title + " " + description(fid)).lower().replace("handle", ""):
        p.append("hand-made claim")
    return p


def switch_off(path):
    """(off, keep): [(garment name, reason)] for the garment colours to switch off, and
    [(garment name, lowest contrast of the line ink)] for those that stay on."""
    from . import checks

    inks = [g for g in checks.ink_groups(path) if g[1] >= FILL_SHARE]
    line = min(inks, key=lambda g: g[2])
    off, keep = [], []
    for name, hexcode in GARMENTS:
        lum = float(checks.luminance(checks.hex_rgb(hexcode)))
        line_ratio = float(checks.contrast(line[2], lum))
        reason = None
        if line_ratio < LINE_CONTRAST:
            reason = "line ink %s at %.1f:1" % (line[0], line_ratio)
        else:
            for ink, share, ilum in inks:
                r = float(checks.contrast(ilum, lum))
                if ink != line[0] and r < FILL_CONTRAST:
                    reason = "ink %s (%.0f%% of the art) at %.1f:1" % (ink, share * 100, r)
                    break
        if reason:
            off.append((name, reason))
        else:
            keep.append((name, round(line_ratio, 1)))
    return off, keep


def build(out_root, catalog_dir, workers=3, log=print, notes=None):
    """Render, check and describe the 10 designs into OUT/spreadshirt. Returns the manifest."""
    from PIL import Image

    from . import checks, owner, sheets
    from designcat import maskhash, registry, render

    out = os.path.join(out_root, "spreadshirt")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(catalog_dir, "manifest.json"), encoding="utf-8") as fh:
        cman = json.load(fh)
    seed = cman["seed"]
    registry.load_all()
    specs = [registry.REGISTRY[fid] for fid in sorted(DESIGNS)]
    tmp = tempfile.mkdtemp(prefix="pod-spreadshirt-")
    try:
        jobs = []
        for spec in specs:
            p = listing_problems(spec.fid)
            if p:
                raise SystemExit("%s listing: %s" % (spec.fid, "; ".join(p)))
            svg = generate(spec.fid, seed).doc.to_string()
            given = os.path.join(catalog_dir, "teepublic", "src", spec.stem + ".svg")
            if os.path.isfile(given):
                with open(given, encoding="utf-8") as fh:
                    if fh.read() != svg:
                        raise SystemExit("%s: the catalogue SVG differs from a redraw with seed %s" % (spec.fid, seed))
            svg_path = os.path.join(tmp, spec.stem + ".svg")
            with open(svg_path, "w", encoding="utf-8", newline="") as fh:
                fh.write(svg)
            jobs.append(dict(svg=svg_path, out=os.path.join(tmp, spec.fid + ".png"), width=SIZE[0], height=SIZE[1], background="transparent"))
            jobs.append(dict(svg=svg_path, out=os.path.join(tmp, spec.fid + "-hash.png"), width=maskhash.SIZE, height=maskhash.SIZE, stretch=True, background="#ffffff"))
        log("rendering %d images" % len(jobs))
        render.render(jobs, workers=workers)
        files, hashes = {}, {}
        for spec in specs:
            path = os.path.join(out, file_name(spec))
            render.finish_print_png(os.path.join(tmp, spec.fid + ".png"), path)
            hashes[spec.fid] = checks.bits_of(os.path.join(tmp, spec.fid + "-hash.png"))
            with Image.open(path) as im:
                size = im.size
            alphas = checks.alpha_values(path)
            off, keep = switch_off(path)
            e = {
                "file": file_name(spec),
                "title": DESIGNS[spec.fid][0],
                "width": size[0],
                "height": size[1],
                "bytes": os.path.getsize(path),
                "sha256": checks.sha256(path),
                "alpha_values": alphas,
                "svg_source": "teepublic/src/%s.svg" % spec.stem,
                "switch_off": [n for n, _ in off],
                "keep_on": [n for n, _ in keep],
                "switch_off_reason": dict(off),
                "line_contrast_kept": dict(keep),
                "inks": [{"hex": h, "share": round(sh, 3)} for h, sh, _l in checks.ink_groups(path)],
                "mask_hash": maskhash.to_hex(hashes[spec.fid]),
            }
            problems = []
            if size != SIZE:
                problems.append("size %s" % (size,))
            if e["bytes"] >= MAX_BYTES:
                problems.append("bytes %d" % e["bytes"])
            if not set(alphas) <= {0, 255}:
                problems.append("partial alpha %s" % alphas[:6])
            if problems:
                raise SystemExit("%s fails: %s" % (spec.fid, "; ".join(problems)))
            files[spec.fid] = e
            log("ok %s %dx%d %.2f MB alpha %s off %d colours" % (e["file"], size[0], size[1], e["bytes"] / 1e6, alphas, len(off)))
        need = maskhash.min_bits()
        pair = checks.pairwise_min(hashes)
        if pair[0] < need:
            raise SystemExit("%s and %s are too alike (%d)" % (pair[1], pair[2], pair[0]))
        manifest = {"catalogue_seed": seed, "files": files, "threshold_bits": need,
                    "closest_pair": {"distance": pair[0], "a": pair[1], "b": pair[2]}}
        write_listings(out, specs, files)
        items = []
        for spec in specs:
            with Image.open(os.path.join(out, file_name(spec))) as im:
                t = im.convert("RGBA")
                t.thumbnail((700, 700), Image.LANCZOS)
            items.append((t, "%s %s" % (spec.fid.lower(), DESIGNS[spec.fid][0])))
        sheets.print_sheet(items, os.path.join(out, "contact-sheet.png"), "spreadshirt - 10 designs for approval",
                           note="3636 x 4000 px - transparent - shown on a light tile")
        with open(os.path.join(out, "owner-steps-he.md"), "w", encoding="utf-8", newline="") as fh:
            fh.write(owner.spreadshirt_steps([files[s.fid] for s in specs], notes))
        with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8", newline="") as fh:
            fh.write(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
        return manifest
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def write_listings(out, specs, files):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["File", "Title", "Description", "Tags", "Switch off colours"])
    for spec in specs:
        title, _d, tags = DESIGNS[spec.fid]
        w.writerow([files[spec.fid]["file"], title, description(spec.fid), ", ".join(tags), ", ".join(files[spec.fid]["switch_off"])])
    with open(os.path.join(out, "listings.csv"), "w", encoding="utf-8", newline="") as fh:
        fh.write(buf.getvalue())
    lines = [
        "# Spreadshirt paste sheet",
        "",
        "One block per design, in upload order. Copy each field into the Spreadshirt upload form.",
        "Every description already ends with the line about how the art was made. Do not remove it.",
        "Colour names below are generic. Spreadshirt's own names differ by product: switch off every",
        "colour that matches one on the list.",
        "",
    ]
    for n, spec in enumerate(specs, 1):
        title, _d, tags = DESIGNS[spec.fid]
        e = files[spec.fid]
        lines += [
            "## %d. %s" % (n, title),
            "",
            "File: %s" % e["file"],
            "",
            "Title: %s" % title,
            "",
            "Description: %s" % description(spec.fid),
            "",
            "Tags: %s" % ", ".join(tags),
            "",
            "Switch off these product colours: %s" % ", ".join(e["switch_off"]),
            "",
            "Colours that stay on: %s" % ", ".join(e["keep_on"]),
            "",
        ]
    with open(os.path.join(out, "paste-sheet.md"), "w", encoding="utf-8", newline="") as fh:
        fh.write("\n".join(lines))
