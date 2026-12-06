"""ffmpeg command for the Status video, plus ffprobe and PDF checks of the finished files."""

import json
import math
import os
import re
import shutil
import subprocess

from .page import PRINT_PAGE_MM

PT_PER_MM = 72 / 25.4
VIDEO_FPS = 30
VIDEO_SECONDS = 18
REVEAL_SECONDS = 8  # the lines rise in during this part (css/base.css): captured at the full rate
MID_FPS = 15  # the slow ambient loops after it: each capture is written twice
HOLD_SECONDS = 2  # the end: one capture repeated


def capture_times(seconds=VIDEO_SECONDS, fps=VIDEO_FPS):
    """Animation time in ms to capture for each output frame (repeats are captured once).

    Screenshots are nearly all of the render time, so only the reveal gets every frame. Videos
    shorter than 12 s (tests, previews) are captured frame by frame.
    ponytail: fixed segment lengths that match the 18 s timeline in css/base.css; a new timeline
    needs new numbers here.
    """
    total = round(fps * seconds)
    staged = seconds >= 12 and fps > MID_FPS
    hold = seconds - HOLD_SECONDS if staged else seconds
    step = 1.0 / MID_FPS
    out = []
    for i in range(total):
        t = i / fps
        if staged and t >= hold:
            t = hold
        elif staged and t >= REVEAL_SECONDS:
            t = REVEAL_SECONDS + math.floor((t - REVEAL_SECONDS) / step + 1e-9) * step
        out.append(round(t * 1000, 3))
    return out


def ffmpeg_args(out_path, fps=VIDEO_FPS, seconds=VIDEO_SECONDS, music=None):
    """Arguments for ffmpeg reading JPEG frames on stdin; optional music faded in and out."""
    args = ["-y", "-hide_banner", "-loglevel", "error"]
    args += ["-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg", "-i", "-"]
    if music:
        args += ["-i", music]
    args += ["-map", "0:v"]
    if music:
        fade_out = max(seconds - 2.0, 0)
        args += [
            "-map",
            "1:a",
            "-af",
            f"afade=t=in:st=0:d=0.8,afade=t=out:st={fade_out:.2f}:d=2",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
        ]
    args += [
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-profile:v",
        "high",
        "-level",
        "4.1",
        "-r",
        str(fps),
        "-t",
        f"{seconds:.3f}",
        "-movflags",
        "+faststart",
        out_path,
    ]
    return args


def probe_video(path):
    """{codec, width, height, seconds, pix_fmt, fps, audio} from ffprobe."""
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", path],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    data = json.loads(out)
    v = next(s for s in data["streams"] if s["codec_type"] == "video")
    num, den = (v.get("avg_frame_rate") or "0/1").split("/")
    return {
        "codec": v["codec_name"],
        "profile": v.get("profile"),
        "width": v["width"],
        "height": v["height"],
        "pix_fmt": v.get("pix_fmt"),
        "fps": round(float(num) / float(den), 3) if float(den) else 0,
        "seconds": round(float(data["format"]["duration"]), 2),
        "audio": any(s["codec_type"] == "audio" for s in data["streams"]),
    }


def check_video(info, seconds=(15, 20), size=(1080, 1920)):
    problems = []
    if info["codec"] != "h264":
        problems.append(f"codec {info['codec']} is not h264")
    if (info["width"], info["height"]) != size:
        problems.append(f"size {info['width']}x{info['height']} is not {size[0]}x{size[1]}")
    if not seconds[0] <= info["seconds"] <= seconds[1]:
        problems.append(f"length {info['seconds']} s is outside {seconds[0]}-{seconds[1]} s")
    if info["pix_fmt"] != "yuv420p":
        problems.append(f"pixel format {info['pix_fmt']} will not play on every phone")
    return problems


