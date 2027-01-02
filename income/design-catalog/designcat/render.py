"""SVG to PNG through headless Chromium (render.cjs), run as a few parallel batches."""
import json
import os
import subprocess
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(HERE, "render.cjs")


def exact_size(width, height, target):
    """A render size about `target` px wide at exactly the artboard's aspect (4800 x 3200 at
    1000 px would be 666.67 px high: the half-covered edge pixels then show as a light line
    where tiled previews meet)."""
    w = target
    while (w * height) % width:
        w -= 1
    return w, w * height // width


def render(jobs, workers=3):
    """Render jobs (dicts as render.cjs takes them). Raises if any job fails."""
    jobs = [dict(j) for j in jobs]
    if not jobs:
        return
    for j in jobs:
        os.makedirs(os.path.dirname(j["out"]), exist_ok=True)
    # spread heavy files across the batches
    order = sorted(range(len(jobs)), key=lambda i: -os.path.getsize(jobs[i]["svg"]))
    batches = [[] for _ in range(max(1, min(workers, len(jobs))))]
    for n, i in enumerate(order):
        batches[n % len(batches)].append(jobs[i])
    procs = []
    tmp = tempfile.mkdtemp(prefix="designcat-render-")
    for n, batch in enumerate(batches):
        path = os.path.join(tmp, "jobs%d.json" % n)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(batch, fh)
        procs.append(
            subprocess.Popen(["node", SCRIPT, path], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        )
    errors = []
    for p in procs:
        out, err = p.communicate()
        if p.returncode != 0:
            errors.append(err.decode("utf-8", "replace")[-2000:])
    for n in range(len(batches)):
        try:
            os.remove(os.path.join(tmp, "jobs%d.json" % n))
        except OSError:
            pass
    try:
        os.rmdir(tmp)
    except OSError:
        pass
    if errors:
        raise RuntimeError("render failed:\n" + "\n".join(errors))


def load_rgba(path):
    with Image.open(path) as im:
        return np.array(im.convert("RGBA"))


def on_white(rgba):
    """Composite an RGBA array over white, return RGB uint8."""
    a = rgba[:, :, 3:4].astype(np.float64) / 255.0
    rgb = rgba[:, :, :3].astype(np.float64)
    return np.clip(rgb * a + 255.0 * (1 - a) + 0.5, 0, 255).astype(np.uint8)


def finish_print_png(src, dst, dpi=150):
    """Make a print file from a Chromium capture: snap alpha to 0 or 255 (direct-to-garment
    printers handle half-transparent pixels badly) and record the DPI in pHYs."""
    with Image.open(src) as im:
        rgba = np.array(im.convert("RGBA"))
    alpha = rgba[:, :, 3]
    solid = alpha >= 128
    rgba[:, :, 3] = np.where(solid, 255, 0).astype(np.uint8)
    rgba[~solid, 0:3] = 0
    out = Image.fromarray(rgba, "RGBA")
    out.save(dst, format="PNG", dpi=(dpi, dpi), optimize=False, compress_level=9)
