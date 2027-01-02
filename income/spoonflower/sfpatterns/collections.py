"""The eight Spoonflower collections: which design-catalog generator draws each, its motif
title, style words, base tags and its three colourways (the first colourway of an
application collection is the one submitted with the Artist Application). Each colourway has a
mood (light, mid or dark ground) chosen so a collection offers three different looks.

Base tags never repeat a word of the listing title (motif or style words): Spoonflower
search already reads the title, so a repeat wastes a tag. Four tags of the build spec did
(c3 floral, c4 map, contour, wavy lines) and were replaced (petals, cartography, geography,
wavy). A tag that only fits some colourways (greenery, neutral, pastel) sits in family_tags
for those colourways alone, so no tag names a colour or mood the print does not have.

The application geometric design is c6 (QG03, a new random path layout at a new scale), not
c1: QG08 has only two grid sizes, so a re-seeded c1 is the Adobe Stock file's 10-arch grid
recoloured, and a reviewer's reverse image search could take it for resold stock art."""

import re
from dataclasses import dataclass

DPI = 150
SQUARE = (1800, 1800)  # 12 x 12 in at 150 DPI
WIDE = (1800, 1200)  # 12 x 8 in: the CF set is drawn at 3:2
ROLL_PX = 3600  # a 24 in wallpaper roll at 150 DPI: Basic repeats must divide it
FILE_RE = re.compile(r"^sf-c[1-8]-[a-z0-9-]+\.png$")


@dataclass(frozen=True)
class Collection:
    cid: str
    fid: str  # design-catalog id, e.g. QG08
    motif: str
    style: str
    families: tuple
    moods: tuple  # per colourway: light, mid or dark ground (colourways.candidates)
    application: bool
    base_tags: tuple
    close_joins: bool = False  # mend the joins between pieces (recolour.close_joins); no pointed tips
    variant: str = ""  # a generators.VARIANTS name drawn instead of the design-catalog generator
    family_tags: tuple = ()  # ((family, (tags...)), ...): extra base tags for some colourways

    @property
    def set(self):
        return self.fid[:2]

    @property
    def motif_slug(self):
        return re.sub(r"[^a-z0-9]+", "-", self.motif.lower()).strip("-")

    @property
    def size(self):
        return WIDE if self.set == "CF" else SQUARE

    @property
    def repeat_in(self):
        w, h = self.size
        return "%d x %d" % (w // DPI, h // DPI)

    def stem(self, family):
        return "sf-%s-%s-%s" % (self.cid, self.motif_slug, family.replace(" ", "-"))

    def filename(self, family):
        return self.stem(family) + ".png"

    def tags_for(self, family):
        """The base tags of this colourway: the collection's, then its family's extras."""
        return tuple(self.base_tags) + tuple(dict(self.family_tags).get(family, ()))


COLLECTIONS = [
    Collection(
        "c1",
        "QG08",
        "Nested Arches",
        "Retro Geometric",
        ("harbour", "olive butter", "rose quartz"),
        ("light", "mid", "dark"),
        False,
        ("rainbow", "mid century", "seventies", "stripes", "kids room", "boho", "semicircle", "modern"),
    ),
    Collection(
        "c2",
        "PG03",
        "Fern Fronds",
        "Botanical",
        ("plum dusk", "harbour", "olive butter"),
        ("dark", "light", "light"),
        True,
        ("leaves", "woodland", "plant", "foliage", "nature", "frond", "garden", "herbarium"),
        variant="fern_fronds_apart",  # PG03 lets fronds cross; this keeps them apart
        family_tags=(("olive butter", ("greenery",)),),
    ),
    Collection(
        "c3",
        "PG10",
        "Ditsy Florets",
        "Small Floral",
        ("rose quartz", "berry ink", "harbour"),
        ("light", "dark", "mid"),
        True,
        ("petals", "flowers", "tiny flowers", "calico", "quilting", "dress", "meadow", "cottagecore"),
    ),
    Collection(
        "c4",
        "CF01",
        "Topographic Lines",
        "Contour Map",
        ("berry ink", "harbour", "olive butter"),
        ("dark", "light", "mid"),
        True,
        ("cartography", "geography", "hiking", "outdoors", "terrain", "elevation", "adventure", "wavy"),
    ),
    Collection(
        "c5",
        "SS01",
        "Terrazzo Chips",
        "Speckle",
        ("olive butter", "rose quartz", "plum dusk"),
        ("light", "light", "mid"),
        True,
        ("speckled", "flecks", "stone", "spotted", "confetti", "abstract", "modern"),
        family_tags=(
            ("olive butter", ("neutral",)),
            ("rose quartz", ("pastel",)),
            ("plum dusk", ("pastel",)),
        ),
    ),
    Collection(
        "c6",
        "QG03",
        "Looping Arc Paths",
        "Geometric",
        ("berry ink", "plum dusk", "olive butter"),
        ("light", "dark", "mid"),
        True,
        ("maze", "labyrinth", "curvy", "tile", "mosaic", "retro", "circles", "swirl"),
        close_joins=True,
    ),  # QG03 leaves a 2-unit wedge at every arc join
    Collection(
        "c7",
        "PG05",
        "Dandelion Clocks",
        "Botanical",
        ("harbour", "rose quartz", "berry ink"),
        ("dark", "light", "mid"),
        False,
        ("seed heads", "wildflower", "meadow", "spring", "puffball", "whimsical", "nature", "garden"),
        variant="dandelion_clocks_backed",  # PG05's stems show through the seed heads
    ),
    Collection(
        "c8",
        "SS04",
        "Rounded Blobs",
        "Modern Abstract",
        ("olive butter", "berry ink", "plum dusk"),
        ("light", "dark", "mid"),
        False,
        ("liquid shapes", "groovy", "seventies", "squiggle", "playful", "amoeba", "retro", "shapes"),
    ),
]

APPLICATION_FIDS = ("QG03", "PG03", "PG10", "CF01", "SS01")  # submission order


def by_cid(cid):
    for c in COLLECTIONS:
        if c.cid == cid:
            return c
    raise KeyError(cid)


def designs():
    """Every (collection, family) pair in listing order; the application colourway first."""
    return [(c, f) for c in COLLECTIONS for f in c.families]


def application_designs():
    """The application colourway (first family) of each application collection, in the order
    of APPLICATION_FIDS: the geometric design first."""
    app = [c for c in COLLECTIONS if c.application]
    return [(c, c.families[0]) for c in sorted(app, key=lambda c: APPLICATION_FIDS.index(c.fid))]
