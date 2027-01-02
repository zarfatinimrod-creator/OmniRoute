"""Acceptance checks C1-C15 on a finished build (spec section 6); C16 is for a human.

    python3 verify.py --out DIR [--quick]

Writes DIR/verify-report.txt and exits 1 if any check fails. --quick skips the slow
re-render of one image per product (C12 rebuild hash).
"""
import argparse
import json
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from print3d import checks, render, strokes, texts, threemf  # noqa: E402
from print3d.products import BY_ID  # noqa: E402

EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿️‍]")
# files per design (spec C1); D13 is filled in from the divider plans, D12 is a minimum
EXPECTED = {"P1": {"D1": 54}, "P2": {"D2": 54, "D3": 2}, "P3": {"D4": 1}, "P4": {"D9": 2},
            "P5": {"D5": 1, "D6": 1}, "P6": {"D7": 8}, "P7": {"D8": 2},
            "P8": {"D10": 3, "D11": 2, "D12": 2, "D13": None, "D14": 3, "D15": 1},
            "P9": {"D10": 3}, "P10": {"D1": 1}}
IMAGE_SIZES = {"hero-4x3.png": (1600, 1200), "cover-16x9.png": (1280, 720),
               "thumb.png": (600, 600)}


class Report:
    def __init__(self):
        self.lines, self.fails, self.counts = [], 0, {}

    def add(self, check, ok, what, detail=""):
        self.counts.setdefault(check, [0, 0])
        self.counts[check][0 if ok else 1] += 1
        if not ok:
            self.fails += 1
        self.lines.append("%s %s %s%s" % ("PASS" if ok else "FAIL", check, what,
                                          ("  " + json.dumps(detail, ensure_ascii=False,
                                                             default=str)) if detail != "" else ""))


def expected_parts(product):
    from print3d import products as cat
    return cat.parts_for(product)


def design_of(stem, parts):
    return {p.stem: p for p in parts}[stem]


# ------------------------------------------------------------------ C1

def check_tree(rep, out, product):
    root = os.path.join(out, product.folder)
    need = ["README.txt", "LICENSE.txt", "print-settings.txt", "listing/cults.txt",
            "listing/gumroad.txt", "listing/payhip.txt", product.pid + ".zip",
            "images/hero-4x3.png", "images/cover-16x9.png", "images/thumb.png",
            "images/06-printed-look.png"]
    if product.free:
        need.append("listing/printables.txt")
    if product.grid:
        need.append("images/07-grid.png")
    if not product.bundle:
        need += ["files", "plates"]
    missing = [n for n in need if not os.path.exists(os.path.join(root, n))]
    angles = [n for n in os.listdir(os.path.join(root, "images"))
              if n[:2] in ("01", "02", "03", "04", "05")]
    ok = not missing and 3 <= len(angles) <= 5
    rep.add("C1", ok, "%s tree" % product.folder, dict(missing=missing, angle_renders=len(angles)))
    if product.bundle:
        return
    parts = expected_parts(product)
    files = sorted(os.listdir(os.path.join(root, "files")))
    stls = sorted(n[:-4] for n in files if n.endswith(".stl"))
    mfs = sorted(n[:-4] for n in files if n.endswith(".3mf"))
    want = sorted(p.stem for p in parts)
    by_design = {}
    for p in parts:
        by_design[p.design] = by_design.get(p.design, 0) + 1
    want_counts = dict(EXPECTED.get(product.pid, {}))
    if "D13" in want_counts:
        from print3d.designs import dividers
        want_counts["D13"] = sum(len(dividers.plan(pr)[0]) + (1 if dividers.plan(pr)[1] else 0)
                                 for pr in dividers.PRESETS)
    counts_ok = all((by_design.get(d, 0) >= n) if d == "D12" else by_design.get(d, 0) == n
                    for d, n in want_counts.items())
    ok = stls == want and mfs == want and counts_ok
    rep.add("C1", ok, "%s files" % product.folder,
            dict(stl=len(stls), threemf=len(mfs), expected=len(want), per_design=by_design))


