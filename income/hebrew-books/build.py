#!/usr/bin/env python3
"""Build the Hebrew-learner books.

  python3 build.py --book all --out OUT_DIR --author "PEN NAME" --data-dir DATA_DIR --seed N

Book 1 (Biblical Hebrew Word Search) goes to OUT_DIR/biblical-word-search/, Book 2
(Alef-Bet Step by Step) to OUT_DIR/alef-bet/, licences and credits to OUT_DIR/sources/.
DATA_DIR caches the pinned downloads (or set HEBBOOKS_DATA); nothing is written inside this
folder. The seed may come from the HEBBOOKS_SEED environment variable instead; it has no
default, and the seed of a published book is kept outside the repository. A seed below 2**64
is refused: the generator and a printed grid are public, so a short seed can be found by trying
every value. Make one with:  python3 -c "import secrets; print(secrets.randbits(128))"
Check the result with:  python3 verify.py OUT_DIR
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from hebbooks import book1, book2, covers, data, hebtext, meta, strokes  # noqa: E402

# The grids are public and the generator is public, so the seed is the only secret: it must
# be too large to find by trying every value.
MIN_SEED = 2 ** 64

LIBERATION_DOC = ("/usr/share/doc/fonts-liberation2/copyright",
                  "/usr/share/doc/fonts-liberation/copyright")


def fingerprint(rows):
    """Same recipe as the puzzle-books word-search registry, UTF-8 for Hebrew."""
    return hashlib.sha256(("wordsearch:" + "/".join(rows)).encode("utf-8")).hexdigest()


def build_book1(args, fonts, out):
    folder = os.path.join(out, book1.SLUG)
    ctx, puzzles, path, pages = book1.build(args.data_dir, folder, args.author, fonts,
                                            seed=args.seed, fetch=not args.no_fetch)
    record_path = os.path.join(folder, "puzzles.json")
    with open(record_path, encoding="utf-8") as handle:
        record = json.load(handle)
    for p in record["puzzles"]:
        p["fingerprint"] = fingerprint(p["grid"])
    record["pages"] = pages
    with open(record_path, "w", encoding="utf-8") as out_file:
        json.dump(record, out_file, ensure_ascii=False, indent=1)
    cover = covers.book1(os.path.join(folder, "cover.pdf"), book1, puzzles, ctx, args.author,
                         fonts, pages)
    covers.preview(cover["path"], cover["geometry"], os.path.join(folder, "preview.png"))
    themed = sum(1 for p in puzzles if p["part"] == 2)
    description = meta.description1(len(puzzles), len(ctx.core), themed,
                                    (len(ctx.short) + 24) // 25)
    extra = ["", "## Built from",
             "- %d puzzles (%d core, %d themed), %d core words, %d short words, %d listed "
             "words in all" % (len(puzzles), len(puzzles) - themed, themed, len(ctx.core),
                               len(ctx.short), len(ctx.all_ids)),
             "- The %d core words cover %s of the %d counted word tokens of the Hebrew Bible "
             "(computed from the pinned morphhb files)." % (len(ctx.core), book1._share(ctx),
                                                            ctx.token_total)]
    text = meta.render(book1, meta.BOOK1, description, pages, args.author, extra)
    with open(os.path.join(folder, "metadata.md"), "w", encoding="utf-8") as handle:
        handle.write(text)
    _write_json(os.path.join(folder, "cover.json"), _cover_record(cover, pages))
    return {"pages": pages, "puzzles": len(puzzles), "folder": folder}


def build_book2(args, fonts, out):
    folder = os.path.join(out, book2.SLUG)
    path, pages, kit = book2.render(folder, args.author, fonts, seed=args.seed)
    cover = covers.book2(os.path.join(folder, "cover.pdf"), book2, path, args.author, fonts,
                         pages, kit.letters, kit.table)
    covers.preview(cover["path"], cover["geometry"], os.path.join(folder, "preview.png"))
    tmp = tempfile.mkdtemp(prefix="hebsheet-")
    try:
        samples = [("page %d: %s" % (n, label), _render(path, n, 70, tmp))
                   for n, label in SAMPLE_PAGES]
        sheet_covers = [(book2.TITLE + " cover", _render(cover["path"], 1, 60, tmp))]
        book1_cover = os.path.join(out, book1.SLUG, "cover.pdf")
        if os.path.exists(book1_cover):
            sheet_covers.append((book1.TITLE + " cover", _render(book1_cover, 1, 60, tmp)))
        book2.contact_sheet(folder, args.author, fonts, samples, sheet_covers)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    text = meta.render(book2, meta.BOOK2, meta.description2(pages), pages, args.author)
    with open(os.path.join(folder, "metadata.md"), "w", encoding="utf-8") as handle:
        handle.write(text)
    _write_json(os.path.join(folder, "cover.json"), _cover_record(cover, pages))
    return {"pages": pages, "folder": folder}


SAMPLE_PAGES = [(7, "meet the letter"), (8, "trace"), (9, "write and find"),
                (22, "review"), (105, "connect the dots"), (111, "word search")]


def _render(pdf, page, dpi, folder):
    """PNG of one PDF page (pdftoppm), for the owner's contact sheet."""
    stem = os.path.join(folder, "%s-%d" % (os.path.basename(os.path.dirname(pdf)), page))
    subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-singlefile", "-f", str(page), "-l",
                    str(page), pdf, stem], check=True)
    return stem + ".png"


