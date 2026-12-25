"""Fixed colour families, one per set (sRGB hex). Colour words in the keywords come from
the names here, so they always describe the real palette."""

QG = {
    "cream": "#efe7d8",
    "oat": "#d9c8a9",
    "clay": "#b8704f",
    "blush clay": "#dba383",
    "sage": "#8ca389",
    "deep sage": "#55705b",
    "ink": "#2c3539",
}

PG = {
    "paper": "#f3eedf",
    "mist": "#dde2c7",
    "dark green": "#22402e",
    "moss": "#6d7e3e",
    "pale sage": "#b8c39a",
    "ochre": "#c8952f",
    "rust": "#a65a35",
}

CF = {
    "navy": "#14213d",
    "deep teal": "#1b5260",
    "teal": "#2a7f86",
    "pale teal": "#9cc9c2",
    "sand": "#e7d3ac",
    "light sand": "#f5ecd9",
    "coral": "#e4846c",
    "deep navy": "#0d1730",
}

PP = {
    "paper": "#faf6ec",
    "graph blue": "#9cc3e0",
    "graphite": "#3a3a3a",
    "pencil yellow": "#f2c14e",
    "deep yellow": "#d9a42e",
    "eraser pink": "#ee9aa2",
    "wood": "#e9c9a0",
    "steel": "#b8b8b8",
}

GR = {
    "deep green": "#1e4d3a",
    "burgundy": "#6e1f2e",
    "gold": "#b8903a",
}

SS = {
    "cream": "#f4ecdf",
    "terracotta": "#c5623a",
    "blush": "#edb9a6",
    "olive": "#7c7d3a",
    "sand": "#e2cba8",
    "mustard": "#d9a23f",
    "cocoa": "#5b3b2c",
    "night": "#3a2a24",
}

TP_INK = "#2f2f2f"
TP_ACCENTS = {
    "mustard": "#d9a23f",
    "terracotta": "#c8553d",
    "teal": "#2a7f86",
    "sage": "#6f8f5e",
    "rose": "#d9727a",
    "sky": "#4f86b8",
}


def name_of(palette, hexcode):
    for k, v in palette.items():
        if v == hexcode:
            return k
    return None


def names_used(palette, colours):
    """Colour names of a palette that appear in a set of hex codes, in palette order."""
    return [k for k, v in palette.items() if v in colours]
