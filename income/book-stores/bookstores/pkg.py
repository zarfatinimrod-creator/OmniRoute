"""Access to the puzzle-book generator (read only) and to the finished paperbacks.

The generator lives in a sibling folder (`../puzzle-books`) or wherever --pkg
points. Nothing here writes to it. Overrides such as a different gutter are made
inside this process only, and undone afterwards.
"""
import contextlib
import hashlib
import importlib
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_PKG = os.path.join(os.path.dirname(HERE), "puzzle-books")

_loaded = {}


def load(pkg_dir=None):
    """Import the generator's modules from `pkg_dir` and return them as a dict."""
    pkg_dir = os.path.abspath(pkg_dir or os.environ.get("PUZZLE_PKG") or DEFAULT_PKG)
    if pkg_dir in _loaded:
        return _loaded[pkg_dir]
    if not os.path.isdir(os.path.join(pkg_dir, "puzzlebooks")):
        raise SystemExit("no puzzlebooks package in %s (give --pkg)" % pkg_dir)
    if pkg_dir not in sys.path:
        sys.path.insert(0, pkg_dir)
    names = ("books", "kdp", "layout", "pdf_cover", "pdf_interior", "registry")
    # importing would write __pycache__ into the generator's folder: it is only read
    bytecode, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        mods = {name: importlib.import_module("puzzlebooks." + name) for name in names}
    finally:
        sys.dont_write_bytecode = bytecode
    mods["dir"] = pkg_dir
    _loaded[pkg_dir] = mods
    return mods


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def is_repository(pkg_dir):
    """True when `pkg_dir` is this repository's own generator (`../puzzle-books`), not a
    copy: only that one is kept, so only a build made with it can be made again."""
    return os.path.realpath(pkg_dir) == os.path.realpath(DEFAULT_PKG)


def code_files(mods):
    """The generator files a build ran on, relative to its folder: every `puzzlebooks`
    module imported so far (call it after the last render), the package's data files and
    the book definitions. Modules the build never loads (the KDP handover, A+ content...)
    are left out, so their edits do not mark a finished folder as stale."""
    pkg_dir, names = mods["dir"], set()
    package = os.path.join(pkg_dir, "puzzlebooks") + os.sep
    for module in list(sys.modules.values()):
        path = os.path.abspath(getattr(module, "__file__", None) or os.sep)
        if path.startswith(package):
            names.add(os.path.relpath(path, pkg_dir))
    for part, keep in (("puzzlebooks", lambda n: not n.endswith((".py", ".pyc"))),
                       ("books", lambda n: True)):
        for root, dirs, files in os.walk(os.path.join(pkg_dir, part)):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            names.update(os.path.relpath(os.path.join(root, n), pkg_dir) for n in files if keep(n))
    return sorted(names)


def fingerprint(pkg_dir, files):
    """SHA-256 over the names and contents of `files` (from code_files) in `pkg_dir`: equal
    fingerprints, same generator code; a missing file counts as a change."""
    digest = hashlib.sha256()
    for name in files:
        path = os.path.join(pkg_dir, name)
        digest.update(name.encode() + b"\0")
        digest.update((sha256(path) if os.path.isfile(path) else "missing").encode() + b"\n")
    return digest.hexdigest()


def read_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


CHECKS = {
    "sudoku": ("check_ladder", "ladder_hashes"),
    "wordsearch": ("check_wordsearch", "wordsearch_hashes"),
    "nonogram": ("check_nonograms", "nonogram_hashes"),
}


def load_paperback(mods, slug, folder):
    """The finished paperback `slug` in `folder`: definition, puzzles, build-info and
    metadata, after proving its puzzles.json is the one it was built from (SHA-256 in
    build-info.json), re-proving every puzzle with the generator's own checks, and
    comparing the puzzle fingerprints with the folder's registry.json."""
    books, registry = mods["books"], mods["registry"]
    book = books.load_book(slug)
    base = os.path.join(folder, slug)
    for name in ("puzzles.json", "build-info.json", "metadata.json", "interior.pdf", "cover.pdf"):
        if not os.path.exists(os.path.join(base, name)):
            raise SystemExit("%s/%s is missing in %s" % (slug, name, folder))
    info = read_json(os.path.join(base, "build-info.json"))
    meta = read_json(os.path.join(base, "metadata.json"))
    puzzles_path = os.path.join(base, "puzzles.json")
    if sha256(puzzles_path) != info["files"]["puzzles.json"]["sha256"]:
        raise SystemExit("%s/puzzles.json is not the file the paperback was built from" % slug)
    for name in ("interior.pdf", "cover.pdf"):
        if sha256(os.path.join(base, name)) != info["files"][name]["sha256"]:
            raise SystemExit("%s/%s differs from its build-info.json" % (slug, name))
    data = read_json(puzzles_path)
    check, hashes = CHECKS[book["kind"]]
    proved = getattr(books, check)(data, book) if book["kind"] == "wordsearch" else (
        getattr(books, check)(data))
    marks = getattr(books, hashes)(data)
    stored = registry.load(os.path.join(folder, "registry.json"))["books"].get(slug)
    if stored != sorted(marks):
        raise SystemExit("%s: the puzzles do not match the paperback's registry entry" % slug)
    return {
        "slug": slug, "book": book, "data": data, "info": info, "meta": meta, "folder": base,
        "interior": os.path.join(base, "interior.pdf"), "cover": os.path.join(base, "cover.pdf"),
        "proof": {"puzzles_reproved": proved, "fingerprints": len(marks),
                  "puzzles_json_sha256": info["files"]["puzzles.json"]["sha256"],
                  "kdp_interior_sha256": info["files"]["interior.pdf"]["sha256"],
                  "kdp_cover_sha256": info["files"]["cover.pdf"]["sha256"],
                  "metadata_json_sha256": sha256(os.path.join(base, "metadata.json"))},
    }


@contextlib.contextmanager
def gutter(mods, inches, top_in=None):
    """Inside the block the generator lays out bound interiors with an inside margin
    of `inches` (it adds 0.25 in to kdp.min_gutter) and, if given, a top margin of
    `top_in`; both restored afterwards."""
    kdp, layout = mods["kdp"], mods["layout"]
    original, margins = kdp.min_gutter, layout.book_margins
    kdp.min_gutter = lambda pages: inches - 0.25
    if top_in is not None:
        layout.book_margins = lambda pages, gutter_in, **kw: margins(
            pages, gutter_in, **dict(kw, top_in=top_in))
    try:
        yield
    finally:
        kdp.min_gutter, layout.book_margins = original, margins


BUILDERS = {"sudoku": "build_sudoku", "wordsearch": "build_wordsearch", "nonogram": "build_nonogram"}


def render_interior(mods, pb, path, gutter_in=None, font_dir=None, top_in=None):
    """Lay out the paperback's interior again from its puzzles.json, at `gutter_in`
    (None: the generator's own KDP margins). Returns the generator's summary."""
    build = getattr(mods["pdf_interior"], BUILDERS[pb["book"]["kind"]])
    args = (pb["book"], pb["data"], pb["info"]["author"], path)
    kwargs = {"font_dir": font_dir, "year": pb["info"]["year"]}
    if gutter_in is None:
        return build(*args, **kwargs)
    with gutter(mods, gutter_in, top_in):
        return build(*args, **kwargs)