def finish_pdf(path):
    """Add TrimBox/BleedBox (pypdf, BSD) and report page size and font embedding.

    Returns a dict; 'problems' lists anything a print shop would reject.
    """
    info = {"problems": [], "trimbox": False}
    want_w, want_h = (round(x * PT_PER_MM, 1) for x in PRINT_PAGE_MM)
    bleed_pt = 3 * PT_PER_MM
    try:
        import pypdf
    except ImportError:
        pypdf = None
    if pypdf:
        reader = pypdf.PdfReader(path)
        info["pages"] = len(reader.pages)
        page = reader.pages[0]
        w, h = float(page.mediabox.width), float(page.mediabox.height)
        writer = pypdf.PdfWriter(clone_from=reader)
        for pg in writer.pages:
            pg.trimbox = pypdf.generic.RectangleObject([bleed_pt, bleed_pt, w - bleed_pt, h - bleed_pt])
            pg.bleedbox = pypdf.generic.RectangleObject([0, 0, w, h])
        writer.add_metadata({"/Title": "Invitation print file 5x7 in + 3 mm bleed"})
        tmp = path + ".tmp"
        with open(tmp, "wb") as fh:
            writer.write(fh)
        os.replace(tmp, path)
        info["trimbox"] = True
        fonts = []
        seen = set()

        def walk(res):
            res = res.get_object() if res is not None else {}
            for _, ref in (res.get("/Font") or {}).items():
                fobj = ref.get_object()
                if id(fobj) in seen:
                    continue
                seen.add(id(fobj))
                sub = str(fobj.get("/Subtype"))
                desc = fobj.get("/FontDescriptor")
                if desc is None and "/DescendantFonts" in fobj:
                    desc = fobj["/DescendantFonts"][0].get_object().get("/FontDescriptor")
                desc = desc.get_object() if desc is not None else {}
                embedded = sub == "/Type3" or any(k in desc for k in ("/FontFile", "/FontFile2", "/FontFile3"))
                fonts.append({"name": str(fobj.get("/BaseFont", "")), "type": sub, "embedded": embedded})
            for _, ref in (res.get("/XObject") or {}).items():
                xo = ref.get_object()
                if xo.get("/Subtype") == "/Form" and "/Resources" in xo:
                    walk(xo["/Resources"])

        for pg in pypdf.PdfReader(path).pages:
            walk(pg.get("/Resources"))
        info["fonts"] = fonts
    else:  # fall back on raw bytes
        raw = open(path, "rb").read()
        m = re.search(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)\s*\]", raw)
        w, h = (float(m.group(1)), float(m.group(2))) if m else (0, 0)
        n_fonts = len(re.findall(rb"/Type\s*/Font\b", raw))
        n_files = len(re.findall(rb"/FontFile[23]?\b", raw))
        info["fonts"] = [{"name": "?", "embedded": n_files > 0}] * max(n_fonts, 1)
        info["problems"].append("pypdf missing: TrimBox/BleedBox not written")
    info["size_pt"] = [round(w, 1), round(h, 1)]
    info["size_mm"] = [round(w / PT_PER_MM, 1), round(h / PT_PER_MM, 1)]
    if abs(w - want_w) > 1 or abs(h - want_h) > 1:
        info["problems"].append(f"page is {w:.1f}x{h:.1f} pt, expected {want_w}x{want_h} pt")
    if not info["fonts"]:
        info["problems"].append("no fonts found in the PDF")
    if any(not f["embedded"] for f in info["fonts"]):
        info["problems"].append("a font is not embedded")
    if any(f.get("type") == "/Type3" for f in info["fonts"]):
        info["problems"].append("Type 3 font in the PDF (print shops may reject it)")
    if shutil.which("pdffonts"):
        info["pdffonts"] = subprocess.run(["pdffonts", path], capture_output=True, text=True).stdout
    return info


def pdf_preview(path, png_path, dpi=150):
    """Rasterise page 1 for a visual check (poppler pdftoppm); returns True when written."""
    if not shutil.which("pdftoppm"):
        return False
    base = png_path[:-4] if png_path.endswith(".png") else png_path
    subprocess.run(["pdftoppm", "-png", "-r", str(dpi), "-singlefile", path, base], check=True)
    return os.path.exists(base + ".png")


def pdf_has_text(path, needle):
    """True when the PDF's text layer contains needle (used to prove the watermark is there or not)."""
    from pypdf import PdfReader

    text = "".join((pg.extract_text() or "") for pg in PdfReader(path).pages)
    return needle in text
