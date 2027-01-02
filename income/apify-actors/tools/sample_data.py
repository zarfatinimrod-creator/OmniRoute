"""Inputs for the sample runs and the tests, all written here: word lists and nonogram
pictures drawn square by square. Nothing is copied from another book or seller."""

WORD_LISTS = [
    ("Fruit", ["apple", "apricot", "banana", "blueberry", "cherry", "grape", "lemon", "mango",
               "orange", "papaya", "peach", "pear"]),
    ("Weather", ["breeze", "cloud", "drizzle", "frost", "hail", "lightning", "mist", "rainbow",
                 "snow", "storm", "sunshine", "thunder"]),
    ("Vegetables", ["carrot", "celery", "spinach", "potato", "onion", "garlic", "cabbage",
                    "broccoli", "lettuce", "radish", "turnip", "zucchini"]),
    ("In the Kitchen", ["kettle", "spoon", "ladle", "whisk", "skillet", "oven", "toaster",
                        "colander", "teapot", "napkin", "grater", "cupboard"]),
    ("Garden", ["shovel", "seeds", "hose", "trowel", "compost", "weeds", "fence", "hedge",
                "flowerbed", "sprinkler", "wheelbarrow", "greenhouse"]),
    ("Birds", ["robin", "sparrow", "finch", "heron", "eagle", "falcon", "pelican", "swallow",
               "magpie", "pigeon", "parrot", "woodpecker"]),
    ("Trees", ["maple", "willow", "birch", "cedar", "spruce", "walnut", "chestnut", "poplar",
               "cypress", "juniper", "sycamore", "magnolia"]),
    ("By the Sea", ["wave", "tide", "shell", "anchor", "harbor", "seagull", "lighthouse",
                    "sandcastle", "starfish", "coral", "dolphin", "pebble"]),
    ("Colors", ["crimson", "scarlet", "indigo", "violet", "turquoise", "amber", "olive",
                "maroon", "silver", "golden", "ivory", "lavender"]),
    ("Music", ["piano", "violin", "guitar", "trumpet", "melody", "rhythm", "chorus", "flute",
               "drummer", "harmony", "cello", "orchestra"]),
    ("Sports", ["tennis", "soccer", "hockey", "rowing", "cycling", "archery", "boxing",
                "fencing", "skiing", "surfing", "baseball", "volleyball"]),
    ("Clothing", ["jacket", "sweater", "scarf", "mittens", "trousers", "blouse", "apron",
                  "slippers", "sandals", "overcoat", "necktie", "pajamas"]),
    ("Tools", ["hammer", "wrench", "pliers", "chisel", "drill", "ladder", "toolbox",
               "screwdriver", "sandpaper", "clamp", "spanner", "tape measure"]),
    ("On the Road", ["bicycle", "tractor", "minivan", "trailer", "scooter", "taxi", "bus stop",
                     "motorcycle", "highway", "tunnel", "bridge", "traffic"]),
    ("On the Farm", ["chicken", "rooster", "donkey", "goat", "sheep", "piglet", "pony",
                     "turkey", "duckling", "barn", "haystack", "orchard"]),
    ("Flowers", ["daisy", "tulip", "orchid", "lily", "poppy", "violets", "sunflower",
                 "daffodil", "peony", "iris", "marigold", "jasmine"]),
    ("Night Sky", ["moon", "comet", "planet", "galaxy", "meteor", "nebula", "orbit",
                   "telescope", "eclipse", "starlight", "twilight", "constellation"]),
    ("Desserts", ["pudding", "custard", "brownie", "cupcake", "pancake", "waffle", "sorbet",
                  "meringue", "caramel", "fudge", "cookie", "trifle"]),
    ("At School", ["pencil", "eraser", "notebook", "teacher", "lesson", "recess", "chalk",
                   "library", "backpack", "ruler", "homework", "classroom"]),
    ("Mountains", ["summit", "valley", "glacier", "canyon", "ridge", "boulder", "cliff",
                   "avalanche", "waterfall", "trail", "meadow", "alpine"]),
]

# drawn here, one row per string; each is solvable one line at a time (tested)
PICTURES = [
    ("House", ["....##....", "...####...", "..######..", ".########.", "##########",
               ".#......#.", ".#.##.#.#.", ".#.##...#.", ".#.##...#.", ".########."]),
    ("Fish", ["..........", "....###...", "..######.#", ".#######.#", "#.########",
              "##########", ".#######.#", "..######.#", "....###...", ".........."]),
    ("Tree", ["....##....", "...####...", "..######..", "...####...", "..######..",
              ".########.", "##########", "....##....", "....##....", "...####..."]),
    ("Boat", [".....#....", ".....##...", ".....###..", ".....####.", ".....#....",
              "##########", ".########.", "..######..", "..........", "##.##.##.#"]),
    ("Cup", ["..........", "..........", "########..", "########..", "##########",
             "########.#", "##########", "########..", ".######...", "##########"]),
    ("Star", [".......#.......", ".......#.......", "......###......", "......###......",
              ".....#####.....", "###############", ".#############.", "..###########..",
              "...#########...", "...#########...", "..###########..", "..#####.#####..",
              ".#####...#####.", ".###.......###.", "##...........##"]),
]
SPARE_PICTURE = ("Mushroom", ["...####...", ".##.##.##.", "#.######.#", "##########",
                              "###.##.###", "..........", "...####...", "...####...",
                              "...####...", "..######.."])
# not solvable one line at a time (the steam makes it ambiguous): must be rejected
AMBIGUOUS_PICTURE = ("Steaming cup", ["..........", ".#.#.#....", "..#.#.#...", "..........",
                                      "#######...", "#######.##", "#######..#", "#######.##",
                                      ".#####....", "##########"])


def word_searches(count=len(WORD_LISTS)):
    return [{"title": title, "words": list(words)} for title, words in WORD_LISTS[:count]]


def nonograms(pictures=PICTURES):
    return [{"name": name, "rows": list(rows)} for name, rows in pictures]
