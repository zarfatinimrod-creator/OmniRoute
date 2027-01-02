"""manifest.csv with SHA-256 for every file, and deterministic zip files (fixed dates, sorted order)."""

import csv
import hashlib
import io
import os
import zipfile

FIXED_DATE = (2026, 1, 1, 0, 0, 0)
STORED_EXT = {".png", ".jpg", ".ogg", ".mp4", ".zip"}  # already compressed


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def list_files(root):
    out = []
    for d, _dirs, files in os.walk(root):
        for f in files:
            out.append(os.path.relpath(os.path.join(d, f), root).replace(os.sep, "/"))
    return sorted(out)


def write_manifest(root, extra_cols=None, name="manifest.csv"):
    """Write manifest.csv listing every other file in root with size and SHA-256.

    extra_cols: optional {relpath: {col: value}} merged into each row (for the SFX columns)."""
    files = [f for f in list_files(root) if f != name]
    cols = ["file", "bytes", "sha256"]
    if extra_cols:
        for v in extra_cols.values():
            for k in v:
                if k not in cols:
                    cols.insert(len(cols) - 2, k)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    for f in files:
        p = os.path.join(root, f)
        row = {"file": f, "bytes": os.path.getsize(p), "sha256": sha256_file(p)}
        if extra_cols and f in extra_cols:
            row.update(extra_cols[f])
        w.writerow(row)
    with open(os.path.join(root, name), "w", encoding="utf-8") as fh:
        fh.write(buf.getvalue())
    return os.path.join(root, name)


def make_zip(src_root, zip_path, top=None):
    """Zip every file under src_root (sorted, fixed timestamps) into zip_path, under folder `top`."""
    os.makedirs(os.path.dirname(zip_path), exist_ok=True)
    top = top if top is not None else os.path.basename(os.path.normpath(src_root))
    with zipfile.ZipFile(zip_path, "w") as zf:
        for rel in list_files(src_root):
            arc = f"{top}/{rel}" if top else rel
            zi = zipfile.ZipInfo(arc, FIXED_DATE)
            zi.external_attr = 0o644 << 16
            ext = os.path.splitext(rel)[1].lower()
            zi.compress_type = zipfile.ZIP_STORED if ext in STORED_EXT else zipfile.ZIP_DEFLATED
            with open(os.path.join(src_root, rel), "rb") as fh:
                zf.writestr(zi, fh.read(), compresslevel=9 if zi.compress_type == zipfile.ZIP_DEFLATED else None)
    return zip_path


def read_manifest(text):
    return list(csv.DictReader(io.StringIO(text)))
