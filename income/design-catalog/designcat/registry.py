"""The catalogue contract: every design id, its file name, kind, size and category.

A generator is a function rng -> Art. Each id has its own generator; the registry refuses a
generator used for more than two ids (stock sites delete look-alike portfolios)."""
from dataclasses import dataclass, field
from typing import Callable

STOCK_SETS = ["QG", "PG", "CF", "PP", "GR", "SS"]
SET_NAMES = {
    "QG": "Quiet Geometry",
    "PG": "Pressed Garden",
    "CF": "Contour Fields",
    "PP": "Pencil and Paper",
    "GR": "Guilloche and Rosettes",
    "SS": "Soft Shapes",
    "TP": "TeePublic",
}
# Adobe Stock takes generative-AI vectors of three types only (spec section 2.1, source A1b):
# "Patterns that can be seamlessly tiled", "Simple shapes that can be easily edited on
# transparent backgrounds as icons", "Original, editable scenes and subjects". Every stock
# file declares one of them through its kind.
STOCK_TYPES = ("seamless pattern", "icon", "scene or subject")
KIND_TO_TYPE = {
    "pattern": "seamless pattern",
    "icon": "icon",
    "scene": "scene or subject",
    "puzzle": "scene or subject",
    "ornament": "scene or subject",
}


@dataclass
class Spec:
    fid: str
    slug: str
    kind: str  # pattern | scene | ornament | puzzle | icon | pod
    width: int
    height: int
    category: int
    fn: Callable
    generator: str

    @property
    def set(self):
        return self.fid[:2]

    @property
    def stem(self):
        return "%s-%s" % (self.fid.lower(), self.slug)

    @property
    def filename(self):
        return self.stem + (".png" if self.kind == "pod" else ".svg")

    @property
    def tiled(self):
        """A seamless pattern: the whole artboard is one tile."""
        return self.kind == "pattern"

    @property
    def stock_type(self):
        """The Adobe Stock type this file is submitted as (None for print files and for any
        kind that is not one of the accepted types)."""
        return KIND_TO_TYPE.get(self.kind)


@dataclass
class Art:
    doc: object
    puzzle: dict = None
    notes: dict = field(default_factory=dict)


REGISTRY = {}
GENERATOR_USE = {}


def design(fid, slug, kind, size, category, generator=None):
    def deco(fn):
        gen = generator or fn.__name__
        if fid in REGISTRY:
            raise ValueError("duplicate id " + fid)
        GENERATOR_USE[gen] = GENERATOR_USE.get(gen, 0) + 1
        if GENERATOR_USE[gen] > 2:
            raise ValueError("generator %s used for more than two files" % gen)
        REGISTRY[fid] = Spec(fid, slug, kind, size[0], size[1], category, fn, gen)
        return fn

    return deco


def load_all():
    import importlib

    for name in ("qg", "pg", "cf", "pp", "gr", "ss", "tp"):
        try:
            importlib.import_module("designcat.sets." + name)
        except ModuleNotFoundError as err:
            if err.name != "designcat.sets." + name:
                raise

    return REGISTRY


def stock_specs():
    load_all()
    return [REGISTRY[k] for k in sorted(REGISTRY) if REGISTRY[k].set in STOCK_SETS]


def tiled_sets():
    """The stock sets that hold at least one seamless pattern (each gets a 2x2 tiled sheet)."""
    return [s for s in STOCK_SETS if any(sp.tiled for sp in stock_specs() if sp.set == s)]


def pod_specs():
    load_all()
    return [REGISTRY[k] for k in sorted(REGISTRY) if REGISTRY[k].set == "TP"]
