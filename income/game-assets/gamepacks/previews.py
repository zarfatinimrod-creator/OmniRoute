"""Run render.cjs for a list of materials and collect the preview images."""

import json
import os
import subprocess

from . import tex_recipes as tr
from .texbuild import map_filename

HERE = os.path.dirname(os.path.abspath(__file__))


def displacement_for(pack, slug):
    _, strength, _ = tr.recipe(pack, slug)
    return min(0.05, 0.004 * strength)


def render_previews(pack_dir, pack, slugs, three_dir, out_dir, work_dir, size=1024):
    """Write <slug>_sphere.jpg and <slug>_tile2x2.jpg into out_dir. Returns their paths."""
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(work_dir, exist_ok=True)
    items = []
    for slug in slugs:
        rel = os.path.join("1K", slug)
        maps = {k: os.path.join(rel, map_filename(pack, slug, "1k", k))
                for k in ("basecolor", "normal_gl", "orm", "height")}
        if os.path.exists(os.path.join(pack_dir, rel, map_filename(pack, slug, "1k", "opacity"))):
            maps["opacity"] = os.path.join(rel, map_filename(pack, slug, "1k", "opacity"))
        items.append({
            "name": slug,
            "maps": maps,
            "sphere": os.path.join(out_dir, f"{slug}_sphere.jpg"),
            "tile": os.path.join(out_dir, f"{slug}_tile2x2.jpg"),
            "disp": displacement_for(pack, slug),
        })
    job = {"three": three_dir, "root": pack_dir, "size": size, "items": items}
    job_path = os.path.join(work_dir, f"render_{pack}.json")
    with open(job_path, "w") as fh:
        json.dump(job, fh)
    subprocess.run(["node", os.path.join(HERE, "render.cjs"), job_path], check=True)
    os.remove(job_path)
    return [(it["sphere"], it["tile"]) for it in items]
