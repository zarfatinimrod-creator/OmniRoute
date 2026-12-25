"""The 8 packs: each is one design-catalog generator drawn with a new seed and recoloured into
6 colourways that share one pack palette, so the six papers of a pack coordinate.

roles: every <g id> the generator writes -> a colour role. Several groups may share a role
(design-catalog draws leaf veins and flower outlines in the ground colour, as cut-outs).
repeats: how many tiles across and down make the 3600 px sheet. The square generators tile at
4000 units, so one tile is the whole 12 in sheet; the contour generator tiles at 4800 x 3200,
so 2 x 3 tiles make a square of 9600 units.
Each colourway: (name, ground colour word for tags, {role: #rrggbb}). Colours are new: none
is a design-catalog palette colour or a colour of the Spoonflower set (checked by verify.py).
"""

from dataclasses import dataclass, field


@dataclass
class Pack:
    pid: str
    generator: str
    name: str
    stem: str
    roles: dict
    colourways: list
    tags: list
    motif: str  # one sentence: what the papers show
    repeats: tuple = (1, 1)
    uses: str = "scrapbook pages, cards, planners, journals, gift wrap and party printables"
    notes: dict = field(default_factory=dict)

    def colourway_names(self):
        return [c[0] for c in self.colourways]

    def group_colours(self, index):
        _, _, role_colours = self.colourways[index]
        return {g: role_colours[r] for g, r in self.roles.items()}

    def file_stem(self, index):
        return self.stem + "_" + self.colourways[index][0].replace(" ", "_")


