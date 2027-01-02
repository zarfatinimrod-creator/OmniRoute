#!/usr/bin/env python3
"""Build the Spreadshirt and Displate kits from the design-catalog generators.

    python3 make_kits.py --out OUT --catalog CATALOG_OUT --seed SEED
                         [--only spreadshirt|displate] [--workers 3] [--owner-notes FILE]

CATALOG_OUT is the output folder of a design-catalog build (it holds manifest.json, the
TeePublic SVGs and the Adobe Stock files). The Spreadshirt files are redrawn with the seed in
that manifest; the Displate pieces use SEED (or the POD_EXPORTS_SEED variable), which is never
stored in this folder. OUT must lie outside the repository. The same inputs give the same
files."""
import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import podexports  # noqa: E402


def repo_root(start):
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


def parse(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True, help="output folder, outside the repository")
    ap.add_argument("--catalog", required=True, help="output folder of a design-catalog build")
    ap.add_argument("--seed", default=os.environ.get("POD_EXPORTS_SEED"), help="Displate seed (env POD_EXPORTS_SEED)")
    ap.add_argument("--only", choices=("spreadshirt", "displate"))
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--owner-notes", default=os.environ.get("POD_EXPORTS_OWNER_NOTES"),
                    help="owner-notes JSON outside the repository (env POD_EXPORTS_OWNER_NOTES)")
    ap.add_argument("--design-catalog", default=None, help="design-catalog code folder (default ../design-catalog)")
    args = ap.parse_args(argv)
    root = repo_root(HERE)
    for name in ("out", "owner_notes"):
        value = getattr(args, name)
        if value and root and inside(value, root):
            sys.exit("--%s must lie outside the repository" % name.replace("_", "-"))
    if args.only != "spreadshirt" and not args.seed:
        sys.exit("no Displate seed: pass --seed or set POD_EXPORTS_SEED")
    if not os.path.isfile(os.path.join(args.catalog, "manifest.json")):
        sys.exit("no manifest.json in --catalog")
    return args


def main(argv=None):
    args = parse(argv)
    podexports.use_catalog(args.design_catalog)
    from podexports import displate, owner, spreadshirt

    notes = owner.load_notes(args.owner_notes)
    os.makedirs(args.out, exist_ok=True)
    t0 = time.time()
    if args.only in (None, "spreadshirt"):
        m = spreadshirt.build(args.out, args.catalog, workers=args.workers, notes=notes)
        print("spreadshirt: %d files, closest pair %d bits (need %d)" % (
            len(m["files"]), m["closest_pair"]["distance"], m["threshold_bits"]))
    if args.only in (None, "displate"):
        m = displate.build(args.out, args.seed, args.catalog, workers=args.workers, notes=notes)
        print("displate: %d files, closest pair %d bits (need %d)" % (
            len(m["files"]), m["closest_pair_art_region"]["distance"], m["threshold_bits"]))
    print("done in %.0f s" % (time.time() - t0))


if __name__ == "__main__":
    main()
