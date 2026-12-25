"""Build Easy Hebrew Stories, Level A1: both EPUBs, the cover, the metadata and the owner's
review files.

python3 build.py --source SRC --out OUT --data-dir DATA --author "PEN NAME" [--checked]

An empty author or the placeholder "Pen Name" is refused unless --draft is given; a draft
build is for checking only (verify.py fails it), never for upload.

SRC holds stories.json, forms.tsv, lemmas.tsv and names.tsv (or set $EHS_SOURCE); DATA is
the font cache (or $EHS_DATA); OUT receives the product files. All three must be outside
this repository. The build stops when the vocabulary checker reports an error.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

from ehs import CODE, PathError, cover, fonts, is_placeholder_author, meta, outside_repo, \
    pipeline, preview, source, vocab, xhtml


def parse(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--source", default=os.environ.get("EHS_SOURCE"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--data-dir", default=os.environ.get("EHS_DATA"))
    ap.add_argument("--author", required=True, help="the pen name printed on the book")
    ap.add_argument("--draft", action="store_true",
                    help="allow the placeholder author; the files are for checking, not upload")
    ap.add_argument("--checked", action="store_true",
                    help="a native Hebrew speaker has checked the text (adds that sentence)")
    ap.add_argument("--he-line-height", default="",
                    help="line-height for Hebrew story text, e.g. 1.5, if marks collide")
    ap.add_argument("--inner-cover", action="store_true",
                    help="also put the cover image in the EPUB manifest (no HTML cover page)")
    ap.add_argument("--skip-pdf", action="store_true", help="skip the Chromium PDFs")
    ap.add_argument("--png-dir", help="also render preview pages to PNG here (for checking)")
    return ap.parse_args(argv)


def write(path, data):
    mode = "wb" if isinstance(data, bytes) else "w"
    with open(path, mode, **({} if mode == "wb" else {"encoding": "utf-8"})) as handle:
        handle.write(data)


def credits_md(vf_hash):
    return "\n".join([
        "# Credits and licences", "",
        "- Hebrew font: Noto Serif Hebrew v2.004, Copyright 2022 The Noto Project Authors, SIL "
        "Open Font License 1.1 (OFL.txt in this folder and inside the EPUB at "
        "EPUB/fonts/OFL.txt). Static subset instances (wght 400 and 700) cut from the variable "
        "font with SHA-256 %s." % vf_hash,
        "- Cover Latin text: Liberation Serif Bold and Liberation Sans Bold (SIL OFL 1.1, "
        "system package fonts-liberation2).",
        "- Stories, glossaries, questions, translations and cover design: original, made for "
        "this book with an AI assistant.",
        "- No stock, scraped or third-party images; no audio.", ""])


def main(argv=None):
    args = parse(argv if argv is not None else sys.argv[1:])
    if is_placeholder_author(args.author) and not args.draft:
        sys.exit("refused: placeholder author (give the real pen name, or --draft)")
    try:
        src = outside_repo(args.source, "source")
        out = outside_repo(args.out, "output")
        data_dir = outside_repo(args.data_dir, "data")
    except PathError as exc:
        sys.exit("refused: %s" % exc)
    os.makedirs(os.path.join(out, "sources"), exist_ok=True)

    book = source.load(src)
    report = vocab.check(book)
    words = set(book.forms) | set(book.names)
    report["hspell_flags"] = vocab.hspell_flags(words)
    write(os.path.join(out, "vocab-report.json"), json.dumps(report, ensure_ascii=False, indent=1))
    if report["errors"]:
        for line in report["errors"][:40]:
            print("vocab error:", line)
        sys.exit("stopped: %d vocabulary errors (see vocab-report.json)" % len(report["errors"]))
    print("vocabulary: %(lemmas)d lemmas, %(tokens)d tokens, %(names)d names, 0 errors"
          % report["totals"])

    font_bytes, ofl, vf_hash = fonts.instances(data_dir)
    img = cover.draw(args.author, font_bytes[400], font_bytes[700])
    cover_path = os.path.join(out, "cover.jpg")
    cover.save(img, cover_path, os.path.join(out, "cover-thumb.png"))
    cover_report = cover.checks()
    cover_report["phrase"] = cover.PHRASE
    cover_report["iou_vs_chromium"], cover_report["mirror_iou"] = cover.crosscheck(font_bytes[700])
    write(os.path.join(out, "cover-report.json"), json.dumps(cover_report, ensure_ascii=False,
                                                             indent=1))
    with open(cover_path, "rb") as handle:
        cover_jpeg = handle.read() if args.inner_cover else None

    epubs = pipeline.make_epubs(book, args.author, font_bytes, ofl, args.checked,
                                args.he_line_height, cover_jpeg)
    for name, data in epubs.items():
        write(os.path.join(out, name), data)
    listing = meta.build(report["totals"]["lemmas"], len(epubs[pipeline.EPUB_FONT]), args.author,
                         args.checked)
    problems = meta.problems(listing)
    if problems:
        sys.exit("metadata problems: %s" % "; ".join(problems))
    write(os.path.join(out, "metadata.json"), json.dumps(listing, ensure_ascii=False, indent=1))
    write(os.path.join(out, "metadata.md"), meta.to_markdown(listing, book.questions,
                                                              draft=args.draft))

    rows = preview.word_rows(book)
    write(os.path.join(out, "review-words.csv"), preview.words_csv(rows))
    if not args.skip_pdf:
        ctx = xhtml.Context(book, args.author, font=True, ofl=ofl, checked=args.checked)
        preview.render_pdfs([
            (preview.preview_html(ctx, font_bytes), os.path.join(out, "preview-phone.pdf")),
            (preview.words_html(rows, font_bytes), os.path.join(out, "review-words.pdf")),
            (preview.sentences_html(book, font_bytes), os.path.join(out, "review-sentences.pdf")),
        ])
        if args.png_dir:
            png_dir = outside_repo(args.png_dir, "png")
            os.makedirs(png_dir, exist_ok=True)
            subprocess.run(["pdftoppm", "-r", "110", "-png",
                            os.path.join(out, "preview-phone.pdf"),
                            os.path.join(png_dir, "page")], check=True)

    write(os.path.join(out, "sources", "OFL.txt"), ofl)
    write(os.path.join(out, "sources", "CREDITS.md"), credits_md(vf_hash))
    shutil.copyfile(fonts.PINS, os.path.join(out, "sources", "pins.tsv"))
    log = {
        "author": args.author, "draft": args.draft, "checked": args.checked,
        "inner_cover": args.inner_cover,
        "he_line_height": args.he_line_height, "font_vf_sha256": vf_hash,
        "font_instances_sha256": {w: pipeline.sha256_bytes(b) for w, b in font_bytes.items()},
        "epub_sha256": {n: pipeline.sha256_bytes(d) for n, d in epubs.items()},
        "epub_bytes": {n: len(d) for n, d in epubs.items()},
    }
    write(os.path.join(out, "build-log.json"), json.dumps(log, indent=1))
    for name, data in epubs.items():
        print("%s  %d bytes  sha256 %s" % (name, len(data), log["epub_sha256"][name][:16]))
    print("cover: IoU vs Chromium %.4f, min contrast %.2f" % (
        cover_report["iou_vs_chromium"], cover_report["min_contrast"]))
    return 0


if __name__ == "__main__":
    sys.path.insert(0, CODE)
    sys.exit(main())
