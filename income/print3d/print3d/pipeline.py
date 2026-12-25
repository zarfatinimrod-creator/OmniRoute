"""Build one product folder: files, plates, images, texts, zip (spec section 5).

Everything is written in a fixed order with fixed zip times, so the same code gives the same
bytes. `build()` builds a list of products and writes the top-level reports.
"""
import hashlib
import io
import json
import os
import zipfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image

from . import products as cat
from . import render, solid, stl, strokes, texts, threemf
from .products import BY_ID, PRODUCTS

FIXED_TIME = (1980, 1, 1, 0, 0, 0)
PLATE = 180.0
GAP = 5.0
PLA_DENSITY = 1.24
FAMILY = {**{d: "letters" for d in ("D1", "D2", "D3")},
          **{d: "holiday" for d in ("D4", "D5", "D6", "D7", "D8", "D9")},
          **{d: "organizers" for d in ("D10", "D11", "D12", "D13", "D14", "D15")}}
VIEWS = [("01-iso-front", 35.0, 30.0), ("02-iso-back", 215.0, 30.0), ("03-top", 0.0, 90.0),
         ("04-front", 0.0, 10.0)]

_MESH = {}


# ------------------------------------------------------------------ meshes

def mesh(part):
    """Canonical print-pose (V, F) of a part, cached by stem."""
    if part.stem not in _MESH:
        _MESH[part.stem] = solid.to_arrays(part.man)
    return _MESH[part.stem]


def components(v, f):
    """Split a mesh into its connected shells (deterministic order: by lowest vertex)."""
    parent = np.arange(len(v))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, b in np.concatenate([f[:, [0, 1]], f[:, [1, 2]]]):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)
    roots = np.array([find(i) for i in range(len(v))])
    out = []
    for r in sorted(set(roots[f[:, 0]].tolist())):
        keep = roots[f[:, 0]] == r
        out.append(solid.canonical(v, f[keep]))
    out.sort(key=lambda m: tuple(m[0].min(axis=0)))
    return out


def objects_3mf(part):
    """The 3MF twin's objects: colour objects (D2), one per body (D4), else the part."""
    v, f = mesh(part)
    if part.objects:
        return [("%s-%s" % (part.stem, name), *solid.to_arrays(m)) for name, m in part.objects]
    if part.bodies > 1:
        return [("%s-body-%d" % (part.stem, i + 1), cv, cf)
                for i, (cv, cf) in enumerate(components(v, f))]
    return [(part.stem, v, f)]


# ------------------------------------------------------------------ files and plates

def write_files(part, folder):
    v, f = mesh(part)
    stl.write(os.path.join(folder, part.stem + ".stl"), v, f)
    threemf.write(os.path.join(folder, part.stem + ".3mf"), objects_3mf(part), part.title)
    vol = solid.mesh_volume(v, f)
    return dict(file=part.stem + ".stl", stem=part.stem, design=part.design, qty=part.qty,
                cm3=vol / 1000.0, grams=vol / 1000.0 * PLA_DENSITY, triangles=int(len(f)),
                bbox=[round(float(x), 2) for x in (solid.bbox(v)[1] - solid.bbox(v)[0])])


def pack_plates(parts):
    """Shelf packing of every copy onto 180 x 180 plates, 5 mm apart. Returns
    [[(name, V, F), ...], ...] with vertices placed on the plate (0..180)."""
    items = []
    for part in parts:
        v, f = mesh(part)
        lo, hi = solid.bbox(v)
        for k in range(part.qty):
            items.append((part, k, v, f, lo, hi - lo))
    items.sort(key=lambda it: (-round(float(it[5][1]), 3), -round(float(it[5][0]), 3),
                               it[0].stem, it[1]))
    plates, cur = [], []
    x = y = row_h = 0.0
    for part, k, v, f, lo, size in items:
        dx, dy = float(size[0]), float(size[1])
        if cur and x + dx > PLATE + 1e-9:
            x, y, row_h = 0.0, y + row_h + GAP, 0.0
        if cur and y + dy > PLATE + 1e-9:
            plates.append(cur)
            cur, x, y, row_h = [], 0.0, 0.0, 0.0
        shift = np.array([x - lo[0], y - lo[1], -lo[2]], dtype=np.float64)
        pv = (np.asarray(v, dtype=np.float64) + shift).astype(np.float32)
        name = part.stem if part.qty == 1 else "%s-%d" % (part.stem, k + 1)
        cur.append((name, pv, f))
        x += dx + GAP
        row_h = max(row_h, dy)
    if cur:
        plates.append(cur)
    return plates


