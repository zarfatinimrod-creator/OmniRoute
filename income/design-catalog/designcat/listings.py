"""TeePublic listing text for the 20 t-shirt designs: title, main tag, tags, description,
suggested garment colours and products. Every description states only what the
picture shows."""
import csv
import io
import re

from .metadata import banned_hits

LIGHT = "white, cream, heather grey"
LIGHT_BLUE = "white, cream, light blue"
# every design is drawn in dark graphite ink, which disappears on a dark garment
DARK_GARMENTS = "Black, Navy, Charcoal, Dark Heather, Forest, Maroon, Purple"
PRODUCTS = "t-shirt, mug, tote bag, poster"
PRODUCTS_ROUND = "t-shirt, mug, tote bag, poster"
# a sticker prints the 5000 px art about 3 inches wide, so a 50 px line comes out near
# 0.75 mm; thinner lines break up. Pins (about 1.25 inches) are never offered.
STICKER_MIN_STROKE = 50
SMALL_PRODUCTS = ("sticker", "pin", "magnet", "button")

LISTINGS = {
    "TP01": ("Pencil Sudoku Grid", "sudoku", ["puzzle", "logic puzzle", "number puzzle", "pencil", "brain teaser", "puzzle lover", "grid", "graphite", "minimalist", "line art", "math", "solver"], "A solved nine by nine number grid drawn in graphite lines with a pencil lying below it. Every row, column and box holds the digits 1 to 9 exactly once.", LIGHT, PRODUCTS),
    "TP02": ("Heart Shaped Maze", "maze", ["heart", "labyrinth", "puzzle", "love", "valentine", "line art", "puzzle lover", "brain teaser", "minimalist", "path", "romantic"], "A heart-shaped maze in bold graphite lines with arrows at the entrance and the exit. There is exactly one path from one arrow to the other.", LIGHT, PRODUCTS),
    "TP03": ("Logic Grid Cat", "nonogram", ["cat", "picture puzzle", "pixel art", "logic puzzle", "cat lover", "puzzle", "grid", "number clues", "kitten", "brain teaser", "geek"], "A solved picture logic grid whose filled squares show a sitting cat. The number clues around the grid match the filled squares.", LIGHT, PRODUCTS),
    "TP04": ("Tangram Swan on Water", "tangram", ["swan", "geometric bird", "puzzle", "shapes", "triangles", "bird", "minimalist", "geometry", "math", "line art", "water"], "A swan built from the seven tangram pieces, floating on three wavy lines of water, with the same seven pieces drawn as one small square in the corner.", LIGHT, PRODUCTS),
    "TP05": ("Graph Paper Jigsaw Piece", "jigsaw", ["puzzle piece", "graph paper", "puzzle", "missing piece", "grid", "math", "engineer", "teacher", "minimalist", "line art", "geek"], "One large jigsaw piece with a bold outline, filled with graph paper lines.", LIGHT, PRODUCTS),
    "TP06": ("Magic Square Ring", "magic square", ["math", "numbers", "puzzle", "math teacher", "arithmetic", "number puzzle", "geometry", "circle", "brain teaser", "nerd", "minimalist"], "A three by three magic square inside a double ring. The numbers 1 to 9 appear once and every row, column and diagonal adds up to 15, the number written around the ring.", LIGHT, PRODUCTS_ROUND),
    "TP07": ("Round Crossword Grid", "crossword", ["word puzzle", "puzzle", "grid", "circle", "word game", "puzzle lover", "geometric", "minimalist", "line art", "numbers", "wordsmith"], "A blank round grid laid out like a crossword, with shaded cells, numbers where the words start and a solid teal centre.", LIGHT_BLUE, PRODUCTS_ROUND),
    "TP08": ("Pencil and Eraser Badge", "pencil", ["eraser", "teacher", "writer", "school", "drawing", "artist", "stationery", "badge", "back to school", "sketching", "line art"], "A long pencil with a block eraser beside it inside a dotted round badge, drawn in graphite lines.", LIGHT, PRODUCTS_ROUND),
    "TP09": ("Spiral Seed Sunflower", "sunflower", ["flower", "botanical", "seeds", "spiral", "summer", "garden", "nature", "floral", "petals", "line art", "plant lover"], "A sunflower with two rows of petals and a seed head of dots set in spirals, on a stem with two leaves.", LIGHT, PRODUCTS),
    "TP10": ("Tall Fern Frond Leaf", "fern", ["botanical", "leaves", "plant", "nature", "forest", "greenery", "plant lover", "hiking", "line art", "minimalist", "woodland"], "A fern frond arching to one side, with paired lobed leaflets along its stem and a young coiled frond beside it, drawn in graphite lines over flat green.", LIGHT, PRODUCTS),
    "TP11": ("Dandelion Seeds Drifting", "dandelion", ["seeds", "wish", "flower", "botanical", "nature", "wildflower", "line art", "summer", "minimalist", "garden", "wind"], "A dandelion seed head of fine radiating lines on a long stem, with five seeds drifting away.", LIGHT_BLUE, PRODUCTS),
    "TP12": ("Bouquet in an Arch", "bouquet", ["flowers", "floral", "botanical", "rose curve", "petals", "garden", "line art", "spring", "flower lover", "arch", "minimalist"], "Five flowers with different petal counts tied in a bunch inside an arched window frame, drawn in graphite lines with pink petals.", LIGHT, PRODUCTS),
    "TP13": ("Spotted Mushroom Cluster", "mushrooms", ["mushroom", "toadstool", "forest", "nature", "cottagecore", "woodland", "foraging", "fungi", "line art", "grass", "moon"], "Four spotted mushrooms of different sizes standing in short grass under a crescent moon, with rounded caps and lined gills.", LIGHT, PRODUCTS),
    "TP14": ("Round Leaf Eucalyptus Branch", "eucalyptus", ["branch", "leaves", "botanical", "plant", "greenery", "nature", "round leaves", "line art", "minimalist", "plant lover", "boho"], "A curving branch with round leaves on short stalks, each leaf with a centre vein.", LIGHT, PRODUCTS),
    "TP15": ("Rosette Starburst Badge", "rosette", ["badge", "geometric", "starburst", "line art", "pattern", "circle", "ornament", "fine lines", "medallion", "minimalist", "math art"], "A star-edged badge with a looping rosette line pattern inside two rings.", LIGHT, PRODUCTS_ROUND),
    "TP16": ("Isometric Cube Stack", "cubes", ["isometric", "geometric", "blocks", "3d shapes", "geometry", "math", "architect", "engineer", "minimalist", "line art", "stack"], "Six cubes stacked in a stepped pyramid, drawn in isometric view with blue tops and hatched sides.", LIGHT, PRODUCTS),
    "TP17": ("Golden Ratio Spiral", "golden ratio", ["spiral", "geometry", "math", "squares", "design", "architect", "math teacher", "minimalist", "line art", "proportion", "nerd"], "A rectangle tiled with squares of sides 1, 1, 2, 3, 5, 8, 13, 21 and 34, the larger ones marked with their side, and one spiral of quarter arcs drawn through them. Ruler ticks one unit apart run along two sides, longer at 1, 2, 3, 5, 8, 13, 21, 34 and 55.", LIGHT, PRODUCTS),
    "TP18": ("Concentric Wave Circle", "waves", ["circle", "ripples", "geometric", "line art", "abstract", "hypnotic", "minimalist", "rings", "pattern", "op art", "zen"], "Sixteen wavy rings inside a bold circle, every third ring in terracotta, around a terracotta centre dot.", LIGHT, PRODUCTS_ROUND),
    "TP19": ("Mountain and Sun Arcs", "mountains", ["sun", "hiking", "outdoors", "adventure", "nature", "line art", "minimalist", "landscape", "camping", "sunrise", "travel"], "A line art mountain range with snow lines, a rising sun of five arcs and five lines below.", LIGHT_BLUE, PRODUCTS),
    "TP20": ("Planets on Orbit Ellipses", "orbits", ["space", "planets", "astronomy", "solar system", "science", "geometric", "line art", "minimalist", "physics", "galaxy", "nerd"], "Six nested elliptical orbits around a dark centre, each carrying one blue planet.", LIGHT_BLUE, PRODUCTS_ROUND),
}

