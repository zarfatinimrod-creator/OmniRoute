#!/usr/bin/env python3
"""Build a print-ready puzzle book.

    python3 build.py --book sudoku-ladder --out DIR --author "NAME" --seed N
    python3 build.py --book birdwatcher --out DIR --author "NAME" --seed N
    python3 build.py --book sudoku-ladder-printable --out DIR --author "NAME"

The seed decides every puzzle; the same seed rebuilds the same book. It can also
come from the environment variable PUZZLE_SEED. The seed is written only to
DIR/<book>/build-info.json: keep it out of any public place, or anyone could
rebuild the exact book. The printable edition reuses DIR/sudoku-ladder/puzzles.json.
"""
import argparse
import datetime
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys

import reportlab

from puzzlebooks import books, kdp, layout, metadata, pdf_cover, pdf_interior, pdfcheck, registry

INCH = layout.INCH
A4 = (595.276, 841.89)  # 210 x 297 mm
LETTER = (612.0, 792.0)
PRINTABLE = "sudoku-ladder-printable"


def say(text):
    print(text, flush=True)


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path, value):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(value, handle, indent=1, ensure_ascii=False)
        handle.write("\n")


def render_png(pdf, page, out, dpi=None, long_side=None):
    """Page `page` of `pdf` as a PNG, if poppler's pdftoppm is installed."""
    if not shutil.which("pdftoppm"):
        return False
    command = ["pdftoppm", "-png", "-f", str(page), "-l", str(page), "-singlefile"]
    command += ["-scale-to", str(long_side)] if long_side else ["-r", str(dpi or 100)]
    subprocess.run(command + [pdf, out[:-4]], check=True)
    return True


def poppler_report(pdf):
    """What pdfinfo and pdffonts say, as a second opinion beside our own checker."""
    report = {}
    if shutil.which("pdfinfo"):
        text = subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout
        for line in text.splitlines():
            if line.startswith(("Pages:", "Page size:")):
                key, value = line.split(":", 1)
                report[key.strip().lower().replace(" ", "_")] = value.strip()
    if shutil.which("pdffonts"):
        rows = subprocess.run(["pdffonts", pdf], capture_output=True, text=True).stdout.splitlines()[2:]
        # columns from the right: emb sub uni object-number generation
        report["fonts"] = len(rows)
        report["fonts_not_embedded"] = sum(1 for row in rows if row.split()[-5] != "yes")
        report["type3_fonts"] = sum(1 for row in rows if "Type 3" in row)
    return report


def file_entry(path, **extra):
    info = pdfcheck.inspect(path) if path.endswith(".pdf") else {}
    entry = {"bytes": os.path.getsize(path), "sha256": sha256(path)}
    if info:
        entry.update({"pages": info["pages"], "page_sizes_pt": info["page_sizes"],
                      "fonts": info["fonts"], "poppler": poppler_report(path)})
    entry.update(extra)
    return entry


def require_clean(path, **expect):
    faults = pdfcheck.problems(path, **expect)
    if faults:
        raise SystemExit("%s is not print-ready: %s" % (path, "; ".join(faults)))


