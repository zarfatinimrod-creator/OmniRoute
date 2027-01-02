"""Build the Passover and Purim activity books (interior, cover, listing, checks).

    python3 build.py --book all --out DIR --author NAME --seed S
                     [--font-dir DIR] [--hebrew-approved] [--puzzle-books DIR]
                     [--registry-seed FILE]

The seed may come from the environment variable ACTIVITY_SEED instead. The author,
the seed and the output folder are never written into this folder; --out must lie
outside the repository. Without --hebrew-approved the interior is written as
interior-proof.pdf with a proof line on every page, and no interior.pdf exists.
Exit status 1 when any acceptance check fails.
"""
import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from abooks import book as bookmod  # noqa: E402
from abooks import checks, cover, fonts, handover, hidden, interior, library, maze  # noqa: E402
from abooks import metadata, plan, proof, reuse  # noqa: E402

PREVIEW_DPI = 150
SHEET_DPI = 26
SHEET_COLS = 14


def repo_root():
    path = HERE
    while path != os.path.dirname(path):
        if os.path.exists(os.path.join(path, ".git")):
            return path
        path = os.path.dirname(path)
    return HERE


def inside(path, folder):
    path, folder = os.path.realpath(path), os.path.realpath(folder)
    return path == folder or path.startswith(folder + os.sep)


def sha256(path):
    with open(path, "rb") as h:
        return hashlib.sha256(h.read()).hexdigest()


def versions():
    import fontTools
    import numpy
    import PIL
    import reportlab
    import shapely
    import uharfbuzz
    node = subprocess.run(["node", "--version"], capture_output=True, text=True).stdout.strip()
    pw = subprocess.run(["node", "-e", "console.log(require('playwright/package.json').version)"],
                        capture_output=True, text=True, cwd=HERE).stdout.strip()
    return {"python": platform.python_version(), "reportlab": reportlab.Version,
            "uharfbuzz": uharfbuzz.__version__, "shapely": shapely.__version__,
            "numpy": numpy.__version__, "pillow": PIL.__version__,
            "fonttools": fontTools.version, "node": node, "playwright": pw}


# ------------------------------------------------------------------ pictures of the output


def previews(interior_pdf, cover_pdf, pages, folder):
    os.makedirs(folder, exist_ok=True)
    for f in os.listdir(folder):
        os.remove(os.path.join(folder, f))
    subprocess.run(["pdftoppm", "-r", str(PREVIEW_DPI), "-png", "-singlefile", cover_pdf,
                    os.path.join(folder, "cover")], check=True)
    wanted = []
    for kind in ("maze", "hidden", "wordsearch", "dots", "coloring"):
        wanted.append(next(p["number"] for p in pages if p["kind"] == kind))
    special = next(p["number"] for p in pages if p["kind"] in ("seder_order", "story_order"))
    wanted.append(special)
    for n in wanted:
        subprocess.run(["pdftoppm", "-r", str(PREVIEW_DPI), "-gray", "-png", "-singlefile",
                        "-f", str(n), "-l", str(n), interior_pdf,
                        os.path.join(folder, "page-%03d" % n)], check=True)
    return sorted(os.listdir(folder))


def contact_sheet(interior_pdf, n_pages, andika, out_png):
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["pdftoppm", "-r", str(SHEET_DPI), "-gray", "-png", interior_pdf,
                        os.path.join(tmp, "p")], check=True)
        files = sorted(os.listdir(tmp))
        thumbs = [Image.open(os.path.join(tmp, f)).convert("L") for f in files]
        w, h = thumbs[0].size
        label = 18
        rows = (n_pages + SHEET_COLS - 1) // SHEET_COLS
        gap = 8
        sheet = Image.new("L", (SHEET_COLS * (w + gap) + gap, rows * (h + label + gap) + gap), 200)
        d = ImageDraw.Draw(sheet)
        font = ImageFont.truetype(andika, 14)
        for i, t in enumerate(thumbs):
            r, c = divmod(i, SHEET_COLS)
            x, y = gap + c * (w + gap), gap + r * (h + label + gap)
            sheet.paste(t, (x, y + label))
            d.text((x + 2, y), str(i + 1), font=font, fill=0)
        sheet.save(out_png, optimize=True)


# ------------------------------------------------------------------ one book


def puzzles_json(content):
    out = json.loads(json.dumps(content, default=list))
    for m, src in zip(out["mazes"], content["mazes"]):
        m["walls"] = [[list(a), list(b)] for a, b in maze.walls(src)]
    for hp, src in zip(out["hidden"], content["hidden"]):
        hp["target_boxes"] = [list(hidden.item_shape(library.get, it).bounds)
                              for it in src["items"] if it["role"] == "target"]
        hp["key_circles"] = [list(c) for c in hidden.key_circles(library.get, src)]
    return out