# ------------------------------------------------------------------ scenes

def _colour(part, override=None):
    return render.COLOURS[override or FAMILY[part.design]]


def _cell_items(parts_by_stem, cell, view=None, print_pose=False, lying=False):
    """Items of one grid cell (a stem or a tuple of stems assembled together), view pose,
    moved so the cell's bbox starts at x = y = z = 0."""
    stems = cell if isinstance(cell, (tuple, list)) else (cell,)
    raw = []
    for s in stems:
        offset = np.zeros(3)
        if isinstance(s, (tuple, list)):  # (stem, (dx, dy, dz)): placed relative to the cell
            s, offset = s[0], np.asarray(s[1], dtype=np.float64)
        part = parts_by_stem[s]
        v, f = mesh(part)
        if print_pose:
            mat = np.eye(4)
        elif view is not None:
            mat = view
        else:
            mat = part.display
        if lying:
            mat = solid.mat_rot("y", 90.0) @ mat
        raw.append((solid.transform_arrays(v, mat).astype(np.float64) + offset, f,
                    np.asarray(v, dtype=np.float64)[:, 2], _colour(part)))
    lo = np.min([r[0].min(axis=0) for r in raw], axis=0)
    hi = np.max([r[0].max(axis=0) for r in raw], axis=0)
    items = [(rv - lo, f, pz, c) for rv, f, pz, c in raw]
    return items, hi - lo


def grid_items(parts_by_stem, spec, view=None):
    view = spec.get("view", view)
    cells = []
    for cell in spec["stems"]:
        cells.append(_cell_items(parts_by_stem, cell, view=view,
                                 print_pose=spec.get("print_pose", False),
                                 lying=spec.get("lying", False)))
    cols, gap = spec["cols"], spec["gap"]
    rows = [cells[i:i + cols] for i in range(0, len(cells), cols)]
    col_w = [max(r[c][1][0] for r in rows if c < len(r)) for c in range(cols)]
    out, y = [], 0.0
    for r in rows:
        row_h = max(size[1] for _, size in r)
        x = sum(col_w) + gap * (cols - 1)  # first cell at the right (Hebrew reading order)
        for c, (items, size) in enumerate(r):
            x -= col_w[c]
            ox = x + (col_w[c] - size[0]) / 2
            oy = y - row_h + (row_h - size[1]) / 2
            for v, f, pz, colour in items:
                out.append(render.Item(v + [ox, oy, 0.0], f, colour, pz))
            x -= gap
        y -= row_h + gap
    return out


def scene_items(product, spec, parts_by_stem):
    kind = spec["kind"]
    if kind == "grid":
        return grid_items(parts_by_stem, spec)
    if kind == "tray":
        from .designs import tiles
        tray = parts_by_stem["tray-1-alef-mem"]
        v, f = mesh(tray)
        out = [render.Item(v, f, _colour(tray), v[:, 2])]
        for i, (x, y) in enumerate(tiles.slot_centres()[:11]):
            t = parts_by_stem["tile-plain-%s" % strokes.slug(tiles.TRAYS[0][i])]
            tv, tf = mesh(t)
            pv = np.asarray(tv, dtype=np.float64) + [x, y, tiles.FLOOR]
            out.append(render.Item(pv, tf, _colour(t), np.asarray(tv)[:, 2]))
        return out
    if kind == "mezuzah":
        from .designs import mezuzah
        cells = [("mezuzah-case-%dcm-body" % s, "mezuzah-case-%dcm-back" % s)
                 for s in mezuzah.SCROLLS]
        return grid_items(parts_by_stem, dict(stems=cells, cols=4, gap=10.0), view=cat.USE_UP)
    if kind == "bundle":
        return grid_items(parts_by_stem, dict(
            stems=["tzedakah-box", ("mezuzah-case-10cm-body", "mezuzah-case-10cm-back"),
                   "mishloach-manot-box", "tile-magnet-alef", "cutter-L-alef"],
            cols=3, gap=12.0))
    raise ValueError(kind)


