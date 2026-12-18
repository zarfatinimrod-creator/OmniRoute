"""The five colour families shared across the collections, the colour maths the checks use,
and the luminance-rank mapping from a design-catalog set palette onto a family.

Each family is 8 colours: (name, search word, sRGB hex). Names go into titles, search words
into tags, so every colour word describes a colour that is really in the print. The values are
muted on purpose (Lab chroma under 60): saturated screen colours (neon greens, pure magenta)
fall outside what fabric and wallpaper inks can print and come out dull."""

import math

FAMILIES = {
    "harbour": [
        ("fog", "white", "#eef1f0"),
        ("pale blue", "blue", "#c8d9e0"),
        ("peach", "orange", "#e8b196"),
        ("dusty blue", "blue", "#7d9db1"),
        ("brick", "red", "#b9533a"),
        ("slate blue", "blue", "#4a6f8a"),
        ("harbor blue", "navy", "#24485f"),  # US spelling: names reach titles
        ("midnight", "navy", "#16212c"),
    ],
    "plum dusk": [
        ("ivory", "cream", "#f5eee3"),
        ("blush", "pink", "#ead2cf"),
        ("lilac", "purple", "#b7a6c9"),
        ("dusty rose", "pink", "#c58f97"),
        ("antique gold", "gold", "#c9a14a"),
        ("mauve", "purple", "#7a5a7e"),
        ("aubergine", "purple", "#3a2740"),
        ("plum black", "black", "#1f1724"),
    ],
    "olive butter": [
        ("butter", "yellow", "#f3e9c6"),
        ("wheat", "beige", "#e2cf95"),
        ("apricot", "orange", "#e8a96a"),
        ("olive", "green", "#8a8a3c"),
        ("caramel", "brown", "#b0702f"),
        ("forest", "green", "#4c5a2b"),
        ("walnut", "brown", "#5a3a24"),
        ("espresso", "brown", "#2b2118"),
    ],
    "berry ink": [
        ("chalk", "white", "#f4f1ea"),
        ("pale pink", "pink", "#f2c9c5"),
        ("mint", "green", "#9fd0c0"),
        ("mustard", "yellow", "#e0b04a"),
        ("coral pink", "pink", "#e07a7a"),
        ("berry", "red", "#8e2f4b"),
        ("deep teal", "teal", "#1f4a52"),
        ("ink blue", "navy", "#141c2e"),
    ],
    "rose quartz": [
        ("blush white", "white", "#f8eeec"),
        ("rose", "pink", "#efc6c3"),
        ("pink clay", "pink", "#d9918c"),
        ("warm gray", "gray", "#9a8f8a"),
        ("dusty red", "red", "#a94e4e"),
        ("cocoa", "brown", "#6b4a3f"),
        ("oxblood", "red", "#5a1f26"),
        ("aubergine black", "black", "#261a1f"),
    ],
}

# Hand tuning of single values (spec 5.3 allows it when recorded here with a reason): none.
OVERRIDES = {}

MIN_GROUND_DELTA_E = 15.0  # ground vs the Adobe twin's ground
MIN_PAIR_DELTA_E = 8.0  # any two colours used in one design
MIN_CONTRAST = 2.5  # ground vs its strongest ink (WCAG ratio)


def slug(family):
    return family.replace(" ", "-")


def hexes(family):
    return [h for _, _, h in FAMILIES[family]]


def name_of(family, hexcode):
    for name, _, h in FAMILIES[family]:
        if h == hexcode:
            return name
    raise KeyError(hexcode)


def word_of(family, hexcode):
    for _, word, h in FAMILIES[family]:
        if h == hexcode:
            return word
    raise KeyError(hexcode)


def rgb(hexcode):
    return tuple(int(hexcode[i : i + 2], 16) for i in (1, 3, 5))


def _linear(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hexcode):
    """WCAG 2 relative luminance."""
    r, g, b = (_linear(c) for c in rgb(hexcode))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def lab(hexcode):
    """CIE L*a*b* (D65) of an sRGB colour."""
    r, g, b = (_linear(c) for c in rgb(hexcode))
    x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883

    def f(t):
        return t ** (1.0 / 3.0) if t > (6.0 / 29.0) ** 3 else t / (3 * (6.0 / 29.0) ** 2) + 4.0 / 29.0

    fx, fy, fz = f(x), f(y), f(z)
    return 116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz)


def delta_e(a, b):
    """CIE76 colour difference."""
    return math.dist(lab(a), lab(b))


def chroma(hexcode):
    _, a, b = lab(hexcode)
    return math.hypot(a, b)


