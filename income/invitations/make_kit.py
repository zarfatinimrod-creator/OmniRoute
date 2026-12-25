#!/usr/bin/env python3
"""Build the sales kit: price sheet (image + text), order form, reply scripts, receipt wording,
revision/refund policy, AI note, spam rule, labelled samples, a sample reel and a numbered catalog.

    python3 make_kit.py --out DIR [--no-video]

Writes DIR/sales-kit/ and the owner's guide DIR/runbook-he.md. Every sample uses obviously fictional names and carries the label 'דוגמה'.
Exit 1 if any fit or video check fails.
"""

import argparse
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from invite import FONTS_DIR, JS_DIR, kit, media, samples, templates  # noqa: E402
from render import render, run_driver  # noqa: E402


def price_sheet(kit_dir, work):
    html_path = os.path.join(work, "price-sheet.html")
    with open(html_path, "w", encoding="utf-8") as fh:
        fh.write(kit.price_sheet_html())
    png = os.path.join(kit_dir, "price-sheet.png")
    job = {"fitScript": os.path.join(JS_DIR, "fit.js"),
           "pages": [{"id": "price", "html": html_path, "width": 1080, "height": 1920, "png": png}]}
    pg = run_driver(job, work)["pages"][0]
    problems = pg["fit"]["fails"] + pg["consoleErrors"]
    return problems


def catalog_sheets(cat_dir, thumbs, per_sheet=9, cols=3):
    """Numbered contact sheets (1080x1920) so a client can answer 'design number 4'."""
    from PIL import Image, ImageDraw, ImageFont

    font = ImageFont.truetype(os.path.join(FONTS_DIR, "heebo", "Heebo[wght].ttf"), 44)
    try:
        font.set_variation_by_axes([700])
    except (OSError, AttributeError):  # older Pillow / no variation support: regular weight is fine
        pass
    small = ImageFont.truetype(os.path.join(FONTS_DIR, "heebo", "Heebo[wght].ttf"), 30)
    out = []
    W, H, pad, top, label_h = 1080, 1920, 28, 140, 92
    rows = -(-per_sheet // cols)
    th = (H - top - pad - rows * label_h) // rows
    tw = th * 9 // 16
    left = (W - cols * tw - (cols - 1) * pad) // 2
    for s in range(0, len(thumbs), per_sheet):
        sheet = Image.new("RGB", (W, H), (36, 34, 32))
        d = ImageDraw.Draw(sheet)
        title = "העיצובים - כותבים בטופס את המספר"
        d.text((W // 2, 70), title, font=small, fill=(235, 225, 205), anchor="mm", direction="rtl")
        chunk = thumbs[s:s + per_sheet]
        for i, (num, path) in enumerate(chunk):
            r, c = divmod(i, cols)
            x = W - left - (c + 1) * tw - c * pad  # right to left, like Hebrew reading order
            y = top + r * (th + label_h)
            im = Image.open(path).convert("RGB").resize((tw, th))
            sheet.paste(im, (x, y))
            cx, cy = x + tw // 2, y + th + 44
            d.ellipse((cx - 32, cy - 32, cx + 32, cy + 32), fill=(196, 160, 98))
            d.text((cx, cy), str(num), font=font, fill=(30, 26, 22), anchor="mm")
        name = os.path.join(cat_dir, f"catalog-{s // per_sheet + 1}.png")
        sheet.save(name)
        out.append(name)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-video", action="store_true", help="skip the sample reel (faster)")
    args = ap.parse_args(argv)
    kit_dir = os.path.join(args.out, "sales-kit")
    sample_dir = os.path.join(kit_dir, "samples")
    cat_dir = os.path.join(kit_dir, "catalog")
    work = os.path.join(args.out, "_kit_work")
    for d in (kit_dir, sample_dir, cat_dir, work):
        os.makedirs(d, exist_ok=True)
    problems = []

    problems += [f"price sheet: {p}" for p in price_sheet(kit_dir, work)]

    sample_names = []
    thumbs = []
    for num, tid in enumerate(samples.CATALOG, 1):
        prefix = f"{num:02d}-{tid}"
        rep = render(samples.SAMPLES[tid], work, sample=True, only=("status",), prefix=prefix)
        for pg in rep["pages"]:
            problems += [f"{tid}: {x}" for x in pg["fit"]["fails"] + pg["consoleErrors"]]
        src = os.path.join(work, f"{prefix}_status_1080x1920.png")
        thumbs.append((num, src))
        if tid in samples.SALES:
            name = f"sample-{num:02d}-{samples.SAMPLES[tid]['event']}.png"
            shutil.copy(src, os.path.join(sample_dir, name))
            sample_names.append(name)
    catalog_sheets(cat_dir, thumbs)

    if not args.no_video:
        rep = render(samples.SAMPLES[samples.REEL], work, sample=True, only=("video",), prefix="reel")
        problems += [f"reel: {x}" for x in rep.get("video_problems", [])]
        name = "sample-reel-wedding.mp4"
        shutil.copy(os.path.join(work, "reel_video_1080x1920.mp4"), os.path.join(sample_dir, name))
        sample_names.append(name)

    for fname, text in kit.text_files(sample_names).items():
        with open(os.path.join(kit_dir, fname), "w", encoding="utf-8") as fh:
            fh.write(text)
    with open(os.path.join(args.out, "runbook-he.md"), "w", encoding="utf-8") as fh:
        fh.write(kit.runbook_text())
    for p in problems:
        print(f"problem: {p}")
    print(f"sales kit written to {kit_dir} ({len(sample_names)} samples)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