def hebrew_entries(book, drawn):
    """Every Hebrew string drawn, in page order, then the book's other word-list strings
    (marked as not printed), so the owner checks the whole list on one sheet."""
    every = bookmod.every_hebrew_string(book)
    known = {e["hebrew"]: e for e in every}
    seen, out = set(), []
    for s in drawn:
        if s not in seen:
            seen.add(s)
            out.append(known.get(s, {"hebrew": s, "english": "?", "translit": "?"}))
    out += [dict(e, english=e["english"] + " (not printed)") for e in every
            if e["hebrew"] not in seen]
    return out


def build_book(slug, args, font_paths, registry_path):
    book = bookmod.load(slug)
    folder = os.path.join(args.out, slug)
    os.makedirs(folder, exist_ok=True)
    content, pages = plan.make(book, args.seed)
    counts = plan.counts(book, content, pages)
    report = {}
    if counts["pages"] != book["pages"]:
        report["plan"] = ["plan has %d pages, the book says %d" % (counts["pages"], book["pages"])]

    name = "interior.pdf" if args.hebrew_approved else "interior-proof.pdf"
    other = "interior-proof.pdf" if args.hebrew_approved else "interior.pdf"
    if os.path.exists(os.path.join(folder, other)):
        os.remove(os.path.join(folder, other))
    interior_pdf = os.path.join(folder, name)
    ctx = interior.render(interior_pdf, book, content, pages, font_paths, args.author,
                          args.hebrew_approved)
    drawn = list(ctx.hebrew_drawn)
    cover_pdf = os.path.join(folder, "cover.pdf")
    g, report["cover_layout"] = cover.build(cover_pdf, book, content, counts, args.author, ctx)

    checks.save(os.path.join(folder, "puzzles.json"), puzzles_json(content))
    meta = metadata.build(book, counts, args.author, args.hebrew_approved)
    metadata.write(folder, meta)
    cover_text = checks.pdf_text(cover_pdf)
    report["listing"] = metadata.listing_problems(meta, cover_text)

    rows = proof.build(hebrew_entries(book, drawn), font_paths["NotoSansHebrew-Variable.ttf"],
                       font_paths["Andika-Regular.ttf"], os.path.join(folder, "hebrew-proof.png"))
    report["hebrew_proof"] = ["%s: overlap %.3f" % (r["translit"], r["iou"]) for r in rows
                              if r["iou"] < proof.MIN_IOU]
    report["hebrew_proof"] += ["%s: %s" % (r["translit"], s) for r in rows for s in r["spelling"]]

    shown = previews(interior_pdf, cover_pdf, pages, os.path.join(folder, "previews"))
    contact_sheet(interior_pdf, len(pages), font_paths["Andika-Regular.ttf"],
                  os.path.join(folder, "contact-sheet.png"))

    ws = reuse.wordsearch()
    hashes = [maze.fingerprint(m) for m in content["mazes"]]
    hashes += [ws.fingerprint(["".join(r) for r in w["grid"]]) for w in content["wordsearches"]]
    try:
        reuse.registry().record(registry_path, slug, hashes)
        report["registry"] = []
    except reuse.registry().DuplicateError as error:
        report["registry"] = [str(error)]

    # ---- acceptance checks on the files themselves
    n = len(pages)
    page_texts = checks.page_texts(interior_pdf, n)
    interior_text = "\n".join(page_texts)
    answer_text = "\n".join(page_texts[p["number"] - 1] for p in pages
                            if p["kind"].startswith("answers"))
    report["interior_file"] = checks.interior_file(interior_pdf, n)
    report["cover_file"] = checks.cover_file(cover_pdf, g)
    report["safe_area"] = checks.safe_area(interior_pdf, n, not args.hebrew_approved)
    report["edge_ink"] = checks.edge_ink(interior_pdf)
    report["barcode"] = checks.barcode_empty(cover_pdf, g)
    with open(os.path.join(folder, "metadata.md"), encoding="utf-8") as h:
        md = h.read()
    named = {"interior": interior_text, "cover": cover_text, "metadata.md": md}
    report["no_year"] = checks.no_dates(named)
    report["respect"] = checks.respect(dict(named, description=meta["description"],
                                            keywords=" ".join(meta["keywords"])), drawn, book)
    share, report["english_share"] = checks.english_share(interior_text, drawn, book)
    report["hebrew_strings"] = checks.hebrew_strings_ok(drawn, book)
    report["puzzles"] = checks.puzzles(book, content, pages, answer_text)
    report["dot_pages"] = checks.dot_pages_solid(interior_pdf, pages, content)
    report["coloring"], small = checks.coloring(interior_pdf, pages, book)
    report["badges"] = checks.badges(interior_pdf, ctx.badges)
    if len(ctx.badges) != 6:                     # one per order card on the answer page
        report["badges"].append("%d answer badges drawn, 6 expected" % len(ctx.badges))
    report["counts"] = checks.counts_match(meta, counts, cover_text)
    m = meta["money"]
    report["money"] = [] if m["list_price_usd"] >= m["min_list_price_usd"] else ["price under minimum"]

    with tempfile.TemporaryDirectory() as tmp:     # reproducible: build again, compare
        again = os.path.join(tmp, "i.pdf")
        ctx2 = interior.render(again, book, content, pages, font_paths, args.author,
                               args.hebrew_approved)
        cover.build(os.path.join(tmp, "c.pdf"), book, content, counts, args.author, ctx2)
        content2, pages2 = plan.make(book, args.seed)
        report["reproducible"] = []
        if json.dumps(content2, default=list) != json.dumps(content, default=list):
            report["reproducible"].append("the plan differs on a second run")
        if sha256(again) != sha256(interior_pdf):
            report["reproducible"].append("interior SHA-256 differs on a second render")
        if sha256(os.path.join(tmp, "c.pdf")) != sha256(cover_pdf):
            report["reproducible"].append("cover SHA-256 differs on a second render")

    info = {
        "book": slug, "seed": str(args.seed), "hebrew_approved": bool(args.hebrew_approved),
        "pages": n, "counts": counts, "versions": versions(),
        "fonts": {k: fonts.sha256(v) for k, v in font_paths.items() if k.endswith(".ttf")},
        "files": {os.path.basename(p): {"sha256": sha256(p), "bytes": os.path.getsize(p)}
                  for p in (interior_pdf, cover_pdf)},
        "cover_in": [round(g["width"] / 72.0, 4), round(g["height"] / 72.0, 4)],
        "spine_in": round(g["spine"] / 72.0, 4),
        "money": meta["money"], "english_share": round(share, 4),
        "hebrew": {"strings": len(rows), "min_iou": min(r["iou"] for r in rows),
                   "approved_by_owner": bool(args.hebrew_approved)},
        "coloring_small_regions": small, "previews": shown,
        "checks": {k: {"pass": not v, "faults": v} for k, v in sorted(report.items())},
    }
    checks.save(os.path.join(folder, "build-info.json"), info)
    return meta, {"approved": bool(args.hebrew_approved), "hebrew_rows": rows}, report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--book", choices=list(bookmod.SLUGS) + ["all"], default="all")
    ap.add_argument("--out", required=True, help="output folder, outside the repository")
    ap.add_argument("--author", required=True, help="the name printed on the book")
    ap.add_argument("--seed", default=os.environ.get("ACTIVITY_SEED"),
                    help="random seed (or the environment variable ACTIVITY_SEED)")
    ap.add_argument("--font-dir", help="pinned fonts (default: <out>/.fonts, downloaded if missing)")
    ap.add_argument("--hebrew-approved", action="store_true",
                    help="the owner has checked hebrew-proof.png: write interior.pdf")
    ap.add_argument("--puzzle-books", help="the sibling puzzle-books folder")
    ap.add_argument("--registry-seed", help="a registry.json of other books to stay distinct from")
    args = ap.parse_args(argv)
    if not args.seed:
        ap.error("give --seed or set ACTIVITY_SEED")
    if inside(args.out, repo_root()):
        ap.error("--out must be outside the repository")
    args.out = os.path.abspath(args.out)
    os.makedirs(args.out, exist_ok=True)
    reuse.set_folder(args.puzzle_books)
    font_paths = fonts.ensure(args.font_dir or os.path.join(args.out, ".fonts"))
    fonts.register(font_paths)

    registry_path = os.path.join(args.out, "registry.json")
    if args.registry_seed:
        reg = reuse.registry().load(registry_path)
        for slug, hashes in reuse.registry().load(args.registry_seed)["books"].items():
            if slug not in bookmod.SLUGS:
                reg["books"][slug] = hashes
        checks.save(registry_path, reg)

    slugs = bookmod.SLUGS if args.book == "all" else (args.book,)
    built, failed = [], False
    for slug in slugs:
        meta, info, report = build_book(slug, args, font_paths, registry_path)
        built.append((slug, meta, info))
        bad = {k: v for k, v in report.items() if v}
        print("%s: %d pages, %s" % (slug, meta["pages"], "all checks pass" if not bad else
                                    "FAILED %s" % ", ".join(sorted(bad))))
        for k, v in sorted(bad.items()):
            for f in v[:8]:
                print("  %s: %s" % (k, f))
            if len(v) > 8:
                print("  %s: ... %d more" % (k, len(v) - 8))
        failed = failed or bool(bad)
    if args.book == "all":
        cmd = ("python3 build.py --book all --seed <seed from build-info.json> "
               "--out %s --author %s --hebrew-approved --registry-seed <S01 registry.json>" % (
                   args.out, json.dumps(args.author)))
        handover.write(args.out, built, cmd)
    repo = checks.repository(HERE, [args.author, args.out])
    if repo:
        print("repository:", *repo, sep="\n  ")
        failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