def _cover_record(cover, pages):
    g = cover["geometry"]
    keep = {k: v for k, v in g.items() if isinstance(v, (int, float))}
    keep["barcode"] = list(g["barcode"])
    record = {"pages": pages, "geometry": keep, "spine_text": cover["spine"],
              "text_inset_in": cover["text_inset_in"]}
    if "spine_wrap_in" in cover:
        record["spine_wrap_in"] = cover["spine_wrap_in"]
    return record


def _write_json(path, value):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=1)


def write_sources(args, out):
    folder = os.path.join(out, "sources")
    os.makedirs(folder, exist_ok=True)
    for name in ("morphhb-LICENSE.md", "HebrewLexicon-readme.md", "NotoSansHebrew-OFL.txt",
                 "NotoSerifHebrew-OFL.txt"):
        shutil.copyfile(os.path.join(args.data_dir, name), os.path.join(folder, name))
    for doc in LIBERATION_DOC:
        if os.path.exists(doc):
            shutil.copyfile(doc, os.path.join(folder, "Liberation-fonts-copyright.txt"))
            break
    lines = ["# name\tsource url\tSHA-256"]
    for name, url, digest in data.pins():
        lines.append("%s\t%s\t%s" % (name, url, digest))
    with open(os.path.join(folder, "pins.tsv"), "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    credits = """# Credits and licences

## Data (Book 1)
- Open Scriptures Hebrew Bible, morphhb (https://github.com/openscriptures/morphhb), commit
  %s: Westminster Leningrad Codex text (public domain) with lemma and morphology data,
  licensed CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Used: lemma (Strong's
  number) of every word, to count how often each word occurs, and the consonant frequencies
  used to fill the grids. Licence file: morphhb-LICENSE.md.
- Open Scriptures HebrewLexicon (https://github.com/openscriptures/HebrewLexicon), commit
  %s: Strong's Hebrew dictionary as XML (Strong's text public domain; the XML data CC BY
  4.0). Used: pointed headwords, transliterations, parts of speech and the words of the
  English meanings. Readme: HebrewLexicon-readme.md.
- Changes: the counts, word lists, grid forms, transliterations and short glosses printed in
  the book were derived from these files by the build code; glosses use only words found in
  each Strong's entry.

## Fonts (both books)
- Noto Sans Hebrew and Noto Serif Hebrew (google/fonts commit %s), SIL Open Font License
  1.1: NotoSansHebrew-OFL.txt, NotoSerifHebrew-OFL.txt. Static instances are cut from the
  variable fonts at build time, with overlapping contours merged; Hebrew is drawn as
  outlines.
- Liberation Sans and Liberation Serif 2.1.5, SIL Open Font License 1.1 (embedded in the
  PDFs): Liberation-fonts-copyright.txt.

## Pictures
- Every picture, dot picture, arrow and grid in both books and on both covers was drawn by
  the build code. No image files, stock art or third-party drawings are used.

## Software
- uharfbuzz (Apache-2.0), fontTools (MIT), skia-pathops (BSD-3-Clause), reportlab (BSD),
  Pillow (MIT-CMU) and poppler pdftoppm (GPL, run as a separate program).
""" % (data.MORPHHB_COMMIT, data.LEXICON_COMMIT, data.FONTS_COMMIT)
    with open(os.path.join(folder, "CREDITS.md"), "w", encoding="utf-8") as handle:
        handle.write(credits)
    return folder


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--book", choices=("biblical", "alefbet", "all"), default="all")
    parser.add_argument("--out", required=True)
    parser.add_argument("--author", required=True, help="the pen name printed as author")
    parser.add_argument("--data-dir", default=os.environ.get("HEBBOOKS_DATA"))
    parser.add_argument("--seed", default=os.environ.get("HEBBOOKS_SEED"),
                        help="random seed, a whole number (or the HEBBOOKS_SEED environment "
                             "variable); the same seed gives the same books")
    parser.add_argument("--hardcover", action="store_true",
                        help="Book 1 hardcover cover (not built yet: after paperback approval)")
    parser.add_argument("--no-fetch", action="store_true",
                        help="fail instead of downloading missing pinned files")
    args = parser.parse_args(argv)
    if not args.data_dir:
        parser.error("pass --data-dir or set HEBBOOKS_DATA")
    if args.seed is None or not str(args.seed).strip().isdigit():
        parser.error("pass --seed N or set HEBBOOKS_SEED to a whole number")
    args.seed = int(str(args.seed).strip())
    if args.seed < MIN_SEED:
        parser.error("the seed is too short to keep the grids private: use a whole number of "
                     "at least 2**64, for example python3 -c \"import secrets; "
                     "print(secrets.randbits(128))\"")
    out = os.path.abspath(args.out)
    for path in (out, os.path.abspath(args.data_dir)):
        if path == HERE or path.startswith(HERE + os.sep):
            parser.error("%s is inside the code folder; write products elsewhere" % path)
    os.makedirs(out, exist_ok=True)
    data.ensure(args.data_dir, fetch=not args.no_fetch)
    fonts = hebtext.Fonts(args.data_dir)
    faults = strokes.check_all(fonts["sans-700"])[0]
    if faults:
        raise SystemExit("stroke data faults:\n  " + "\n  ".join(faults))
    done = {}
    if args.book in ("biblical", "all"):
        done["biblical"] = build_book1(args, fonts, out)
        if args.hardcover:
            print("hardcover: not built; it follows the owner's approval of the paperback")
    if args.book in ("alefbet", "all"):
        done["alefbet"] = build_book2(args, fonts, out)
    write_sources(args, out)
    for key, value in done.items():
        print("%s: %d pages -> %s" % (key, value["pages"], value["folder"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
