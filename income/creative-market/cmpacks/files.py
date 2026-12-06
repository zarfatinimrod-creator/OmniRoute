"""The pack files: SVG, JPG and PNG per design, the seam checks, Help.pdf, the contact sheet and
the ZIP of each pack."""

import hashlib
import json
import os
import re
import zipfile

import numpy as np
from PIL import Image

from . import art, helpdoc, produce

ZIP_TIME = (2026, 12, 6, 0, 0, 0)


def words(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def camel(name):
    return "".join(w.capitalize() for w in re.split(r"[^A-Za-z0-9]+", name) if w)


def base_name(pack, rec):
    return "%s-%02d-%s" % (pack.slug, rec["index"], words(rec["name"]))


def zip_name(pack):
    return "%s_SeamlessPatterns.zip" % camel(pack.name)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def designs_of(pack, sel):
    out = []
    for i in range(len(pack.slots)):
        label = "%s-%02d" % (pack.pid, i + 1)
        rec = dict(sel["designs"][label])
        rec["label"] = label
        out.append(rec)
    return out


def stage_dir(pth, pack):
    return os.path.join(pth["work"], "packs", pack.slug)


def build_files(packs, sel, pth, log=print):
    from designcat import render

    renders = os.path.join(pth["work"], "render")
    seams = os.path.join(pth["checks"], "seams")
    os.makedirs(renders, exist_ok=True)
    os.makedirs(seams, exist_ok=True)
    jobs, todo = [], []
    for pack in packs:
        st = stage_dir(pth, pack)
        for sub in ("JPG", "PNG", "SVG"):
            os.makedirs(os.path.join(st, sub), exist_ok=True)
        for rec in designs_of(pack, sel):
            with open(os.path.join(pth["work"], "tiles", rec["label"] + ".svg"), encoding="utf-8") as fh:
                svg = fh.read()
            svg = art.set_display_size(svg, produce.SVG_PX)
            problems = produce.svg_problems(svg)
            if problems:
                raise SystemExit("%s is not a flat SVG: %s" % (rec["label"], problems))
            b = base_name(pack, rec)
            svg_path = os.path.join(st, "SVG", b + ".svg")
            with open(svg_path, "w", encoding="utf-8") as fh:
                fh.write(svg)
            r_big = os.path.join(renders, rec["label"] + "-3600.png")
            r_small = os.path.join(renders, rec["label"] + "-1200.png")
            jobs.append(dict(svg=svg_path, out=r_big, width=produce.JPG_PX, height=produce.JPG_PX,
                             background="#ffffff"))
            jobs.append(dict(svg=svg_path, out=r_small, width=produce.PNG_PX, height=produce.PNG_PX,
                             background="#ffffff"))
            todo.append((pack, rec, b, svg_path, r_big, r_small))
    log("rendering %d files" % len(jobs))
    render.render(jobs, workers=3)
    report = {}
    for pack, rec, b, svg_path, r_big, r_small in todo:
        st = stage_dir(pth, pack)
        jpg = produce.finish_jpg(r_big, os.path.join(st, "JPG", b + ".jpg"))
        png = produce.finish_png(r_small, os.path.join(st, "PNG", b + ".png"))
        with Image.open(jpg) as im:
            js = produce.seam_stats(im.convert("RGB"))
        with Image.open(png) as im:
            tile = im.convert("RGB")
        ps = produce.seam_stats(tile)
        produce.repeat(tile, 2, 2).reduce(2).save(os.path.join(seams, b + "-2x2.png"))
        ok = all(e <= p for e, p in js.values()) and all(e <= p for e, p in ps.values())
        if not ok:
            raise SystemExit("seam check failed: %s %s %s" % (b, js, ps))
        report[rec["label"]] = dict(
            base=b,
            jpg_seam={k: [round(v[0], 3), round(v[1], 3)] for k, v in js.items()},
            png_seam={k: [round(v[0], 3), round(v[1], 3)] for k, v in ps.items()},
        )
    for pack in packs:
        helpdoc.write_help(pack, designs_of(pack, sel), os.path.join(stage_dir(pth, pack), "Help.pdf"),
                           [base_name(pack, r) for r in designs_of(pack, sel)])
    with open(os.path.join(pth["checks"], "seam-report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1, sort_keys=True)
    contact_sheet(packs, sel, pth)
    log("files done: %d designs, seam check passed on every JPG and PNG" % len(report))


def font(size, weight="Medium"):
    from PIL import ImageFont

    return ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-%s.otf" % weight, size)


def contact_sheet(packs, sel, pth):
    """Every design as a 2 x 2 repeat, one row per pack, for the owner's approval."""
    from PIL import ImageDraw

    thumb, gap, head = 280, 24, 70
    cols = 12
    W = cols * thumb + (cols + 1) * gap
    row_h = head + thumb + 64
    H = 120 + len(packs) * row_h
    sheet = Image.new("RGB", (W, H), (246, 245, 242))
    d = ImageDraw.Draw(sheet)
    d.text((gap, 34), "Creative Market seamless patterns - 6 packs x 12 - each shown as a 2 x 2 repeat",
           fill=(40, 40, 40), font=font(40, "SemiBold"))
    seams = os.path.join(pth["checks"], "seams")
    for r, pack in enumerate(packs):
        y0 = 120 + r * row_h
        d.text((gap, y0 + 14), "%s  (%s)" % (pack.name, pack.pid), fill=(30, 30, 30), font=font(34, "SemiBold"))
        for c, rec in enumerate(designs_of(pack, sel)):
            x = gap + c * (thumb + gap)
            with Image.open(os.path.join(seams, base_name(pack, rec) + "-2x2.png")) as im:
                sheet.paste(im.convert("RGB").resize((thumb, thumb), Image.LANCZOS), (x, y0 + head))
            d.text((x, y0 + head + thumb + 8), "%02d %s" % (rec["index"], rec["name"]),
                   fill=(50, 50, 50), font=font(19))
            d.text((x, y0 + head + thumb + 32), rec["gen"], fill=(120, 120, 120), font=font(16))
    out = os.path.join(pth["checks"], "contact-sheet.png")
    sheet.save(out, optimize=True)
    sheet.save(os.path.join(pth["out"], "contact-sheet.jpg"), quality=90)
    return out


def build_zips(packs, pth, log=print):
    for pack in packs:
        st = stage_dir(pth, pack)
        dest = os.path.join(pth["products"], pack.slug)
        os.makedirs(dest, exist_ok=True)
        zpath = os.path.join(dest, zip_name(pack))
        entries = []
        for sub in ("JPG", "PNG", "SVG"):
            for f in sorted(os.listdir(os.path.join(st, sub))):
                entries.append((os.path.join(st, sub, f), "%s/%s" % (sub, f)))
        entries.append((os.path.join(st, "Help.pdf"), "Help.pdf"))
        tmp = zpath + ".tmp"
        with zipfile.ZipFile(tmp, "w") as z:
            for src, arc in entries:
                info = zipfile.ZipInfo(arc, date_time=ZIP_TIME)
                info.external_attr = 0o644 << 16
                stored = arc.endswith((".jpg", ".png"))
                info.compress_type = zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED
                with open(src, "rb") as fh:
                    z.writestr(info, fh.read())
        os.replace(tmp, zpath)
        log("zip %s: %d files, %.1f MB" % (os.path.basename(zpath), len(entries), os.path.getsize(zpath) / 1e6))


def file_table(root):
    """[(relative path, bytes)] of every file under root, sorted."""
    out = []
    for dirpath, _, filenames in os.walk(root):
        for f in filenames:
            p = os.path.join(dirpath, f)
            out.append((os.path.relpath(p, root), os.path.getsize(p)))
    return sorted(out)


def mean_colour(path):
    with Image.open(path) as im:
        return tuple(int(v) for v in np.asarray(im.convert("RGB")).reshape(-1, 3).mean(axis=0))
