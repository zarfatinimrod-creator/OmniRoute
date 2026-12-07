"""Colour maths and the group recolour.

The design-catalog SVG writer puts every layer in its own flat <g id="..."> holding only
<path> elements with #rrggbb fills or strokes, and never nests groups. A layer is one colour,
so recolouring by group id is complete: every hex inside a group becomes the colour of that
group's role. A group the role map does not know is an error, never left as it was."""

import math
import re

HEX = re.compile(r"#[0-9a-fA-F]{6}\b")
GROUP = re.compile(r'(<g id="([^"]+)">)(.*?)(</g>)', re.S)


def rgb(hexcode):
    h = hexcode.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def _lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hexcode):
    r, g, b = (_lin(c) for c in rgb(hexcode))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    """WCAG contrast ratio of two colours (1 to 21)."""
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def lab(hexcode):
    r, g, b = (_lin(c) for c in rgb(hexcode))
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t):
        return t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116

    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def delta_e(a, b):
    """CIE76 colour difference."""
    return math.dist(lab(a), lab(b))


def svg_groups(svg_text):
    """The group ids of a design-catalog SVG, in order."""
    return [m.group(2) for m in GROUP.finditer(svg_text)]


def colours_in(svg_text):
    return {m.group(0).lower() for m in HEX.finditer(svg_text)}


def recolour_groups(svg_text, group_colours):
    """svg_text with every hex inside <g id=X> replaced by group_colours[X]. Raises when a group
    is missing from the map, when the map names a group the file lacks, or when a hex sits
    outside every group."""
    if svg_text.count("<g") != svg_text.count("</g>"):
        raise ValueError("unbalanced groups")
    found = svg_groups(svg_text)
    if len(found) != svg_text.count("<g"):
        raise ValueError("nested or unexpected group markup")
    unknown = [g for g in found if g not in group_colours]
    if unknown:
        raise ValueError("groups without a colour: %s" % ", ".join(unknown))
    unused = sorted(set(group_colours) - set(found))
    if unused:
        raise ValueError("colours for groups the file lacks: %s" % ", ".join(unused))
    for g, c in group_colours.items():
        if not HEX.fullmatch(c):
            raise ValueError("group %s colour is not #rrggbb: %r" % (g, c))
    outside = HEX.findall(GROUP.sub("", svg_text))
    if outside:
        raise ValueError("colours outside any group")

    def fix(m):
        colour = group_colours[m.group(2)].lower()
        return m.group(1) + HEX.sub(colour, m.group(3)) + m.group(4)

    return GROUP.sub(fix, svg_text)