PACKS = [
    Pack(
        pid="p1",
        generator="QG09",
        name="Garden Trellis Diamonds",
        stem="Garden_Trellis",
        roles={"background": "ground", "slats": "line", "nodes": "node", "flowers": "flower"},
        colourways=[
            ("Cream", "cream", {"ground": "#f5efe2", "line": "#3f5f7a", "node": "#d08a4a", "flower": "#9fb8d0"}),
            ("Sage", "sage green", {"ground": "#b7c8b0", "line": "#f7f2e7", "node": "#8e4d63", "flower": "#f2d9cc"}),
            ("Blush", "blush pink", {"ground": "#ecc9bd", "line": "#9b5b5e", "node": "#5b7560", "flower": "#faf1ea"}),
            ("Navy", "navy blue", {"ground": "#2a3b55", "line": "#d8c8a8", "node": "#e0a174", "flower": "#9fb6cf"}),
            ("Mustard", "mustard yellow", {"ground": "#dfb75e", "line": "#fbf3df", "node": "#7d4a2a", "flower": "#a5562f"}),
            ("Dove Grey", "grey", {"ground": "#dcdcd8", "line": "#6c7480", "node": "#c58b7d", "flower": "#f6f4f0"}),
        ],
        tags=["digital paper", "scrapbook paper", "seamless", "trellis", "diamond", "lattice",
              "geometric", "garden", "vintage", "flowers"],
        motif="a garden trellis of double slats with a small four-petal flower in every diamond and a dot at every crossing",
    ),
    Pack(
        pid="p2",
        generator="QG04",
        name="Tumbling Blocks",
        stem="Tumbling_Blocks",
        roles={"background": "grout", "faces-top": "top", "faces-left": "left", "faces-right": "right", "lids": "lid"},
        colourways=[
            ("Denim", "denim blue", {"grout": "#f2f4f6", "top": "#c3d3e0", "left": "#6f8fab", "right": "#2c3e57", "lid": "#e2eaf1"}),
            ("Rose", "dusty rose", {"grout": "#faf0ee", "top": "#efc9c6", "left": "#c9858a", "right": "#74404a", "lid": "#f8e2e0"}),
            ("Sage", "sage green", {"grout": "#f3f5ee", "top": "#cfd9c1", "left": "#8aa07c", "right": "#3d553f", "lid": "#e8eee0"}),
            ("Teal", "teal", {"grout": "#eef6f5", "top": "#bfdcd8", "left": "#5d9c95", "right": "#24514d", "lid": "#dcecea"}),
            ("Honey", "honey yellow", {"grout": "#fcf5e3", "top": "#efd598", "left": "#cf9f48", "right": "#74522a", "lid": "#f8eac6"}),
            ("Lilac", "lilac", {"grout": "#f5f1f8", "top": "#d7cbe4", "left": "#9a86b4", "right": "#4c3d63", "lid": "#ece5f3"}),
        ],
        tags=["digital paper", "scrapbook paper", "seamless", "tumbling blocks", "cubes",
              "isometric", "geometric", "quilt", "retro", "optical illusion"],
        motif="rows of cubes in three shades of one colour, a light top, a middle left face and a dark right face, with a small inset square on every top",
    ),
    Pack(
        pid="p3",
        generator="PG01",
        name="Meadow Blossoms",
        stem="Meadow_Blossoms",
        roles={"background": "ground", "leaf-veins": "ground", "leaves": "leaf", "blossom-lines": "petal",
               "blossom-centres": "centre", "sprinkles": "dot"},
        colourways=[
            ("Ivory", "ivory", {"ground": "#fbf6ec", "leaf": "#6f9a8a", "petal": "#c2456b", "centre": "#f1c04f", "dot": "#3d5a6c"}),
            ("Blush", "blush pink", {"ground": "#f6e0da", "leaf": "#6c8c66", "petal": "#b4546a", "centre": "#f0bf5e", "dot": "#8a4a57"}),
            ("Cornflower", "light blue", {"ground": "#dde8f1", "leaf": "#6f9070", "petal": "#4f73a8", "centre": "#eeb94d", "dot": "#2d4566"}),
            ("Sage", "sage green", {"ground": "#dce5cf", "leaf": "#3f6b5c", "petal": "#7a5aa6", "centre": "#f2d07c", "dot": "#2f4858"}),
            ("Navy", "navy blue", {"ground": "#233149", "leaf": "#8db38a", "petal": "#f2b0a8", "centre": "#f3cf6e", "dot": "#e8e2d4"}),
            ("Butter", "butter yellow", {"ground": "#f6e8b9", "leaf": "#4f8a6e", "petal": "#d4506a", "centre": "#8a3b52", "dot": "#4a5f8a"}),
        ],
        tags=["digital paper", "scrapbook paper", "seamless", "floral", "flowers", "blossoms",
              "wildflowers", "meadow", "spring", "botanical", "leaves"],
        motif="outlined blossoms with round centres, small leaves and scattered dots",
    ),
    Pack(
        pid="p4",
        generator="PG04",
        name="Leafy Sprigs",
        stem="Leafy_Sprigs",
        roles={"background": "ground", "leaf-ribs": "ground", "stems": "stem", "leaves-moss": "leaf",
               "leaves-pale-sage": "leaf2"},
        colourways=[
            ("Linen", "linen", {"ground": "#f4efe5", "stem": "#3d5550", "leaf": "#7a9a93", "leaf2": "#bcd0c9"}),
            ("Mist", "light blue", {"ground": "#e1eaee", "stem": "#33495a", "leaf": "#6c8ea0", "leaf2": "#b3cad5"}),
            ("Blush", "blush pink", {"ground": "#f3e0d9", "stem": "#4f5e48", "leaf": "#889c80", "leaf2": "#d6aa9b"}),
            ("Eucalyptus", "eucalyptus", {"ground": "#cfdcd6", "stem": "#2f4a4a", "leaf": "#5f8783", "leaf2": "#f3f6f2"}),
            ("Deep Teal", "teal", {"ground": "#1e3d42", "stem": "#e3eeea", "leaf": "#7fb0a8", "leaf2": "#c4dcd6"}),
            ("Kraft", "kraft brown", {"ground": "#d6c09f", "stem": "#5a3a2e", "leaf": "#b0644a", "leaf2": "#f2e6d3"}),
        ],
        tags=["digital paper", "scrapbook paper", "seamless", "leaves", "foliage", "greenery",
              "sprigs", "branches", "botanical", "nature", "neutral"],
        motif="thin stems with round leaves in two tones, scattered in every direction",
    ),
    Pack(
        pid="p5",
        generator="PG08",
        name="Lucky Clover",
        stem="Lucky_Clover",
        roles={"background": "ground", "chevrons": "ground", "flower-lines": "ground", "stems": "stem",
               "veins": "stem", "leaves-moss": "leaf", "leaves-pale-sage": "leaf2", "flower-heads": "flower"},
        colourways=[
            ("Cream", "cream", {"ground": "#fbf7ea", "stem": "#2e5733", "leaf": "#4e8a4a", "leaf2": "#a6cc96", "flower": "#e0a23e"}),
            ("Mint", "mint green", {"ground": "#e1f0e2", "stem": "#22462a", "leaf": "#3e7a45", "leaf2": "#f9fcf5", "flower": "#d6a03a"}),
            ("Kelly", "kelly green", {"ground": "#2f6c3f", "stem": "#f1f6ea", "leaf": "#9dcd8c", "leaf2": "#def0d4", "flower": "#f2c84f"}),
            ("Gold", "gold", {"ground": "#f2dc9c", "stem": "#2a4925", "leaf": "#4b7c3d", "leaf2": "#92ba7b", "flower": "#b5532f"}),
            ("Kraft", "kraft brown", {"ground": "#d8c29d", "stem": "#4a3b2a", "leaf": "#fbf6e9", "leaf2": "#7f9f6b", "flower": "#d9604e"}),
            ("Navy", "navy blue", {"ground": "#1f2e44", "stem": "#e8f2e3", "leaf": "#6cad68", "leaf2": "#bfdfae", "flower": "#e9c45c"}),
        ],
        tags=["digital paper", "scrapbook paper", "seamless", "clover", "shamrock",
              "st patricks day", "lucky", "irish", "spring", "botanical", "green"],
        motif="three-leaf clovers in two greens with round clover flower heads",
    ),
    Pack(
        pid="p6",
        generator="CF02",
        name="Flowing Lines",
        stem="Flowing_Lines",
        roles={"background": "ground", "streamlines": "line", "light-streamlines": "light",
               "accent-streamlines": "accent"},
        colourways=[
            ("Indigo", "indigo", {"ground": "#262a52", "line": "#5f70b4", "light": "#c9d1f0", "accent": "#efb45c"}),
            ("Ivory", "ivory", {"ground": "#f6f0e4", "line": "#c6ab8e", "light": "#5c4a3c", "accent": "#c85a3f"}),
            ("Blush", "blush pink", {"ground": "#f4ddd6", "line": "#d79a90", "light": "#874b55", "accent": "#e5ac48"}),
            ("Forest", "forest green", {"ground": "#1f3a31", "line": "#4f7f65", "light": "#bcd6c3", "accent": "#e3b75e"}),
            ("Plum", "plum", {"ground": "#36223d", "line": "#7a5689", "light": "#dac6e2", "accent": "#ec937c"}),
            ("Seafoam", "seafoam", {"ground": "#e4eff0", "line": "#8db6bf", "light": "#2c5565", "accent": "#df8e63"}),
        ],
        tags=["digital paper", "scrapbook paper", "seamless", "flowing lines", "abstract",
              "waves", "swirls", "line art", "modern", "minimal"],
        motif="hundreds of fine lines that follow one smooth current, in a main colour, a contrast colour and a few accent lines",
        repeats=(2, 3),
    ),
    Pack(
        pid="p7",
        generator="SS10",
        name="Boho Suns and Rainbows",
        stem="Boho_Suns",
        roles={"background": "ground", "arches-terracotta": "arch1", "arches-blush": "arch2",
               "arches-mustard": "arch3", "half-circles": "dome", "suns": "sun", "sun-rays": "ray", "dots": "dot"},
        colourways=[
            ("Sky", "sky blue", {"ground": "#dce9f3", "arch1": "#e07a6a", "arch2": "#fbf7f0", "arch3": "#f2c45a",
                                 "dome": "#5d86b0", "sun": "#f2c45a", "ray": "#e07a6a", "dot": "#4f6d8f"}),
            ("Mint", "mint green", {"ground": "#d9efe4", "arch1": "#3f8f7a", "arch2": "#f39c8a", "arch3": "#f5d36e",
                                    "dome": "#2f6f62", "sun": "#f5d36e", "ray": "#f39c8a", "dot": "#2f5f55"}),
            ("Lilac", "lilac", {"ground": "#e9e2f2", "arch1": "#8a6bb3", "arch2": "#f6b8c8", "arch3": "#f4cf6a",
                                "dome": "#5a8f9e", "sun": "#f4cf6a", "ray": "#8a6bb3", "dot": "#5b4a78"}),
            ("Peach", "peach", {"ground": "#fde6d8", "arch1": "#e46f5e", "arch2": "#8cc3c0", "arch3": "#f2b84b",
                                "dome": "#4f8f8a", "sun": "#f2b84b", "ray": "#e46f5e", "dot": "#8a5a4e"}),
            ("Navy", "navy blue", {"ground": "#22304d", "arch1": "#f08a74", "arch2": "#9fd0c8", "arch3": "#f5cf63",
                                   "dome": "#e8eef5", "sun": "#f5cf63", "ray": "#f08a74", "dot": "#c9d6ea"}),
            ("Teal", "teal", {"ground": "#1e4f52", "arch1": "#f4a37e", "arch2": "#f7e6d4", "arch3": "#f2c94c",
                              "dome": "#8fc9b9", "sun": "#f2c94c", "ray": "#f4a37e", "dot": "#d8efe6"}),
        ],
        tags=["digital paper", "scrapbook paper", "seamless", "boho", "rainbow", "sun",
              "sunshine", "retro", "70s", "nursery", "kids"],
        motif="small rainbow arches, suns with rays and half-circle domes on a field of tiny dots",
    ),
    Pack(
        pid="p8",
        generator="SS09",
        name="Night Sky Sparkles",
        stem="Night_Sparkles",
        roles={"background": "ground", "dust": "dust", "sparkles-cream": "spark1", "sparkles-mustard": "spark2",
               "sparkles-blush": "spark3"},
        colourways=[
            ("Midnight", "midnight blue", {"ground": "#18223b", "dust": "#7f8db3", "spark1": "#f6f1e3", "spark2": "#e8c15f", "spark3": "#c4d3ee"}),
            ("Plum", "plum", {"ground": "#2c1e35", "dust": "#8e709b", "spark1": "#f8efe9", "spark2": "#e6b65b", "spark3": "#eaa9c1"}),
            ("Forest", "forest green", {"ground": "#1c3429", "dust": "#6e9080", "spark1": "#f2f1e2", "spark2": "#e2be60", "spark3": "#a7d4c0"}),
            ("Charcoal", "charcoal", {"ground": "#1d1d22", "dust": "#6b6b76", "spark1": "#f3efe6", "spark2": "#d8b25a", "spark3": "#b9b9c6"}),
            ("Teal", "teal", {"ground": "#144047", "dust": "#5f8f93", "spark1": "#f4f0e6", "spark2": "#f0c56b", "spark3": "#f2aa90"}),
            ("Pearl", "pearl grey", {"ground": "#ececf0", "dust": "#b0b4c6", "spark1": "#2d3b5d", "spark2": "#c4963a", "spark3": "#c98995"}),
        ],
        tags=["digital paper", "scrapbook paper", "seamless", "stars", "night sky", "celestial",
              "sparkle", "twinkle", "starry", "space", "magic"],
        motif="four-point sparkles of several sizes in three colours over a dusting of tiny stars",
    ),
]


def by_id(pid):
    for p in PACKS:
        if p.pid == pid:
            return p
    raise KeyError(pid)
