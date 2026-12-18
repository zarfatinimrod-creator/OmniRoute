"""Reads back the PDFs this project writes and reports what a printer cares about:
page count, page sizes, fonts and whether they are embedded, images, and the
colour operators used. Pure Python; it understands the plain structure reportlab
produces (no object streams, Flate-compressed page content), not PDFs in general.
"""
import base64
import re
import zlib

STANDARD_14 = (
    "Helvetica", "Times-Roman", "Times-Bold", "Times-Italic", "Courier", "Symbol",
    "ZapfDingbats", "Arial",
)


def _streams(data):
    """Decoded content of every stream that is Flate-compressed (optionally
    wrapped in ASCII85, as reportlab does for page content by default)."""
    for match in re.finditer(rb"(?<!end)stream\r?\n", data):
        start = match.end()
        head = data[max(0, match.start() - 200):match.start()]
        head = head[head.rfind(b"<<"):]
        length = re.search(rb"/Length\s+(\d+)", head)
        if not length:
            continue
        raw = data[start:start + int(length.group(1))]
        try:
            if b"/ASCII85Decode" in head:
                raw = base64.a85decode(raw.strip(), adobe=True)
            yield zlib.decompress(raw)
        except (zlib.error, ValueError):
            continue


def inspect(path):
    """Facts about one PDF file."""
    with open(path, "rb") as handle:
        data = handle.read()
    pages = len(re.findall(rb"/Type\s*/Page(?![s\w])", data))
    sizes = [
        (round(float(m.group(3)) - float(m.group(1)), 2), round(float(m.group(4)) - float(m.group(2)), 2))
        for m in re.finditer(
            rb"/MediaBox\s*\[\s*([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s+([\d.\-]+)\s*\]", data)
    ]
    fonts = sorted({m.group(1).decode("ascii") for m in re.finditer(rb"/BaseFont\s*/([^\s/>\]]+)", data)})
    font_files = len(re.findall(rb"/FontFile2?3?\s", data))
    descriptors = len(re.findall(rb"/Type\s*/FontDescriptor", data))
    not_embedded = [f for f in fonts if "+" not in f or f.split("+", 1)[1] in STANDARD_14]
    operators = set()
    for content in _streams(data):
        if b"BT" not in content and b" re" not in content and b" l" not in content:
            continue
        for op in (b"rg", b"RG", b"k", b"K", b"g", b"G"):
            if re.search(rb"(?<![\w/])[\d.]+\s+" + op + rb"(?=\s)", content):
                operators.add(op.decode("ascii"))
    return {
        "pages": pages,
        "page_sizes": sorted(set(sizes)),
        "all_pages_same_size": len(set(sizes)) == 1 and len(sizes) == pages,
        "fonts": fonts,
        "fonts_embedded": bool(fonts) and not not_embedded and font_files == descriptors == len(fonts),
        "type3_fonts": len(re.findall(rb"/Subtype\s*/Type3", data)),
        "images": len(re.findall(rb"/Subtype\s*/Image", data)),
        "annotations": len(re.findall(rb"/Annots\s", data)),
        "bookmarks": len(re.findall(rb"/Outlines\s", data)),
        "rgb_operators": sorted(op for op in operators if op in ("rg", "RG")),
        "colour_operators": sorted(operators),
        "bytes": len(data),
    }


def problems(path, pages=None, size=None, tolerance=0.5, allow_rgb=False):
    """List of reasons this PDF is not print-ready; empty when it is."""
    info = inspect(path)
    faults = []
    if pages is not None and info["pages"] != pages:
        faults.append("has %d pages, expected %d" % (info["pages"], pages))
    if not info["all_pages_same_size"]:
        faults.append("pages differ in size: %s" % info["page_sizes"])
    if size is not None:
        for w, h in info["page_sizes"]:
            if abs(w - size[0]) > tolerance or abs(h - size[1]) > tolerance:
                faults.append("page size %.2f x %.2f pt, expected %.2f x %.2f" % (w, h, size[0], size[1]))
    if not info["fonts_embedded"]:
        faults.append("a font is not embedded: %s" % ", ".join(info["fonts"]))
    if info["type3_fonts"]:
        faults.append("Type 3 fonts present")
    if info["images"]:
        faults.append("raster images present")
    if info["annotations"] or info["bookmarks"]:
        faults.append("annotations or bookmarks present")
    if info["rgb_operators"] and not allow_rgb:
        faults.append("RGB colour used")
    return faults
