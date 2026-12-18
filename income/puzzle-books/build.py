#!/usr/bin/env python3
"""Build a print-ready puzzle book.

    python3 build.py --book sudoku-ladder --out DIR --author "NAME" --seed N
    python3 build.py --book birdwatcher --out DIR --author "NAME" --seed N
    python3 build.py --book sudoku-ladder-printable --out DIR --author "NAME"
    python3 build.py --book sudoku-ladder-2 --out DIR --author "NAME" --seed N
    python3 build.py --book garden-nonograms --out DIR --author "NAME" --seed N --pictures LIB
    python3 build.py --book sudoku-ladder --edition hardcover --from PB_DIR --out DIR \
        --author "NAME"
    python3 build.py --handover --out PB_DIR
    python3 build.py --extras --from PB_DIR --out DIR --author "NAME"

The series comes from the book definitions and books/series.json (one ordered series,
The Sudoku Ladder; the other books stand alone). --series is still accepted and must
then name that series.

The seed decides every puzzle; the same seed rebuilds the same book. It can also
come from the environment variable PUZZLE_SEED. The seed is written only to
DIR/<book>/build-info.json: keep it out of any public place, or anyone could
rebuild the exact book. The printable edition reuses DIR/sudoku-ladder/puzzles.json.

A hardcover is made from a finished paperback folder (PB_DIR, never changed): the
same puzzles, read from its puzzles.json and checked against its build-info.json
and registry.json. --handover writes the owner's Hebrew page for the paperbacks built
into PB_DIR (PB_DIR/handover-he.md; --book all writes it too). --extras writes the A+
Content images and texts, the price table for every marketplace, the series and author
page texts and the owner's addendum, which sends him to that page first; build both
hardcovers into DIR and write the page first.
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

from puzzlebooks import books, hardcover, kdp, layout, metadata, pdf_cover, pdf_interior, pdfcheck
from puzzlebooks import registry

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


def solutions_sheet(data, png, font_dir=None):
    """All solution pictures of a nonogram book on one image, numbers only and no
    names, for the naming check (a person names each picture without help)."""
    import tempfile

    if not shutil.which("pdftoppm"):
        return False
    with tempfile.TemporaryDirectory() as scratch:
        pdf = os.path.join(scratch, "sheet.pdf")
        pdf_interior.solutions_sheet(data, pdf, font_dir=font_dir)
        return render_png(pdf, 1, png, long_side=2400)


def build_book(slug, args):
    book = books.load_book(slug)
    banned = metadata.banned_in_book(book)
    if banned:
        raise SystemExit("books/%s.json names %s: brands of other companies" % (slug, ", ".join(banned)))
    seed = args.seed if args.seed is not None else os.environ.get("PUZZLE_SEED")
    if seed is None or str(seed).strip() == "":
        raise SystemExit("give the seed with --seed or the PUZZLE_SEED environment variable")
    seed = str(seed)
    folder = os.path.join(args.out, slug)
    os.makedirs(folder, exist_ok=True)
    # fingerprints of the other books built into this folder: no puzzle may repeat one
    others = {mark for other, marks in registry.load(os.path.join(args.out, "registry.json"))["books"].items()
              if other != slug for mark in marks}
    say("%s: making the puzzles" % slug)
    library = None
    if book["kind"] == "sudoku":
        data = books.generate_ladder(book, seed, jobs=args.jobs, log=say, avoid=others)
        proved = books.check_ladder(data)
        hashes = books.ladder_hashes(data)
    elif book["kind"] == "nonogram":
        path = args.pictures or os.environ.get("PUZZLE_PICTURES")
        if not path:
            raise SystemExit("give the picture library with --pictures or PUZZLE_PICTURES")
        pictures = books.load_pictures(path)
        library = {"pictures": len(pictures), "sha256": sha256(path)}
        data = books.generate_nonograms(
            book, seed, pictures, books.load_demo(book), log=say, avoid=others,
            fits=lambda g: pdf_interior.nonogram_fits(g["row_clues"], g["col_clues"]))
        proved = books.check_nonograms(data)
        hashes = books.nonogram_hashes(data)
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
    elif book["kind"] == "nonogram":
        interior = pdf_interior.build_nonogram(book, data, args.author, interior_path,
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
        elif book["kind"] == "nonogram":
            lessons = interior["lesson_page_numbers"]
            shots = [4, lessons[2], lessons[4] + 1, interior["solutions_page"]]
        else:
            shots = [4, interior["first_puzzle_page"], interior["first_puzzle_page"] + 60,
                     interior["solutions_page"]]
        wanted += [("page-%03d" % n, interior_path, n, 110) for n in shots]
        for name, pdf, page, dpi in wanted:
            out = os.path.join(folder, "previews", name + ".png")
            if render_png(pdf, page, out, dpi=dpi):
                previews.append(os.path.relpath(out, folder))
        if book["kind"] == "nonogram":
            out = os.path.join(folder, "previews", "solutions-sheet.png")
            if solutions_sheet(data, out, font_dir=args.font_dir):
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
    if book["kind"] == "nonogram":
        per_level = {}
        for p in data["puzzles"]:
            entry = per_level.setdefault(str(p["level"]), {"puzzles": 0, "size": p["size"],
                                                            "needs_rule_s_or_f": 0})
            entry["puzzles"] += 1
            entry["needs_rule_s_or_f"] += bool(p["rule_steps"]["S"] or p["rule_steps"]["F"])
        info["nonogram"] = {"library": dict(library, **data["library"]), "levels": per_level,
                            "independent_counter": "every puzzle has exactly 1 solution",
                            "smallest_clue_pt": interior["clue_pt"]}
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


def printable_ai_note(book):
    """The AI lines of the printable edition's listing, the same answers as its paperback."""
    if "ai_images" not in book:
        return ["- The text was drafted with an AI assistant and edited; the puzzles and drawings "
                "were made", "  by ordinary program code. Say so if the store asks about AI content."]
    pictures = book["ai_images"].replace("Yes. AI-generated: ", "")
    return ["- The text was drafted with an AI assistant and edited. Pictures: %s" % pictures,
            "- Say so if the store asks about AI content: text yes, images yes."]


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
    ] + printable_ai_note(book) + [""])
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


