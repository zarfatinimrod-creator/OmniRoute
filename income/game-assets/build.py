#!/usr/bin/env python3
"""Build the code-made game asset products into an output folder OUTSIDE this repository.

  python3 build.py --out DIR --seed N [--only textures|sfx|sampler|listen|store] [--res 1k|2k]
                   [--workers N] [--three DIR] [--owner-reviewed]

Products (see README.md): A/B texture packs, C sound pack, D free sampler, E listen page, store files.
The seed is never stored in the repository; it is written to DIR/build-info.json.
"""

import argparse
import csv
import json
import os
import shutil
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from gamepacks import docs, listen, previews, reel, store, texbuild, zips  # noqa: E402
from gamepacks import sfxbuild  # noqa: E402
from gamepacks import tex_recipes as tr  # noqa: E402

STEPS = ["textures", "sfx", "sampler", "listen", "store"]
SFX_COLS = ["category", "description", "channels", "duration_s", "peak_dbfs", "true_peak_dbtp", "m_max_lufs"]


# ---------------------------------------------------------------- paths and guards

def repo_root():
    d = HERE
    while d != os.path.dirname(d):
        if os.path.exists(os.path.join(d, ".git")):
            return d
        d = os.path.dirname(d)
    return HERE


def check_out_path(out):
    """Refuse an output folder inside the repository: products never go into the public repo."""
    o = os.path.realpath(out)
    r = os.path.realpath(repo_root())
    if o == r or o.startswith(r + os.sep) or r.startswith(o + os.sep):
        raise SystemExit("refusing --out inside (or above) the repository; choose a folder outside it")
    return o


def stage_dir(out, key):
    return os.path.join(out, "work", "stage", key)


def dist_zip(out, key):
    p = docs.PRODUCTS[key]
    return os.path.join(out, p["dir"], "dist", p["zip"])


def zip_top(key):
    return "" if key == "E" else os.path.splitext(docs.PRODUCTS[key]["zip"])[0]


def ensure_stage(out, key):
    """Unpacked product folder; re-extracted from its zip when a later step runs on its own."""
    st = stage_dir(out, key)
    if os.path.isdir(st):
        return st
    z = dist_zip(out, key)
    if not os.path.exists(z):
        raise SystemExit(f"product {key} is not built yet (run its step first)")
    tmp = st + ".tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    with zipfile.ZipFile(z) as zf:
        zf.extractall(tmp)
    top = zip_top(key)
    os.makedirs(os.path.dirname(st), exist_ok=True)
    os.rename(os.path.join(tmp, top) if top else tmp, st)
    shutil.rmtree(tmp, ignore_errors=True)
    return st


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


def finish_zip(out, key, stage):
    z = dist_zip(out, key)
    if os.path.exists(z):
        os.remove(z)
    zips.make_zip(stage, z, top=zip_top(key))
    print(f"  {os.path.relpath(z, out)}  {docs.human_size(os.path.getsize(z))}", flush=True)
    return z


# ---------------------------------------------------------------- A, B: texture packs

def materials_json(pack, results):
    out = []
    for r in results:
        s = dict(r["stats"])
        slug = s.pop("slug")
        s.pop("pack")
        out.append({"material": f"{pack}_{slug}", "slug": slug, "intent": tr.recipe(pack, slug)[2],
                    "techniques": tr.TECHNIQUES[slug], **s})
    return json.dumps(out, indent=1) + "\n"


