"""Titles, keywords and categories for the stock files, and the banned-term scan.

All words come from this module's own vocabulary. Keywords are ordered by importance:
the file's own words first (what is seen), then the colour words of the colours the
file really uses, then the set's words, then general words."""
import os
import re

from . import palettes

GENERAL = ["vector", "illustration", "design", "graphic", "decorative", "flat"]

SET_WORDS = {
    "QG": ["seamless", "seamless pattern", "geometric pattern", "repeat pattern", "tile", "textile", "wallpaper", "fabric print", "background", "modern", "minimal"],
    "PG": ["seamless", "seamless pattern", "botanical", "floral pattern", "repeat pattern", "nature", "textile", "wallpaper", "fabric print", "background", "spring"],
    "CF": ["seamless", "seamless pattern", "repeat pattern", "abstract pattern", "background", "wallpaper", "textile", "fabric print", "texture", "modern", "surface design"],
    "PP": ["puzzle", "brain teaser", "game", "pencil", "paper", "hobby", "leisure", "logic", "school", "education", "stationery"],
    "GR": ["guilloche", "ornament", "fine line", "line art", "vintage", "elegant", "certificate", "diploma", "voucher", "luxury", "engraving"],
    "SS": ["seamless", "seamless pattern", "organic shapes", "repeat pattern", "textile", "wallpaper", "fabric print", "background", "boho", "playful", "trendy"],
}

# set words for the two CF files that are landscapes (scenes), not seamless patterns: what the
# picture is, never a use as a background
SCENE_WORDS = {
    "CF": ["landscape", "scenery", "nature", "outdoors", "travel", "sunset", "panorama", "view", "vacation", "peaceful"],
}

# set words for a seamless pattern in a set of subjects (GR05 among the GR ornaments)
PATTERN_WORDS = {
    "GR": ["seamless", "seamless pattern", "repeat pattern", "guilloche", "fine line", "line art", "vintage", "elegant", "textile", "wallpaper", "engraving"],
}

# plain colour words for every palette colour
COLOUR_WORDS = {
    "#efe7d8": "cream", "#d9c8a9": "beige", "#b8704f": "terracotta", "#dba383": "peach",
    "#8ca389": "sage green", "#55705b": "green", "#2c3539": "charcoal",
    "#f3eedf": "cream", "#dde2c7": "pale green", "#22402e": "dark green", "#6d7e3e": "olive green",
    "#b8c39a": "sage green", "#c8952f": "ochre", "#a65a35": "rust",
    "#14213d": "navy blue", "#1b5260": "teal", "#2a7f86": "teal", "#9cc9c2": "mint",
    "#e7d3ac": "sand", "#f5ecd9": "cream", "#e4846c": "coral", "#0d1730": "navy blue",
    "#faf6ec": "cream", "#9cc3e0": "light blue", "#3a3a3a": "charcoal", "#f2c14e": "yellow",
    "#d9a42e": "mustard", "#ee9aa2": "pink", "#e9c9a0": "beige", "#b8b8b8": "grey",
    "#1e4d3a": "dark green", "#6e1f2e": "burgundy", "#b8903a": "gold",
    "#f4ecdf": "cream", "#c5623a": "terracotta", "#edb9a6": "blush pink", "#7c7d3a": "olive green",
    "#e2cba8": "sand", "#d9a23f": "mustard", "#5b3b2c": "brown", "#3a2a24": "dark brown",
}

