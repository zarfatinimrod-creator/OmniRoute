"""Shared helpers for the build scripts (rendering, LibreOffice, image layout)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

REPO_MARK = os.path.abspath(os.path.join(ROOT, "..", ".."))


def check_out_dir(out: str) -> str:
    out = os.path.abspath(out)
    if out == REPO_MARK or out.startswith(REPO_MARK + os.sep):
        raise SystemExit(f"--out must be outside the repository ({REPO_MARK})")
    os.makedirs(out, exist_ok=True)
    return out


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=True, **kw)


def font_face_css(fonts_dir: str) -> str:
    """@font-face rules for every Heebo / Frank Ruhl Libre weight found in fonts_dir."""
    rules = []
    for fn in sorted(os.listdir(fonts_dir)):
        if not fn.endswith(".ttf") or "-" not in fn:
            continue
        family, weight = fn[:-4].rsplit("-", 1)
        if not weight.isdigit():
            continue
        name = {"Heebo": "Heebo", "FrankRuhlLibre": "Frank Ruhl Libre"}.get(family, family)
        path = os.path.join(os.path.abspath(fonts_dir), fn)
        rules.append(f"@font-face{{font-family:'{name}';font-weight:{weight};src:url('file://{path}') format('truetype');}}")
    if not rules:
        raise SystemExit(f"no Heebo-*.ttf fonts found in {fonts_dir}")
    return "\n".join(rules)


def render_html(jobs: list[dict]) -> list[dict]:
    """Render HTML to PNG/PDF with build/render.cjs; returns one result per job and fails
    if any element marked class="fit" overflows its box."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(jobs, f)
        jobs_path = f.name
    try:
        proc = subprocess.run(["node", os.path.join(HERE, "render.cjs"), jobs_path], check=True,
                              capture_output=True, text=True, cwd=HERE)
    finally:
        os.unlink(jobs_path)
    results = [json.loads(line) for line in proc.stdout.splitlines() if line.startswith("{")]
    bad = [r for r in results if r["overflow"]]
    if bad:
        raise SystemExit("text overflows its box: " + json.dumps(bad, ensure_ascii=False))
    return results


def office_to_pngs(path: str, outdir: str, dpi: int = 80, profile_dir: str | None = None) -> list[str]:
    """LibreOffice (headless) -> PDF -> one PNG per page with pdftoppm. Returns PNG paths."""
    if not shutil.which("soffice"):
        raise SystemExit("LibreOffice (soffice) is needed for previews")
    os.makedirs(outdir, exist_ok=True)
    profile = profile_dir or tempfile.mkdtemp(prefix="lo-profile-")
    run(["soffice", f"-env:UserInstallation=file://{profile}", "--headless", "--convert-to", "pdf",
         "--outdir", outdir, path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    pdf = os.path.join(outdir, os.path.splitext(os.path.basename(path))[0] + ".pdf")
    stem = os.path.join(outdir, os.path.splitext(os.path.basename(path))[0])
    run(["pdftoppm", "-png", "-r", str(dpi), pdf, stem])
    os.unlink(pdf)
    pages = sorted(p for p in os.listdir(outdir) if p.startswith(os.path.basename(stem) + "-") and p.endswith(".png"))
    return [os.path.join(outdir, p) for p in pages]


def strip_png_metadata(path: str) -> None:
    """Re-save a PNG with no text or EXIF chunks (Fiverr asks for images without
    metadata), marked 72 DPI as Fiverr's guideline states."""
    from PIL import Image

    with Image.open(path) as im:
        im.load()
        clean = im.copy()
    clean.save(path, format="PNG", optimize=True, dpi=(72, 72))
