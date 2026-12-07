"""The six packs: one theme, one 8-colour palette and 12 pattern slots each.

A slot names a generator (a design-catalog pattern id or a cmpacks.geo id), the palette colour
its ground takes, and the pattern's name. When a slot's generator gives no design that passes
the checks within the attempt limit, the pack's fallback generators are tried in order.
No palette colour is a design-catalog palette colour (tests/test_packs.py)."""

from dataclasses import dataclass, field

PRICES = {"Personal": 12, "Commercial": 18, "Extended Commercial": 48}
FLOORS = {"Personal": 6, "Commercial": 9, "Extended Commercial": 24}  # Graphics, read 2026-12-06


@dataclass
class Slot:
    gen: str
    ground: str
    name: str


@dataclass
class Pack:
    pid: str
    name: str  # the pack name on the cover
    title: str  # the listing title
    slug: str
    palette: dict
    slots: list
    fallbacks: list
    theme: str  # one sentence: what the pack holds
    uses: str
    tags: list
    mood: str = "light"
    notes: dict = field(default_factory=dict)

    def slot_names(self):
        return [s.name for s in self.slots]


def S(gen, ground, name):
    return Slot(gen, ground, name)


PACKS = [
    Pack(
        pid="cm1",
        name="Wildflower Meadow",
        title="Wildflower Meadow Botanical Seamless Patterns",
        slug="wildflower-meadow",
        palette={
            "linen": "#f7f1e3",
            "petal pink": "#efc3b8",
            "poppy red": "#d9654b",
            "buttercup": "#ecc04f",
            "sage": "#b3c6a1",
            "fern green": "#6e9a57",
            "cornflower": "#6d8fc4",
            "forest green": "#2f4b33",
        },
        slots=[
            S("PG01", "linen", "Poppy Blossoms"),
            S("PG04", "linen", "Leaf Sprigs"),
            S("PG08", "sage", "Clover Field"),
            S("PG10", "forest green", "Ditsy Florets"),
            S("PG07", "linen", "Meadow Grass"),
            S("PG09", "petal pink", "Berry Twigs"),
            S("PG06", "linen", "Curling Vines"),
            S("PG02", "forest green", "Seed Heads"),
            S("PG01", "petal pink", "Blossom Toss"),
            S("SS06", "linen", "Garden Dots"),
            S("GEO-gingham", "sage", "Picnic Gingham"),
            S("PG10", "linen", "Tiny Florets"),
        ],
        fallbacks=["SS03", "GEO-polka", "PG04"],
        theme="small flowers, leaves, grasses and seed heads on light and deep green grounds, with a dot and a gingham to pair with them",
        uses="fabric, gift wrap, stationery, scrapbook pages, packaging and backgrounds",
        tags=["floral pattern", "botanical", "wildflowers", "leaves", "meadow", "spring",
              "ditsy floral", "gingham", "seamless pattern", "garden"],
    ),
    Pack(
        pid="cm2",
        name="Midnight Garden",
        title="Midnight Garden Dark Floral Seamless Patterns",
        slug="midnight-garden",
        palette={
            "midnight blue": "#1b2236",
            "dark plum": "#3a2340",
            "deep teal": "#19474a",
            "moonlight": "#efe6d0",
            "antique gold": "#cfa54e",
            "dusty rose": "#d6979a",
            "lilac": "#a597c2",
            "eucalyptus": "#86ae9f",
        },
        slots=[
            S("PG02", "midnight blue", "Night Seed Heads"),
            S("PG04", "dark plum", "Moonlit Sprigs"),
            S("PG06", "deep teal", "Night Vines"),
            S("PG08", "midnight blue", "Dark Clover"),
            S("PG09", "dark plum", "Night Berries"),
            S("PG01", "deep teal", "Night Blossoms"),
            S("SS09", "midnight blue", "Star Sparkles"),
            S("SS09", "dark plum", "Plum Sparkles"),
            S("GEO-stars", "midnight blue", "Starry Sky"),
            S("GEO-polka", "deep teal", "Moon Dots"),
            S("PG10", "dark plum", "Night Florets"),
            S("PG07", "moonlight", "Moonlight Grass"),
        ],
        fallbacks=["CF02", "GR05", "SS03"],
        theme="botanicals and starry sparkles on midnight blue, dark plum and deep teal grounds, with one light print to pair",
        uses="fabric, gift wrap, journal covers, phone backgrounds, packaging and party stationery",
        tags=["dark floral", "night garden", "moody botanical", "stars", "celestial", "leaves",
              "seamless pattern", "plum", "midnight blue", "sparkles"],
        mood="dark",
    ),
    Pack(
        pid="cm3",
        name="Tide Lines",
        title="Tide Lines Coastal Contour Seamless Patterns",
        slug="tide-lines",
        palette={
            "sea salt": "#eef2ee",
            "mist blue": "#bfd3d9",
            "harbour blue": "#4d7d94",
            "deep sea": "#15344a",
            "sandbar": "#e4d0a7",
            "coral": "#e0846a",
            "kelp green": "#5d806e",
            "driftwood": "#a8927b",
        },
        slots=[
            S("CF01", "deep sea", "Depth Contours"),
            S("CF02", "mist blue", "Current Lines"),
            S("CF04", "harbour blue", "Ripple Rings"),
            S("CF05", "sea salt", "Sea Spray Halftone"),
            S("CF07", "sandbar", "Shoal Lattice"),
            S("CF09", "deep sea", "Swell Lines"),
            S("CF10", "harbour blue", "Drift Capsules"),
            S("GEO-scallops", "mist blue", "Shell Scallops"),
            S("GEO-chevron", "sea salt", "Wave Chevron"),
            S("GEO-diagonal", "sea salt", "Deck Stripes"),
            S("SS05", "sandbar", "Wave Strokes"),
            S("SS02", "sea salt", "Beach Pebbles"),
        ],
        fallbacks=["CF06", "GEO-gingham", "SS03"],
        theme="contour lines, currents, ripples and halftone spray in sea blues, sand and coral, with scallops, chevrons and stripes to pair",
        uses="fabric, wallpaper, gift wrap, stationery, branding backgrounds and packaging",
        tags=["coastal pattern", "nautical", "contour lines", "topographic", "waves", "ocean",
              "scallop", "seamless pattern", "blue", "abstract lines"],
    ),
    Pack(
        pid="cm4",
        name="Mid-Century Blocks",
        title="Mid-Century Blocks Geometric Seamless Patterns",
        slug="mid-century-blocks",
        palette={
            "paper white": "#f5efe3",
            "mustard": "#d7a033",
            "burnt orange": "#cb5b2f",
            "teal": "#25747b",
            "powder blue": "#a3c6d0",
            "blush": "#ebb9a3",
            "olive": "#8b8b3e",
            "charcoal": "#2d2e33",
        },
        slots=[
            S("GEO-bauhaus", "paper white", "Bauhaus Tiles"),
            S("GEO-bauhaus", "charcoal", "Night Bauhaus"),
            S("GEO-mosaic", "paper white", "Triangle Mosaic"),
            S("GEO-wavycheck", "mustard", "Wavy Check"),
            S("GEO-honeycomb", "paper white", "Honeycomb"),
            S("GEO-plus", "paper white", "Plus Grid"),
            S("GEO-basket", "powder blue", "Basketweave"),
            S("QG04", "paper white", "Stacked Cubes"),
            S("SS10", "paper white", "Arches and Suns"),
            S("CF06", "teal", "Sunburst"),
            S("GEO-diagonal", "blush", "Retro Stripes"),
            S("GEO-argyle", "charcoal", "Argyle"),
        ],
        fallbacks=["GEO-kilim", "SS04", "GEO-scallops"],
        theme="bold geometric blocks in mustard, burnt orange, teal and charcoal: Bauhaus tiles, mosaic, wavy check, honeycomb, cubes and stripes",
        uses="fabric, wallpaper, packaging, posters, stationery and branding backgrounds",
        tags=["geometric pattern", "mid century", "bauhaus", "retro", "mosaic", "checkerboard",
              "honeycomb", "seamless pattern", "mustard", "modern"],
    ),
    Pack(
        pid="cm5",
        name="Sprinkle Party",
        title="Sprinkle Party Playful Confetti Seamless Patterns",
        slug="sprinkle-party",
        palette={
            "vanilla": "#fcf6eb",
            "bubblegum pink": "#f4a0ba",
            "tangerine": "#f48b3e",
            "lemon": "#f6d04d",
            "mint": "#93d3bb",
            "sky blue": "#72b4e2",
            "grape": "#7b5ba8",
            "cocoa": "#4a3530",
        },
        slots=[
            S("SS03", "vanilla", "Confetti"),
            S("SS01", "vanilla", "Party Terrazzo"),
            S("SS02", "mint", "Gumdrop Pebbles"),
            S("SS04", "lemon", "Bubble Blobs"),
            S("SS06", "bubblegum pink", "Party Dots"),
            S("SS08", "vanilla", "Squiggles"),
            S("GEO-memphis", "vanilla", "Memphis Shapes"),
            S("GEO-memphis", "grape", "Grape Memphis"),
            S("GEO-stars", "sky blue", "Party Stars"),
            S("GEO-polka", "vanilla", "Big Spots"),
            S("GEO-wavycheck", "bubblegum pink", "Candy Check"),
            S("PG10", "grape", "Sprinkle Florets"),
        ],
        fallbacks=["SS10", "GEO-bauhaus", "GEO-plus"],
        theme="confetti, sprinkles, squiggles, spots and playful shapes in bright candy colours",
        uses="party stationery, gift wrap, kids' projects, packaging, fabric and social media backgrounds",
        tags=["confetti pattern", "sprinkles", "party", "playful", "kids", "memphis",
              "polka dots", "seamless pattern", "colorful", "birthday"],
    ),
    Pack(
        pid="cm6",
        name="Desert Clay",
        title="Desert Clay Earthy Boho Seamless Patterns",
        slug="desert-clay",
        palette={
            "bone": "#f0e7d7",
            "adobe": "#dbb591",
            "clay": "#b6603d",
            "rust": "#8e3e25",
            "sagebrush": "#9ca489",
            "juniper": "#4e5d47",
            "cactus bloom": "#e1897a",
            "umber": "#4a3428",
        },
        slots=[
            S("SS01", "bone", "Clay Terrazzo"),
            S("SS05", "bone", "Desert Strokes"),
            S("CF05", "bone", "Faded Halftone"),
            S("CF09", "umber", "Dune Lines"),
            S("PG07", "bone", "Prairie Grass"),
            S("PG09", "adobe", "Desert Twigs"),
            S("GEO-mosaic", "bone", "Mesa Mosaic"),
            S("GEO-gingham", "sagebrush", "Sage Check"),
            S("GEO-chevron", "bone", "Canyon Chevron"),
            S("SS04", "umber", "Clay Blobs"),
            S("GEO-kilim", "adobe", "Kilim Steps"),
            S("SS06", "clay", "Clay Dots"),
        ],
        fallbacks=["CF04", "GEO-argyle", "SS02"],
        theme="terrazzo, brush strokes, grasses, kilim steps and earthy checks in clay, rust, sage and bone",
        uses="fabric, home decor, packaging, stationery, branding backgrounds and gift wrap",
        tags=["boho pattern", "earthy", "terracotta", "desert", "southwestern", "terrazzo",
              "kilim", "seamless pattern", "neutral", "rustic"],
    ),
]


def by_id(pid):
    for p in PACKS:
        if p.pid == pid:
            return p
    raise KeyError(pid)