# id: (title, the file's own keywords in order of importance)
FILES = {
    "QG01": ("Seamless triaxial woven ribbon pattern", ["woven", "weave", "ribbons", "triaxial", "interlaced", "over under", "basket weave", "hexagonal", "lattice", "strips", "craft", "stitches", "handmade look", "symmetry", "triangular grid"]),
    "QG02": ("Seamless pentagon tile pattern with inset lines", ["pentagon", "pentagonal tiling", "tessellation", "mosaic", "inset lines", "two tone", "polygons", "floor tile", "ceramic", "outline", "grid", "angular", "structure", "interlocking", "paving"]),
    "QG03": ("Seamless quarter circle arc tile pattern", ["quarter circle", "arcs", "curved lines", "circle tiles", "maze like", "random tiles", "rounded", "curves", "line pattern", "labyrinth look", "squares", "retro", "path", "loops", "connections"]),
    "QG04": ("Seamless three tone stacked cube pattern", ["cubes", "isometric", "stacked boxes", "three tone", "optical illusion", "blocks", "3d effect", "rhombus", "hexagon", "depth", "parquet", "volume", "shading", "box pattern", "architecture"]),
    "QG05": ("Seamless octagon and square lattice with rings", ["octagon", "square", "lattice", "rings", "circles", "octagonal grid", "tracery", "floor pattern", "inlay", "ornamental grid", "frame", "window grille", "classic", "symmetry", "nested shapes"]),
    "QG06": ("Seamless overlapping rings pattern", ["overlapping circles", "rings", "lens shapes", "interlocking circles", "petal shapes", "circle grid", "chain", "links", "cushion shapes", "rounded", "orbits", "harmony", "repeating circles", "soft geometry", "medallion"]),
    "QG07": ("Seamless whirling nested squares pattern", ["nested squares", "whirl", "rotation", "spiral squares", "twisted squares", "vortex", "concentric squares", "turning", "dynamic", "illusion", "motion", "square spiral", "rotated", "framed", "radiating"]),
    "QG08": ("Seamless rows of nested arches pattern", ["arches", "nested arches", "rainbow shapes", "semicircles", "rows", "scallop", "arcade", "retro arches", "curves", "stripes", "mid century", "rounded", "layered", "bands", "doorway"]),
    "QG09": ("Seamless trellis diamond pattern with dot nodes", ["trellis", "diamonds", "lattice", "dots", "nodes", "garden fence", "diagonal grid", "rhombus", "crossing lines", "diamond grid", "net", "mesh", "joints", "rustic", "criss cross"]),
    "QG10": ("Seamless zigzag band pattern with dot rows", ["zigzag", "chevron", "bands", "stripes", "dot rows", "teeth", "horizontal stripes", "sawtooth", "folk", "rhythm", "lines", "geometric border", "borders", "angular stripes", "polka rows"]),
    "PG01": ("Seamless rose curve blossom pattern", ["blossoms", "flowers", "petals", "rose curve", "blooms", "scattered flowers", "flower heads", "garden", "romantic", "feminine", "florals", "buds", "petal shapes", "summer", "dainty"]),
    "PG02": ("Seamless seed head pattern with spiral seeds", ["seed heads", "golden angle", "spiral seeds", "seeds", "flower centre", "sunflower centre", "phyllotaxis", "dots", "spirals", "harvest", "autumn", "organic", "growth", "circles", "meadow flowers"]),
    "PG03": ("Seamless fern frond pattern", ["fern", "fronds", "leaves", "foliage", "greenery", "forest", "woodland", "plant", "branching", "leaflets", "tropical", "shade plant", "herbarium", "natural", "fresh"]),
    "PG04": ("Seamless round leaf sprig pattern", ["sprigs", "round leaves", "leaves", "twigs", "branches", "foliage", "greenery", "eucalyptus look", "stems", "plant", "herbal", "garden", "simple", "delicate", "leafy"]),
    "PG05": ("Seamless dandelion clock pattern", ["dandelion", "seed clocks", "wildflower", "seeds", "puff balls", "stems", "summer", "meadow", "wish", "airy", "fluffy", "field", "weeds", "light", "dreamy"]),
    "PG06": ("Seamless spiral vine pattern with leaves", ["vines", "spiral", "tendrils", "curls", "climbing plant", "leaves", "scrolls", "foliage", "flourish", "growth", "swirls", "garden", "trailing plant", "curving stems", "ivy look"]),
    "PG07": ("Seamless meadow grass pattern", ["grass", "meadow", "blades", "field", "lawn", "tufts", "wild grass", "prairie", "pasture", "outdoors", "summer", "countryside", "stems", "spring grass", "growth"]),
    "PG08": ("Seamless three lobed clover leaf pattern", ["clover", "three leaf", "trefoil", "shamrock shape", "leaves", "polar curve", "lawn", "ground cover", "small leaves", "field", "greenery", "foliage", "plant", "meadow"]),
    "PG09": ("Seamless seed pod and twig pattern", ["seed pods", "twigs", "branches", "pods", "berries", "autumn", "harvest", "botanical branches", "stems", "dried plants", "forest", "rustic", "woodland", "fall", "nature walk"]),
    "PG10": ("Seamless ditsy floret pattern", ["ditsy", "florets", "tiny flowers", "small flowers", "calico", "scattered", "flower print", "cute", "dress fabric", "petals", "blooms", "vintage floral", "cottage", "flower sprinkle", "posies"]),
    "CF01": ("Seamless topographic contour line pattern", ["topographic", "contour lines", "map", "terrain", "elevation", "isolines", "cartography", "hiking", "relief", "geography", "outdoor", "mountain map", "landscape lines", "levels", "adventure"]),
    "CF02": ("Seamless flowing streamline pattern", ["streamlines", "flow lines", "flowing lines", "current", "wind", "motion", "waves", "stream", "fluid", "dynamic lines", "smooth", "drift", "energy", "movement", "swirl"]),
    "CF03": ("Sun setting over layered sea waves and a sandy beach", ["seascape", "sea", "waves", "sun", "beach", "ocean", "horizon", "coast", "shore", "reflection", "layered waves", "water", "dusk", "summer", "holiday"]),
    "CF04": ("Seamless ring interference moire pattern", ["concentric rings", "ripples", "interference", "moire", "circles", "sound waves", "radar", "signal", "pulse", "vibration", "rings", "optical", "physics", "resonance", "ripple effect"]),
    "CF05": ("Seamless halftone dot gradient pattern", ["halftone", "dots", "dot gradient", "comic", "pop art", "print", "dot pattern", "screen print", "fade", "retro print", "spots", "grain", "newspaper print", "transition"]),
    "CF06": ("Seamless sunburst tile pattern with half suns", ["sunburst", "sun tiles", "half suns", "rays", "sunrise", "arcs", "radial", "retro sun", "light rays", "beams", "rows", "summer", "warm", "glow", "horizon"]),
    "CF07": ("Seamless isometric grid pattern dissolving in patches", ["isometric grid", "grid", "dashes", "dots", "dissolve", "patches", "triangles", "technical", "blueprint", "fading grid", "engineering", "network", "structure", "geometry", "data"]),
    "CF08": ("Paper cut hills landscape with sun", ["paper cut", "hills", "landscape", "mountains", "sun", "valley", "scenery", "papercraft", "layers", "rolling hills", "depth", "nature", "dusk", "panorama", "travel"]),
    "CF09": ("Seamless pattern of lines bent by bulges", ["bent lines", "bulge", "distortion", "warp", "lines", "optical illusion", "stripes", "swell", "lens effect", "parallel lines", "deformation", "surface", "3d effect", "hypnotic", "flow"]),
    "CF10": ("Seamless diagonal flowing capsule pattern", ["capsules", "pills", "rounded bars", "diagonal", "dashes", "flow", "motion", "speed", "traffic", "streaks", "rain", "movement", "lines", "rounded shapes", "dynamic"]),
    "PP01": ("Sudoku in progress with pencil marks", ["sudoku", "number puzzle", "grid", "digits", "candidates", "pencil marks", "solving", "nine by nine", "numbers", "math", "concentration", "thinking", "mind game", "pastime", "newspaper puzzle"]),
    "PP02": ("Circular maze solved to the center with pencil", ["maze", "labyrinth", "circular maze", "round maze", "solution path", "dashed line", "path", "rings", "goal", "route", "challenge", "kids activity", "lost", "find the center", "problem solving"]),
    "PP03": ("Half solved picture logic grid with pencil", ["nonogram", "picture puzzle", "logic grid", "pixel puzzle", "number clues", "squares", "filled cells", "crosses", "teacup", "grid puzzle", "solving", "pixel art", "mind game", "pastime", "cup"]),
    "PP04": ("Blank crossword grid with numbered squares", ["crossword", "crossword grid", "blank grid", "black squares", "numbered squares", "word game", "words", "symmetry", "newspaper puzzle", "vocabulary", "quiz", "squares", "grid", "pastime", "template"]),
    "PP05": ("Seven tangram pieces on graph paper", ["tangram", "puzzle pieces", "triangles", "square", "parallelogram", "graph paper", "shapes", "geometry", "math", "kids activity", "dissection puzzle", "seven pieces", "learning", "colorful shapes", "spatial"]),
    "PP06": ("Four interlocking jigsaw pieces on graph paper", ["jigsaw", "jigsaw pieces", "puzzle pieces", "interlocking", "teamwork", "connection", "solution", "fit", "four pieces", "graph paper", "together", "missing piece", "concept", "cooperation", "strategy"]),
    "PP07": ("Dots and boxes game in progress with pencil", ["dots and boxes", "paper game", "dots", "lines", "boxes", "two players", "classroom", "doodle", "strategy", "turn based", "kids game", "notebook", "squares", "competition", "board game"]),
    "PP08": ("Four by four magic square with pencil sums", ["magic square", "numbers", "sums", "math puzzle", "arithmetic", "grid", "ticks", "addition", "digits", "four by four", "mathematics", "number puzzle", "check marks", "classroom", "problem solving"]),
    "PP09": ("Hexagon maze with dashed solution line", ["hexagon maze", "honeycomb maze", "hexagons", "honeycomb", "hex grid", "cells", "winding path", "yellow line", "start and finish", "rectangular maze", "geometric maze", "network", "orienteering", "brainwork", "puzzle book"]),
    "PP10": ("Pencils eraser sharpener and wood shavings", ["pencils", "eraser", "sharpener", "shavings", "wood shavings", "school supplies", "office supplies", "desk", "drawing", "writing", "back to school", "tools", "art supplies", "still life", "objects"]),
    "GR01": ("Dense guilloche rosette ornament", ["rosette", "medallion", "circular ornament", "hypotrochoid", "woven band", "round", "intricate", "security printing", "filigree", "official", "seal", "fine lines", "wave lines", "radial", "emblem"]),
    "GR02": ("Guilloche certificate border frame", ["border", "frame", "certificate border", "rectangular frame", "woven border", "corner rosettes", "award", "document", "blank frame", "copy space", "filigree", "share certificate", "official", "decorative border", "edge"]),
    "GR03": ("Four guilloche corner ornaments", ["corner ornaments", "corners", "quarter fans", "corner decoration", "page corners", "frame corners", "rosettes", "invitation", "wedding card", "document", "card design", "copy space", "fan", "arcs", "classic"]),
    "GR04": ("Three guilloche divider bands", ["dividers", "divider lines", "bands", "separators", "borders", "rule lines", "headers", "text divider", "woven lines", "braid", "page elements", "invitation", "menu", "document", "horizontal"]),
    "GR05": ("Seamless guilloche wave mesh pattern with rosettes", ["guilloche pattern", "wave mesh", "rosettes", "crossing waves", "medallions", "lattice", "net", "fine lines", "banknote pattern", "security printing", "money", "ticket", "gift card", "intricate", "official"]),
    "GR06": ("Scalloped guilloche seal without text", ["seal", "scalloped", "badge", "stamp", "medal", "rosette", "award", "quality", "blank seal", "round badge", "emblem", "beads", "official", "label", "copy space"]),
    "GR07": ("Layered petal lobe radial ornament", ["petals", "lobes", "radial", "flower ornament", "layered", "medallion", "symmetry", "lace", "doily", "circular ornament", "rosette", "intricate", "loops", "bloom", "centerpiece"]),
    "GR08": ("Oval guilloche frame", ["oval frame", "oval", "frame", "portrait frame", "cameo", "ellipse", "copy space", "label", "woven border", "photo frame", "badge", "blank frame", "official", "classic", "knots"]),
    "GR09": ("Three guilloche rosettes with different gear ratios", ["rosettes", "three rosettes", "hypotrochoid", "gear ratio", "circles", "medallions", "rings", "overlapping", "set", "geometric flowers", "emblems", "round", "intricate", "radial", "collection"]),
    "GR10": ("Looped guilloche garland swags", ["garland", "swags", "loops", "festoon", "drapery", "chain", "tassels", "hanging", "header", "wedding", "celebration", "party decoration", "trochoid", "scallops", "top border"]),
    "SS01": ("Seamless terrazzo chip pattern", ["terrazzo", "chips", "stone chips", "speckles", "marble look", "flooring", "confetti", "fragments", "mosaic", "random shapes", "interior", "spots", "scattered", "granite look", "surface"]),
    "SS02": ("Seamless superellipse pebble pattern", ["pebbles", "stones", "rounded shapes", "river stones", "rocks", "soft shapes", "blobs", "zen", "spa", "natural", "calm", "beach", "scattered", "organic", "smooth"]),
    "SS03": ("Seamless confetti dash pattern", ["confetti", "dashes", "sprinkles", "party", "celebration", "festive", "birthday", "streaks", "fun", "short lines", "scattered", "carnival", "joy", "cheerful", "random"]),
    "SS04": ("Seamless metaball blob outline pattern", ["blobs", "metaballs", "organic blobs", "outlines", "liquid", "bubbles", "wax blobs", "fluid shapes", "retro", "groovy", "merging", "cells", "amoeba", "soft", "funky"]),
    "SS05": ("Seamless wavy brush stroke pattern", ["brush strokes", "wavy lines", "strokes", "waves", "squiggles", "paint", "hand drawn look", "marks", "stripes", "texture", "movement", "artistic", "loose", "bold lines", "rhythm"]),
    "SS06": ("Seamless irregular polka dot pattern", ["polka dots", "dots", "spots", "irregular dots", "circles", "scattered dots", "round", "cute", "kids", "simple", "children", "baby", "nursery", "speckled", "fun"]),
    "SS07": ("Seamless wobbly grid pattern", ["wobbly grid", "grid", "hand drawn grid", "line grid", "lines", "squares", "doodle", "uneven", "playful grid", "net", "windowpane look", "warped", "crossing lines", "naive", "sketchy"]),
    "SS08": ("Seamless squiggle line pattern", ["squiggles", "wiggles", "squiggly lines", "doodles", "curly lines", "nineties pattern", "noodles", "worms", "scribbles", "fun", "kids", "retro", "colorful lines", "party", "cheerful"]),
    "SS09": ("Seamless night sky sparkle pattern", ["sparkles", "stars", "night sky", "twinkle", "starry", "four point stars", "magic", "celestial", "night", "glitter", "dreamy", "space", "bedtime", "shine"]),
    "SS10": ("Seamless arches half circles and suns pattern", ["arches", "half circles", "suns", "rainbows", "semicircles", "boho shapes", "mid century", "retro", "sunshine", "abstract shapes", "rounded shapes", "kids", "nursery", "earthy", "minimal shapes"]),
}

