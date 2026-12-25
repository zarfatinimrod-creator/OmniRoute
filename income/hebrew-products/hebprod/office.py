"""LibreOffice as an independent checker and renderer (never part of a sold file).

recalc(): opens the xlsx headless and saves it again, so every formula carries the value
LibreOffice computed. render_pages(): xlsx -> PDF -> one PNG per page.
"""
import glob
import os
import shutil
import subprocess
import tempfile
import warnings

ERRORS = ("#REF!", "#NAME?", "#VALUE!", "#DIV/0!", "#N/A", "#NUM!", "Err:")


def available():
    return bool(shutil.which("soffice"))


def _convert(target, paths, outdir):
    os.makedirs(outdir, exist_ok=True)
    profile = tempfile.mkdtemp(prefix="lo-profile-")
    try:
        subprocess.run(
            ["soffice", f"-env:UserInstallation=file://{profile}", "--headless",
             "--convert-to", target, "--outdir", outdir, *paths],
            check=True, capture_output=True, timeout=600)
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    ext = target.split(":")[0]
    out = [os.path.join(outdir, os.path.splitext(os.path.basename(p))[0] + "." + ext)
           for p in paths]
    missing = [p for p in out if not os.path.exists(p)]
    if missing:
        raise RuntimeError(f"LibreOffice did not write: {missing}")
    return out


def recalc(paths, outdir):
    """Recalculate the workbooks; returns the paths of the recalculated copies."""
    return _convert("xlsx", list(paths), outdir)


def render_pages(path, outdir, dpi=110):
    """Render every printed page of a workbook to PNG; returns the PNG paths in order."""
    pdf = _convert("pdf", [path], outdir)[0]
    stem = os.path.splitext(pdf)[0]
    subprocess.run(["pdftoppm", "-r", str(dpi), "-png", pdf, stem], check=True,
                   capture_output=True, timeout=600)
    return sorted(glob.glob(stem + "-*.png"))


def error_cells(path):
    """Every (sheet, cell, value) whose computed value is a spreadsheet error."""
    from openpyxl import load_workbook
    found = []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # openpyxl: LibreOffice's data-bar extension
        sheets = load_workbook(path, data_only=True).worksheets
    for ws in sheets:
        for row in ws.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith(ERRORS):
                    found.append((ws.title, cell.coordinate, cell.value))
    return found