def load_paperback(slug, source):
    """The finished paperback of `slug` in folder `source`: its book definition, puzzles,
    build-info and metadata, after proving the puzzles are the ones it was built with."""
    book = books.load_book(slug)
    folder = os.path.join(source, slug)
    for name in ("puzzles.json", "build-info.json", "metadata.json"):
        if not os.path.exists(os.path.join(folder, name)):
            raise SystemExit("%s/%s is missing: build the paperback first" % (slug, name))
    with open(os.path.join(folder, "build-info.json"), encoding="utf-8") as handle:
        info = json.load(handle)
    with open(os.path.join(folder, "metadata.json"), encoding="utf-8") as handle:
        meta = json.load(handle)
    puzzles_path = os.path.join(folder, "puzzles.json")
    if sha256(puzzles_path) != info["files"]["puzzles.json"]["sha256"]:
        raise SystemExit("%s/puzzles.json is not the file the paperback was built from" % slug)
    with open(puzzles_path, encoding="utf-8") as handle:
        data = json.load(handle)
    if book["kind"] == "sudoku":
        proved, hashes = books.check_ladder(data), books.ladder_hashes(data)
    else:
        proved, hashes = books.check_wordsearch(data, book), books.wordsearch_hashes(data)
    stored = registry.load(os.path.join(source, "registry.json"))["books"].get(slug)
    if stored != sorted(hashes):
        raise SystemExit("%s: the puzzles do not match the paperback's registry entry" % slug)
    return book, data, info, meta, {"puzzles_reproved": proved, "fingerprints": len(hashes),
                                    "puzzles_sha256": info["files"]["puzzles.json"]["sha256"]}