BANNED_EXTRA = [
    "fibonacci", "truchet", "voronoi", "penrose", "escher", "euler", "gauss", "gaussian", "poisson",
    "bezier", "lissajous", "archimedes", "archimedean", "pythagoras", "pythagorean", "platonic",
    "euclid", "euclidean", "descartes", "cartesian", "mandelbrot", "sierpinski", "koch", "durer",
    "mobius", "hilbert", "peano", "kepler", "lindenmayer", "dirichlet", "delaunay", "perlin", "cairo",
    "kagome", "tartan", "plaid", "gingham", "argyle", "damask", "toile", "ikat", "shibori", "sashiko",
    "asanoha", "bauhaus", "art deco", "mandala", "picross", "griddlers", "spirograph", "nikoli",
    "kenken", "tetris", "rubik", "lego", "kente", "girih", "seigaiha", "celtic", "maori", "ai",
    "generative", "neural", "neural network", "midjourney", "3d render", "in the style of",
    "inspired by", "checkerboard", "monogram", "news", "breaking", "vlisco", "louis vuitton",
]

_BLOCKLIST = None


def blocklist():
    """The puzzle-books offensive-word list (read-only), plus the banned names above."""
    global _BLOCKLIST
    if _BLOCKLIST is None:
        from .puzzles import _PB  # noqa: F401  (adds the puzzle-books path)
        from puzzlebooks import wordsearch

        words = {w.lower() for w in wordsearch.load_blocklist()}
        _BLOCKLIST = words | set(BANNED_EXTRA)
    return _BLOCKLIST


