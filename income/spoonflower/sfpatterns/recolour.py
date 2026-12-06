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


FILLED_PATH = re.compile(r'(<path\b[^>]*?\bfill="(#[0-9a-fA-F]{6})"[^>]*?)\s*/>')


def seal(svg_text, width):
    """Stroke every filled path in its own colour (width in SVG units). Shapes that only touch
    edge to edge (the flat ends of neighbouring arcs) are drawn by renderers and printers with
    a faint hairline where they meet; a thin stroke of the same colour closes it. Paths drawn as
    lines (fill="none") are left alone."""
    if not width:
        return svg_text
    w = ("%.2f" % width).rstrip("0").rstrip(".")

    def add(m):
        if "stroke=" in m.group(1):
            return m.group(0)
        return '%s stroke="%s" stroke-width="%s" stroke-linejoin="round"/>' % (m.group(1), m.group(2), w)

    return FILLED_PATH.sub(add, svg_text)