def by_luminance(colours):
    """Colours darkest first (ties by hex, so the order never depends on input order)."""
    return sorted(colours, key=lambda h: (luminance(h), h))


def colour_map(source_palette, family, invert=False):
    """Source hex -> family hex. The source palette (a design-catalog set palette: name -> hex)
    and the family are both sorted by luminance; source rank i of n goes to family rank
    round(i * 7 / (n - 1)) (a light ground stays light, a dark ink stays dark). invert=True
    reverses the family (a dark ground for a light one)."""
    src = by_luminance(set(source_palette.values()))
    fam = by_luminance(hexes(family))
    if invert:
        fam = fam[::-1]
    n, top = len(src), len(fam) - 1
    if n < 2:
        raise ValueError("a source palette needs at least two colours")
    mapping = {h: fam[int(round(i * top / (n - 1)))] for i, h in enumerate(src)}
    mapping.update(OVERRIDES.get((family, invert), {}))
    if len(set(mapping.values())) != len(mapping):
        raise ValueError("colour map for %s is not one to one" % family)
    return mapping


def shift_ground(mapping, family, ground_src, shift):
    """Move the ground `shift` luminance steps from its mapped place toward the middle of the
    family (a light ground gets darker, a dark one lighter), swapping places with the source
    colour that held that step, if any. Used when the plain rank map puts the ground too close
    to the Adobe twin's ground, or for a mid-tone colourway: a tinted ground keeps every ink in
    its place, where inverting the whole map can sink a light ink into a dark ground."""
    if shift == 0:
        return dict(mapping)
    fam = by_luminance(hexes(family))
    cur = fam.index(mapping[ground_src])
    step = -1 if cur >= len(fam) / 2 else 1
    new = cur + step * shift
    if not 0 <= new < len(fam):
        raise ValueError("shift %d leaves the family" % shift)
    out = dict(mapping)
    target = fam[new]
    for src, dst in mapping.items():
        if dst == target:
            out[src] = mapping[ground_src]
    out[ground_src] = target
    return out


MOODS = ("light", "mid", "dark")


def candidates(mood, ground_is_light):
    """(invert, shift) pairs to try, in order, for a colourway of the given mood; every other
    pair follows as a fallback so a colourway always gets the nearest passing variant."""
    if mood == "light":  # invert=True turns a light ground dark and a dark one light
        first = [(not ground_is_light, k) for k in (0, 1, 2)]
    elif mood == "dark":
        first = [(ground_is_light, k) for k in (0, 1, 2)]
    elif mood == "mid":
        first = [(False, k) for k in (2, 3, 1)]
    else:
        raise ValueError(mood)
    rest = [(inv, k) for inv in (False, True) for k in (0, 1, 2, 3) if (inv, k) not in first]
    return first + rest


def catalog_colours(palettes_module):
    """Every hex in design-catalog's palettes module (the Adobe Stock and TeePublic colours)."""
    out = set()
    for key, value in vars(palettes_module).items():
        if not key.isupper():
            continue
        if isinstance(value, dict):
            out |= {v for v in value.values() if isinstance(v, str)}
        elif isinstance(value, str):
            out.add(value)
    return out


def colour_problems(family, used, ground, twin_ground, forbidden=()):
    """Why a colourway fails check F10 (empty list = passes).
    used: hex codes in the recoloured SVG; ground: the most common colour of its render;
    twin_ground: the most common colour of the Adobe file drawn by the same generator;
    forbidden: colours of the design-catalog palettes (none may be reused)."""
    out = []
    fam = set(hexes(family))
    stray = sorted(set(used) - fam)
    if stray:
        out.append("colours outside %s: %s" % (family, ", ".join(stray)))
    reused = sorted(set(used) & set(forbidden))
    if reused:
        out.append("design-catalog palette colours reused: %s" % ", ".join(reused))
    if twin_ground and delta_e(ground, twin_ground) < MIN_GROUND_DELTA_E:
        out.append(
            "ground %s too close to the Adobe twin's %s (dE %.1f)"
            % (ground, twin_ground, delta_e(ground, twin_ground))
        )
    used = sorted(set(used))
    for i, a in enumerate(used):
        for b in used[i + 1 :]:
            if delta_e(a, b) < MIN_PAIR_DELTA_E:
                out.append("%s and %s too alike (dE %.1f)" % (a, b, delta_e(a, b)))
    inks = [h for h in used if h != ground]
    if not inks:
        out.append("no ink besides the ground")
    else:
        best = max(contrast(ground, h) for h in inks)
        if best < MIN_CONTRAST:
            out.append("strongest ink contrast %.2f < %.1f" % (best, MIN_CONTRAST))
    return out