# ------------------------------------------------------------------ C2-C10 per part

def check_part(rep, out, product, part, done):
    path = os.path.join(out, product.folder, "files", part.stem + ".stl")
    tag = "%s/%s" % (product.pid, part.stem)
    if part.stem in done:  # same geometry as in an earlier product: compare bytes, skip rest
        with open(path, "rb") as a, open(done[part.stem], "rb") as b:
            rep.add("C2", a.read() == b.read(), tag + " (same file as %s)" % done[part.stem])
        return
    done[part.stem] = path
    ok, d, (v, f, man) = checks.check_stl(path)
    rep.add("C2", ok, tag, d)
    mode = "colour" if part.objects else ("bodies" if part.bodies > 1 else "single")
    ok3, d3 = checks.check_3mf(path[:-4] + ".3mf", (v, f), mode)
    want_objs = 2 if (part.objects or part.bodies > 1) else 1
    rep.add("C3", ok3 and d3.get("objects") == want_objs, tag, d3)
    nb = len(checks.bodies(man))
    rep.add("C4", nb == part.bodies, tag, dict(bodies=nb, expected=part.bodies))
    okb, db = checks.check_bed(v, man)
    rep.add("C5", okb, tag, db)
    okw, dw = checks.check_walls(man)
    rep.add("C6", okw, tag, dw)
    oko, do = checks.check_overhang(v, f, part.bridges)
    rep.add("C7", oko, tag, do)
    if part.design == "D4":
        okg, dg = checks.check_gragger(v, f)
        rep.add("C8", okg, tag, dg)
    if part.design == "D1":
        okc, dc = checks.check_cutter(v, f, part.meta["letter"], part.meta["size"])
        rep.add("C9", okc, tag, dc)
    if part.design in ("D5", "D6"):
        okd, dd = checks.check_dreidel(v, f, part.stem.split("-")[-1])
        rep.add("C10", okd, tag, dd)


def check_plates(rep, out, product):
    pdir = os.path.join(out, product.folder, "plates")
    for n in sorted(os.listdir(pdir)):
        objs, unit = threemf.read(os.path.join(pdir, n))
        allv = np.vstack([v for _, v, _ in objs])
        lo, hi = allv.min(axis=0), allv.max(axis=0)
        ok = (unit == "millimeter" and abs(lo[2]) <= 1e-3 and lo[0] >= -1e-3 and lo[1] >= -1e-3
              and (hi <= checks.BED + 1e-3).all())
        rep.add("C5", ok, "%s plate %s" % (product.pid, n),
                dict(objects=len(objs), min=[round(float(x), 3) for x in lo],
                     max=[round(float(x), 2) for x in hi]))


# ------------------------------------------------------------------ C12 images