def banned_hits(text):
    """Banned words or phrases that appear in `text` as whole words."""
    low = text.lower()
    hits = []
    for term in blocklist():
        if re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", low):
            hits.append(term)
    return sorted(hits)


def colour_words(colours):
    out = []
    for c in sorted(colours):
        w = COLOUR_WORDS.get(c)
        if w and w not in out:
            out.append(w)
    return out


# set words that do not fit one file: a still life of pencils is no puzzle, and a festive
# garland is not a certificate border
DROP = {
    "PP10": {"puzzle", "brain teaser", "game", "logic"},
    "GR10": {"certificate", "diploma"},
}


def set_words(spec):
    """The set vocabulary that fits the file: the scene words for a landscape in a set of
    patterns, the pattern words for a pattern in a set of subjects, the set's own words
    otherwise."""
    if spec.stock_type == "scene or subject" and spec.set in SCENE_WORDS:
        return SCENE_WORDS[spec.set]
    if spec.stock_type == "seamless pattern" and spec.set in PATTERN_WORDS:
        return PATTERN_WORDS[spec.set]
    return SET_WORDS[spec.set]


def keywords_for(spec, colours):
    title, own = FILES[spec.fid]
    drop = DROP.get(spec.fid, set())
    words = []
    for w in own[:10] + colour_words(colours) + set_words(spec) + own[10:] + GENERAL:
        if w not in words and w not in drop:
            words.append(w)
    return words[:49]