def build_textures(out, seed, workers, three, reviewed, write_2k):
    for key in ("A", "B"):
        p = docs.PRODUCTS[key]
        pack = p["pack"]
        st = stage_dir(out, key)
        shutil.rmtree(st, ignore_errors=True)
        print(f"[textures] {p['title']}", flush=True)
        results = texbuild.build_pack(pack, seed, st, workers=workers, write_2k=write_2k)
        slugs = [m[0] for m in tr.PACKS[pack]["materials"]]
        previews.render_previews(st, pack, slugs, three, os.path.join(st, "Previews"), os.path.join(out, "work"))
        write(os.path.join(st, "README.txt"), docs.pack_readme(pack, p["zip"], reviewed))
        write(os.path.join(st, "LICENSE.txt"), docs.licence_text(p["title"]))
        write(os.path.join(st, "IMPORT_NOTES.txt"), docs.IMPORT_NOTES.format(title=p["title"]))
        write(os.path.join(st, "materials.json"), materials_json(pack, results))
        zips.write_manifest(st)
        finish_zip(out, key, st)


# ---------------------------------------------------------------- C: sound pack

def sfx_rows_from_stage(st, wav_root="WAV"):
    """Rows (one per WAV) read back from manifest.csv, with absolute wav paths."""
    with open(os.path.join(st, "manifest.csv"), encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if r["file"].startswith(wav_root + "/") and r["file"].endswith(".wav")]
    out = []
    for r in rows:
        out.append({"file": os.path.splitext(os.path.basename(r["file"]))[0], "category": r["category"],
                    "description": r["description"], "channels": int(r["channels"]),
                    "duration_s": float(r["duration_s"]), "peak_dbfs": float(r["peak_dbfs"]),
                    "true_peak_dbtp": float(r["true_peak_dbtp"]), "m_max_lufs": float(r["m_max_lufs"]),
                    "wav": os.path.join(st, r["file"])})
    order = {sfxbuild.sr.file_stem(e[0], e[1], e[2]): i for i, e in enumerate(sfxbuild.sr.SOUNDS)}
    return sorted(out, key=lambda r: order.get(r["file"], 10 ** 6))


def sfx_manifest(st, rows, prefix=""):
    extra = {}
    for r in rows:
        meta = {k: r[k] for k in SFX_COLS}
        extra[f"{prefix}WAV/{r['category']}/{r['file']}.wav"] = meta
        extra[f"{prefix}OGG/{r['category']}/{r['file']}.ogg"] = meta
    return extra


def build_sfx(out, seed, workers, reviewed):
    key = "C"
    p = docs.PRODUCTS[key]
    st = stage_dir(out, key)
    shutil.rmtree(st, ignore_errors=True)
    print(f"[sfx] {p['title']}", flush=True)
    rows = sfxbuild.build_all(seed, os.path.join(st, "WAV"), os.path.join(st, "OGG"), workers=workers)
    work = os.path.join(out, "work", "reel")
    prev = os.path.join(st, "Preview")
    os.makedirs(prev, exist_ok=True)
    reel.preview_reel(rows, os.path.join(prev, "sfx_preview_reel.mp4"), work)
    reel.highlight_reel(rows, os.path.join(prev, "sfx_highlight_30s.mp4"), work)
    reel.spectrogram_sheet(rows, os.path.join(prev, "sfx_spectrogram_sheet.png"), work)
    rev = os.path.join(out, "review")
    os.makedirs(rev, exist_ok=True)
    for f in ("sfx_preview_reel.mp4", "sfx_highlight_30s.mp4"):
        shutil.copyfile(os.path.join(prev, f), os.path.join(rev, f))
    write(os.path.join(st, "README.txt"), docs.sfx_readme(rows, reviewed))
    write(os.path.join(st, "LICENSE.txt"), docs.licence_text(p["title"]))
    zips.write_manifest(st, sfx_manifest(st, rows))
    finish_zip(out, key, st)


# ---------------------------------------------------------------- D: sampler, E: listen page