def tag_present(im):
    a = np.asarray(im.convert("RGB"), dtype=np.int16)
    h, w = a.shape[:2]
    corner = a[h - h // 12:, w - w // 6:]
    light = (np.abs(corner - 250) <= 2).all(axis=2).sum()
    dark = (corner.max(axis=2) <= 110).sum()
    return light > 200 and dark > 30


def check_images(rep, out, product, rerender, manifest):
    from print3d import pipeline
    idir = os.path.join(out, product.folder, "images")
    for n in sorted(os.listdir(idir)):
        im = Image.open(os.path.join(idir, n))
        size = IMAGE_SIZES.get(n, (1200, 1200))
        a = np.asarray(im.convert("RGB"), dtype=np.float64)
        std = float(a.std())
        closeup = n.startswith("06-")
        frac = render.object_bbox_fraction(im)
        cov_ok = closeup or 0.25 <= frac <= 0.85
        tag_ok = (not closeup) or tag_present(im)
        rep.add("C12", im.size == size and std > 10 and cov_ok and tag_ok,
                "%s/%s" % (product.pid, n),
                dict(size=im.size, std=round(std, 1), bbox_fraction=round(frac, 3),
                     render_tag=tag_ok if closeup else None))
    if rerender:
        entry = pipeline.image_plan(product)[0]
        im = pipeline.render_one(product, entry)
        with open(os.path.join(idir, entry[0]), "rb") as fh:
            same = fh.read() == pipeline._png(im)
        rep.add("C12", same, "%s/%s re-rendered, same bytes" % (product.pid, entry[0]))


def check_manifest(rep, out):
    from print3d import pipeline
    path = os.path.join(out, "manifest.json")
    if not os.path.exists(path):
        rep.add("C12", False, "manifest.json missing")
        return None
    with open(path, encoding="utf-8") as fh:
        man = json.load(fh)
    now = pipeline.manifest(out)
    diff = sorted(k for k in set(now) | set(man["files"]) if now.get(k) != man["files"].get(k))
    rep.add("C12", not diff, "manifest hashes match the files", dict(differ=diff[:10]))
    return man


# ------------------------------------------------------------------ C13 texts

def _words(text):
    return re.findall(r"[a-z][a-z\-]*", text.lower())


def banned_hits(text):
    low = text.lower()
    words = set(_words(text))
    hits = [w for w in texts.BANNED if " " not in w and "-" not in w and w in words]
    hits += [w for w in texts.BANNED if (" " in w or "-" in w) and
             re.search(r"(?<![a-z])%s(?![a-z])" % re.escape(w), low)]
    return hits


def check_texts(rep, out, product):
    root = os.path.join(out, product.folder)
    names = ["README.txt", "LICENSE.txt", "print-settings.txt", "listing/cults.txt",
             "listing/gumroad.txt", "listing/payhip.txt"]
    if product.free:
        names.append("listing/printables.txt")
    body = {}
    for n in names:
        with open(os.path.join(root, n), encoding="utf-8") as fh:
            body[n] = fh.read()
    for n, t in body.items():
        bad = banned_hits(t)
        rep.add("C13", not bad and "!" not in t and not EMOJI.search(t),
                "%s/%s plain" % (product.pid, n),
                dict(banned=bad, exclamation="!" in t, emoji=bool(EMOJI.search(t))))
    need = [texts.MAKING, texts.LICENCE_SUMMARY] + [texts.REQUIRED[k][0] for k in product.notes]
    for n in [x for x in names if x not in ("LICENSE.txt", "print-settings.txt")]:
        missing = [r[:40] for r in need if r not in body[n]]
        rep.add("C13", not missing, "%s/%s required lines" % (product.pid, n),
                dict(missing=missing))
    lic_ok = texts.LICENCE_SUMMARY in body["LICENSE.txt"]
    rep.add("C13", lic_ok, "%s/LICENSE.txt summary" % product.pid)
    price = "free (price 0)" if product.free else texts.usd(product.price)
    for n in ("listing/cults.txt", "listing/gumroad.txt", "listing/payhip.txt"):
        rep.add("C13", ("PRICE: " + price) in body[n], "%s/%s price %s" % (product.pid, n, price))
    he = body["listing/gumroad.txt"]
    logical = product.title_he in he and "םירופ" not in he
    if product.pid in ("P3", "P4"):
        logical = logical and "פורים" in he
    rep.add("C13", logical, "%s Hebrew in logical order" % product.pid)
    if product.pid == "P3":
        rep.add("C13", all("Test-printed" not in t for t in body.values()),
                "P3 has no test-print claim without a record")


# ------------------------------------------------------------------ C14 zips

def check_zip(rep, out, product):
    zp = os.path.join(out, product.folder, product.pid + ".zip")
    with zipfile.ZipFile(zp) as z:
        infos = z.infolist()
        names = [i.filename for i in infos]
        times_ok = all(i.date_time == (1980, 1, 1, 0, 0, 0) for i in infos)
        bad = z.testzip()
    top = product.folder + "/"
    need = [top + n for n in ("README.txt", "LICENSE.txt", "print-settings.txt", "preview.png")]
    if product.bundle:
        need += [top + b + ".zip" for b in product.bundle]
    else:
        for sub in ("files", "plates"):
            need += [top + sub + "/" + n for n in
                     sorted(os.listdir(os.path.join(out, product.folder, sub)))]
    size = os.path.getsize(zp)
    ok = (sorted(names) == sorted(need) and names == sorted(names) and times_ok and bad is None
          and (not product.free or size < 250e6))
    rep.add("C14", ok, "%s.zip" % product.pid,
            dict(entries=len(names), expected=len(need), fixed_times=times_ok,
                 bytes=size, extra=sorted(set(names) - set(need))[:5],
                 missing=sorted(set(need) - set(names))[:5]))


# ------------------------------------------------------------------ C11 / C15

def check_provenance(rep, out):
    path = os.path.join(out, "build-report.md")
    sha = strokes.sha256()
    ok = os.path.exists(path) and sha in open(path, encoding="utf-8").read()
    rep.add("C11", ok, "strokes.json SHA-256 in build-report.md", dict(sha256=sha))


# built from pieces so this file does not match its own patterns
LOCAL = re.compile("|".join(re.escape(p) for p in ("/" + "home/", "/" + "root/", "/" + "tmp/",
                                                   "scratch" + "pad", "claude" + "-0",
                                                   ":\\" + "Users")))
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
TOKEN = re.compile(r"(?:ghp|gho|sk|pk|rk)_[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16}")


def hygiene_hits(folder, skip=("tests/test_hygiene.py",)):
    hits = []
    for dp, dn, fn in os.walk(folder):
        dn[:] = sorted(d for d in dn if d not in ("__pycache__", ".git"))
        for n in sorted(fn):
            rel = os.path.relpath(os.path.join(dp, n), folder).replace(os.sep, "/")
            if rel in skip or not n.endswith((".py", ".md", ".txt", ".json", ".cfg", ".toml")):
                continue
            with open(os.path.join(dp, n), encoding="utf-8", errors="replace") as fh:
                t = fh.read()
            for rx in (LOCAL, EMAIL, TOKEN):
                m = rx.search(t)
                if m:
                    hits.append("%s: %s" % (rel, m.group(0)))
    return hits


def check_hygiene(rep):
    hits = hygiene_hits(HERE)
    rep.add("C15", not hits, "no local path, email or token in the code folder", dict(hits=hits))
    import build
    try:
        build.check_out_dir(os.path.join(HERE, "out-test"))
        refused = False
    except SystemExit:
        refused = True
    rep.add("C15", refused, "--out inside the repository is refused")


# ------------------------------------------------------------------ main

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=os.environ.get("PRINT3D_OUT"), required=False)
    ap.add_argument("--quick", action="store_true", help="skip the re-render hash check")
    args = ap.parse_args(argv)
    if not args.out:
        raise SystemExit("pass --out DIR (the build folder)")
    out = os.path.realpath(args.out)
    rep = Report()
    man = check_manifest(rep, out)
    pids = man["products"] if man else [p for p in BY_ID if os.path.isdir(
        os.path.join(out, BY_ID[p].folder))]
    done = {}
    for pid in pids:
        product = BY_ID[pid]
        check_tree(rep, out, product)
        if not product.bundle:
            for part in expected_parts(product):
                check_part(rep, out, product, part, done)
            check_plates(rep, out, product)
        check_images(rep, out, product, not args.quick, man)
        check_texts(rep, out, product)
        check_zip(rep, out, product)
        print("checked %s" % product.folder, flush=True)
    check_provenance(rep, out)
    check_hygiene(rep)
    rep.lines.append("MANUAL C16 open the images and one STL per design in a viewer or slicer; "
                     "letters read correctly, not mirrored; text faces upright in use")
    summary = ["verify-report: %s" % ("PASS" if rep.fails == 0 else "FAIL (%d)" % rep.fails), ""]
    for c in sorted(rep.counts, key=lambda c: int(c[1:])):
        p, f = rep.counts[c]
        summary.append("%-4s pass %4d  fail %d" % (c, p, f))
    text = "\n".join(summary + [""] + rep.lines) + "\n"
    with open(os.path.join(out, "verify-report.txt"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print("\n".join(summary))
    return 1 if rep.fails else 0


if __name__ == "__main__":
    sys.exit(main())
