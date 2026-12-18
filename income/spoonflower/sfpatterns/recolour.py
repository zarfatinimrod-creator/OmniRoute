"""Recolour an SVG by replacing every #rrggbb through a map, in one pass.

The design-catalog SVG writer emits flat #rrggbb fills and strokes only, so a hex remap is a
complete recolour. The remap is exhaustive (a hex the map does not know is an error, never
left as it was) and injective (two source colours never merge into one)."""

import re

HEX = re.compile(r"#[0-9a-fA-F]{6}\b")


def check_map(mapping):
    if len(set(mapping.values())) != len(mapping):
        raise ValueError("colour map is not one to one")
    for k, v in mapping.items():
        if not (HEX.fullmatch(k) and HEX.fullmatch(v)):
            raise ValueError("colour map entries are #rrggbb: %r -> %r" % (k, v))


def colours_in(svg_text):
    return {m.group(0).lower() for m in HEX.finditer(svg_text)}


def recolour(svg_text, mapping):
    """svg_text with every hex replaced through mapping (keys and values #rrggbb)."""
    mapping = {k.lower(): v.lower() for k, v in mapping.items()}
    check_map(mapping)
    missing = sorted(colours_in(svg_text) - set(mapping))
    if missing:
        raise ValueError("colours not in the map: %s" % ", ".join(missing))
    return HEX.sub(lambda m: mapping[m.group(0).lower()], svg_text)


def background_colour(svg_text):
    """The fill of the design-catalog background group (the opaque ground rectangle)."""
    m = re.search(r'<g id="background">\s*<path[^>]*\bfill="(#[0-9a-fA-F]{6})"', svg_text)
    if not m:
        raise ValueError("no background group")
    return m.group(1).lower()


PATH_D = re.compile(r'(<path\b[^>]*?\bd=")([^"]*)(")')
SEGMENT = re.compile(r"([MLCZ])([^MLCZ]*)")


def despike(svg_text, gap=4.0, depth=8.0):
    """Close the sliver wedges a path can carry where two pieces were joined: a run from A
    straight in to a point P more than `depth` units away and straight back out to a point B
    within `gap` units of A. design-catalog's QG03 leaves one at every arc join (2 units wide at
    the band edge, tapering to the band centre), which prints as a hairline across the band.
    Dropping P joins A to B and closes it. A pointed tip (a leaf, a petal) is the same figure, so
    this is only for generators without tips. The design-catalog writer uses absolute M, L, C
    and Z only; anything else is an error."""
    import math

    def fix(d):
        if re.search(r"[^MLCZ0-9 .-]", d):
            raise ValueError("path data beyond absolute M/L/C/Z")
        segs = SEGMENT.findall(d)
        keep, prev, start = [], None, None
        for i, (c, args) in enumerate(segs):
            n = [float(v) for v in args.split()]
            end = (n[-2], n[-1]) if n else start
            if c == "M":
                start = end
            if c == "L" and prev and i + 1 < len(segs) and segs[i + 1][0] == "L":
                b = [float(v) for v in segs[i + 1][1].split()]
                if math.dist(prev, b) < gap and math.dist(prev, end) > depth:
                    continue
            keep.append(c + args)
            prev = end
        return "".join(keep)

    return PATH_D.sub(lambda m: m.group(1) + fix(m.group(2)) + m.group(3), svg_text)


FILLED_PATH = re.compile(r'(<path\b[^>]*?\bfill="(#[0-9a-fA-F]{6})"[^>]*?)\s*/>')


def seal(svg_text, width):
    """Stroke every filled path in its own colour (width in SVG units). Pieces that only touch
    edge to edge, or leave a gap under a unit wide, are drawn by renderers and printers with a
    faint hairline where they meet; a thin stroke of the same colour closes it. Paths drawn as
    lines (fill="none") are left alone."""
    if not width:
        return svg_text
    w = ("%.2f" % width).rstrip("0").rstrip(".")

    def add(m):
        if "stroke=" in m.group(1):
            return m.group(0)
        return '%s stroke="%s" stroke-width="%s" stroke-linejoin="round"/>' % (m.group(1), m.group(2), w)

    return FILLED_PATH.sub(add, svg_text)


def close_joins(svg_text):
    """Both repairs QG03 needs: despike closes the wedges inside a path, a 2-unit seal closes the
    sub-unit gaps between neighbouring pieces. Measured on a 1800 px render of the c6 geometry:
    one-pixel lines in flat colour went from 2489 (none) to 1222 (seal only), 452 (despike
    only) and 0 (both)."""
    return seal(despike(svg_text), 2.0)
