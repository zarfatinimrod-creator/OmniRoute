"""Spreadshirt and Displate files drawn by the design-catalog generators.

design-catalog (../design-catalog) is imported read-only: nothing here writes into it."""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DESIGN_CATALOG = os.path.normpath(os.path.join(HERE, "..", "design-catalog"))

HONEST_LINE = "Drawn by original code written with an AI coding assistant; no image-generation model."


def use_catalog(path=None):
    """Put the design-catalog folder on sys.path so `import designcat` works. Returns it."""
    folder = os.path.abspath(path or os.environ.get("POD_EXPORTS_DESIGN_CATALOG") or DESIGN_CATALOG)
    if not os.path.isfile(os.path.join(folder, "designcat", "registry.py")):
        raise SystemExit("design-catalog not found at %s" % folder)
    if folder not in sys.path:
        sys.path.insert(0, folder)
    return folder


_BUILD = None


def catalog_build():
    """design-catalog's build.py, loaded under its own module name (its generate() draws one
    design from a seed exactly as the catalogue build does)."""
    global _BUILD
    if _BUILD is None:
        folder = use_catalog()
        spec = importlib.util.spec_from_file_location("designcat_build", os.path.join(folder, "build.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _BUILD = mod
    return _BUILD


def generate(fid, seed):
    """The catalogue design `fid` drawn from `seed` (same bytes as a catalogue build)."""
    b = catalog_build()
    from designcat import registry

    registry.load_all()
    return b.generate(registry.REGISTRY[fid], seed)
