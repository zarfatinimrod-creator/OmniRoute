"""Digital-paper packs drawn with the design-catalog generators.

design-catalog (../design-catalog) is imported read-only: nothing here writes into it."""

import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # income/digital-paper
DESIGN_CATALOG = os.path.normpath(os.path.join(HERE, "..", "design-catalog"))
REPO_ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))

HONEST_LINE = "Drawn by original code written with an AI coding assistant; no image-generation model."


def use_design_catalog(path=None):
    """Put the design-catalog folder on sys.path so `import designcat` works. Returns it."""
    folder = os.path.abspath(path or os.environ.get("DIGITALPAPER_DESIGN_CATALOG") or DESIGN_CATALOG)
    if not os.path.isdir(os.path.join(folder, "designcat")):
        raise SystemExit("design-catalog not found (expected a designcat package in it)")
    if folder not in sys.path:
        sys.path.insert(0, folder)
    return folder


EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# pieces joined so these patterns do not match their own source line
LOCAL_PATH = re.compile("/" + "tmp\\b|" + "scratch" + "pad|" + "/" + "home/|" + "/" + "root/")
OUTPUT_EXT = (".png", ".svg", ".csv", ".json", ".pdf", ".jpg", ".jpeg", ".zip")
# the one address the owner steps name: Creative Fabrica's public designer desk, printed on
# every designer help page (not a personal address)
CF_DESIGNER_DESK = "designers@creativefabrica.com"
ALLOWED_EMAILS = (CF_DESIGNER_DESK,)


def private_words(extra=()):
    """Words that must never appear in this folder: DIGITALPAPER_PRIVATE_WORDS (comma separated)
    plus `extra` (the store name, the seed). Empty strings are dropped."""
    words = [w.strip() for w in os.environ.get("DIGITALPAPER_PRIVATE_WORDS", "").split(",")]
    words += [w for w in extra if w]
    return [w for w in words if w]


def scan_code_folder(folder=HERE, extra_words=()):
    """Problems in the public code folder: output files, binaries, e-mail addresses, local
    paths, and any of extra_words (store name, seed, private words). Never prints the words."""
    bad = []
    words = [w.lower() for w in extra_words if w]
    for dp, dn, fn in os.walk(folder):
        dn[:] = [d for d in dn if d not in ("__pycache__", ".git")]
        for f in sorted(fn):
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, folder)
            if f.endswith(".pyc"):
                continue
            if f.lower().endswith(OUTPUT_EXT):
                bad.append(rel + " (output file in the code folder)")
                continue
            try:
                with open(p, encoding="utf-8") as fh:
                    text = fh.read()
            except UnicodeDecodeError:
                bad.append(rel + " (binary)")
                continue
            if any(m.group(0) not in ALLOWED_EMAILS for m in EMAIL.finditer(text)):
                bad.append(rel + " (e-mail address)")
            if LOCAL_PATH.search(text):
                bad.append(rel + " (local path)")
            low = text.lower()
            if any(w in low for w in words):
                bad.append(rel + " (store name, seed or private word)")
    return bad


def inside(path, folder):
    """True when `path` is `folder` or lies under it (both resolved)."""
    path, folder = os.path.realpath(path), os.path.realpath(folder)
    return os.path.commonpath([path, folder]) == folder