def scene_parts(product):
    """Parts available to a product's scenes (a bundle borrows from its members)."""
    parts = cat.parts_for(product)
    if product.bundle:
        for pid in product.bundle:
            parts = parts + cat.parts_for(BY_ID[pid])
    return {p.stem: p for p in parts}


def _png(im):
    buf = io.BytesIO()
    im.save(buf, format="PNG", compress_level=9)
    return buf.getvalue()


def image_plan(product):
    """(file name, scene spec, az, el, size, printed_look)."""
    iso_az, iso = product.iso
    cams = {"01-iso-front": (iso_az, iso), "02-iso-back": (iso_az + 180.0, iso)}
    plan = [(name + ".png", product.views.get(name, product.scene)) + cams.get(name, (az, el))
            + ((1200, 1200), False) for name, az, el in VIEWS]
    if product.detail:
        plan.append(("05-detail.png", product.detail, iso_az, iso, (1200, 1200), False))
    plan.append(("06-printed-look.png", product.scene, iso_az, iso, (1200, 1200), True))
    if product.grid:
        plan.append(("07-grid.png", product.grid, 0.0, 90.0, (1200, 1200), False))
    wide = product.wide or product.scene
    plan.append(("hero-4x3.png", wide, iso_az, iso, (1600, 1200), False))
    plan.append(("cover-16x9.png", wide, iso_az, iso, (1280, 720), False))
    return plan


CLOSEUP_MM = 56.0  # width of the printed-look window: 0.2 mm layers come out about 4 px apart


def closeup_frame(items, az, el, width=CLOSEUP_MM):
    """Screen window of `width` mm centred on the first item (the main object)."""
    _, right, up = render.camera(az, el)
    v = items[0].v
    cx, cy = float((v @ right).mean()), float((v @ up).mean())
    sx_all = np.concatenate([it.v @ right for it in items])
    sy_all = np.concatenate([it.v @ up for it in items])
    half = width / 2
    # keep the window inside the scene so it never shows empty background only
    cx = min(max(cx, sx_all.min() + half), sx_all.max() - half) if np.ptp(sx_all) > width else cx
    cy = min(max(cy, sy_all.min() + half), sy_all.max() - half) if np.ptp(sy_all) > width else cy
    return (cx - half, cx + half, cy - half, cy + half)


def render_one(product, entry, parts_by_stem=None):
    """The printed-look image is a close-up, so its 0.2 mm layer banding can be seen."""
    name, spec, az, el, size, printed = entry
    parts_by_stem = parts_by_stem or scene_parts(product)
    items = scene_items(product, spec, parts_by_stem)
    if printed:
        im, _ = render.render(items, az, el, size=size, printed_look=True, tag=True, fit=1.0,
                              frame=closeup_frame(items, az, el))
    else:
        # hero and cover frames are wide: fill them a little more
        im, _ = render.render(items, az, el, size=size, fit=0.82 if size == (1200, 1200) else 0.86)
    return im


def write_images(product, folder):
    parts_by_stem = scene_parts(product)
    names = []
    for entry in image_plan(product):
        im = render_one(product, entry, parts_by_stem)
        with open(os.path.join(folder, entry[0]), "wb") as fh:
            fh.write(_png(im))
        names.append(entry[0])
        if entry[0] == "01-iso-front.png":
            thumb = im.resize((600, 600), Image.LANCZOS)
            with open(os.path.join(folder, "thumb.png"), "wb") as fh:
                fh.write(_png(thumb))
            names.append("thumb.png")
    return names


