"""Listing text for each pack: name, category, tags, description; the CSV and the paste sheet.

Creative Fabrica's product rules (help article 25796577543196, read 2026-12-06): no category
word in the name, formats listed in the description, no prices or discounts, no own licence
text, no contact details, correct category, AI-generated designs in the AI category. Title and
tag length limits are not published (UNVERIFIED), so names stay under 50 characters and packs
carry 12-15 tags."""

import csv
import io
import re

from . import HONEST_LINE
from .tiles import DPI, SHEET_PX

CATEGORY = "Backgrounds"
# category words Creative Fabrica adds itself or that name the product type; never in a name
NAME_BANNED = re.compile(
    r"\b(digital|papers?|backgrounds?|backdrops?|textures?|patterns?|graphics?|illustrations?|crafts?|"
    r"fonts?|svg|png|jpe?g|clip ?art|bundle|set of|pack)\b",
    re.I,
)
TEXT_BANNED = re.compile(
    r"(\$|\bprice|\bdiscount|\bsale\b|\bfree\b|\blicen[cs]e|\bcommercial use\b|https?://|www\.|@|"
    r"\bhand[- ]?(made|drawn|painted)\b|\bwatercolou?r\b|\bperfect\b|\bstunning\b|\bbest\b)",
    re.I,
)
TAG_RE = re.compile(r"^[a-z0-9][a-z0-9 ]{0,29}$")
MAX_NAME = 50


def name_for(pack):
    return pack.name


def colour_list(pack):
    return [c[0] for c in pack.colourways]


def ground_tags(pack):
    """The colour words of the six grounds (each names the main colour of one paper)."""
    out = []
    for _, word, _ in pack.colourways:
        if word not in out:
            out.append(word)
    return out


def tags_for(pack, max_tags=15):
    tags = list(pack.tags)
    for w in ground_tags(pack):
        if len(tags) >= max_tags:
            break
        if w not in tags:
            tags.append(w)
    return tags[:max_tags]


def tile_size_text(pack):
    w, h = pack.notes.get("tile_px", (1800, 1800))
    return "%d x %d px" % (w, h)


def description_for(pack):
    names = colour_list(pack)
    inches = SHEET_PX // DPI
    tw, th = pack.notes.get("tile_px", (1800, 1800))
    lines = [
        "%s: %s, in six coordinating colourways (%s)." % (pack.name, pack.motif, ", ".join(names[:-1]) + " and " + names[-1]),
        "",
        "Every paper repeats seamlessly: placed side by side, the copies join without a visible line.",
        "",
        "What you get (one ZIP file):",
        "- 6 JPG files, %d x %d px, %d x %d in at %d DPI, sRGB" % (SHEET_PX, SHEET_PX, inches, inches, DPI),
        "- 6 seamless PNG tiles, %d x %d px (%g x %g in at %d DPI), one per colourway, for pattern fills" % (tw, th, tw / DPI, th / DPI, DPI),
        "",
        "Ideas for use: %s." % pack.uses,
        "The files open in any program that reads JPG or PNG; no special software is needed.",
        "",
        HONEST_LINE,
    ]
    return "\n".join(lines)


def listing_problems(pack, tags=None, description=None):
    """Rule breaks in a pack's listing (empty list when clean)."""
    bad = []
    name = name_for(pack)
    tags = tags if tags is not None else tags_for(pack)
    description = description if description is not None else description_for(pack)
    if NAME_BANNED.search(name):
        bad.append("category word in name: " + name)
    if len(name) > MAX_NAME:
        bad.append("name longer than %d characters" % MAX_NAME)
    if not re.fullmatch(r"[A-Z][A-Za-z ]+", name):
        bad.append("name has characters other than letters and spaces")
    if HONEST_LINE not in description:
        bad.append("honest line missing")
    for word in ("JPG", "PNG", "%d x %d px" % (SHEET_PX, SHEET_PX), "%d DPI" % DPI, "seamless"):
        if word not in description:
            bad.append("description lacks " + word)
    m = TEXT_BANNED.search(description)
    if m:
        bad.append("banned word in description: " + m.group(0))
    if not 10 <= len(tags) <= 15:
        bad.append("tag count %d not in 10-15" % len(tags))
    if len(set(tags)) != len(tags):
        bad.append("repeated tag")
    for t in tags:
        if not TAG_RE.fullmatch(t):
            bad.append("tag format: " + t)
        if TEXT_BANNED.search(t):
            bad.append("banned word in tag: " + t)
    return bad


CSV_HEADER = ["pack", "generator", "name", "category", "tags", "description", "zip", "preview_1_grid",
              "preview_2_repeat", "preview_3_mockup", "preview_4_swatch", "colourways", "files_in_zip"]


def rows(packs, zips, previews, files):
    out = []
    for p in packs:
        out.append([
            p.pid, p.generator, name_for(p), CATEGORY, ", ".join(tags_for(p)), description_for(p), zips[p.pid],
            *previews[p.pid], ", ".join(colour_list(p)), " | ".join(files[p.pid]),
        ])
    return out


def to_csv(packs, zips, previews, files):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(CSV_HEADER)
    for r in rows(packs, zips, previews, files):
        w.writerow(r)
    return buf.getvalue()


def paste_sheet(packs, zips, previews, upload_days):
    """Markdown the owner copies from, field by field, in upload order."""
    out = [
        "# Creative Fabrica paste sheet",
        "",
        "One block per product, in upload order. Copy each field exactly as written.",
        "Category for every product: **%s**. If the form offers an AI category or an AI checkbox, choose it as well." % CATEGORY,
        "Preview images: upload them in the order 1, 2, 3, 4 (image 1 is the cover).",
        "",
    ]
    for p in packs:
        out += [
            "---",
            "",
            "## %s (%s)" % (name_for(p), upload_days[p.pid]),
            "",
            "Product name:",
            "",
            "```",
            name_for(p),
            "```",
            "",
            "Tags (one at a time, or comma separated if the field accepts that):",
            "",
            "```",
            ", ".join(tags_for(p)),
            "```",
            "",
            "Description:",
            "",
            "```",
            description_for(p),
            "```",
            "",
            "Download file: `zips/%s`" % zips[p.pid],
            "",
            "Preview images:",
            "",
        ]
        for n, f in enumerate(previews[p.pid], 1):
            out.append("%d. `previews/%s`" % (n, f))
        out.append("")
    return "\n".join(out)
