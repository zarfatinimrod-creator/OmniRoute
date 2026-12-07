"""The full build: fonts, documents, covers, listing, zip and the build summary."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import zipfile

from . import docs, params as P, texts
from .fontbuild import build_all

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RENDER = os.path.join(HERE, "tools", "render.cjs")
ZIP_NAME = "alef-bet-steps-v1.0.zip"
SAMPLE_NAME = "alef-bet-steps-free-sample.pdf"
ZIP_TIME = (2026, 12, 6, 0, 0, 0)
REPORT_BEGIN = "<!-- build.py summary: begin -->"
REPORT_END = "<!-- build.py summary: end -->"


class BuildError(Exception):
    pass


def check_out_dir(out):
    """The output folder must be given and must lie outside this code folder."""
    if not out:
        raise BuildError("no output folder: pass --out DIR or set TRACING_FONT_OUT")
    real = os.path.realpath(out)
    repo = os.path.realpath(HERE)
    git_root = repo
    probe = repo
    while probe != os.path.dirname(probe):
        if os.path.isdir(os.path.join(probe, ".git")):
            git_root = probe
            break
        probe = os.path.dirname(probe)
    for root in {repo, git_root}:
        if real == root or real.startswith(root + os.sep):
            raise BuildError("refusing to write inside the repository: %s" % out)
    return real


def render(jobs):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(jobs, f)
        path = f.name
    try:
        r = subprocess.run(["node", RENDER, path], capture_output=True, text=True)
    finally:
        os.unlink(path)
    if r.returncode != 0:
        raise BuildError("render failed: " + r.stderr.strip()[-2000:])


_DATE = re.compile(rb"/(CreationDate|ModDate) \(D:[0-9]{14}[^)]*\)")
_ID = re.compile(rb"/ID \[<([0-9A-Fa-f]+)> <([0-9A-Fa-f]+)>\]")


def normalize_pdf(path):
    """Fixed dates and a content-derived file ID, same byte lengths, so the zip repeats."""
    with open(path, "rb") as f:
        data = f.read()
    stamp = b"20261206000000"

    def fix_date(m):
        old = m.group(0)
        new = b"/" + m.group(1) + b" (D:" + stamp
        return new + b"Z" * (len(old) - len(new) - 1) + b")"

    data = _DATE.sub(fix_date, data)
    digest = hashlib.sha256(_ID.sub(b"", data)).hexdigest().upper().encode()

    def fix_id(m):
        a, b = m.group(1), m.group(2)
        return b"/ID [<" + digest[:len(a)] + b"> <" + digest[:len(b)] + b">]"

    data = _ID.sub(fix_id, data)
    with open(path, "wb") as f:
        f.write(data)


def write_zip(out, files):
    """files: list of (archive name, source path); fixed order, times and modes."""
    path = os.path.join(out, "zip", ZIP_NAME)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, src in files:
            info = zipfile.ZipInfo(name, ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            with open(src, "rb") as f:
                z.writestr(info, f.read(), compresslevel=9)
    return path


def zip_entries():
    return (["fonts/OTF/%s-%s.otf" % (P.PS_FAMILY, s) for s in P.STYLES]
            + ["fonts/TTF/%s-%s.ttf" % (P.PS_FAMILY, s) for s in P.STYLES]
            + ["AlefBetSteps-Specimen.pdf", "Sample-Worksheet-A4.pdf", "Sample-Worksheet-Letter.pdf",
               "LICENSE.txt", "README.txt"])


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def build(out, strokes_data=None, documents=True):
    out = check_out_dir(out)
    os.makedirs(out, exist_ok=True)
    for sub in ("fonts", "specimen", "covers", "zip", "listing", "free-sample"):
        shutil.rmtree(os.path.join(out, sub), ignore_errors=True)
    layouts, (asc, desc), font_paths = build_all(out, strokes_data)
    result = {"out": out, "ascender": asc, "descender": desc, "fonts": font_paths, "layouts": layouts}
    if not documents:
        return result
    ctx = docs.Ctx(os.path.join(out, "fonts"), asc, desc, layouts)
    spec_dir = os.path.join(out, "specimen")
    cover_dir = os.path.join(out, "covers")
    sample_dir = os.path.join(out, "free-sample")
    for d in (spec_dir, cover_dir, sample_dir):
        os.makedirs(d, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        pages = {
            "spec.html": (docs.specimen(ctx), os.path.join(spec_dir, "AlefBetSteps-Specimen.pdf"), "A4"),
            "ws-a4.html": (docs.worksheet(ctx, "A4"), os.path.join(spec_dir, "Sample-Worksheet-A4.pdf"), "A4"),
            "ws-letter.html": (docs.worksheet(ctx, "Letter"),
                               os.path.join(spec_dir, "Sample-Worksheet-Letter.pdf"), "Letter"),
            "sample.html": (docs.free_sample(ctx), os.path.join(sample_dir, SAMPLE_NAME), "A4"),
        }
        jobs = []
        covers = docs.cover_pages(ctx)
        for name, text in [(k, v[0]) for k, v in pages.items()] + list(covers.items()):
            stray = docs.stray_hebrew(text)
            if stray:
                raise BuildError("Hebrew outside the font spans in %s: %s" % (name, "".join(stray)))
        for name, (text, pdf, fmt) in pages.items():
            p = os.path.join(tmp, name)
            write_text(p, text)
            jobs.append({"html": p, "pdf": pdf, "format": fmt})
        for name, w, h in docs.COVERS:
            p = os.path.join(tmp, name + ".html")
            write_text(p, covers[name])
            jobs.append({"html": p, "png": os.path.join(cover_dir, name), "width": w, "height": h})
        render(jobs)
    for _, pdf, _ in pages.values():
        normalize_pdf(pdf)
    with tempfile.TemporaryDirectory() as tmp:
        lic = os.path.join(tmp, "LICENSE.txt")
        readme = os.path.join(tmp, "README.txt")
        write_text(lic, texts.LICENSE)
        write_text(readme, texts.README)
        srcs = {
            "AlefBetSteps-Specimen.pdf": os.path.join(spec_dir, "AlefBetSteps-Specimen.pdf"),
            "Sample-Worksheet-A4.pdf": os.path.join(spec_dir, "Sample-Worksheet-A4.pdf"),
            "Sample-Worksheet-Letter.pdf": os.path.join(spec_dir, "Sample-Worksheet-Letter.pdf"),
            "LICENSE.txt": lic, "README.txt": readme,
        }
        files = []
        for name in zip_entries():
            files.append((name, srcs.get(name) or os.path.join(out, name)))
        result["zip"] = write_zip(out, files)
    write_text(os.path.join(out, "listing", "payhip.txt"), texts.payhip())
    write_text(os.path.join(out, "listing", "gumroad.txt"), texts.gumroad())
    write_text(os.path.join(out, "listing", "owner-steps-he.md"), texts.OWNER_STEPS)
    write_report(out, result)
    return result


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def write_report(out, result):
    """Write the generated summary between markers in build-report.md, keeping the rest."""
    lines = [REPORT_BEGIN, "", "Generated by `build.py` (do not edit between the markers).", "",
             "Vertical metrics (all 6 files): ascender %d, descender %d, line gap 0."
             % (result["ascender"], result["descender"]), "", "| File | Bytes | SHA-256 |",
             "|---|---|---|"]
    paths = list(result["fonts"]) + [result["zip"]]
    for p in paths:
        lines.append("| %s | %d | `%s` |" % (os.path.relpath(p, out), os.path.getsize(p), sha256(p)))
    lines.append("")
    strokes = {}
    for st, L in result["layouts"].items():
        strokes[st] = sum(g.labels for g in L.values())
    lines.append("Arrows labels drawn: %d (one per stroke of every letter and digit)." % strokes["Arrows"])
    lines += ["", REPORT_END]
    block = "\n".join(lines)
    path = os.path.join(out, "build-report.md")
    text = ""
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            text = f.read()
    if REPORT_BEGIN in text and REPORT_END in text:
        head, rest = text.split(REPORT_BEGIN, 1)
        tail = rest.split(REPORT_END, 1)[1]
        text = head + block + tail
    else:
        text = (text.rstrip("\n") + "\n\n" if text else "# Build report\n\n") + block + "\n"
    write_text(path, text)
