"""Home-print editions: the pages of a bound book placed on US Letter or A4 sheets.

Page 1 is a cover drawn for the sheet (pages.printable_cover), page 2 the readme page.
Each interior page is cut to its safe area (the trim minus the book's margins; on
odd pages the inside margin is on the left) and centred on the sheet, at one
scale for the whole file. The scale never goes below 1.00 (no text smaller than
in the book) and never above the cap. Everything stays vector: pypdf copies the
page content under a clipping rectangle and a transformation.
"""
from pypdf import PdfReader, PdfWriter
from pypdf.generic import FloatObject, NameObject, RectangleObject

INCH = 72.0
LETTER = (612.0, 792.0)
A4 = (595.276, 841.89)  # 210 x 297 mm, the size the puzzle-book package uses
SHEETS = {"letter": LETTER, "a4": A4}
SHEET_MARGIN_IN = 0.5     # white border kept on the sheet for home printers
# narrower borders tried in turn when a page would otherwise need a scale below 1.00 (an
# 8.5 x 11 in page on A4); home printers leave about 0.25 in unprinted at most
SHEET_MARGINS_IN = (0.5, 0.4, 0.3, 0.25)
SCALE_MIN, SCALE_MAX = 1.00, 1.30


class ImposeError(Exception):
    pass


def safe_rect(number, trim_in, gutter_in, outside_in=0.5, top_in=0.5, bottom_in=0.5):
    """The safe area of page `number` (1-based) in points: (x0, y0, x1, y1)."""
    w, h = trim_in[0] * INCH, trim_in[1] * INCH
    inside, outside = gutter_in * INCH, outside_in * INCH
    left, right = (inside, outside) if number % 2 else (outside, inside)
    return (left, bottom_in * INCH, w - right, h - top_in * INCH)


def fit_scale(content, sheet, margin_in, low=None, high=None):
    """The largest scale that fits `content` (w, h) on `sheet` (w, h) inside the margin,
    capped at `high`; refuses one below `low`."""
    room_w = sheet[0] - 2 * margin_in * INCH
    room_h = sheet[1] - 2 * margin_in * INCH
    scale = min(room_w / content[0], room_h / content[1])
    if high is not None:
        scale = min(scale, high)
    if low is not None and scale < low - 1e-9:
        raise ImposeError("the pages fit only at %.3f, below %.2f" % (scale, low))
    return scale


def placement(rect, scale, sheet):
    """Offsets (tx, ty) that centre `rect`, scaled, on `sheet`."""
    x0, y0, x1, y1 = rect
    tx = (sheet[0] - scale * (x1 - x0)) / 2.0 - scale * x0
    ty = (sheet[1] - scale * (y1 - y0)) / 2.0 - scale * y0
    return tx, ty


def place(writer, source_page, rect, scale, sheet):
    """Add a sheet to `writer` holding `rect` of `source_page`, clipped and scaled.
    The page is copied once (its fonts are shared with the other pages) and its own
    content is wrapped: transformation, clipping rectangle, then the original drawing."""
    tx, ty = placement(rect, scale, sheet)
    page = writer.add_page(source_page)
    content = page.get_contents()
    x0, y0, x1, y1 = rect
    ops = [([FloatObject(v) for v in (scale, 0, 0, scale, tx, ty)], b"cm"),
           ([FloatObject(v) for v in (x0, y0, x1 - x0, y1 - y0)], b"re"),
           ([], b"W"), ([], b"n")]
    content.operations = [([], b"q")] + ops + content.operations + [([], b"Q")]
    page.replace_contents(content)
    for box in ("/CropBox", "/TrimBox", "/BleedBox", "/ArtBox"):
        if box in page:
            del page[NameObject(box)]
    page.mediabox = RectangleObject((0, 0, sheet[0], sheet[1]))
    page.compress_content_streams()
    return page


def impose_book(interior_pdf, trim_in, gutter_in, sheet, out_pdf, front_pdfs=(), title="", author="",
                margin_in=SHEET_MARGIN_IN):
    """Write the home-print file: the pages of `front_pdfs` (already at the sheet size:
    the printable cover, the readme page), then every interior page in order.
    Returns a summary with the scale and where each interior page landed."""
    interior = PdfReader(interior_pdf)
    writer = PdfWriter()
    extra = 0
    for front_pdf in front_pdfs:
        for page in PdfReader(front_pdf).pages:
            pw, ph = float(page.mediabox.width), float(page.mediabox.height)
            if abs(pw - sheet[0]) > 0.5 or abs(ph - sheet[1]) > 0.5:
                raise ImposeError("%s is not the sheet size" % front_pdf)
            writer.add_page(page)
            extra += 1
    first = safe_rect(1, trim_in, gutter_in)
    content = (first[2] - first[0], first[3] - first[1])
    margins = [m for m in SHEET_MARGINS_IN if m <= margin_in] or [margin_in]
    for margin_in in margins:
        try:
            scale = fit_scale(content, sheet, margin_in, low=SCALE_MIN, high=SCALE_MAX)
            break
        except ImposeError:
            if margin_in == margins[-1]:
                raise
    for number, page in enumerate(interior.pages, start=1):
        place(writer, page, safe_rect(number, trim_in, gutter_in), scale, sheet)
    writer.add_metadata({"/Title": title + " (printable edition)" if title else "",
                         "/Author": author, "/Producer": "pypdf"})
    with open(out_pdf, "wb") as handle:
        writer.write(handle)
    return {
        "pages": len(interior.pages) + extra,
        "book_pages": len(interior.pages),
        "pages_before_book": extra,
        "sheet_pt": [round(sheet[0], 3), round(sheet[1], 3)],
        "scale": round(scale, 4),
        "safe_area_in": [round((first[2] - first[0]) / INCH, 4), round((first[3] - first[1]) / INCH, 4)],
        "sheet_margin_in": margin_in,
    }