# ------------------------------------------------------------------ zip

def write_zip(path, entries):
    """entries: [(arcname, bytes)], written sorted with fixed times."""
    with zipfile.ZipFile(path, "w") as z:
        for arc, data in sorted(entries, key=lambda e: e[0]):
            info = zipfile.ZipInfo(arc, date_time=FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, data, compresslevel=9)


def _read(path):
    with open(path, "rb") as fh:
        return fh.read()


def _write_text(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text if text.endswith("\n") else text + "\n")


# ------------------------------------------------------------------ one product

def build_product(pid, out, shop=None):
    product = BY_ID[pid]
    root = os.path.join(out, product.folder)
    for sub in ("images", "listing") if product.bundle else ("files", "plates", "images", "listing"):
        os.makedirs(os.path.join(root, sub), exist_ok=True)
    inv = dict(pid=pid, folder=product.folder, rows=[], n_files=0, n_plates=0, bundle=[])
    if product.bundle:
        for b in product.bundle:
            bp = BY_ID[b]
            inv["bundle"].append(dict(pid=b, title=bp.title_en, title_he=bp.title_he,
                                      folder=bp.folder))
    else:
        parts = cat.parts_for(product)
        for part in parts:
            inv["rows"].append(write_files(part, os.path.join(root, "files")))
        plates = pack_plates(parts)
        for i, objs in enumerate(plates, start=1):
            name = "%s-plate-%02d.3mf" % (pid, i)
            threemf.write(os.path.join(root, "plates", name), objs,
                          "%s plate %d" % (product.title_en, i))
        inv["n_files"], inv["n_plates"] = len(parts), len(plates)
    images = write_images(product, os.path.join(root, "images"))
    inv["images"] = images
    angle = [n for n in images if n[:2] in ("01", "02", "03", "04", "05")]
    inv["images_order"] = ["images/" + n for n in angle + ["06-printed-look.png"]
                           + (["07-grid.png"] if product.grid else [])]
    inv["images_square"] = ["images/thumb.png"] + inv["images_order"]
    # texts
    _write_text(os.path.join(root, "LICENSE.txt"), texts.license_text(shop))
    _write_text(os.path.join(root, "README.txt"), texts.readme(product, inv))
    if product.bundle:
        ps = ["PRINT SETTINGS - %s" % product.title_en, "",
              "Each set in this bundle has its own print-settings.txt inside its zip:", ""]
        ps += ["- %s.zip: %s" % (b["pid"], b["title"]) for b in inv["bundle"]]
        _write_text(os.path.join(root, "print-settings.txt"), "\n".join(ps))
    else:
        _write_text(os.path.join(root, "print-settings.txt"),
                    texts.print_settings(product, inv["rows"]))
    lst = os.path.join(root, "listing")
    _write_text(os.path.join(lst, "cults.txt"), texts.listing_cults(product, inv))
    _write_text(os.path.join(lst, "gumroad.txt"), texts.listing_gumroad(product, inv))
    _write_text(os.path.join(lst, "payhip.txt"), texts.listing_payhip(product, inv))
    if product.free:
        _write_text(os.path.join(lst, "printables.txt"),
                    texts.listing_printables(product, inv, shop))
    # zip
    top = product.folder + "/"
    entries = [(top + n, _read(os.path.join(root, n)))
               for n in ("README.txt", "LICENSE.txt", "print-settings.txt")]
    entries.append((top + "preview.png", _read(os.path.join(root, "images", "01-iso-front.png"))))
    if product.bundle:
        for b in inv["bundle"]:
            zp = os.path.join(out, b["folder"], b["pid"] + ".zip")
            entries.append((top + b["pid"] + ".zip", _read(zp)))
    else:
        for sub in ("files", "plates"):
            for n in sorted(os.listdir(os.path.join(root, sub))):
                entries.append((top + sub + "/" + n, _read(os.path.join(root, sub, n))))
    zpath = os.path.join(root, pid + ".zip")
    write_zip(zpath, entries)
    inv["zip_bytes"] = os.path.getsize(zpath)
    return inv


