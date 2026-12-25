"""Build one material: run its recipe at 2048 px, derive the map set, write PNG files.

The 1K set is the exact 2x2 box average of the 2K set, so it tiles exactly like 2K.
2K files are only written when asked (they are large); 1K + the 256 px retro colour map
are the shipped default.
"""

import os
import zlib

import numpy as np

from . import tex_recipes as tr
from . import texmaps as tm

GEN_SIZE = 2048


def material_rng(seed, pack, slug):
    return np.random.default_rng([int(seed), zlib.crc32(f"{pack}:{slug}".encode())])


def map_filename(pack, slug, res, name):
    return f"{pack}_{slug}_{res}_{name}.png"


def generate(pack, slug, seed, size=GEN_SIZE):
    """Return (maps_at_size, fields) for one material."""
    fn, strength, _ = tr.recipe(pack, slug)
    fields = fn(size, material_rng(seed, pack, slug))
    maps = tm.build_maps(fields, strength, size)
    # Tile origin at the calmest row/column of the shipped (half-size) maps: a circular shift
    # of periodic maps, so tiling is unchanged. Even shifts keep 1K = 2x2 box average of 2K.
    f = 2 if size % 2 == 0 else 1
    dy, dx = tm.calm_origin(tm.downsample_maps(maps) if f == 2 else maps)
    maps = tm.roll_maps(maps, f * dy, f * dx)
    fields = {k: (np.roll(v, (f * dy, f * dx), axis=(0, 1)) if isinstance(v, np.ndarray) and v.ndim >= 2 else v)
              for k, v in fields.items()}
    return maps, fields


def write_set(maps, folder, pack, slug, res, level=9):
    os.makedirs(folder, exist_ok=True)
    out = {}
    for name, arr in maps.items():
        path = os.path.join(folder, map_filename(pack, slug, res, name))
        data = tm.png_bytes(tm.to_image(name, arr), level)
        with open(path, "wb") as fh:
            fh.write(data)
        out[name] = path
    return out


def build_material(pack, slug, seed, pack_dir, write_2k=False, level=9):
    """Write 1K (and optionally 2K) maps + the retro colour map. Returns stats."""
    maps2k, fields = generate(pack, slug, seed)
    maps1k = tm.downsample_maps(maps2k)
    files = {}
    if write_2k:
        files["2k"] = write_set(maps2k, os.path.join(pack_dir, "2K", slug), pack, slug, "2k", level)
    files["1k"] = write_set(maps1k, os.path.join(pack_dir, "1K", slug), pack, slug, "1k", level)
    retro = tm.retro_basecolor(maps2k["basecolor"])
    rdir = os.path.join(pack_dir, "Retro256")
    os.makedirs(rdir, exist_ok=True)
    rpath = os.path.join(rdir, f"{pack}_{slug}_256_basecolor.png")
    retro.save(rpath, format="PNG", compress_level=level)
    files["retro"] = rpath
    mask = fields["metal_mask"]
    mask1k = mask.reshape(1024, 2, 1024, 2).mean(axis=(1, 3)) > 0.99
    metal1k = maps1k["metallic"].astype(np.float64)
    stats = {
        "pack": pack,
        "slug": slug,
        "is_metal": slug in tr.METALS,
        "bare_metal_fraction": round(float(mask1k.mean()), 4),
        "metallic_mean_on_bare_metal": round(float(metal1k[mask1k].mean()), 2) if mask1k.any() else 0.0,
        "metallic_max": int(maps1k["metallic"].max()),
        "has_opacity": "opacity" in maps1k,
        "ao_mean": round(float(maps1k["ao"].mean()), 2),
    }
    return {"files": files, "stats": stats}


def _job(args):
    pack, slug, seed, pack_dir, write_2k = args
    return build_material(pack, slug, seed, pack_dir, write_2k)


def build_pack(pack, seed, pack_dir, workers=3, write_2k=False, only=None):
    from concurrent.futures import ProcessPoolExecutor
    slugs = [m[0] for m in tr.PACKS[pack]["materials"]]
    if only:
        slugs = [s for s in slugs if s in only]
    jobs = [(pack, s, seed, pack_dir, write_2k) for s in slugs]
    if workers <= 1:
        return [_job(j) for j in jobs]
    with ProcessPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(_job, jobs))
