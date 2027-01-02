"""Listing texts per pack: listing.csv (one row) and paste-sheet.md (every field in the order
of the product editor), plus products/listings.csv with all six rows.

Rules the texts keep: plain English, no exclamation marks, no praise words, the formats and
sizes as built, "mock-ups not included", and the honest line about how the art was made."""

import csv
import io
import json
import os

from . import files, previews
from .packs import PRICES

HONEST = "Drawn by original code written with an AI coding assistant; no image-generation model."
CATEGORY = "Graphics"
SUBCATEGORY = "Patterns"
AI_ANSWER = "Yes"
KIND = {
    "cm1": "floral and botanical",
    "cm2": "dark floral and starry",
    "cm3": "coastal line and wave",
    "cm4": "mid-century geometric",
    "cm5": "confetti and playful shape",
    "cm6": "earthy boho",
}
SOFTWARE = ("Checked in Chromium 153 (web browser engine) and Inkscape 1.2.2. Not tested in "
            "Adobe Photoshop, Adobe Illustrator, Affinity, Procreate, Canva or other programs. "
            "A program that can fill an area with a repeating image or vector tile should work, "
            "but only the two above were checked.")
FIELDS = ["pack_id", "title", "category", "subcategory", "zip_file", "price_personal_usd",
          "price_commercial_usd", "price_extended_commercial_usd", "ai_question_answer", "tags",
          "description", "meta_title", "meta_description"] + \
    ["preview_%d" % i for i in range(1, 6)] + ["alt_%d" % i for i in range(1, 6)]


def description(pack, designs):
    names = ", ".join("%02d %s" % (d["index"], d["name"]) for d in designs)
    pal = ", ".join("%s %s" % (n, h.upper()) for n, h in pack.palette.items())
    return "\n".join([
        "%s: 12 seamless %s patterns. The pack holds %s." % (pack.name, KIND[pack.pid], pack.theme),
        "",
        "What you get",
        "- 12 seamless pattern tiles, each as JPG (3600 x 3600 px, 300 DPI, sRGB), "
        "PNG (1200 x 1200 px, 300 DPI, sRGB) and SVG (vector, scales to any size).",
        "- Help.pdf with the contents, sizes, palette HEX codes and how to use a seamless tile.",
        "- One ZIP file with the JPG, PNG and SVG folders.",
        "",
        "Patterns: %s." % names,
        "",
        "Palette: %s." % pal,
        "",
        "Uses: %s." % pack.uses,
        "",
        "Software: %s" % SOFTWARE,
        "",
        "Mock-ups not included. The gift wrap and notebook previews are drawn in code to show "
        "the patterns in use.",
        "",
        HONEST,
    ])


def alt_texts(pack, designs):
    hero = designs[previews.PICKS[pack.pid]["hero"]]["name"]
    alts = [
        "%s cover with 12 %s seamless pattern swatches" % (pack.name, KIND[pack.pid]),
        "%s pattern shown as a 3 x 3 seamless repeat" % hero,
        "Gift boxes wrapped in three %s patterns, mock-up drawn in code" % pack.name,
        "Two notebooks and a card with %s patterns, mock-up drawn in code" % pack.name,
        "%s palette of eight colours with HEX codes and the file list" % pack.name,
    ]
    for a in alts:
        if not 20 <= len(a) <= 100:
            raise ValueError("alt text length %d: %s" % (len(a), a))
    return alts


def meta_description(pack):
    s = "12 seamless %s patterns as JPG 3600 px, PNG 1200 px and SVG vector tiles, with palette HEX codes." % KIND[pack.pid]
    if len(s) > 155:
        raise ValueError("meta description too long: %d" % len(s))
    return s


def row(pack, designs, rel_previews):
    return dict(
        pack_id=pack.pid, title=pack.title, category=CATEGORY, subcategory=SUBCATEGORY,
        zip_file=files.zip_name(pack),
        price_personal_usd=PRICES["Personal"], price_commercial_usd=PRICES["Commercial"],
        price_extended_commercial_usd=PRICES["Extended Commercial"],
        ai_question_answer=AI_ANSWER, tags=", ".join(pack.tags),
        description=description(pack, designs), meta_title=pack.title,
        meta_description=meta_description(pack),
        **{"preview_%d" % (i + 1): p for i, p in enumerate(rel_previews)},
        **{"alt_%d" % (i + 1): a for i, a in enumerate(alt_texts(pack, designs))},
    )


def write_csv(path, rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow(r)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(buf.getvalue())


def paste_sheet(pack, r):
    lines = [
        "# %s - paste sheet" % pack.name,
        "",
        "Copy each field into the Creative Market product editor in this order. Text in a box is",
        "pasted as it is.",
        "",
        "## 1. Product file",
        "",
        "Upload `%s` (in this folder)." % r["zip_file"],
        "",
        "## 2. Title",
        "",
        "```", r["title"], "```",
        "",
        "## 3. Category",
        "",
        "%s > %s" % (CATEGORY, SUBCATEGORY),
        "",
        "## 4. Prices (USD)",
        "",
        "- Personal: %s" % r["price_personal_usd"],
        "- Commercial: %s" % r["price_commercial_usd"],
        "- Extended Commercial: %s" % r["price_extended_commercial_usd"],
        "",
        "## 5. Description",
        "",
        "```", r["description"], "```",
        "",
        "## 6. Images (in this order) and their alt text",
        "",
    ]
    for i in range(1, 6):
        lines += ["%d. `%s`" % (i, os.path.basename(r["preview_%d" % i])), "", "   ```",
                  "   " + r["alt_%d" % i], "   ```", ""]
    lines += [
        "## 7. Tags (type each one and press Enter)",
        "",
        "```", r["tags"], "```",
        "",
        "## 8. AI question",
        "",
        "\"Was this product or one of its key features primarily created using generative "
        "artificial intelligence tools?\" Answer: **%s**. The description says how the art was made." % r["ai_question_answer"],
        "",
        "## 9. Search engine listing (optional)",
        "",
        "Title:", "", "```", r["meta_title"], "```", "",
        "Meta description:", "", "```", r["meta_description"], "```",
        "",
    ]
    return "\n".join(lines)


def build_texts(packs, sel, pth, log=print):
    rows = []
    for pack in packs:
        designs = files.designs_of(pack, sel)
        dest = os.path.join(pth["products"], pack.slug)
        os.makedirs(dest, exist_ok=True)
        rel = ["previews/%s-%s.jpg" % (pack.slug, n) for n in previews.NAMES]
        r = row(pack, designs, rel)
        rows.append(r)
        write_csv(os.path.join(dest, "listing.csv"), [r])
        with open(os.path.join(dest, "paste-sheet.md"), "w", encoding="utf-8") as fh:
            fh.write(paste_sheet(pack, r))
    names = [r["title"] for r in rows]
    if len(set(names)) != len(names):
        raise SystemExit("listing titles are not distinct")
    write_csv(os.path.join(pth["products"], "listings.csv"), rows)
    with open(os.path.join(pth["work"], "texts.json"), "w", encoding="utf-8") as fh:
        json.dump(rows, fh, indent=1, ensure_ascii=False)
    log("texts done: %d listings" % len(rows))