# ------------------------------------------------------------------ whole build

def resolve(only):
    ids = [p.pid for p in PRODUCTS] if not only else list(only)
    for pid in ids:
        if pid not in BY_ID:
            raise SystemExit("unknown product id: %s" % pid)
    need = set(ids)
    for pid in ids:
        need |= set(BY_ID[pid].bundle or [])
    return [p.pid for p in PRODUCTS if p.pid in need]


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def manifest(out):
    rows = {}
    for dp, dn, fn in os.walk(out):
        dn.sort()
        for n in sorted(fn):
            p = os.path.join(dp, n)
            rel = os.path.relpath(p, out).replace(os.sep, "/")
            if rel in ("manifest.json", "verify-report.txt", "build-report.md"):
                continue
            rows[rel] = _sha(p)
    return rows


def _size(n):
    return "%.1f MB" % (n / 1e6) if n >= 1e6 else "%.1f kB" % (n / 1e3)


def build_report(out, invs, shop):
    from importlib.metadata import version
    import PIL
    import shapely
    lines = ["# print3d build report (generated)", "",
             "strokes.json SHA-256: `%s`" % strokes.sha256(), "",
             "Tools: manifold3d %s, shapely %s, numpy %s, Pillow %s" % (
                 version("manifold3d"), shapely.__version__,
                 np.__version__, PIL.__version__), "",
             "| Product | Folder | STL | Plates | Images | Zip |", "|---|---|---|---|---|---|"]
    for inv in invs:
        lines.append("| %s | %s | %d | %d | %d | %s |" % (
            inv["pid"], inv["folder"], inv["n_files"], inv["n_plates"], len(inv["images"]),
            _size(inv["zip_bytes"])))
    lines += ["", "## Parts", "", "| File | Design | Qty | Volume cm3 | Mass g (PLA, solid) | "
              "Size mm | Triangles |", "|---|---|---|---|---|---|---|"]
    seen = set()
    for inv in invs:
        for r in inv["rows"]:
            if r["file"] in seen:
                continue
            seen.add(r["file"])
            lines.append("| %s | %s | %d | %.2f | %.1f | %s | %d |" % (
                r["file"], r["design"], r["qty"], r["cm3"], r["grams"],
                " x ".join("%g" % x for x in r["bbox"]), r["triangles"]))
    total = sum(os.path.getsize(os.path.join(dp, n)) for dp, _, fn in os.walk(out) for n in fn)
    lines += ["", "Output size: %s" % _size(total), ""]
    return "\n".join(lines)


def _worker(args):
    pid, out, shop = args
    return build_product(pid, out, shop)


def build(out, only=None, shop=None, jobs=1, log=print):
    ids = resolve(only)
    first = [pid for pid in ids if not BY_ID[pid].bundle]
    last = [pid for pid in ids if BY_ID[pid].bundle]
    invs = {}
    if jobs > 1 and len(first) > 1:
        with ProcessPoolExecutor(max_workers=jobs) as ex:
            for inv in ex.map(_worker, [(pid, out, shop) for pid in first]):
                invs[inv["pid"]] = inv
                log("built %s" % inv["folder"])
    else:
        for pid in first:
            invs[pid] = build_product(pid, out, shop)
            log("built %s" % invs[pid]["folder"])
    for pid in last:
        invs[pid] = build_product(pid, out, shop)
        log("built %s" % invs[pid]["folder"])
    ordered = [invs[pid] for pid in ids]
    _write_text(os.path.join(out, "handover-he.md"),
                texts.handover_he([BY_ID[pid] for pid in ids], invs, shop))
    _write_text(os.path.join(out, "build-report.md"), build_report(out, ordered, shop))
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(dict(strokes_sha256=strokes.sha256(), products=ids, files=manifest(out)), fh,
                  indent=1, sort_keys=True, ensure_ascii=False)
        fh.write("\n")
    return ordered