def build_sampler(out, reviewed):
    key = "D"
    p = docs.PRODUCTS[key]
    st = stage_dir(out, key)
    shutil.rmtree(st, ignore_errors=True)
    print(f"[sampler] {p['title']}", flush=True)
    src = {"sbr": ensure_stage(out, "A"), "wmp": ensure_stage(out, "B")}
    for pack, slug in docs.SAMPLER_MATERIALS:
        shutil.copytree(os.path.join(src[pack], "1K", slug), os.path.join(st, "Textures", "1K", slug))
        os.makedirs(os.path.join(st, "Textures", "Retro256"), exist_ok=True)
        r = f"{pack}_{slug}_256_basecolor.png"
        shutil.copyfile(os.path.join(src[pack], "Retro256", r), os.path.join(st, "Textures", "Retro256", r))
        os.makedirs(os.path.join(st, "Textures", "Previews"), exist_ok=True)
        for kind in ("sphere", "tile2x2"):
            f = f"{slug}_{kind}.jpg"
            shutil.copyfile(os.path.join(src[pack], "Previews", f), os.path.join(st, "Textures", "Previews", f))
    c = ensure_stage(out, "C")
    rows = [r for r in sfx_rows_from_stage(c) if r["file"] in docs.SAMPLER_SOUNDS]
    for r in rows:
        for kind, ext in (("WAV", "wav"), ("OGG", "ogg")):
            d = os.path.join(st, "Sounds", kind, r["category"])
            os.makedirs(d, exist_ok=True)
            shutil.copyfile(os.path.join(c, kind, r["category"], f"{r['file']}.{ext}"),
                            os.path.join(d, f"{r['file']}.{ext}"))
    write(os.path.join(st, "README.txt"), docs.sampler_readme(rows, reviewed))
    write(os.path.join(st, "LICENSE.txt"), docs.licence_text(p["title"]))
    write(os.path.join(st, "IMPORT_NOTES.txt"), docs.IMPORT_NOTES.format(title=p["title"]))
    zips.write_manifest(st, sfx_manifest(st, rows, prefix="Sounds/"))
    finish_zip(out, key, st)


def build_listen(out):
    key = "E"
    st = stage_dir(out, key)
    shutil.rmtree(st, ignore_errors=True)
    print(f"[listen] {docs.PRODUCTS[key]['title']}", flush=True)
    rows = sfx_rows_from_stage(ensure_stage(out, "C"))
    listen.build_listen_page(rows, st)
    finish_zip(out, key, st)


# ---------------------------------------------------------------- store files

def tree_lines(st, top, max_lines=70):
    """Folder tree with file counts for the 'what is in the zip' sheet."""
    lines = [f"{top}/"]
    for d, dirs, files in sorted(os.walk(st)):
        dirs.sort()
        rel = os.path.relpath(d, st)
        depth = 0 if rel == "." else rel.count(os.sep) + 1
        if rel != ".":
            sub = [f for f in files]
            lines.append("    " * depth + f"{os.path.basename(d)}/" + (f"  ({len(sub)} files)" if sub else ""))
        else:
            for f in sorted(files):
                lines.append("    " + f)
    return lines[:max_lines]


