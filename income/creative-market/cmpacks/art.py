"""Draw one design: run a generator with its own random stream, write the SVG, and make the
square tile a pack file needs.

Generator ids: a design-catalog pattern id (QG03, PG01, SS06, CF02, GR05, ...) or a GEO-* id
from cmpacks.geo. design-catalog's CF tiles are 4800 x 3200; two across and three down make a
square tile of 9600 x 9600 with one ground rectangle under all six copies."""

import random
import re

from . import geo

CF_REPEAT = (2, 3)
# design-catalog generators whose drawing has a known flaw at print size (found by the
# Spoonflower build): QG03 leaves sliver wedges at arc joins, PG03 fronds knot together,
# PG05 stems show through the seed heads. The packs do not use them.
AVOID = {"QG03", "PG03", "PG05"}


def is_cf(gen):
    return gen.startswith("CF")


def stream(seed, *parts):
    return random.Random(":".join(["cm", str(seed)] + [str(p) for p in parts]))


def generator(gen):
    if gen in geo.GENERATORS:
        return geo.GENERATORS[gen]
    from designcat import registry

    reg = registry.load_all()
    spec = reg.get(gen)
    if spec is None or spec.kind != "pattern":
        raise KeyError("not a seamless pattern generator: %s" % gen)
    return spec.fn


def source_palette(gen):
    """The colours a generator draws with ({name: hex})."""
    if gen in geo.GENERATORS:
        return dict(geo.ROLES)
    from designcat import palettes

    return dict(getattr(palettes, gen[:2]))


def draw(gen, rng):
    """(svg text, width, height, notes) of one tile drawn by `gen`."""
    art = generator(gen)(rng)
    doc = art.doc
    return doc.to_string(), doc.width, doc.height, dict(getattr(art, "notes", {}) or {})


BG_GROUP = re.compile(r'<g id="background">\s*(<path[^>]*/>)\s*</g>\n?')


def square_tile(svg_text, width, height):
    """A square SVG tile (text, size). Square tiles come back unchanged; a CF tile becomes
    CF_REPEAT copies, each copy's groups inside a translate, under one ground rectangle."""
    if width == height:
        return svg_text, width
    nx, ny = CF_REPEAT
    if width * nx != height * ny:
        raise ValueError("cannot square a %d x %d tile" % (width, height))
    size = width * nx
    m = BG_GROUP.search(svg_text)
    if not m:
        raise ValueError("no background group")
    fill = re.search(r'fill="(#[0-9a-f]{6})"', m.group(1)).group(1)
    body = svg_text[svg_text.index(">", svg_text.index("<svg")) + 1 : svg_text.rindex("</svg>")]
    body = BG_GROUP.sub("", body).strip("\n")
    out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" version="1.1" width="%d" height="%d" '
        'viewBox="0 0 %d %d">' % (size, size, size, size),
        '<g id="background">',
        '<path d="M0 0L%d 0L%d %dL0 %dZ" fill="%s"/>' % (size, size, size, size, fill),
        "</g>",
    ]
    for j in range(ny):
        for i in range(nx):
            tag = "%d-%d" % (i + 1, j + 1)
            out.append('<g id="repeat-%s" transform="translate(%d %d)">' % (tag, i * width, j * height))
            # ids stay unique: every inner group id gets the copy's number
            out.append(re.sub(r'<g id="([a-z0-9-]+)">', lambda mm: '<g id="%s-%s">' % (mm.group(1), tag), body))
            out.append("</g>")
    out.append("</svg>")
    return "\n".join(out) + "\n", size


def set_display_size(svg_text, px):
    """Width and height attributes of the root svg set to px (the viewBox is kept), so the
    file opens at the size of its PNG tile."""
    return re.sub(
        r'(<svg\b[^>]*?)\swidth="\d+(?:\.\d+)?"\sheight="\d+(?:\.\d+)?"',
        lambda m: '%s width="%d" height="%d"' % (m.group(1), px, px),
        svg_text,
        count=1,
    )
