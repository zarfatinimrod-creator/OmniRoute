"""Build the six Creative Market pattern packs and the shop application kit.

    python3 build.py --out OUT_DIR [--refs-root DIR] [--seed 1] [--stage all]

OUT_DIR gets products/ (one folder per pack: ZIP, previews, listing texts), application/
(Behance project, shop request answers, avatar, banner), checks/ (seam previews, contact sheet,
near-duplicate report), work/ (intermediate files) and manifest.json.
--refs-root is the folder holding the other build outputs whose manifests are compared for
near-duplicates (default: the parent of OUT_DIR). Stages: select, files, previews, texts, kit,
zip, exclusive, all. Every stage reads what the earlier stages wrote, so one can be re-run alone.
"""

import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import cmpacks  # noqa: E402

cmpacks.use_design_catalog()

from cmpacks import packs as P  # noqa: E402

STAGES = ["select", "files", "previews", "texts", "kit", "zip", "exclusive"]


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def paths(out):
    return dict(
        out=out,
        work=os.path.join(out, "work"),
        products=os.path.join(out, "products"),
        application=os.path.join(out, "application"),
        checks=os.path.join(out, "checks"),
        selection=os.path.join(out, "work", "selection.json"),
        manifest=os.path.join(out, "manifest.json"),
    )


def load_json(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1, sort_keys=True, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)


def refs_for(args, pth):
    from cmpacks import select

    manifests = select.find_manifests(args.refs_root, skip=[pth["out"]])
    return select.load_refs(manifests, args.refs_root)


def stage_select(args, pth, packs):
    from cmpacks import select

    refs, counts = refs_for(args, pth)
    log("reference manifests: %s (%d hashes)" % (", ".join("%s=%d" % c for c in counts), len(refs)))
    kept = select.select(packs, refs, os.path.join(pth["work"], "select"), args.seed, log=log)
    tiles = os.path.join(pth["work"], "tiles")
    os.makedirs(tiles, exist_ok=True)
    recs = load_json(pth["selection"], {"designs": {}})
    for (pid, i), rec in sorted(kept.items()):
        label = "%s-%02d" % (pid, i + 1)
        with open(os.path.join(tiles, label + ".svg"), "w", encoding="utf-8") as fh:
            fh.write(rec.pop("svg_text"))
        recs["designs"][label] = rec
    recs["seed"] = args.seed
    recs["reference_manifests"] = counts
    save_json(pth["selection"], recs)
    log("selected %d designs" % len(kept))


def stage_files(args, pth, packs):
    from cmpacks import files

    sel = load_json(pth["selection"])
    files.build_files(packs, sel, pth, log=log)


def stage_previews(args, pth, packs):
    from cmpacks import previews

    sel = load_json(pth["selection"])
    previews.build_previews(packs, sel, pth, log=log)


def stage_texts(args, pth, packs):
    from cmpacks import texts

    sel = load_json(pth["selection"])
    texts.build_texts(packs, sel, pth, log=log)


def stage_kit(args, pth, packs):
    from cmpacks import kit

    sel = load_json(pth["selection"])
    kit.build_kit(packs, sel, pth, args, log=log)


def stage_zip(args, pth, packs):
    from cmpacks import files

    files.build_zips(packs, pth, log=log)


def stage_exclusive(args, pth, packs):
    from cmpacks import exclusive

    exclusive.report(pth, args.refs_root, log=log)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, help="output folder (outside the repository)")
    ap.add_argument("--refs-root", help="folder with other build outputs (default: parent of --out)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--stage", default="all", choices=STAGES + ["all"])
    ap.add_argument("--packs", help="comma-separated pack ids (default: all six)")
    args = ap.parse_args(argv)
    args.out = os.path.abspath(args.out)
    args.refs_root = os.path.abspath(args.refs_root or os.path.dirname(args.out))
    root = cmpacks.repo_root()
    if root and cmpacks.inside(args.out, root):
        raise SystemExit("--out must be outside the repository (%s)" % root)
    pth = paths(args.out)
    os.makedirs(args.out, exist_ok=True)
    packs = P.PACKS
    if args.packs:
        want = args.packs.split(",")
        packs = [p for p in packs if p.pid in want]
    stages = STAGES if args.stage == "all" else [args.stage]
    for s in stages:
        t = time.time()
        log("stage %s" % s)
        globals()["stage_" + s](args, pth, packs)
        log("stage %s done in %.0f s" % (s, time.time() - t))


if __name__ == "__main__":
    main()