def build_hardcover(slug, args):
    """The hardcover edition of a finished paperback: same puzzles, its own trim,
    cover, listing and prices. Writes no registry: the puzzles belong to the paperback."""
    book, data, paper_info, paper_meta, proof = load_paperback(slug, args.from_dir)
    author = args.author or paper_info["author"]
    if author != paper_info["author"]:
        raise SystemExit("the hardcover must carry the paperback's author name exactly, "
                         "or KDP will not link the editions")
    year = paper_info["year"]
    folder = os.path.join(args.out, slug + "-hardcover")
    os.makedirs(folder, exist_ok=True)
    say("%s hardcover: %d puzzles re-checked, fingerprints equal the paperback's" % (
        slug, proof["puzzles_reproved"]))
    interior_path = os.path.join(folder, "interior.pdf")
    cover_path = os.path.join(folder, "cover.pdf")
    build_interior = pdf_interior.build_sudoku if book["kind"] == "sudoku" else (
        pdf_interior.build_wordsearch)
    interior = build_interior(book, data, author, interior_path, font_dir=args.font_dir, year=year,
                              edition="hardcover", series=args.series or None)
    pages = interior["pages"]
    if pages != paper_meta["print"]["pages"]:
        raise SystemExit("the hardcover has %d pages, the paperback %d" % (
            pages, paper_meta["print"]["pages"]))
    cover = pdf_cover.build_hardcover(book, data, author, pages, cover_path, font_dir=args.font_dir)
    tw, th = book["hardcover"]["trim_in"]
    require_clean(interior_path, pages=pages, size=(tw * INCH, th * INCH))
    g = kdp.hc_cover_geometry(tw, th, pages)
    require_clean(cover_path, pages=1, size=(g["width"] * INCH, g["height"] * INCH))
    if len(interior["blank_pages"]) > pdf_interior.MAX_BLANKS:
        raise SystemExit("too many blank pages: %s" % interior["blank_pages"])
    try:
        meta = hardcover.build(book, data, interior, cover, author, args.series or None)
    except ValueError as error:
        raise SystemExit(str(error))
    faults = hardcover.problems(meta, paper_meta)
    if faults:
        raise SystemExit("hardcover metadata breaks a rule: %s" % "; ".join(faults))
    write_json(os.path.join(folder, "metadata.json"), meta)
    with open(os.path.join(folder, "metadata.md"), "w", encoding="utf-8") as handle:
        handle.write(hardcover.to_markdown(meta))
    previews = []
    if not args.no_previews:
        os.makedirs(os.path.join(folder, "previews"), exist_ok=True)
        if book["kind"] == "sudoku":
            lessons = interior["lesson_page_numbers"]
            shots = [2, interior["first_lesson_page"], interior["first_puzzle_page"],
                     lessons[len(lessons) // 2], interior["solutions_page"]]
        else:
            shots = [2, 4, interior["first_puzzle_page"], interior["first_puzzle_page"] + 60,
                     interior["solutions_page"]]
        wanted = [("cover", cover_path, 1, 150)]
        wanted += [("page-%03d" % n, interior_path, n, 110) for n in shots]
        for name, pdf, page, dpi in wanted:
            out = os.path.join(folder, "previews", name + ".png")
            if render_png(pdf, page, out, dpi=dpi):
                previews.append(os.path.relpath(out, folder))
    info = {
        "book": slug,
        "edition": "hardcover",
        "series": meta.get("series") or meta.get("series_name"),
        "author": author,
        "year": year,
        "built": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "python": platform.python_version(),
        "reportlab": reportlab.Version,
        "from_paperback": {
            "puzzles_json_sha256": proof["puzzles_sha256"],
            "interior_pdf_sha256": paper_info["files"]["interior.pdf"]["sha256"],
            "pages": paper_meta["print"]["pages"],
        },
        "interior": interior,
        "cover": cover,
        "files": {
            "interior.pdf": file_entry(interior_path),
            "cover.pdf": file_entry(cover_path),
            "metadata.json": file_entry(os.path.join(folder, "metadata.json")),
            "metadata.md": file_entry(os.path.join(folder, "metadata.md")),
        },
        "previews": previews,
        "checks": {
            "puzzles_reproved": proof["puzzles_reproved"],
            "puzzles_json_equals_paperback_build_info": True,
            "fingerprints_equal_paperback_registry": proof["fingerprints"],
            "registry_written": False,
            "interior_print_ready": True,
            "cover_print_ready": True,
            "metadata_rules": True,
        },
    }
    write_json(os.path.join(folder, "build-info.json"), info)
    say("%s hardcover: %d pages, cover %.4f x %.4f in, royalty %.2f USD per copy at %.2f USD" % (
        slug, pages, cover["width_in"], cover["height_in"],
        meta["price"]["royalty_per_copy_usd"], meta["price"]["list_price_usd"]))
    return info


def write_handover(folder):
    """The owner's page for the paperbacks in `folder` (handover-he.md beside them)."""
    from puzzlebooks import handover

    try:
        path = handover.write_paperback_page(folder)
    except ValueError as error:
        raise SystemExit(str(error))
    say("owner page: %s" % os.path.relpath(path, folder))
    return path


def build_extras(args):
    """A+ Content, prices for every marketplace, series and author page texts and the
    owner's addendum, from the paperbacks in --from and the hardcovers in --out."""
    from puzzlebooks import extras

    return extras.build(args.from_dir, args.out, args.author, args.series or None,
                        font_dir=args.font_dir, log=say)


def repository_root(here):
    """The git checkout this project lives in, or the project folder if there is none."""
    folder = here
    while True:
        if os.path.exists(os.path.join(folder, ".git")):
            return folder
        parent = os.path.dirname(folder)
        if parent == folder:
            return here
        folder = parent


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--book", default=None,
                        help="sudoku-ladder, birdwatcher, %s, sudoku-ladder-2, garden-nonograms, "
                             "or all (the three batch-1 products)" % PRINTABLE)
    parser.add_argument("--edition", default="paperback", choices=("paperback", "hardcover"),
                        help="hardcover: made from the finished paperback in --from")
    parser.add_argument("--extras", action="store_true",
                        help="A+ Content, marketplace prices, series, author page, addendum")
    parser.add_argument("--handover", action="store_true",
                        help="write the owner's page for the paperbacks in --out (handover-he.md)")
    parser.add_argument("--from", dest="from_dir", default=None,
                        help="folder of the finished paperbacks (read only)")
    parser.add_argument("--series", default="",
                        help="optional: the series name, checked against books/series.json")
    parser.add_argument("--pictures", default=None,
                        help="picture library for a nonogram book; default: PUZZLE_PICTURES")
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
    if args.handover and not args.book:
        write_handover(args.out)
        return 0
    if args.edition == "hardcover" or args.extras:
        root = repository_root(here)
        if not args.from_dir:
            raise SystemExit("give the folder of the finished paperbacks with --from")
        args.from_dir = os.path.abspath(args.from_dir)
        for name, path in (("--out", args.out), ("--from", args.from_dir)):
            if os.path.commonpath([root, path]) == root:
                raise SystemExit("%s must be outside the repository" % name)
        if os.path.commonpath([args.from_dir, args.out]) == args.from_dir:
            raise SystemExit("--out must not be inside --from: the paperback folder stays as it is")
        if args.extras:
            build_extras(args)
            return 0
        slugs = ["sudoku-ladder", "birdwatcher"] if args.book == "all" else [args.book]
        for slug in slugs:
            if slug not in ("sudoku-ladder", "birdwatcher"):
                raise SystemExit("no hardcover is defined for %s" % slug)
            build_hardcover(slug, args)
        return 0
    if not args.book:
        raise SystemExit("give --book (or --extras or --handover)")
    order = ["sudoku-ladder", "birdwatcher", PRINTABLE] if args.book == "all" else [args.book]
    for slug in order:
        if slug == PRINTABLE:
            build_printable(args)
        else:
            build_book(slug, args)
    if args.book == "all" or args.handover:
        write_handover(args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
