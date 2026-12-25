#!/usr/bin/env python3
"""Build the three products into OUT_DIR (outside the repository).

    python3 build.py --out /path/to/out [--brand "שם המותג"] [--only budget]

Per product: <slug>.xlsx, <slug>-lite.xlsx, <slug>-guide.pdf, <slug>-guide-lite.pdf,
cover.png, cover-lite.png, thumb.png, preview-1.png, preview-2.png, listing.md,
listing-lite.md, post.md.
Working files (sample-filled copies, sheet renders, fonts) go to OUT_DIR/.work and .fonts.
"""
import argparse
import os
import sys

sys.dont_write_bytecode = True  # a build writes nothing inside the code folder

from hebprod import budget, media, office, soldier, texts, wedding  # noqa: E402
from hebprod import config as c  # noqa: E402

MODULES = {"budget": budget, "wedding": wedding, "soldier": soldier}
# Which sheet each picture shows, and how wide (px) the render is drawn inside its frame.
# "lite_guide": how wide the lite file's sheet is drawn in its own guide.
SHOTS = {
    "budget": {"cover": ("ינואר", 1180), "lite": ("חודש", 1180), "lite_guide": 1560,
               "previews": [("ינואר", 1560), ("שנתי", 1310)]},
    "wedding": {"cover": ("לוח בקרה", 1180), "lite": ("לוח בקרה", 1000), "lite_guide": 1192,
                "previews": [("לוח בקרה", 1192), ("מוזמנים", 1192)]},
    "soldier": {"cover": ("הנתונים שלי", 900), "lite": ("הנתונים שלי", 900), "lite_guide": 930,
                "previews": [("הנתונים שלי", 930), ("שנה ראשונה", 1500)]},
}


def write(path, text):
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def sheet_images(sheet_names, workbook_path, work):
    """{sheet name: trimmed PNG render}; the workbook prints exactly one page per sheet."""
    pages = office.render_pages(workbook_path, os.path.join(work, "render"), dpi=200)
    if len(pages) != len(sheet_names):
        raise SystemExit(f"{workbook_path}: {len(pages)} pages for {len(sheet_names)} sheets")
    for page in pages:
        media.trim(page)
    return dict(zip(sheet_names, pages))


def build_product(slug, out, brand, font):
    module = MODULES[slug]
    folder, work = os.path.join(out, slug), os.path.join(out, ".work")
    os.makedirs(folder, exist_ok=True)
    os.makedirs(work, exist_ok=True)

    sold = {"full": os.path.join(folder, f"{slug}.xlsx"),
            "lite": os.path.join(folder, f"{slug}-lite.xlsx")}
    samples = {"full": os.path.join(work, f"{slug}-sample.xlsx"),
               "lite": os.path.join(work, f"{slug}-lite-sample.xlsx")}
    for variant in ("full", "lite"):
        module.build(variant, brand).save(sold[variant])
        module.build(variant, brand, sample=True, preview=True).save(samples[variant])

    # LibreOffice recalculates every file; any error value stops the build.
    checked = office.recalc([*sold.values(), *samples.values()], os.path.join(work, "recalc"))
    errors = [(path, office.error_cells(path)) for path in checked]
    if any(found for _, found in errors):
        raise SystemExit(f"formula errors in {slug}: {[e for e in errors if e[1]]}")

    # Real renders of the sample-filled workbooks: one page per sheet.
    images = sheet_images(module.build("full", sample=True).sheetnames, samples["full"], work)
    lite_images = sheet_images(module.build("lite", sample=True).sheetnames, samples["lite"], work)

    shots, text = SHOTS[slug], texts.PRODUCTS[slug]
    (cover_sheet, cover_zoom), (lite_sheet, lite_zoom) = shots["cover"], shots["lite"]
    jobs = [("cover", media.cover(slug, font, images[cover_sheet], cover_zoom, brand),
             os.path.join(folder, "cover.png"), (1280, 720)),
            ("cover-lite", media.cover(slug, font, lite_images[lite_sheet], lite_zoom, brand,
                                       lite=True),
             os.path.join(folder, "cover-lite.png"), (1280, 720)),
            ("thumb", media.thumb(slug, font), os.path.join(folder, "thumb.png"), (600, 600))]
    for i, ((sheet, zoom), (_, caption)) in enumerate(zip(shots["previews"], text["previews"]),
                                                      start=1):
        jobs.append((f"preview-{i}", media.preview(slug, font, images[sheet], zoom, caption),
                     os.path.join(folder, f"preview-{i}.png"), (1280, 720)))
    zooms = [round(zoom / 1192 * 100) for _, zoom in shots["previews"]]
    jobs.append(("guide", media.guide(slug, font, images, brand, zooms),
                 os.path.join(folder, f"{slug}-guide.pdf"), None))
    lite_zoom = [round(shots["lite_guide"] / 1192 * 100)]
    jobs.append(("guide-lite", media.guide(slug, font, lite_images, brand, lite_zoom, lite=True),
                 os.path.join(folder, f"{slug}-guide-lite.pdf"), None))
    media.run([(f"{slug}-{name}", page, target, size) for name, page, target, size in jobs],
              os.path.join(work, "html"))

    write(os.path.join(folder, "listing.md"), texts.listing(slug))
    write(os.path.join(folder, "listing-lite.md"), texts.listing_lite(slug))
    write(os.path.join(folder, "post.md"), texts.post(slug))
    return folder


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=os.environ.get("HEBPROD_OUT"),
                        help="output folder (or the HEBPROD_OUT environment variable)")
    parser.add_argument("--brand", default=c.BRAND, help="neutral brand name written in the files")
    parser.add_argument("--only", choices=sorted(MODULES), help="build one product")
    args = parser.parse_args(argv)
    if not args.out:
        parser.error("--out is required")
    out = os.path.abspath(args.out)
    repo = os.path.dirname(os.path.abspath(__file__))
    if os.path.commonpath([out, repo]) == repo:
        parser.error("the output folder must be outside the code folder")
    if not office.available():
        parser.error("LibreOffice (soffice) is needed to check and render the workbooks")
    font = media.ensure_fonts(os.path.join(out, ".fonts"))
    for slug in ([args.only] if args.only else MODULES):
        print("built", build_product(slug, out, args.brand, font))
    return 0


if __name__ == "__main__":
    sys.exit(main())
