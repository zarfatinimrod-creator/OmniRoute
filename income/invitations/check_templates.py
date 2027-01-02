#!/usr/bin/env python3
"""Render every template's sample (fictional details) in Status, chat and print, run the fit check.

    python3 check_templates.py --out DIR [--templates a,b] [--formats status,chat,print] [--sheet]

Writes DIR/<template>_<format>.png (print as a 150 dpi preview of the real PDF), DIR/templates-report.json,
and with --sheet contact sheets DIR/contact-sheet-N.png, three designs each (needs Pillow). Exit 1 if any fit check fails.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from invite import JS_DIR, media, page, samples, templates  # noqa: E402
from invite import order as order_mod  # noqa: E402
from render import run_driver  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--templates", default="")
    ap.add_argument("--formats", default="status,chat,print")
    ap.add_argument("--sheet", action="store_true")
    ap.add_argument("--proof", action="store_true")
    args = ap.parse_args(argv)
    tids = [t for t in args.templates.split(",") if t] or sorted(templates.T)
    fmts = [x for x in args.formats.split(",") if x]
    os.makedirs(args.out, exist_ok=True)
    work = os.path.join(args.out, "_work")
    os.makedirs(work, exist_ok=True)
    job = {"fitScript": os.path.join(JS_DIR, "fit.js"), "pages": []}
    warnings = {}
    for tid in tids:
        view, warns = order_mod.build_view(samples.SAMPLES[tid])
        warnings[tid] = warns
        for fmt in fmts:
            html, _ = page.build(view, fmt, proof=args.proof)
            hp = os.path.join(work, f"{tid}_{fmt}.html")
            with open(hp, "w", encoding="utf-8") as fh:
                fh.write(html)
            g = page.geometry(fmt)
            entry = {"id": f"{tid}:{fmt}", "html": hp, "width": g["W"], "height": g["H"]}
            if fmt == "print":
                entry["pdf"] = {
                    "path": os.path.join(work, f"{tid}_print.pdf"),
                    "width": f"{page.PRINT_PAGE_MM[0]}mm",
                    "height": f"{page.PRINT_PAGE_MM[1]}mm",
                }
            else:
                entry["png"] = os.path.join(args.out, f"{tid}_{fmt}.png")
            job["pages"].append(entry)
    res = run_driver(job, work)
    bad = 0
    rows = []
    for pg in res["pages"]:
        tid, fmt = pg["id"].split(":")
        if fmt == "print":
            pdf = os.path.join(work, f"{tid}_print.pdf")
            info = media.finish_pdf(pdf)
            media.pdf_preview(pdf, os.path.join(args.out, f"{tid}_print.png"), dpi=150)
            if info["problems"]:
                pg["fit"]["fails"] += info["problems"]
                pg["fit"]["ok"] = False
        ok = pg["fit"]["ok"] and not pg["consoleErrors"]
        bad += 0 if ok else 1
        rows.append({"template": tid, "format": fmt, "ok": ok, "k": pg["fit"]["k"], "fails": pg["fit"]["fails"],
                     "console": pg["consoleErrors"]})
        print(f"{tid:20s} {fmt:7s} {'ok' if ok else 'FAIL'}  k={pg['fit']['k']}")
        for fl in pg["fit"]["fails"] + pg["consoleErrors"]:
            print(f"    - {fl}")
    with open(os.path.join(args.out, "templates-report.json"), "w", encoding="utf-8") as fh:
        json.dump({"rows": rows, "warnings": warnings}, fh, ensure_ascii=False, indent=2)
    if args.sheet:
        contact_sheet(args.out, tids, fmts)
    print(f"{len(rows) - bad}/{len(rows)} renders passed the fit check")
    return 1 if bad else 0


def contact_sheet(out, tids, fmts, thumb_h=640):
    try:
        from PIL import Image
    except ImportError:
        print("Pillow not installed; no contact sheet")
        return
    cols = len(fmts)
    tiles = []
    for tid in tids:
        row = []
        for fmt in fmts:
            p = os.path.join(out, f"{tid}_{fmt}.png")
            im = Image.open(p).convert("RGB")
            im.thumbnail((10000, thumb_h))
            row.append(im)
        tiles.append(row)
    widths = [max(r[c].width for r in tiles) for c in range(cols)]
    pad = 16
    W = sum(widths) + pad * (cols + 1)
    per = 3
    for start in range(0, len(tiles), per):
        chunk = tiles[start:start + per]
        H = (thumb_h + pad) * len(chunk) + pad
        sheet = Image.new("RGB", (W, H), (60, 60, 60))
        y = pad
        for r in chunk:
            x = pad
            for c, im in enumerate(r):
                sheet.paste(im, (x, y))
                x += widths[c] + pad
            y += thumb_h + pad
        sheet.save(os.path.join(out, f"contact-sheet-{start // per + 1}.png"))


if __name__ == "__main__":
    sys.exit(main())
