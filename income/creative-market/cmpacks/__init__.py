"""Creative Market seamless-pattern packs.

design-catalog (../design-catalog, or the folder named by CM_DESIGN_CATALOG) is imported
read-only: its generators, palettes, SVG writer, renderer, mask hash and verify module. Nothing
here writes into it."""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def design_catalog_dir(path=None):
    path = path or os.environ.get("CM_DESIGN_CATALOG") or os.path.join(HERE, "..", "design-catalog")
    return os.path.abspath(path)


def use_design_catalog(path=None):
    """Put design-catalog on sys.path (once) and return its folder."""
    d = design_catalog_dir(path)
    if not os.path.isdir(os.path.join(d, "designcat")):
        raise SystemExit("design-catalog not found at %s (set CM_DESIGN_CATALOG)" % d)
    if d not in sys.path:
        sys.path.insert(0, d)
    return d


def repo_root(start=HERE):
    """The git repository that holds this folder (or None)."""
    d = os.path.abspath(start)
    while True:
        if os.path.exists(os.path.join(d, ".git")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def inside(path, folder):
    path, folder = os.path.realpath(path), os.path.realpath(folder)
    return path == folder or path.startswith(folder + os.sep)