TITLE_RE = re.compile(r"^[A-Za-z0-9 ]+$")


def listing_problems(fid):
    title, main, tags, desc, colours, products = LISTINGS[fid]
    p = []
    words = title.split()
    if not 3 <= len(words) <= 6 or len(title) > 60 or not TITLE_RE.match(title):
        p.append("title")
    if not 1 <= len(main.split()) <= 2:
        p.append("main tag")
    if not 8 <= len(tags) <= 14 or len(set(tags)) != len(tags) or main in tags:
        p.append("tags")
    if len(desc) > 300 or desc.count(". ") + 1 > 2:
        p.append("description")
    hits = banned_hits(" , ".join([title, main, desc] + tags))
    if hits:
        p.append("banned: " + ", ".join(hits))
    return p


def products_for(fid, min_stroke):
    """The products a design is offered on: stickers only when its thinnest line is at least
    STICKER_MIN_STROKE px, pins never."""
    products = LISTINGS[fid][5]
    if min_stroke is not None and min_stroke >= STICKER_MIN_STROKE:
        products += ", sticker"
    return products


def small_product_problems(products, min_stroke):
    """Small products listed for a design whose lines are too thin for them."""
    listed = [p.strip() for p in products.split(",")]
    bad = [p for p in listed if p == "pin" or (p in SMALL_PRODUCTS and (min_stroke is None or min_stroke < STICKER_MIN_STROKE))]
    return bad


def rows(filenames, min_strokes):
    """[(filename, title, main tag, tags, description, colours, colours to turn off,
    products)] in id order."""
    out = []
    for fid in sorted(LISTINGS):
        title, main, tags, desc, colours, _products = LISTINGS[fid]
        out.append((filenames[fid], title, main, ", ".join(tags), desc, colours, DARK_GARMENTS,
                    products_for(fid, min_strokes.get(fid))))
    return out


def to_csv(filenames, min_strokes):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["File", "Title", "Main tag", "Tags", "Description", "Suggested colours", "Turn off colours", "Suggested products"])
    for r in rows(filenames, min_strokes):
        w.writerow(r)
    return buf.getvalue()


def to_markdown(filenames, min_strokes):
    lines = ["# TeePublic listings", "", "One block per design. Paste each field into the TeePublic upload form.",
             "In every design, turn off the dark garment colours listed under Turn off colours: the art is drawn in dark ink.", ""]
    for fid, r in zip(sorted(LISTINGS), rows(filenames, min_strokes)):
        f, title, main, tags, desc, colours, dark, products = r
        lines += [
            "## %s  (%s)" % (title, f),
            "",
            "Title: %s" % title,
            "",
            "Main tag: %s" % main,
            "",
            "Tags: %s" % tags,
            "",
            "Description: %s" % desc,
            "",
            "Suggested colours: %s" % colours,
            "",
            "Turn off colours: %s" % dark,
            "",
            "Suggested products: %s" % products,
            "",
        ]
    return "\n".join(lines)