def build_store(out, reviewed):
    print("[store]", flush=True)
    infos = {}
    for key in "ABCDE":
        z = dist_zip(out, key)
        infos[key] = {"zip": docs.PRODUCTS[key]["zip"], "zip_size": os.path.getsize(z),
                      "zip_size_h": docs.human_size(os.path.getsize(z))}
    stages = {k: ensure_stage(out, k) for k in "ABCD"}
    for key in ("A", "B"):
        st = stages[key]
        infos[key]["n_png_1k"] = sum(len(fs) for d, _ds, fs in os.walk(os.path.join(st, "1K")))
    sdir = {k: os.path.join(out, "store", docs.PRODUCTS[k]["dir"]) for k in "ABCDE"}
    for k in sdir:
        shutil.rmtree(sdir[k], ignore_errors=True)
    store.texture_store("sbr", os.path.join(stages["A"], "Previews"), stages["A"], sdir["A"], "Stone, Brick & Ruins",
                        ["cobblestone", "castle_ashlar", "sandstone_layered", "brick_mossy"], ["red_brick_old"],
                        ["rubble_wall", "hex_stone_tiles", "dry_cracked_earth"])
    store.texture_store("wmp", os.path.join(stages["B"], "Previews"), stages["B"], sdir["B"], "Wood, Metal & Panels",
                        ["copper_patina", "oak_planks", "steel_diamond_plate"], ["oak_planks", "steel_rusted_plate"],
                        ["wood_parquet_herringbone", "corrugated_metal_paint", "metal_grate_floor"])
    rows = sfx_rows_from_stage(stages["C"])
    store.sfx_store(rows, os.path.join(stages["C"], "Preview", "sfx_spectrogram_sheet.png"), sdir["C"],
                    tree_lines(stages["C"], zip_top("C")))
    srows = sfx_rows_from_stage(stages["D"], wav_root="Sounds/WAV")
    store.sampler_store(docs.SAMPLER_MATERIALS, srows, sdir["D"], tree_lines(stages["D"], zip_top("D")),
                        {"sbr": os.path.join(stages["A"], "Previews"), "wmp": os.path.join(stages["B"], "Previews")},
                        {"sbr": stages["A"], "wmp": stages["B"]})
    store.listen_cover(rows, sdir["E"])
    for key in "ABCDE":
        write(os.path.join(sdir[key], "itch.md"), docs.itch_md(key, infos[key], reviewed))
        write(os.path.join(sdir[key], "itch.html"), docs.md_to_html(docs.store_description(key, infos[key], reviewed)))
        if key in "ABCD":
            write(os.path.join(sdir[key], "gumroad.md"), docs.shop_md(key, infos[key], "Gumroad", reviewed))
            write(os.path.join(sdir[key], "payhip.md"), docs.shop_md(key, infos[key], "Payhip", reviewed))
        if key in "ABC":
            write(os.path.join(sdir[key], "unity.md"), docs.unity_md(key, infos[key], reviewed))
    write(os.path.join(out, "handover-he.md"), docs.handover_he(infos, os.path.basename(out)))


# ---------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, help="output folder (must be outside the repository)")
    ap.add_argument("--seed", required=True, type=int, help="product seed (kept out of the repository)")
    ap.add_argument("--only", choices=STEPS, action="append", help="run only these steps (repeatable)")
    ap.add_argument("--res", choices=["1k", "2k"], default="1k", help="2k also writes 2K map folders")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--three", default=os.environ.get("GAMEPACKS_THREE_DIR"),
                    help="node_modules/three folder (three@0.187.0); or set GAMEPACKS_THREE_DIR")
    ap.add_argument("--owner-reviewed", action="store_true",
                    help="the owner has looked at every material and listened to every sound; adds the "
                         "review sentence to the disclosure")
    ap.add_argument("--keep-work", action="store_true", help="keep the unpacked work folder")
    a = ap.parse_args(argv)
    out = check_out_path(a.out)
    os.makedirs(out, exist_ok=True)
    steps = a.only or STEPS
    if "textures" in steps and not (a.three and os.path.exists(os.path.join(a.three, "build", "three.module.js"))):
        raise SystemExit("--three must point at an installed three@0.187.0 (npm install three@0.187.0)")
    with open(os.path.join(out, "build-info.json"), "w") as fh:
        json.dump({"seed": a.seed}, fh)
        fh.write("\n")
    if "textures" in steps:
        build_textures(out, a.seed, a.workers, a.three, a.owner_reviewed, a.res == "2k")
    if "sfx" in steps:
        build_sfx(out, a.seed, a.workers, a.owner_reviewed)
    if "sampler" in steps:
        build_sampler(out, a.owner_reviewed)
    if "listen" in steps:
        build_listen(out)
    if "store" in steps:
        build_store(out, a.owner_reviewed)
    if not a.keep_work:
        shutil.rmtree(os.path.join(out, "work"), ignore_errors=True)
    print("done", flush=True)


if __name__ == "__main__":
    main()
