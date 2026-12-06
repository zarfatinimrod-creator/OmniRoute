"""Spoonflower-only variants of the design-catalog seamless patterns.

design-catalog (../design-catalog) is imported read-only: nothing here writes into it."""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # income/spoonflower
DESIGN_CATALOG = os.path.normpath(os.path.join(HERE, "..", "design-catalog"))
REPO_ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))


def use_design_catalog(path=None):
    """Put the design-catalog folder on sys.path so `import designcat` works. Returns it."""
    folder = os.path.abspath(path or os.environ.get("SPOONFLOWER_DESIGN_CATALOG") or DESIGN_CATALOG)
    if not os.path.isdir(os.path.join(folder, "designcat")):
        raise SystemExit("design-catalog not found (expected a designcat package in it)")
    if folder not in sys.path:
        sys.path.insert(0, folder)
    return folder


import re  # noqa: E402

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# pieces joined so these lines do not match themselves
LOCAL_PATH = re.compile("/" + "tmp\\b|" + "scratch" + "pad|" + "/" + "home/")
OUTPUT_EXT = (".png", ".svg", ".csv", ".json", ".pdf", ".jpg")


def scan_code_folder(folder=HERE, extra_words=()):
    """Problems in the public code folder: output files, binaries, e-mail addresses, local
    paths, and any of extra_words (the seed, private words). Never prints the words."""
    bad = []
    words = [w.lower() for w in extra_words if w]
    for dp, dn, fn in os.walk(folder):
        dn[:] = [d for d in dn if d not in ("__pycache__", ".git")]
        for f in sorted(fn):
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, folder)
            if f.endswith(".pyc"):
                continue
            if f.endswith(OUTPUT_EXT):
                bad.append(rel + " (output file in the code folder)")
                continue
            try:
                with open(p, encoding="utf-8") as fh:
                    text = fh.read()
            except UnicodeDecodeError:
                bad.append(rel + " (binary)")
                continue
            if EMAIL.search(text):
                bad.append(rel + " (e-mail address)")
            if LOCAL_PATH.search(text):
                bad.append(rel + " (local path)")
            low = text.lower()
            if any(w in low for w in words):
                bad.append(rel + " (seed or private word)")
    return bad


def inside(path, folder):
    """True when `path` is `folder` or lies under it (both resolved)."""
    path, folder = os.path.realpath(path), os.path.realpath(folder)
    return os.path.commonpath([path, folder]) == folder