def title_for(spec):
    return FILES[spec.fid][0]


TITLE_RE = re.compile(r"^[A-Za-z0-9 -]{1,70}$")
KEYWORD_RE = re.compile(r"^[a-z0-9][a-z0-9 -]*$")
# a scene or subject is never offered as a background or backdrop of any kind
BACKGROUND_RE = re.compile(r"\b(?:background|backdrop)s?\b")


def background_words(keywords):
    """The keywords that offer the file as a background ("security background", "backdrop")."""
    return [k for k in keywords if BACKGROUND_RE.search(k)]


def row_problems(filename, title, keywords, category, stock_type):
    """Rule check of one CSV row (empty list when it passes). stock_type is the Adobe type the
    file is submitted as (registry.STOCK_TYPES): only a seamless pattern may say "seamless",
    and it must say so; nothing is offered as an abstract background, a type Adobe does not
    take for generative-AI vectors: no title says background or backdrop, and no keyword of a
    scene or subject does."""
    p = []
    if not re.match(r"^[a-z0-9-]+\.svg$", filename) or len(filename) > 30:
        p.append("bad filename " + filename)
    if not TITLE_RE.match(title):
        p.append("bad title " + title)
    if not 25 <= len(keywords) <= 49:
        p.append("%d keywords" % len(keywords))
    if len(set(keywords)) != len(keywords):
        p.append("repeated keyword")
    for k in keywords:
        if not KEYWORD_RE.match(k) or "," in k:
            p.append("bad keyword " + k)
    if category not in (8, 9):
        p.append("bad category")
    says_seamless = "seamless" in title.lower() or "seamless" in " ".join(keywords)
    if stock_type == "seamless pattern":
        if "seamless" not in title.lower():
            p.append("pattern title does not say seamless")
    elif says_seamless:
        p.append("seamless on a file that is not a seamless pattern")
    if stock_type not in ("seamless pattern", "icon", "scene or subject"):
        p.append("not an accepted stock type: %s" % stock_type)
    if "abstract background" in keywords or BACKGROUND_RE.search(title.lower()):
        p.append("offered as a background")
    if stock_type == "scene or subject" and background_words(keywords):
        p.append("scene offered as a background: " + ", ".join(background_words(keywords)))
    hits = banned_hits(title + " , " + " , ".join(keywords))
    if hits:
        p.append("banned: " + ", ".join(hits))
    return p


def project_dir():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
