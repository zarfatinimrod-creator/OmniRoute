"""The only door to the sibling puzzle-books package (read only, never edited here).

The folder is found next to this project, or at --puzzle-books / PUZZLE_BOOKS_DIR.
EXPECTED lists every name used from it with its parameters; tests/test_reuse.py checks
them, so a change in that package fails here, loudly, in one place.
"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DIR = os.path.join(os.path.dirname(HERE), "puzzle-books")

EXPECTED = {
    "kdp": {
        "printing_cost": ["pages", "width_in", "height_in", "binding", "marketplace"],
        "royalty": ["list_price", "pages", "width_in", "height_in", "binding", "marketplace"],
        "min_list_price": ["pages", "width_in", "height_in", "binding", "marketplace"],
        "cover_size": ["width_in", "height_in", "pages"],
        "spine_width": ["pages"],
        "min_gutter": ["pages"],
        "price_table": ["book", "pages", "binding"],
        "price_problems": ["rows"],
        "after_withholding": ["amount", "rate"],
    },
    "wordsearch": {
        "make": ["words", "rng", "size", "band", "other_words", "blocklist", "searches"],
        "problems": ["grid", "placements", "other_words", "blocklist"],
        "load_blocklist": ["path"],
        "fingerprint": ["grid_rows"],
    },
    "pdfcheck": {"problems": ["path", "pages", "size", "tolerance", "allow_rgb"]},
    "registry": {"check": ["registry", "slug", "hashes"], "record": ["path", "slug", "hashes"],
                 "load": ["path"]},
}

_cache = {}


def folder():
    return os.path.abspath(os.environ.get("PUZZLE_BOOKS_DIR") or DEFAULT_DIR)


def set_folder(path):
    if path:
        os.environ["PUZZLE_BOOKS_DIR"] = os.path.abspath(path)
    _cache.clear()


def module(name):
    """puzzlebooks.<name>, imported from the sibling folder."""
    if name not in EXPECTED:
        raise KeyError("not a reused module: %s" % name)
    if name not in _cache:
        root = folder()
        if not os.path.isdir(os.path.join(root, "puzzlebooks")):
            raise ImportError("puzzle-books package not found at %s" % root)
        if root not in sys.path:
            sys.path.insert(0, root)
        _cache[name] = importlib.import_module("puzzlebooks." + name)
    return _cache[name]


def kdp():
    return module("kdp")


def wordsearch():
    return module("wordsearch")


def pdfcheck():
    return module("pdfcheck")


def registry():
    return module("registry")