def build_book(slug, args):
    book = books.load_book(slug)
    seed = args.seed if args.seed is not None else os.environ.get("PUZZLE_SEED")
    if seed is None or str(seed).strip() == "":
        raise SystemExit("give the seed with --seed or the PUZZLE_SEED environment variable")
    seed = str(seed)
    folder = os.path.join(args.out, slug)
    os.makedirs(folder, exist_ok=True)
    say("%s: making the puzzles" % slug)
    if book["kind"] == "sudoku":
        data = books.generate_ladder(book, seed, jobs=args.jobs, log=say)
        proved = books.check_ladder(data)
        hashes = books.ladder_hashes(data)
    else:
        data = books.generate_wordsearch(book, seed, log=say)
        proved = books.check_wordsearch(data, book)
        hashes = books.wordsearch_hashes(data)
    say("%s: %d puzzles re-checked from the stored data" % (slug, proved))
    registry.record(os.path.join(args.out, "registry.json"), slug, hashes)
    write_json(os.path.join(folder, "puzzles.json"), data)

    interior_path = os.path.join(folder, "interior.pdf")
    cover_path = os.path.join(folder, "cover.pdf")
    if book["kind"] == "sudoku":
        interior = pdf_interior.build_sudoku(book, data, args.author, interior_path,
                                             font_dir=args.font_dir, year=args.year)
    else:
        interior = pdf_interior.build_wordsearch(book, data, args.author, interior_path,
                                                 font_dir=args.font_dir, year=args.year)
    pages = interior["pages"]
    cover = pdf_cover.build(book, data, args.author, pages, cover_path, font_dir=args.font_dir)

    trim = (book["trim_in"][0] * INCH, book["trim_in"][1] * INCH)
    require_clean(interior_path, pages=pages, size=trim)
    width_in, height_in = kdp.cover_size(book["trim_in"][0], book["trim_in"][1], pages)
    require_clean(cover_path, pages=1, size=(width_in * INCH, height_in * INCH))
    if len(interior["blank_pages"]) > pdf_interior.MAX_BLANKS:
        raise SystemExit("too many blank pages: %s" % interior["blank_pages"])

    meta = metadata.build(book, data, interior, cover, args.author)
    faults = metadata.problems(meta)
    if faults:
        raise SystemExit("metadata breaks a rule: %s" % "; ".join(faults))
    write_json(os.path.join(folder, "metadata.json"), meta)
    with open(os.path.join(folder, "metadata.md"), "w", encoding="utf-8") as handle:
        handle.write(metadata.to_markdown(meta))

    previews = []
    if not args.no_previews:
        os.makedirs(os.path.join(folder, "previews"), exist_ok=True)
        wanted = [("cover", cover_path, 1, 150)]
        if book["kind"] == "sudoku":
            lessons = interior["lesson_page_numbers"]
            shots = [interior["first_lesson_page"], interior["first_puzzle_page"],
                     lessons[len(lessons) // 2], interior["solutions_page"]]
        else:
            shots = [4, interior["first_puzzle_page"], interior["first_puzzle_page"] + 60,
                     interior["solutions_page"]]
        wanted += [("page-%03d" % n, interior_path, n, 110) for n in shots]
        for name, pdf, page, dpi in wanted:
            out = os.path.join(folder, "previews", name + ".png")
            if render_png(pdf, page, out, dpi=dpi):
                previews.append(os.path.relpath(out, folder))

    info = {
        "book": slug,
        "seed": seed,
        "author": args.author,
        "year": args.year,
        "built": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "python": platform.python_version(),
        "reportlab": reportlab.Version,
        "interior": interior,
        "cover": cover,
        "files": {
            "interior.pdf": file_entry(interior_path),
            "cover.pdf": file_entry(cover_path),
            "puzzles.json": file_entry(os.path.join(folder, "puzzles.json")),
            "metadata.json": file_entry(os.path.join(folder, "metadata.json")),
            "metadata.md": file_entry(os.path.join(folder, "metadata.md")),
        },
        "previews": previews,
        "checks": {
            "puzzles_reproved": proved,
            "registry_fingerprints": len(hashes),
            "interior_print_ready": True,
            "cover_print_ready": True,
            "metadata_rules": True,
        },
    }
    if book["kind"] == "wordsearch":
        info["wordsearch"] = {
            "totals": data["totals"],
            "fewest_diagonal_words_in_bands_2_and_3": min(
                p["diagonal"] for p in data["puzzles"] if p["band"] > 1),
            "fewest_backward_words_in_band_3": min(
                p["backward"] for p in data["puzzles"] if p["band"] == 3),
            "fewest_words_on_the_rarer_axis_in_band_1": min(
                min(p["across"], p["down"]) for p in data["puzzles"] if p["band"] == 1),
        }
    write_json(os.path.join(folder, "build-info.json"), info)
    say("%s: %d pages, cover %.4f x %.4f in, royalty %.2f USD per copy at %.2f USD" % (
        slug, pages, cover["width_in"], cover["height_in"],
        meta["price"]["royalty_per_copy_usd"], meta["price"]["list_price_usd"]))
    return info


def build_printable(args):
    source = "sudoku-ladder"
    book = books.load_book(source)
    puzzles_path = os.path.join(args.out, source, "puzzles.json")
    if not os.path.exists(puzzles_path):
        raise SystemExit("build --book %s into the same --out first" % source)
    with open(puzzles_path, encoding="utf-8") as handle:
        data = json.load(handle)
    books.check_ladder(data)
    folder = os.path.join(args.out, PRINTABLE)
    os.makedirs(folder, exist_ok=True)
    files = {}
    summary = {}
    for name, size in (("letter", LETTER), ("a4", A4)):
        path = os.path.join(folder, "sudoku-ladder-%s.pdf" % name)
        summary[name] = pdf_interior.build_sudoku(book, data, args.author, path, page_size=size,
                                                  edition="printable", font_dir=args.font_dir,
                                                  year=args.year)
        require_clean(path, pages=summary[name]["pages"], size=size, tolerance=1.0)
        files[os.path.basename(path)] = file_entry(path)
    if summary["letter"]["pages"] != summary["a4"]["pages"]:
        raise SystemExit("the two paper sizes came out with different page counts")
    previews = []
    if not args.no_previews:
        letter = os.path.join(folder, "sudoku-ladder-letter.pdf")
        lessons = summary["letter"]["lesson_page_numbers"]
        for name, page in (("preview-1-cover", 1), ("preview-2-lesson", lessons[2]),
                           ("preview-3-puzzle", summary["letter"]["first_puzzle_page"])):
            out = os.path.join(folder, name + ".png")
            if render_png(letter, page, out, long_side=1200):
                previews.append(os.path.basename(out))
    pack = book["printable"]
    text = pack["text"].replace("{puzzles}", str(len(data["puzzles"])))
    listing = "\n".join([
        "# %s" % pack["name"],
        "",
        "Listing text for a digital store (itch.io or Payhip). Upload the two PDFs and the three",
        "preview images.",
        "",
        "- Name: %s" % pack["name"],
        "- Price: %.2f USD" % pack["price_usd"],
        "- Files: sudoku-ladder-letter.pdf (US Letter, %d pages), sudoku-ladder-a4.pdf (A4, %d pages)" % (
            summary["letter"]["pages"], summary["a4"]["pages"]),
        "",
        "## Text",
        "",
        text,
        "",
        "## Honest notes for the listing",
        "",
        "- The puzzles are the same %d puzzles as the paperback The Sudoku Ladder." % len(data["puzzles"]),
        "- The text was drafted with an AI assistant and edited; the puzzles and drawings were made",
        "  by ordinary program code. Say so if the store asks about AI content.",
        "",
    ])
    with open(os.path.join(folder, "listing.md"), "w", encoding="utf-8") as handle:
        handle.write(listing)
    info = {
        "book": PRINTABLE,
        "puzzles_from": source,
        "author": args.author,
        "year": args.year,
        "built": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "python": platform.python_version(),
        "reportlab": reportlab.Version,
        "editions": summary,
        "files": files,
        "previews": previews,
        "price_usd": pack["price_usd"],
    }
    write_json(os.path.join(folder, "build-info.json"), info)
    say("%s: %d pages in each of 2 files" % (PRINTABLE, summary["letter"]["pages"]))
    return info


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--book", required=True,
                        help="sudoku-ladder, birdwatcher, %s, or all" % PRINTABLE)
    parser.add_argument("--out", required=True, help="output folder (outside the repository)")
    parser.add_argument("--author", default="", help="author or pen name printed in the book")
    parser.add_argument("--seed", default=None, help="seed; default: environment PUZZLE_SEED")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1,
                        help="worker processes for sudoku generation (does not change the result)")
    parser.add_argument("--font-dir", default=None, help="folder holding the Liberation fonts")
    parser.add_argument("--year", type=int, default=datetime.date.today().year,
                        help="copyright year printed in the book")
    parser.add_argument("--no-previews", action="store_true", help="skip the PNG previews")
    args = parser.parse_args(argv)
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.abspath(args.out)
    if os.path.commonpath([here, out]) == here:
        raise SystemExit("--out must be outside the project folder: finished books are not source")
    args.out = out
    order = ["sudoku-ladder", "birdwatcher", PRINTABLE] if args.book == "all" else [args.book]
    for slug in order:
        if slug == PRINTABLE:
            build_printable(args)
        else:
            build_book(slug, args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
